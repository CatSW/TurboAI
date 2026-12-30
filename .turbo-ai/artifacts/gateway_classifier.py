#!/usr/bin/env python3
# Copyright (c) 2026 Stefano Vesco (IK0VCK) - CatSW. All rights reserved.
# Version 1.0
from __future__ import annotations

import contextlib
import difflib
import hashlib
import importlib.util
import io
import re
import shutil
import sys
import tempfile
import zipfile
from dataclasses import dataclass, field
from enum import Enum
from pathlib import Path
from types import ModuleType
from typing import Any

ARTIFACTS_DIR = Path(__file__).resolve().parent

_MODULE_CACHE: dict[str, ModuleType] = {}

_CR_FILENAME_RE = re.compile(r"^context-request-[A-Za-z0-9._-]+\.md$")
_CR_HEADER_RE = re.compile(r"^#\s+files\s+needed\s+for\s+\S.*$", re.IGNORECASE)
_CR_FRONTMATTER_FILENAME_RE = re.compile(r"^filename\s*:\s*(.+?)\s*$", re.IGNORECASE)
_SLICE_SUFFIX_RE = re.compile(r"^\d+-\d+(?:,\d+-\d+)*$")
_SAFE_DESC_RE = re.compile(r"[^A-Za-z0-9._-]+")
_SAFE_ZIP_NAME_RE = re.compile(r"^FromLlm-[A-Za-z0-9._-]+\.zip$", re.IGNORECASE)

_BUNDLE_HEADER_RE = re.compile(r"^#\s*CONTEXT\s+BUNDLE\s*$", re.IGNORECASE)
_BUNDLE_VERSION_RE = re.compile(r"^#\s*BundleFormatVersion\s*:\s*(\S+)\s*$", re.IGNORECASE)
_V3_START_LOOSE_RE = re.compile(r"^\s*<<<FILE\b")
_V3_END_LOOSE_RE = re.compile(r"^\s*<<<END\s+FILE\b")

_FENCE_OPEN_RE = re.compile(r"^[ \t]{0,3}(`{3,}|~{3,})([^\r\n]*)$")
_URL_RE = re.compile(r"(?:https?://|www\.)\S+", re.IGNORECASE)

_TAI_DIAGNOSTICS_RE = re.compile(r"\bTAI-DIAGNOSTICS\b", re.IGNORECASE)
_QUESTION_PHRASE_PATTERNS: tuple[tuple[str, re.Pattern[str]], ...] = (
    ("marker TAI-DIAGNOSTICS", _TAI_DIAGNOSTICS_RE),
    (
        "richiesta conferma/scelta IT",
        re.compile(
            r"\b(?:"
            r"mi\s+confermi|confermi|puoi\s+confermare|vorrei\s+conferma|"
            r"in\s+attesa\s+di\s+conferma|prima\s+di\s+procedere|"
            r"preferisci|quale\s+opzion[ei]|quale\s+preferisci|scegli|"
            r"indicami|fammi\s+sapere|chiarisc\w*|"
            r"se\s+vuoi\s+che\s+proceda|"
            r"attendo\s+(?:la\s+tua\s+|una\s+)?(?:conferma|risposta|scelta|decisione|indicazione|chiariment\w*)|"
            r"(?:richied\w*|serv\w*|necessari\w*)\s+(?:un\s+)?chiariment\w*|"
            r"(?:ambiguit[aà]|contraddizion[ei])\s+(?:rilevat\w*|bloccant\w*|da\s+risolvere|material\w*)|"
            r"segnalo\s+(?:un[' ]?)?(?:ambiguit[aà]|contraddizion[ei])|"
            r"decisione\s+richiest\w*"
            r")\b",
            re.IGNORECASE,
        ),
    ),
    (
        "richiesta conferma/scelta EN",
        re.compile(
            r"\b(?:"
            r"please\s+confirm|can\s+you\s+confirm|could\s+you\s+confirm|would\s+you\s+confirm|"
            r"confirm\s+(?:if|whether|that|before)|"
            r"which\s+option|which\s+approach|which\s+one|"
            r"do\s+you\s+prefer|would\s+you\s+prefer|would\s+you\s+like|"
            r"please\s+choose|please\s+clarify|need\s+clarification|"
            r"before\s+proceeding|"
            r"waiting\s+for\s+your\s+(?:confirmation|answer|choice|decision|input)|"
            r"let\s+me\s+know\s+(?:if|which|how|whether)|"
            r"decision\s+required|"
            r"(?:material\s+)?contradiction\s+(?:detected|found|to\s+resolve)"
            r")\b",
            re.IGNORECASE,
        ),
    ),
)


class ResponseKind(str, Enum):
    """Esiti esclusivi della classificazione risposte LLM per il canale G."""

    AMBIGUOUS_FAIL_SAFE = "AMBIGUOUS_FAIL_SAFE"
    USER_QUESTION_STOP = "USER_QUESTION_STOP"
    ZIP_DELIVERY_MITM = "ZIP_DELIVERY_MITM"
    CONTEXT_REQUEST_AUTO = "CONTEXT_REQUEST_AUTO"
    TEXT_ONLY_STOP = "TEXT_ONLY_STOP"


@dataclass
class ClassificationResult:
    """Esito strutturato di classify_response()."""

    kind: ResponseKind
    reason: str
    context_request_name: str | None = None
    context_request_text: str | None = None
    context_request_paths: list[str] = field(default_factory=list)
    staged_zip_path: Path | None = None
    zip_members: list[str] = field(default_factory=list)
    declared_script: str | None = None
    script_preview: str | None = None
    file_previews: dict[str, str] = field(default_factory=dict)
    warnings: list[str] = field(default_factory=list)


@dataclass
class _V3Entry:
    path: str
    data: bytes
    expected_bytes: int | None
    expected_sha256: str | None


@dataclass
class _ContextRequestCandidate:
    name: str | None
    text: str
    paths: list[str]
    error: str | None = None


def _load_local_module(alias: str, filename: str) -> ModuleType:
    """Carica un modulo fratello da .turbo-ai/artifacts via importlib.util."""
    cached = _MODULE_CACHE.get(alias)
    if cached is not None:
        return cached
    mod_path = ARTIFACTS_DIR / filename
    if not mod_path.is_file():
        raise RuntimeError(f"Modulo locale richiesto non trovato: {mod_path}")
    spec = importlib.util.spec_from_file_location(alias, mod_path)
    if spec is None or spec.loader is None:
        raise RuntimeError(f"Impossibile creare spec importlib per: {mod_path}")
    module = importlib.util.module_from_spec(spec)
    prev = sys.modules.get(alias)
    sys.modules[alias] = module
    try:
        spec.loader.exec_module(module)
    except Exception:
        if prev is None:
            sys.modules.pop(alias, None)
        else:
            sys.modules[alias] = prev
        raise
    _MODULE_CACHE[alias] = module
    return module


def _get_unbundler() -> ModuleType:
    return _load_local_module("tai_gw_unbundler", "unbundler.py")


def _get_genera_zip() -> ModuleType:
    return _load_local_module("tai_gw_genera_zip", "genera_zip.py")


def _get_process_zip() -> ModuleType:
    return _load_local_module("tai_gw_process_zip", "process-zip-and-scripts-from-llm.py")


def _sanitize_description(description: str) -> str:
    cleaned = _SAFE_DESC_RE.sub("-", (description or "").strip()).strip(".-")
    return cleaned or "bridge"


def _fail_safe(reason: str, warnings: list[str] | None = None) -> ClassificationResult:
    return ClassificationResult(
        kind=ResponseKind.AMBIGUOUS_FAIL_SAFE,
        reason=reason,
        warnings=list(warnings) if warnings else [],
    )


def _split_fenced_segments(text: str) -> list[tuple[bool, str, str]]:
    """Suddivide il testo in segmenti (is_fenced, info_string, raw_content).

    Mentre si e' dentro un blocco V3 non-fenced (<<<FILE ...>>> ... <<<END FILE>>>),
    eventuali code fence interni al payload del file non aprono segmenti markdown.
    """
    lines = text.splitlines(keepends=True)
    segments: list[tuple[bool, str, str]] = []
    plain_buf: list[str] = []
    fence_buf: list[str] = []
    fence_char: str | None = None
    fence_len = 0
    fence_info = ""
    in_v3_file = False

    def flush_plain() -> None:
        if plain_buf:
            segments.append((False, "", "".join(plain_buf)))
            plain_buf.clear()

    for raw_line in lines:
        line = raw_line.rstrip("\r\n")
        if fence_char is None:
            if in_v3_file:
                plain_buf.append(raw_line)
                if _V3_END_LOOSE_RE.match(line):
                    in_v3_file = False
                continue

            if _V3_START_LOOSE_RE.match(line):
                in_v3_file = True
                plain_buf.append(raw_line)
                continue

            m = _FENCE_OPEN_RE.match(line)
            if m:
                marker = m.group(1)
                info = m.group(2).strip()
                if marker[0] == "`" and "`" in info:
                    plain_buf.append(raw_line)
                    continue
                flush_plain()
                fence_char = marker[0]
                fence_len = len(marker)
                fence_info = info
                fence_buf = []
                continue
            plain_buf.append(raw_line)
        else:
            close_re = re.compile(
                rf"^[ \t]{{0,3}}{re.escape(fence_char)}{{{fence_len},}}[ \t]*$"
            )
            if close_re.match(line):
                segments.append((True, fence_info, "".join(fence_buf)))
                fence_char = None
                fence_len = 0
                fence_info = ""
                fence_buf = []
            else:
                fence_buf.append(raw_line)

    if fence_char is not None:
        segments.append((True, fence_info, "".join(fence_buf)))
    flush_plain()
    return segments


def _is_fenced_v3_candidate(info: str, content: str) -> bool:
    """True se un blocco fenced rappresenta un bundle/blocco V3."""
    if not _looks_like_v3_text(content):
        return False
    if re.search(r"^#\s*CONTEXT\s+BUNDLE\s*$", content, re.IGNORECASE | re.MULTILINE):
        return True
    if re.search(
        r"^#\s*BundleFormatVersion\s*:\s*\S+",
        content,
        re.IGNORECASE | re.MULTILINE,
    ):
        return True
    info_lang = info.split()[0].lower() if info.strip() else ""
    if info_lang in ("", "text", "txt", "markdown", "md"):
        for raw_line in content.splitlines():
            m = re.match(r'^\s*<<<FILE\s+path="([^"]*)"', raw_line)
            if m and m.group(1) != "...":
                return True
    return False


def _strip_inline_code(text: str) -> str:
    """Rimuove span inline code (`...`, ``...``) senza alterare il resto del testo."""
    out: list[str] = []
    i = 0
    n = len(text)
    while i < n:
        if text[i] != "`":
            out.append(text[i])
            i += 1
            continue
        j = i
        while j < n and text[j] == "`":
            j += 1
        tick_len = j - i
        close_idx = -1
        k = j
        while k < n:
            if text[k] == "`":
                m = k
                while m < n and text[m] == "`":
                    m += 1
                if m - k == tick_len:
                    close_idx = m
                    break
                k = m
            else:
                k += 1
        if close_idx != -1:
            out.append(" ")
            i = close_idx
        else:
            out.append(text[i:j])
            i = j
    return "".join(out)


def _detect_question_in_prose(prose: str) -> str | None:
    """Rileva domande o richieste esplicite di conferma/scelta nella prosa esterna."""
    cleaned = _strip_inline_code(prose)
    cleaned = _URL_RE.sub(" ", cleaned)
    if "?" in cleaned:
        return "Domanda esplicita ('?') rilevata nella prosa esterna."
    for label, pattern in _QUESTION_PHRASE_PATTERNS:
        m = pattern.search(cleaned)
        if m:
            return f"Richiesta/segnale utente rilevato ({label}: {m.group(0)!r})."
    return None


def _looks_like_v3_text(text: str) -> bool:
    """True se il testo contiene header BundleFormatVersion 3 o marker <<<FILE/<<<END FILE>>>."""
    has_ctx_header = False
    has_ver_header = False
    for raw_line in text.splitlines():
        line = raw_line.rstrip("\r\n")
        if _V3_START_LOOSE_RE.match(line) or _V3_END_LOOSE_RE.match(line):
            return True
        if _BUNDLE_HEADER_RE.match(line):
            has_ctx_header = True
        elif _BUNDLE_VERSION_RE.match(line):
            has_ver_header = True
    return has_ctx_header or has_ver_header


def _validate_v3_path(raw_path: str, *, unbundler: ModuleType) -> tuple[str | None, str | None]:
    """Valida strettamente un path di entry V3 senza lasciar propagare SystemExit."""
    if not raw_path or not raw_path.strip():
        return None, "Path V3 vuoto."
    if raw_path != raw_path.strip():
        return None, f"Path V3 con spazi iniziali/finali non consentiti: {raw_path!r}"
    if "\x00" in raw_path:
        return None, f"Path V3 con carattere NUL non consentito: {raw_path!r}"
    if "\\" in raw_path:
        return None, f"Path V3 con backslash '\\' non consentito: {raw_path!r}"
    if ":" in raw_path:
        return None, f"Path V3 con drive letter o ':' non consentito: {raw_path!r}"
    if raw_path.startswith("/") or raw_path.endswith("/"):
        return None, f"Path V3 assoluto o di sola directory non consentito: {raw_path!r}"
    parts = raw_path.split("/")
    if any(p == "" or p == "." or p == ".." for p in parts):
        return None, f"Path V3 con segmenti vuoti, '.' o traversal '..': {raw_path!r}"

    err_buf = io.StringIO()
    out_buf = io.StringIO()
    try:
        with contextlib.redirect_stdout(out_buf), contextlib.redirect_stderr(err_buf):
            norm = unbundler.safe_rel_path(raw_path)
    except SystemExit:
        detail = err_buf.getvalue().strip() or raw_path
        return None, f"Path V3 rifiutato da unbundler.safe_rel_path: {detail}"
    return norm, None


def _matches_v3_constraints(
    data: bytes,
    exp_bytes: int | None,
    exp_sha: str | None,
) -> bool:
    if exp_bytes is not None and len(data) != exp_bytes:
        return False
    if exp_sha is not None and hashlib.sha256(data).hexdigest() != exp_sha:
        return False
    return True


def _strip_single_trailing_eol(raw_body: str) -> str:
    if raw_body.endswith("\r\n"):
        return raw_body[:-2]
    if raw_body.endswith("\n"):
        return raw_body[:-1]
    return raw_body


def _parse_v3_strict(
    v3_text: str,
    *,
    unbundler: ModuleType,
) -> tuple[list[_V3Entry], list[str], str | None, str]:
    """
    Parsa in modo strict un blocco BundleFormatVersion 3.
    Ritorna (entries, warnings, error, remaining_prose_outside_v3).
    """
    lines = v3_text.splitlines(keepends=True)
    n = len(lines)
    i = 0
    entries: list[_V3Entry] = []
    warnings: list[str] = []
    outside_lines: list[str] = []
    seen_lower: set[str] = set()
    has_ctx_header = False
    has_ver_header = False
    declared_version: str | None = None

    while i < n:
        raw_line = lines[i]
        line = raw_line.rstrip("\r\n")

        if _V3_END_LOOSE_RE.match(line):
            return [], warnings, "Tag di chiusura <<<END FILE>>> orfano nel bundle V3.", ""

        if _V3_START_LOOSE_RE.match(line):
            m = unbundler.FILE_V3_START.match(line)
            if not m:
                return [], warnings, f"Header <<<FILE ...>>> V3 malformato: {line!r}", ""
            raw_path = m.group(1)
            exp_bytes = int(m.group(2)) if m.group(2) is not None else None
            exp_sha = m.group(3).lower() if m.group(3) is not None else None

            norm_path, path_err = _validate_v3_path(raw_path, unbundler=unbundler)
            if path_err is not None or norm_path is None:
                return [], warnings, path_err or f"Path V3 non valido: {raw_path!r}", ""

            norm_key = norm_path.lower()
            if norm_key in seen_lower:
                return [], warnings, f"Path V3 duplicato (o collisione case-insensitive): {norm_path!r}", ""
            seen_lower.add(norm_key)

            i += 1
            content_raw_lines: list[str] = []
            closed = False
            while i < n:
                cur_raw = lines[i]
                cur_line = cur_raw.rstrip("\r\n")
                if unbundler.FILE_V3_END.match(cur_line):
                    closed = True
                    i += 1
                    break
                if _V3_END_LOOSE_RE.match(cur_line):
                    return (
                        [],
                        warnings,
                        f"Tag di chiusura <<<END FILE>>> malformato per '{norm_path}': {cur_line!r}",
                        "",
                    )
                content_raw_lines.append(cur_raw)
                i += 1

            if not closed:
                return [], warnings, f"Blocco file V3 '{norm_path}' senza chiusura <<<END FILE>>>.", ""

            # Se il blocco non dichiara bytes/sha256, vieta header <<<FILE>>> annidati
            # per intercettare la dimenticanza di <<<END FILE>>> tra due file consecutivi.
            if exp_bytes is None and exp_sha is None:
                for inner_raw in content_raw_lines:
                    if unbundler.FILE_V3_START.match(inner_raw.rstrip("\r\n")):
                        return (
                            [],
                            warnings,
                            f"Blocco file V3 '{norm_path}' privo di chiusura prima del <<<FILE successivo.",
                            "",
                        )

            raw_body = _strip_single_trailing_eol("".join(content_raw_lines))
            exact_bytes = raw_body.encode("utf-8")
            lf_bytes = "\n".join(l.rstrip("\r\n") for l in content_raw_lines).encode("utf-8")

            if exp_bytes is not None or exp_sha is not None:
                if _matches_v3_constraints(exact_bytes, exp_bytes, exp_sha):
                    chosen_bytes = exact_bytes
                elif lf_bytes != exact_bytes and _matches_v3_constraints(lf_bytes, exp_bytes, exp_sha):
                    chosen_bytes = lf_bytes
                else:
                    actual_len = len(exact_bytes)
                    actual_sha = hashlib.sha256(exact_bytes).hexdigest()
                    if exp_bytes is not None and actual_len != exp_bytes:
                        return (
                            [],
                            warnings,
                            f"Mismatch bytes per '{norm_path}': dichiarati={exp_bytes}, reali={actual_len}.",
                            "",
                        )
                    return (
                        [],
                        warnings,
                        f"Mismatch sha256 per '{norm_path}': dichiarato={exp_sha}, reale={actual_sha}.",
                        "",
                    )
            else:
                chosen_bytes = exact_bytes

            entries.append(
                _V3Entry(
                    path=norm_path,
                    data=chosen_bytes,
                    expected_bytes=exp_bytes,
                    expected_sha256=exp_sha,
                )
            )
            continue

        if _BUNDLE_HEADER_RE.match(line):
            has_ctx_header = True
            i += 1
            continue

        vm = _BUNDLE_VERSION_RE.match(line)
        if vm:
            has_ver_header = True
            declared_version = vm.group(1).strip()
            i += 1
            continue

        # Ignora righe di metadata commentate tipiche dell'header V3
        if (has_ctx_header or has_ver_header) and not entries and line.startswith("#"):
            i += 1
            continue

        outside_lines.append(raw_line)
        i += 1

    if declared_version is not None and declared_version != "3":
        return (
            [],
            warnings,
            f"BundleFormatVersion non supportata: {declared_version!r} (attesa '3').",
            "",
        )

    if not entries:
        return (
            [],
            warnings,
            "Header bundle V3 rilevato senza alcun blocco <<<FILE ...>>> completo.",
            "",
        )

    # Verifica collisioni file vs directory (es. "a" e "a/b.txt")
    entry_paths = [e.path for e in entries]
    lower_set = {p.lower() for p in entry_paths}
    for p in entry_paths:
        parts = p.split("/")
        for depth in range(1, len(parts)):
            prefix = "/".join(parts[:depth]).lower()
            if prefix in lower_set:
                return (
                    [],
                    warnings,
                    f"Collisione file/directory nel bundle V3: '{prefix}' vs '{p}'.",
                    "",
                )

    if not (has_ctx_header and has_ver_header):
        warnings.append("Header '# CONTEXT BUNDLE' / '# BundleFormatVersion: 3' non completo.")

    return entries, warnings, None, "".join(outside_lines)


def _strip_cr_frontmatter(raw_block: str) -> tuple[str | None, str, str | None]:
    """
    Rimuove opzionale front-matter AI Studio:
        ---
        filename: context-request-<desc>.md
        ---
    Ritorna (filename_or_none, body_without_frontmatter, error_or_none).
    """
    lines = raw_block.splitlines()
    while lines and not lines[0].strip():
        lines.pop(0)
    while lines and not lines[-1].strip():
        lines.pop()
    if not lines:
        return None, "", "Blocco context-request vuoto."

    if lines[0].strip() != "---":
        return None, "\n".join(lines), None

    close_idx = None
    for idx in range(1, len(lines)):
        if lines[idx].strip() == "---":
            close_idx = idx
            break
    if close_idx is None:
        return None, "", "Front-matter AI Studio in context-request non chiuso ('---' mancante)."

    fm_lines = [l.strip() for l in lines[1:close_idx] if l.strip()]
    filename: str | None = None
    for fm in fm_lines:
        m = _CR_FRONTMATTER_FILENAME_RE.match(fm)
        if not m:
            return None, "", f"Riga front-matter context-request non riconosciuta: {fm!r}"
        if filename is not None:
            return None, "", "Campo 'filename' duplicato nel front-matter context-request."
        filename = m.group(1).strip()

    if filename is None:
        return None, "", "Front-matter context-request privo del campo 'filename'."
    if not _CR_FILENAME_RE.match(filename) or ".." in filename:
        return None, "", f"Nome file context-request non valido nel front-matter: {filename!r}"

    rest = lines[close_idx + 1 :]
    while rest and not rest[0].strip():
        rest.pop(0)
    return filename, "\n".join(rest), None


def _validate_cr_path_line(
    raw_line: str,
    *,
    unbundler: ModuleType,
    solution_root: Path | None,
) -> tuple[str | None, str | None]:
    """Valida una singola riga path di una context-request."""
    line = raw_line.strip()
    if not line:
        return None, "Riga path vuota."
    if "\x00" in line:
        return None, f"Path context-request con carattere NUL: {line!r}"
    if any(ch.isspace() for ch in line):
        return None, f"Testo estraneo nella lista path della context-request: {line!r}"
    if line.startswith(("#", "-", "*", ">", "+")):
        return None, f"Riga non valida (commento/elenco/testo) nella context-request: {line!r}"
    if "://" in line:
        return None, f"URL non consentito nella context-request: {line!r}"
    if "*" in line or "?" in line:
        return None, f"Wildcard non consentito nella context-request: {line!r}"
    if "\\" in line:
        return None, f"Backslash non consentito nella context-request: {line!r}"
    if any(ch in line for ch in (";", "|", "<", ">", '"', "'")):
        return None, f"Carattere non valido nella context-request: {line!r}"

    base_path = line
    slice_suffix = ""
    if ":" in line:
        # Supporta slice TurboAI path:start-end[,start2-end2], rifiutando drive letter (es. C:foo)
        head, tail = line.rsplit(":", 1)
        is_drive_like = len(head) == 1 and head.isalpha()
        if is_drive_like or ":" in head or not _SLICE_SUFFIX_RE.match(tail):
            return None, f"Drive letter o ':' non valido nella context-request: {line!r}"
        base_path = head
        slice_suffix = f":{tail}"

    if base_path.startswith("/") or base_path.endswith("/"):
        return None, f"Path assoluto o di sola directory nella context-request: {line!r}"
    parts = base_path.split("/")
    if any(p == "" or p == "." or p == ".." for p in parts):
        return None, f"Path con segmenti non sicuri ('.', '..', vuoto) nella context-request: {line!r}"

    err_buf = io.StringIO()
    out_buf = io.StringIO()
    try:
        with contextlib.redirect_stdout(out_buf), contextlib.redirect_stderr(err_buf):
            norm_base = unbundler.safe_rel_path(base_path)
            if solution_root is not None:
                unbundler.safe_target(solution_root, norm_base)
    except SystemExit:
        detail = err_buf.getvalue().strip() or line
        return None, f"Path context-request non sicuro: {detail}"

    return f"{norm_base}{slice_suffix}", None


def _parse_context_request_block(
    raw_block: str,
    *,
    unbundler: ModuleType,
    solution_root: Path | None,
) -> _ContextRequestCandidate:
    """Analizza e valida un singolo blocco context-request."""
    fm_name, body, fm_err = _strip_cr_frontmatter(raw_block)
    if fm_err is not None:
        return _ContextRequestCandidate(name=fm_name, text="", paths=[], error=fm_err)

    lines = [l.rstrip() for l in body.splitlines()]
    while lines and not lines[0].strip():
        lines.pop(0)
    while lines and not lines[-1].strip():
        lines.pop()

    if not lines or not _CR_HEADER_RE.match(lines[0].strip()):
        return _ContextRequestCandidate(
            name=fm_name,
            text="",
            paths=[],
            error="Prima riga context-request non valida (atteso '# files needed for ...').",
        )

    header = lines[0].strip()
    raw_path_lines = [l for l in lines[1:] if l.strip()]
    if not raw_path_lines:
        return _ContextRequestCandidate(
            name=fm_name,
            text="",
            paths=[],
            error="Context-request priva di path richiesti.",
        )

    validated_paths: list[str] = []
    for pl in raw_path_lines:
        norm_p, err = _validate_cr_path_line(pl, unbundler=unbundler, solution_root=solution_root)
        if err is not None or norm_p is None:
            return _ContextRequestCandidate(name=fm_name, text="", paths=[], error=err)
        validated_paths.append(norm_p)

    clean_text = "\n".join([header, *validated_paths]) + "\n"
    return _ContextRequestCandidate(name=fm_name, text=clean_text, paths=validated_paths)


def _looks_like_context_request(raw_block: str) -> bool:
    """Riconosce un blocco candidato context-request (con o senza front-matter AI Studio)."""
    lines = [l.strip() for l in raw_block.splitlines() if l.strip()]
    if not lines:
        return False
    if lines[0] == "---":
        has_filename_fm = False
        close_idx = None
        for idx, line in enumerate(lines[1:], start=1):
            if line == "---":
                close_idx = idx
                break
            m = _CR_FRONTMATTER_FILENAME_RE.match(line)
            if m:
                has_filename_fm = True
                if m.group(1).strip().lower().startswith("context-request-"):
                    return True
        if close_idx is not None and close_idx + 1 < len(lines):
            if _CR_HEADER_RE.match(lines[close_idx + 1]):
                return True
        if has_filename_fm and any(_CR_HEADER_RE.match(line) for line in lines):
            return True
    return any(_CR_HEADER_RE.match(line) for line in lines[:3])


def _extract_bare_context_requests(plain_text: str) -> tuple[list[str], str]:
    """
    Estrae eventuali blocchi context-request non racchiusi in code fence.
    Ritorna (lista_blocchi_cr, prosa_residua).
    """
    lines = plain_text.splitlines(keepends=True)
    n = len(lines)
    i = 0
    found: list[str] = []
    prose_out: list[str] = []

    while i < n:
        stripped = lines[i].strip()
        starts_fm = False
        if stripped == "---":
            j = i + 1
            while j < n and lines[j].strip() != "---":
                j += 1
            if j < n:
                fm_slice = "".join(lines[i : j + 1])
                if re.search(r"filename\s*:\s*context-request-", fm_slice, re.IGNORECASE):
                    starts_fm = True
                elif re.search(r"filename\s*:", fm_slice, re.IGNORECASE):
                    k = j + 1
                    while k < n and not lines[k].strip():
                        k += 1
                    if k < n and _CR_HEADER_RE.match(lines[k].strip()):
                        starts_fm = True

        if starts_fm or _CR_HEADER_RE.match(stripped):
            block_lines: list[str] = []
            if starts_fm:
                while i < n and lines[i].strip() != "---":
                    block_lines.append(lines[i])
                    i += 1
                if i < n:
                    block_lines.append(lines[i])  # closing ---
                    i += 1
                while i < n and not lines[i].strip():
                    block_lines.append(lines[i])
                    i += 1
                if i < n:
                    block_lines.append(lines[i])  # header line
                    i += 1
            else:
                block_lines.append(lines[i])
                i += 1

            while i < n and lines[i].strip():
                block_lines.append(lines[i])
                i += 1

            found.append("".join(block_lines))
            continue

        prose_out.append(lines[i])
        i += 1

    return found, "".join(prose_out)


def _is_binary_bytes(data: bytes) -> bool:
    return b"\x00" in data


def _truncate_preview(text: str, *, max_lines: int = 80, max_chars: int = 4000) -> str:
    lines = text.splitlines()
    truncated = False
    total_lines = len(lines)
    if total_lines > max_lines:
        lines = lines[:max_lines]
        truncated = True
    out = "\n".join(lines)
    if len(out) > max_chars:
        out = out[:max_chars]
        truncated = True
    if truncated:
        out += f"\n... [troncato, {total_lines} righe totali]"
    return out


def build_file_preview(
    rel_path: str,
    content_bytes: bytes,
    solution_root: Path | None = None,
    *,
    max_lines: int = 80,
    max_chars: int = 4000,
) -> str:
    """Costruisce un'anteprima testuale o un unified diff sintetico rispetto a solution_root."""
    norm = rel_path.replace("\\", "/")
    existing: Path | None = None
    if solution_root is not None:
        candidate = (solution_root.resolve() / norm).resolve()
        if candidate.is_relative_to(solution_root.resolve()) and candidate.is_file():
            existing = candidate

    if existing is not None:
        try:
            old_bytes = existing.read_bytes()
        except OSError:
            old_bytes = None
        if old_bytes is not None:
            if old_bytes == content_bytes:
                return "[INVARIATO]"
            if _is_binary_bytes(old_bytes) or _is_binary_bytes(content_bytes):
                return f"[MODIFICATO - BINARIO, {len(old_bytes)} -> {len(content_bytes)} byte]"
            try:
                old_text = old_bytes.decode("utf-8")
                new_text = content_bytes.decode("utf-8")
            except UnicodeDecodeError:
                return f"[MODIFICATO - NON UTF-8, {len(old_bytes)} -> {len(content_bytes)} byte]"
            diff_lines = list(
                difflib.unified_diff(
                    old_text.splitlines(),
                    new_text.splitlines(),
                    fromfile=f"a/{norm}",
                    tofile=f"b/{norm}",
                    lineterm="",
                )
            )
            return _truncate_preview("\n".join(diff_lines), max_lines=max_lines, max_chars=max_chars)

    if _is_binary_bytes(content_bytes):
        return f"[NUOVO FILE - BINARIO, {len(content_bytes)} byte]"
    try:
        new_text = content_bytes.decode("utf-8")
    except UnicodeDecodeError:
        return f"[NUOVO FILE - NON UTF-8, {len(content_bytes)} byte]"
    return _truncate_preview(
        "[NUOVO FILE]\n" + new_text,
        max_lines=max_lines,
        max_chars=max_chars,
    )


def build_zip_previews(
    zip_path: Path,
    *,
    solution_root: Path | None = None,
    declared_script: str | None = None,
    max_lines: int = 80,
    max_chars: int = 4000,
) -> tuple[dict[str, str], str | None, list[str]]:
    """
    Costruisce anteprime/diff per ogni file dello ZIP e restituisce il testo
    completo dell'eventuale script dichiarato.
    """
    previews: dict[str, str] = {}
    script_preview: str | None = None
    warnings: list[str] = []
    declared_norm = declared_script.replace("\\", "/") if declared_script else None

    with zipfile.ZipFile(zip_path) as zf:
        for info in zf.infolist():
            norm = info.filename.replace("\\", "/")
            if norm.endswith("/"):
                continue
            data = zf.read(info)
            previews[norm] = build_file_preview(
                norm,
                data,
                solution_root=solution_root,
                max_lines=max_lines,
                max_chars=max_chars,
            )
            if declared_norm is not None and norm == declared_norm:
                try:
                    script_preview = data.decode("utf-8")
                except UnicodeDecodeError:
                    script_preview = data.decode("utf-8", errors="replace")
                    warnings.append(
                        f"Script dichiarato '{norm}' non e' UTF-8 valido; decodificato con replacement."
                    )

    return previews, script_preview, warnings


def _validate_zip_strict(
    zip_path: Path,
    *,
    validation_roots: list[Path],
    process_zip: ModuleType,
) -> tuple[list[str], str | None, str | None]:
    """
    Valida un file ZIP esistente con validate_zip_members(..., infos=...) e
    find_zip_declared_script(...) piu' controlli strict aggiuntivi.
    Ritorna (members_normalizzati, declared_script, error_or_none).
    """
    if not zip_path.is_file():
        return [], None, f"Artefatto ZIP non trovato: {zip_path}"

    try:
        with zipfile.ZipFile(zip_path) as zf:
            infos = zf.infolist()
            raw_members = [info.filename for info in infos]
    except (zipfile.BadZipFile, OSError, ValueError) as exc:
        return [], None, f"Artefatto ZIP non leggibile o corrotto: {exc}"

    if not infos:
        return [], None, "Artefatto ZIP vuoto."

    # Controlli strict aggiuntivi su nomi entry (backslash, vuoti, duplicati)
    seen_files_lower: set[str] = set()
    file_members: list[str] = []
    for info in infos:
        raw_name = info.filename
        if not raw_name or not raw_name.strip():
            return [], None, f"ZIP entry vuota non consentita: {raw_name!r}"
        if "\x00" in raw_name:
            return [], None, f"ZIP entry con carattere NUL non consentita: {raw_name!r}"
        if "\\" in raw_name:
            return [], None, f"ZIP entry con backslash non consentita: {raw_name!r}"
        if not raw_name.endswith("/"):
            key = raw_name.lower()
            if key in seen_files_lower:
                return [], None, f"ZIP entry duplicata (o collisione case-insensitive): {raw_name!r}"
            seen_files_lower.add(key)
            file_members.append(raw_name)

    if not file_members:
        return [], None, "Artefatto ZIP privo di file (solo directory)."

    for root in validation_roots:
        try:
            process_zip.validate_zip_members(raw_members, root, infos=infos)
        except ValueError as exc:
            return [], None, str(exc)

    try:
        declared_script = process_zip.find_zip_declared_script(raw_members)
    except ValueError as exc:
        return [], None, str(exc)

    return file_members, declared_script, None


def _stage_v3_as_zip(
    entries: list[_V3Entry],
    *,
    staging_dir: Path,
    solution_root: Path | None,
    description: str,
    unbundler: ModuleType,
    genera_zip: ModuleType,
    process_zip: ModuleType,
) -> tuple[Path | None, list[str], str | None, str | None]:
    """
    Scrive le entry V3 validate in un albero temporaneo dentro staging_dir,
    crea lo ZIP tramite genera_zip.make_zip_from_tree e rimuove sempre l'albero temp.
    """
    staging_resolved = staging_dir.resolve()
    staging_resolved.mkdir(parents=True, exist_ok=True)
    safe_desc = _sanitize_description(description)
    zip_path = (staging_resolved / f"FromLlm-{safe_desc}.zip").resolve()
    if not zip_path.is_relative_to(staging_resolved):
        return None, [], None, "Destinazione ZIP di staging fuori da staging_dir."

    tree_dir = Path(tempfile.mkdtemp(prefix="_v3_tree_", dir=str(staging_resolved))).resolve()
    try:
        for entry in entries:
            err_buf = io.StringIO()
            out_buf = io.StringIO()
            try:
                with contextlib.redirect_stdout(out_buf), contextlib.redirect_stderr(err_buf):
                    if solution_root is not None:
                        unbundler.safe_target(solution_root, entry.path)
                    target = unbundler.safe_target(tree_dir, entry.path)
            except SystemExit:
                detail = err_buf.getvalue().strip() or entry.path
                return None, [], None, f"Destinazione V3 rifiutata: {detail}"

            try:
                target.parent.mkdir(parents=True, exist_ok=True)
                target.write_bytes(entry.data)
            except OSError as exc:
                return None, [], None, f"Errore scrittura file in staging per '{entry.path}': {exc}"

        try:
            with contextlib.redirect_stdout(io.StringIO()):
                count = genera_zip.make_zip_from_tree(tree_dir, zip_path)
        except (OSError, zipfile.BadZipFile, ValueError, SystemExit) as exc:
            if zip_path.exists():
                zip_path.unlink(missing_ok=True)
            return None, [], None, f"Errore creazione ZIP di staging via genera_zip: {exc}"

        if count <= 0 or not zip_path.is_file():
            zip_path.unlink(missing_ok=True)
            return None, [], None, "Nessun file impacchettato nello ZIP di staging."
    finally:
        shutil.rmtree(tree_dir, ignore_errors=True)

    roots = [staging_resolved]
    if solution_root is not None:
        roots.append(solution_root.resolve())
    members, declared_script, zip_err = _validate_zip_strict(
        zip_path,
        validation_roots=roots,
        process_zip=process_zip,
    )
    if zip_err is not None:
        zip_path.unlink(missing_ok=True)
        return None, [], None, zip_err

    return zip_path, members, declared_script, None


def classify_response(
    text: str,
    *,
    staging_dir: Path,
    solution_root: Path | None = None,
    artifact_zip_path: Path | None = None,
    description: str = "bridge",
) -> ClassificationResult:
    """
    Classifica deterministicamente una risposta LLM nei 5 esiti esclusivi definiti
    in .ai-context/spec/channel-g-contract.md, senza mai propagare SystemExit e
    senza mai accedere a Downloads.

    Ordine di valutazione rigoroso (primo match vincente):
    1. AMBIGUOUS_FAIL_SAFE
    2. USER_QUESTION_STOP
    3. ZIP_DELIVERY_MITM
    4. CONTEXT_REQUEST_AUTO
    5. TEXT_ONLY_STOP
    """
    if not isinstance(text, str):
        return _fail_safe("Input risposta non testuale.")

    try:
        unbundler = _get_unbundler()
        genera_zip = _get_genera_zip()
        process_zip = _get_process_zip()
    except Exception as exc:
        return _fail_safe(f"Impossibile caricare gli helper locali TurboAI: {exc}")

    staging_resolved = Path(staging_dir).resolve()
    eff_solution_root = Path(solution_root).resolve() if solution_root is not None else None

    segments = _split_fenced_segments(text)

    v3_candidates: list[str] = []
    cr_raw_blocks: list[str] = []
    prose_chunks: list[str] = []

    for is_fenced, _info, content in segments:
        if is_fenced:
            if _is_fenced_v3_candidate(_info, content):
                v3_candidates.append(content)
            elif _looks_like_context_request(content):
                cr_raw_blocks.append(content)
            else:
                # Code fence generico: escluso da rilevazione domande e marker V3
                continue
        else:
            if _looks_like_v3_text(content):
                v3_candidates.append(content)
            else:
                bare_crs, residual_prose = _extract_bare_context_requests(content)
                cr_raw_blocks.extend(bare_crs)
                if residual_prose:
                    prose_chunks.append(residual_prose)

    # Se un blocco non-fenced conteneva sia V3 sia prosa/context-request,
    # _parse_v3_strict restituira' remaining_prose da riesaminare.
    v3_entries: list[_V3Entry] = []
    v3_warnings: list[str] = []
    has_v3_text = bool(v3_candidates)

    if len(v3_candidates) > 1:
        return _fail_safe("Rilevati piu' blocchi BundleFormatVersion 3 distinti nella stessa risposta.")

    if has_v3_text:
        v3_entries, v3_warnings, v3_err, v3_outside_prose = _parse_v3_strict(
            v3_candidates[0],
            unbundler=unbundler,
        )
        if v3_err is not None:
            return _fail_safe(v3_err, warnings=v3_warnings)
        if v3_outside_prose:
            bare_crs, residual_prose = _extract_bare_context_requests(v3_outside_prose)
            cr_raw_blocks.extend(bare_crs)
            if residual_prose:
                prose_chunks.append(residual_prose)

    has_zip_artifact = artifact_zip_path is not None
    has_delivery = has_v3_text or has_zip_artifact

    # Analisi context-request candidate
    cr_parsed: list[_ContextRequestCandidate] = [
        _parse_context_request_block(
            blk,
            unbundler=unbundler,
            solution_root=eff_solution_root,
        )
        for blk in cr_raw_blocks
    ]
    has_cr = bool(cr_parsed)

    # Rilevazione domande/dubbi SOLO nella prosa esterna (non code fence, URL, CR o blocchi V3)
    full_prose = "\n".join(prose_chunks)
    question_reason = _detect_question_in_prose(full_prose)

    # --- 1. Malformato / misto / insicuro -> AMBIGUOUS_FAIL_SAFE -------------
    if has_v3_text and has_zip_artifact:
        return _fail_safe(
            "Combinazione incompatibile: ricevuti sia bundle V3 nel testo sia artifact_zip_path."
        )

    if has_delivery and has_cr:
        return _fail_safe(
            "Combinazione incompatibile: consegna ZIP/V3 e context-request nella stessa risposta."
        )

    if len(cr_parsed) > 1:
        return _fail_safe(
            f"Rilevati {len(cr_parsed)} blocchi context-request nella stessa risposta (atteso al massimo 1)."
        )

    if has_cr and cr_parsed[0].error is not None:
        return _fail_safe(f"Context-request malformata: {cr_parsed[0].error}")

    if has_delivery and question_reason is not None:
        return _fail_safe(
            f"Combinazione incompatibile: consegna ZIP/V3 accompagnata da dubbio/domanda ({question_reason})."
        )

    # Validazione preventiva artefatto ZIP o bundle V3 (prima di decidere esito 3)
    if has_zip_artifact:
        src_zip = Path(artifact_zip_path)  # type: ignore[arg-type]
        roots = [staging_resolved]
        if eff_solution_root is not None:
            roots.append(eff_solution_root)
        members, declared_script, zip_err = _validate_zip_strict(
            src_zip,
            validation_roots=roots,
            process_zip=process_zip,
        )
        if zip_err is not None:
            return _fail_safe(f"Artefatto ZIP non sicuro o invalido: {zip_err}")

        staging_resolved.mkdir(parents=True, exist_ok=True)
        src_resolved = src_zip.resolve()
        if src_resolved.is_relative_to(staging_resolved):
            staged_zip = src_resolved
        else:
            safe_name = (
                src_zip.name
                if _SAFE_ZIP_NAME_RE.match(src_zip.name)
                else f"FromLlm-{_sanitize_description(description)}.zip"
            )
            staged_zip = (staging_resolved / safe_name).resolve()
            try:
                shutil.copy2(src_resolved, staged_zip)
            except OSError as exc:
                return _fail_safe(f"Impossibile copiare lo ZIP in staging: {exc}")

        previews, script_preview, preview_warnings = build_zip_previews(
            staged_zip,
            solution_root=eff_solution_root,
            declared_script=declared_script,
        )
        return ClassificationResult(
            kind=ResponseKind.ZIP_DELIVERY_MITM,
            reason="Artefatto ZIP validato e pronto per approvazione MitM.",
            staged_zip_path=staged_zip,
            zip_members=members,
            declared_script=declared_script,
            script_preview=script_preview,
            file_previews=previews,
            warnings=preview_warnings,
        )

    if has_v3_text:
        staged_zip, members, declared_script, stage_err = _stage_v3_as_zip(
            v3_entries,
            staging_dir=staging_resolved,
            solution_root=eff_solution_root,
            description=description,
            unbundler=unbundler,
            genera_zip=genera_zip,
            process_zip=process_zip,
        )
        if stage_err is not None or staged_zip is None:
            return _fail_safe(stage_err or "Errore staging ZIP da bundle V3.", warnings=v3_warnings)

        previews, script_preview, preview_warnings = build_zip_previews(
            staged_zip,
            solution_root=eff_solution_root,
            declared_script=declared_script,
        )
        return ClassificationResult(
            kind=ResponseKind.ZIP_DELIVERY_MITM,
            reason="Bundle V3 validato e convertito in ZIP di staging per approvazione MitM.",
            staged_zip_path=staged_zip,
            zip_members=members,
            declared_script=declared_script,
            script_preview=script_preview,
            file_previews=previews,
            warnings=v3_warnings + preview_warnings,
        )

    # --- 2. Dubbi / domande esplicite -> USER_QUESTION_STOP ------------------
    if question_reason is not None:
        return ClassificationResult(
            kind=ResponseKind.USER_QUESTION_STOP,
            reason=question_reason,
        )

    # --- 4. Context-request standard -> CONTEXT_REQUEST_AUTO -----------------
    if has_cr:
        cr = cr_parsed[0]
        cr_name = cr.name or f"context-request-{_sanitize_description(description)}.md"
        return ClassificationResult(
            kind=ResponseKind.CONTEXT_REQUEST_AUTO,
            reason="Context-request standard valida, senza dubbi o ambiguità.",
            context_request_name=cr_name,
            context_request_text=cr.text,
            context_request_paths=cr.paths,
        )

    # --- 5. Solo testo -> TEXT_ONLY_STOP -------------------------------------
    return ClassificationResult(
        kind=ResponseKind.TEXT_ONLY_STOP,
        reason="Risposta puramente testuale senza context-request, domande o consegne ZIP/V3.",
    )
