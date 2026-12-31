#!/usr/bin/env python3
# Copyright (c) 2026 Stefano Vesco (IK0VCK) - CatSW. All rights reserved.
# Licensed under the MIT License. See LICENSE file in the project root for full license information.
# Version 1.4
"""Runner/Bridge locale MitM per il canale G (FSM esplicita, redazione segreti, zero auto-commit)."""
from __future__ import annotations

import argparse
import contextlib
import copy
import importlib.util
import inspect
import io
import os
import re
import subprocess
import sys
import tempfile
from collections.abc import Callable, Iterable, Mapping
from dataclasses import dataclass, field
from enum import Enum
from fnmatch import fnmatchcase
from pathlib import Path
from types import ModuleType
from typing import Any

ARTIFACTS_DIR = Path(__file__).resolve().parent
UTILITY_ROOT = ARTIFACTS_DIR.parent
SOLUTION_ROOT = UTILITY_ROOT.parent

if str(ARTIFACTS_DIR) not in sys.path:
    sys.path.insert(0, str(ARTIFACTS_DIR))

import gateway_config  # noqa: E402
import provider_loader  # noqa: E402
from gateway_classifier import (  # noqa: E402
    ClassificationResult,
    ResponseKind,
    classify_response,
)
from provider_api import (  # noqa: E402
    FatalError,
    ProviderError,
    ProviderRequest,
    ProviderResponse,
    redact_patterns,
    redact_secrets,
)

EXIT_OK = 0
EXIT_ERROR = 1
EXIT_CONFIG_ERROR = 2
EXIT_AMBIGUOUS = 3
EXIT_LIMIT = 4

_CR_SAFE_FILENAME_RE = re.compile(r"^context-request-[A-Za-z0-9._-]+\.md$")
_ABORT_TOKENS = frozenset({"i", "interrompi", "[i]"})
_APPROVE_TOKENS = frozenset({"a", "approva", "[a]"})
_REJECT_TOKENS = frozenset({"r", "rifiuta", "[r]"})

SENSITIVE_EXACT_NAMES = frozenset({".env", "secrets.json"})
SENSITIVE_GLOB_PATTERNS: tuple[str, ...] = (
    ".env.*",
    "appsettings*.json",
    "*.pfx",
    "*.pem",
    "*.key",
)
DEFAULT_GIT_CHECK_TIMEOUT_S = 10.0
GEMINI_PRIVACY_WARNING = (
    "AVVISO PRIVACY (Gemini free tier): prompt, codice e risposte possono essere "
    "utilizzati dal provider per migliorare i propri servizi. Non inviare segreti o dati riservati."
)

_SLICE_SUFFIX_RE = re.compile(r":\d+-\d+(?:,\d+-\d+)*$")
_SECRET_WARNINGS_HEADER_RE = re.compile(r"^#\s*SecretWarnings\s*:\s*(\d+)\s*$")
_EXCLUDED_ENTRIES_HEADER_RE = re.compile(r"^#\s*ExcludedEntries\s*:\s*(\d+)\s*$")
_HEADER_DETAIL_RE = re.compile(r"^#\s{2,}(\S.*)$")

_LAZY_MODULE_CACHE: dict[str, ModuleType] = {}


class BridgeState(str, Enum):
    """Stati espliciti della FSM MitM definita in channel-g-contract.md."""

    SEND_BUNDLE = "SEND_BUNDLE"
    CLASSIFY_RESPONSE = "CLASSIFY_RESPONSE"
    CONTEXT_REQUEST_AUTO = "CONTEXT_REQUEST_AUTO"
    SENSITIVE_CONTEXT_GATE = "SENSITIVE_CONTEXT_GATE"
    USER_QUESTION_STOP = "USER_QUESTION_STOP"
    ZIP_DELIVERY_MITM = "ZIP_DELIVERY_MITM"
    APPLY_APPROVED_ZIP = "APPLY_APPROVED_ZIP"
    SEND_TO_LLM_AUTO = "SEND_TO_LLM_AUTO"
    TEXT_ONLY_STOP = "TEXT_ONLY_STOP"
    AMBIGUOUS_FAIL_SAFE = "AMBIGUOUS_FAIL_SAFE"


@dataclass
class BridgeRunResult:
    """Esito strutturato di una sessione run_bridge()."""

    ok: bool
    exit_code: int
    final_state: BridgeState
    stop_reason: str
    turns: int
    auto_context_turns: int
    consecutive_fix_attempts: int
    applied_zip_count: int
    staging_dir: Path
    messages: list[dict[str, Any]] = field(default_factory=list)
    state_history: list[BridgeState] = field(default_factory=list)
    last_classification: ClassificationResult | None = None
    error: str | None = None


def configure_utf8_stdio() -> None:
    for stream_name in ("stdin", "stdout", "stderr"):
        stream = getattr(sys, stream_name, None)
        if stream is not None and hasattr(stream, "reconfigure"):
            stream.reconfigure(encoding="utf-8", errors="strict")


def _load_local_module(alias: str, filename: str) -> ModuleType:
    cached = _LAZY_MODULE_CACHE.get(alias)
    if cached is not None:
        return cached
    mod_path = ARTIFACTS_DIR / filename
    if not mod_path.is_file():
        raise FatalError(f"Modulo locale richiesto non trovato: {mod_path.name}")
    spec = importlib.util.spec_from_file_location(alias, mod_path)
    if spec is None or spec.loader is None:
        raise FatalError(f"Impossibile creare spec importlib per: {mod_path.name}")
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
    _LAZY_MODULE_CACHE[alias] = module
    return module


def _get_downloads_dir() -> Path:
    try:
        mod = _load_local_module("tai_gw_bridge_downloads_path", "downloads_path.py")
        getter = getattr(mod, "get_downloads_path", None)
        if callable(getter):
            return Path(getter()).resolve()
    except Exception:
        pass
    return (Path.home() / "Downloads").resolve()


def _resolve_staging_dir(staging_dir: Path | None) -> Path:
    downloads_dir = _get_downloads_dir()
    if staging_dir is None:
        resolved = Path(tempfile.mkdtemp(prefix="tai-gateway-bridge-")).resolve()
    else:
        resolved = Path(staging_dir).resolve()
    if resolved == downloads_dir or resolved.is_relative_to(downloads_dir):
        raise FatalError(
            "staging_dir non puo' coincidere con Downloads ne' trovarsi al suo interno."
        )
    resolved.mkdir(parents=True, exist_ok=True)
    return resolved


def _collect_secrets(
    config: Mapping[str, Any],
    environ: Mapping[str, str] | None = None,
    extra_secrets: Iterable[str] = (),
) -> tuple[str, ...]:
    eff_env = os.environ if environ is None else environ
    found: set[str] = set()
    env_name = config.get("api_key_env")
    if isinstance(env_name, str) and env_name:
        val = eff_env.get(env_name)
        if isinstance(val, str) and val:
            found.add(val)
    for item in extra_secrets:
        if isinstance(item, str) and item:
            found.add(item)
    return tuple(sorted(found, key=len, reverse=True))


def _filter_supported_kwargs(
    fn: Callable[..., Any],
    extra_kwargs: Mapping[str, Any],
) -> dict[str, Any]:
    try:
        sig = inspect.signature(fn)
    except (TypeError, ValueError):
        return {}
    params = sig.parameters
    if any(p.kind is inspect.Parameter.VAR_KEYWORD for p in params.values()):
        return dict(extra_kwargs)
    return {k: v for k, v in extra_kwargs.items() if k in params}


def _default_request_runner(
    request_path: Path,
    *,
    solution_root: Path | None = None,
    output_path: Path | None = None,
    log_file: Path | None = None,
    write_tolllm_log: bool = True,
    exclude_env: Iterable[str] | None = None,
    timeout_s: float | None = None,
    stdin_devnull: bool = False,
) -> Any:
    mod = _load_local_module("tai_gw_bridge_process_from_llm", "process-from-llm.py")
    fn = getattr(mod, "process_context_request", None)
    if not callable(fn):
        raise FatalError("process-from-llm.py non espone process_context_request()")
    with contextlib.redirect_stdout(io.StringIO()), contextlib.redirect_stderr(io.StringIO()):
        return fn(
            request_path,
            solution_root=solution_root,
            output_path=output_path,
            log_file=log_file,
            write_tolllm_log=write_tolllm_log,
            exclude_env=exclude_env,
            timeout_s=timeout_s,
            stdin_devnull=stdin_devnull,
        )


def _default_zip_runner(
    zip_path: Path,
    *,
    solution_root: Path | None = None,
    log_file: Path | None = None,
    write_tolllm_log: bool = True,
    exclude_env: Iterable[str] | None = None,
    timeout_s: float | None = None,
    stdin_devnull: bool = False,
) -> Any:
    mod = _load_local_module(
        "tai_gw_bridge_process_zip",
        "process-zip-and-scripts-from-llm.py",
    )
    fn = getattr(mod, "process_zip_file", None)
    if not callable(fn):
        raise FatalError("process-zip-and-scripts-from-llm.py non espone process_zip_file()")
    with contextlib.redirect_stdout(io.StringIO()), contextlib.redirect_stderr(io.StringIO()):
        return fn(
            zip_path,
            solution_root=solution_root,
            log_file=log_file,
            write_tolllm_log=write_tolllm_log,
            exclude_env=exclude_env,
            timeout_s=timeout_s,
            stdin_devnull=stdin_devnull,
        )


def _append_staging_log(log_path: Path, safe_msg: str) -> None:
    log_path.parent.mkdir(parents=True, exist_ok=True)
    with log_path.open("a", encoding="utf-8", newline="\n") as handle:
        handle.write(safe_msg + "\n")


def _scrub_and_read_log_delta(
    log_path: Path,
    pre_len: int,
    secrets: tuple[str, ...],
) -> str:
    if not log_path.is_file():
        return ""
    try:
        raw_bytes = log_path.read_bytes()
    except OSError:
        return ""
    delta_bytes = raw_bytes[pre_len:] if len(raw_bytes) >= pre_len else raw_bytes
    full_text = raw_bytes.decode("utf-8", errors="replace")
    safe_full = redact_patterns(full_text, secrets)
    if safe_full != full_text:
        try:
            log_path.write_text(safe_full, encoding="utf-8", newline="\n")
        except OSError:
            pass
    return redact_patterns(delta_bytes.decode("utf-8", errors="replace"), secrets)


def _sanitize_cr_target(
    raw_name: str | None,
    turn: int,
    staging_dir: Path,
) -> Path:
    staging_resolved = staging_dir.resolve()
    candidate_name = (raw_name or "").strip()
    if (
        not candidate_name
        or "/" in candidate_name
        or "\\" in candidate_name
        or ".." in candidate_name
        or _CR_SAFE_FILENAME_RE.fullmatch(candidate_name) is None
    ):
        candidate_name = f"context-request-turn-{turn}.md"

    target = (staging_resolved / candidate_name).resolve()
    if target.exists():
        stem = Path(candidate_name).stem
        target = (staging_resolved / f"{stem}-t{turn}.md").resolve()
        counter = 1
        while target.exists():
            target = (staging_resolved / f"{stem}-t{turn}-{counter}.md").resolve()
            counter += 1

    if not target.is_relative_to(staging_resolved):
        raise FatalError("Destinazione context-request fuori da staging_dir.")
    return target


def _unique_staging_file(staging_dir: Path, stem: str, suffix: str) -> Path:
    staging_resolved = staging_dir.resolve()
    candidate = (staging_resolved / f"{stem}{suffix}").resolve()
    counter = 1
    while candidate.exists():
        candidate = (staging_resolved / f"{stem}-{counter}{suffix}").resolve()
        counter += 1
    if not candidate.is_relative_to(staging_resolved):
        raise FatalError("Destinazione file di staging fuori da staging_dir.")
    return candidate


def _snapshot_staging_files(staging_dir: Path) -> set[Path]:
    resolved = staging_dir.resolve()
    files: set[Path] = set()
    try:
        for entry in resolved.rglob("*"):
            try:
                if entry.is_file() or entry.is_symlink():
                    files.add(entry.resolve())
            except OSError:
                continue
    except OSError:
        pass
    return files


def _track_run_file(
    candidate: Path | str | None,
    *,
    staging_dir: Path,
    staging_log_path: Path,
    preexisting_files: set[Path],
    run_created_files: set[Path],
) -> None:
    if candidate is None:
        return
    try:
        resolved = Path(candidate).resolve()
    except OSError:
        return
    staging_resolved = staging_dir.resolve()
    if resolved == staging_log_path.resolve():
        return
    if not resolved.is_relative_to(staging_resolved):
        return
    if resolved in preexisting_files:
        return
    run_created_files.add(resolved)


def _cleanup_staging_files(
    staging_dir: Path,
    run_created_files: Iterable[Path],
    *,
    preexisting_files: set[Path],
    preserve_files: set[Path],
    emit_warning: Callable[[str], None] | None = None,
) -> list[Path]:
    """Rimuove dallo staging i soli file creati dalla run non marcati da conservare."""
    staging_resolved = staging_dir.resolve()
    removed: list[Path] = []
    for raw_path in sorted(set(run_created_files)):
        try:
            resolved = Path(raw_path).resolve()
        except OSError:
            continue
        if not resolved.is_relative_to(staging_resolved):
            continue
        if resolved in preexisting_files or resolved in preserve_files:
            continue
        try:
            if resolved.is_file() and not resolved.is_symlink():
                resolved.unlink()
                removed.append(resolved)
        except FileNotFoundError:
            continue
        except OSError as exc:
            if emit_warning is not None:
                try:
                    emit_warning(f"Impossibile rimuovere file di staging '{resolved.name}': {exc}")
                except Exception:
                    pass
    return removed



@dataclass
class BundleHeaderWarnings:
    """Avvisi estratti dall'header di un bundle V3 (prima del primo <<<FILE)."""

    secret_warning_count: int = 0
    secret_warnings: list[str] = field(default_factory=list)
    excluded_entry_count: int = 0
    excluded_entries: list[str] = field(default_factory=list)

    @property
    def has_secret_warnings(self) -> bool:
        return self.secret_warning_count > 0 or bool(self.secret_warnings)

    @property
    def has_excluded_entries(self) -> bool:
        return self.excluded_entry_count > 0 or bool(self.excluded_entries)


def _normalize_request_path(raw_path: str) -> str:
    """Rimuove eventuale suffisso slice TurboAI (path:start-end) e normalizza separatori."""
    cleaned = _SLICE_SUFFIX_RE.sub("", raw_path.strip()).replace("\\", "/")
    while cleaned.startswith("./"):
        cleaned = cleaned[2:]
    return cleaned


def _match_sensitive_path_pattern(raw_path: str) -> str | None:
    """Restituisce il motivo se il path rientra nella denylist sensibile o sotto .git/."""
    norm = _normalize_request_path(raw_path)
    parts = [p for p in norm.split("/") if p]
    if not parts:
        return None
    if any(p.lower() == ".git" for p in parts):
        return "path sotto .git/"
    base = parts[-1].lower()
    if base in SENSITIVE_EXACT_NAMES:
        return f"file sensibile ({base})"
    for pattern in SENSITIVE_GLOB_PATTERNS:
        if fnmatchcase(base, pattern):
            return f"file sensibile ({pattern})"
    return None


def _child_env_without(exclude_env: Iterable[str] = ()) -> dict[str, str]:
    env = os.environ.copy()
    excluded = tuple(name for name in exclude_env if isinstance(name, str) and name)
    if excluded:
        if os.name == "nt":
            excluded_upper = {name.upper() for name in excluded}
            for key in [k for k in env if k.upper() in excluded_upper]:
                env.pop(key, None)
        else:
            excluded_set = set(excluded)
            for key in [k for k in env if k in excluded_set]:
                env.pop(key, None)
    env["PYTHONUTF8"] = "1"
    env["PYTHONIOENCODING"] = "utf-8"
    return env


def _extract_request_paths(classification: ClassificationResult, cr_text: str) -> list[str]:
    if classification.context_request_paths:
        return [str(p).strip() for p in classification.context_request_paths if str(p).strip()]
    extracted: list[str] = []
    for raw_line in cr_text.splitlines():
        line = raw_line.strip()
        if not line or line.startswith("#") or line == "---":
            continue
        extracted.append(line)
    return extracted


def find_sensitive_request_paths(
    paths: Iterable[str],
    solution_root: Path,
    *,
    exclude_env: Iterable[str] = (),
    git_timeout_s: float = DEFAULT_GIT_CHECK_TIMEOUT_S,
) -> list[tuple[str, str]]:
    """Controlla ogni path di una context-request contro denylist, .git/ e git check-ignore.

    Ritorna una lista di coppie ``(path_richiesto, motivo)`` per i path sensibili.
    Fail-closed: se ``git`` e' assente, va in timeout o restituisce errore (!= 0 e != 1),
    tutti i path non gia' coperti dalla denylist vengono marcati come sensibili.
    """
    flagged: list[tuple[str, str]] = []
    unchecked: list[tuple[str, str]] = []

    for raw in paths:
        orig = str(raw).strip()
        if not orig:
            continue
        norm = _normalize_request_path(orig)
        reason = _match_sensitive_path_pattern(norm)
        if reason is not None:
            flagged.append((orig, reason))
        else:
            unchecked.append((orig, norm))

    if not unchecked:
        return flagged

    stdin_payload = b"\0".join(norm.encode("utf-8") for _, norm in unchecked)
    try:
        proc = subprocess.run(
            ["git", "check-ignore", "--stdin", "-z"],
            cwd=str(Path(solution_root).resolve()),
            input=stdin_payload,
            capture_output=True,
            timeout=git_timeout_s,
            env=_child_env_without(exclude_env),
            check=False,
        )
    except FileNotFoundError:
        for orig, _ in unchecked:
            flagged.append((orig, "git assente (fail-closed)"))
        return flagged
    except (subprocess.TimeoutExpired, subprocess.SubprocessError, OSError):
        for orig, _ in unchecked:
            flagged.append((orig, "errore esecuzione git check-ignore (fail-closed)"))
        return flagged

    if proc.returncode == 1:
        return flagged

    if proc.returncode != 0:
        for orig, _ in unchecked:
            flagged.append((orig, f"git check-ignore errore (exit {proc.returncode}; fail-closed)"))
        return flagged

    stdout_bytes = proc.stdout or b""
    ignored_exact: set[str] = set()
    ignored_lower: set[str] = set()
    for chunk in stdout_bytes.split(b"\0"):
        if not chunk:
            continue
        norm_ignored = chunk.decode("utf-8", errors="replace").replace("\\", "/")
        while norm_ignored.startswith("./"):
            norm_ignored = norm_ignored[2:]
        if norm_ignored:
            ignored_exact.add(norm_ignored)
            ignored_lower.add(norm_ignored.lower())

    if not ignored_exact:
        for orig, _ in unchecked:
            flagged.append((orig, "git check-ignore output ambiguo (fail-closed)"))
        return flagged

    for orig, norm in unchecked:
        if norm in ignored_exact or norm.lower() in ignored_lower:
            flagged.append((orig, "ignorato da git (git check-ignore)"))
    return flagged


def _sanitize_header_warning_line(raw_detail: str) -> str:
    """Mantiene al massimo i 3 campi canonici '<path> | <kind> | <loc>' per evitare leak."""
    parts = [part.strip() for part in raw_detail.split("|")]
    if len(parts) >= 3:
        return " | ".join(parts[:3])
    return raw_detail.strip()


def parse_bundle_header_warnings(bundle_text: str) -> BundleHeaderWarnings:
    """Parsa ``# SecretWarnings`` e ``# ExcludedEntries`` reali di ContextBundler V1.7.0.0.

    Scansiona esclusivamente le righe header precedenti al primo blocco ``<<<FILE ``.
    Formato verificato:
        # SecretWarnings: <N>
        #   <rel_path> | <kind> | riga <line>
        # ExcludedEntries: <N>
        #   <path> | <reason>
    """
    result = BundleHeaderWarnings()
    active_section: str | None = None

    for raw_line in bundle_text.splitlines():
        if raw_line.startswith("<<<FILE "):
            break

        sm = _SECRET_WARNINGS_HEADER_RE.match(raw_line)
        if sm:
            result.secret_warning_count = max(result.secret_warning_count, int(sm.group(1)))
            active_section = "secret"
            continue

        em = _EXCLUDED_ENTRIES_HEADER_RE.match(raw_line)
        if em:
            result.excluded_entry_count = max(result.excluded_entry_count, int(em.group(1)))
            active_section = "excluded"
            continue

        if active_section is not None:
            dm = _HEADER_DETAIL_RE.match(raw_line)
            if dm:
                entry = _sanitize_header_warning_line(dm.group(1))
                if entry:
                    if active_section == "secret":
                        result.secret_warnings.append(entry)
                    else:
                        result.excluded_entries.append(entry)
                continue
            active_section = None

    return result


def _prompt_sensitive_gate(
    *,
    title: str,
    lines: Iterable[str],
    non_interactive: bool,
    non_interactive_reason: str,
    input_fn: Callable[[str], str],
    emit: Callable[[str], None],
    emit_detail: Callable[[str], None] | None = None,
) -> tuple[bool, str]:
    """Gate MitM ``[A]pprova / [I]nterrompi`` per context-request sensibili o # SecretWarnings.

    Usa ``emit_detail`` (se fornito) per preservare in console etichette come
    ``bearer token`` redigendo comunque i segreti noti, mantenendo la redazione
    a pattern sul log persistito.

    Ritorna ``(approved, stop_reason)``.
    """
    eff_emit_detail = emit_detail if emit_detail is not None else emit
    emit(f"=== STOP MitM: {title} ===")
    for item in lines:
        eff_emit_detail(f"  - {item}")
    if non_interactive:
        emit("==> Modalita' --non-interactive: uscita pulita senza inviare il bundle al provider.")
        return False, non_interactive_reason
    while True:
        raw = _read_user_input("[A]pprova / [I]nterrompi: ", input_fn)
        if raw is None:
            emit("==> EOF/interruzione utente: invio annullato.")
            return False, "user_eof"
        lower = raw.strip().lower()
        if lower in _APPROVE_TOKENS:
            return True, ""
        if lower in _ABORT_TOKENS:
            emit("==> Invio annullato dall'utente. Nessun dato sensibile trasmesso al provider.")
            return False, "user_abort"
        emit("Scelta non valida. Usa [A]pprova oppure [I]nterrompi.")


def _read_user_input(prompt: str, input_fn: Callable[[str], str]) -> str | None:
    try:
        return input_fn(prompt)
    except (EOFError, KeyboardInterrupt):
        return None


def _member_status(
    rel_path: str,
    preview: str | None,
    solution_root: Path,
) -> str:
    if preview == "[INVARIATO]":
        return "INVARIATO"
    norm = rel_path.replace("\\", "/")
    try:
        candidate = (solution_root.resolve() / norm).resolve()
        if candidate.is_relative_to(solution_root.resolve()) and candidate.is_file():
            return "SOVRASCRIVE"
    except OSError:
        pass
    return "NUOVO"


def _emit_zip_inspection(
    classification: ClassificationResult,
    solution_root: Path,
    emit: Callable[[str], None],
    emit_content: Callable[[str], None] | None = None,
) -> None:
    eff_emit_content = emit_content if emit_content is not None else emit
    emit("=== STOP MitM: CONSEGNA ZIP DA ISPEZIONARE ===")
    emit(f"Motivo: {classification.reason}")
    emit(f"ZIP di staging: {classification.staged_zip_path}")

    declared_norm = (
        classification.declared_script.replace("\\", "/")
        if classification.declared_script
        else None
    )

    emit("File nello ZIP:")
    for member in classification.zip_members:
        norm = member.replace("\\", "/")
        preview = classification.file_previews.get(norm)
        status = _member_status(norm, preview, solution_root)
        marker = " [SCRIPT]" if (declared_norm is not None and norm == declared_norm) else ""
        emit(f"  - [{status}]{marker} {norm}")

    for warning in classification.warnings:
        emit(f"WARNING: {warning}")

    for rel_path, preview in classification.file_previews.items():
        norm = rel_path.replace("\\", "/")
        if declared_norm is not None and norm == declared_norm:
            continue
        emit(f"--- PREVIEW/DIFF: {norm} ---")
        eff_emit_content(preview)

    if declared_norm is not None:
        emit(f"=== SCRIPT OPERATIVO COMPLETO (NON TRONCATO): {declared_norm} ===")
        if classification.script_preview is not None:
            eff_emit_content(classification.script_preview)
        else:
            emit("(contenuto script non disponibile)")
        emit("=== FINE SCRIPT OPERATIVO ===")


def _build_fix_feedback(
    zip_res: Any,
    log_delta: str,
    secrets: tuple[str, ...],
) -> str:
    rc = int(getattr(zip_res, "returncode", 1))
    raw_error = getattr(zip_res, "error", None)
    safe_error = redact_patterns(str(raw_error), secrets).strip() if raw_error else ""
    if log_delta.strip():
        safe_body = log_delta.strip()
    else:
        raw_lines = getattr(zip_res, "output_lines", None) or ()
        safe_body = redact_patterns("\n".join(str(line) for line in raw_lines), secrets).strip()

    parts = [
        "[AUTO FIX-AFTER-FAIL]",
        f"L'esecuzione dello ZIP approvato e' fallita (exit code {rc}).",
    ]
    if safe_error and safe_error not in safe_body:
        parts.append(f"Errore: {safe_error}")
    parts.append("Output redatto:")
    parts.append(safe_body if safe_body else "(nessun output catturato)")
    parts.append(
        "Produci una patch correttiva (verra' comunque sottoposta a nuovo stop MitM obbligatorio)."
    )
    return "\n".join(parts)


def run_bridge(
    config: Mapping[str, Any],
    initial_content: str,
    *,
    system_instruction: str = "",
    provider: Any | None = None,
    input_fn: Callable[[str], str] = input,
    output_fn: Callable[[str], None] | None = None,
    request_runner: Callable[..., Any] | None = None,
    zip_runner: Callable[..., Any] | None = None,
    solution_root: Path | None = None,
    staging_dir: Path | None = None,
    non_interactive: bool = False,
    environ: Mapping[str, str] | None = None,
    secrets: Iterable[str] = (),
) -> BridgeRunResult:
    """Esegue la FSM MitM del gateway per il canale G.

    Seam iniettabili:
    - ``provider``: istanza con metodo ``send(ProviderRequest) -> ProviderResponse``
    - ``input_fn(prompt: str) -> str``
    - ``output_fn(message: str) -> None``
    - ``request_runner(request_path, *, solution_root, output_path, log_file, write_tolllm_log, exclude_env, timeout_s, stdin_devnull)``
    - ``zip_runner(zip_path, *, solution_root, log_file, write_tolllm_log, exclude_env, timeout_s, stdin_devnull)``
    - ``solution_root``: Path radice repository (default: SOLUTION_ROOT)
    - ``staging_dir``: Path isolato (mai dentro Downloads)
    - ``environ``: mapping variabili ambiente per lettura sicura della chiave
    - ``secrets``: stringhe aggiuntive da redigere con ``[REDACTED]``
    """
    if not isinstance(initial_content, str) or not initial_content.strip():
        raise FatalError("Contenuto iniziale vuoto o non testuale.")

    eff_solution_root = (
        Path(solution_root).resolve() if solution_root is not None else SOLUTION_ROOT.resolve()
    )
    eff_staging_dir = _resolve_staging_dir(staging_dir)
    staging_log_path = (eff_staging_dir / "ToLlm.txt").resolve()
    preexisting_files = _snapshot_staging_files(eff_staging_dir)
    run_created_files: set[Path] = set()
    eff_secrets = _collect_secrets(config, environ=environ, extra_secrets=secrets)
    eff_output = output_fn if output_fn is not None else print
    eff_req_runner = request_runner if request_runner is not None else _default_request_runner
    eff_zip_runner = zip_runner if zip_runner is not None else _default_zip_runner

    max_auto_context_turns = int(config["max_auto_context_turns"])
    max_consecutive_fix_attempts = int(config["max_consecutive_fix_attempts"])
    model_name = str(config["model"])
    timeout_s = int(config["http_timeout_s"])
    raw_script_timeout = config.get("script_timeout_s", gateway_config.DEFAULT_SCRIPT_TIMEOUT_S)
    if (
        isinstance(raw_script_timeout, bool)
        or not isinstance(raw_script_timeout, int)
        or raw_script_timeout <= 0
    ):
        raise FatalError("Campo 'script_timeout_s' non valido: atteso int > 0 (bool non ammessi).")
    raw_api_key_env = config.get("api_key_env")
    excluded_env_vars: tuple[str, ...] = (
        (raw_api_key_env,) if isinstance(raw_api_key_env, str) and raw_api_key_env else ()
    )
    runner_guardrails: dict[str, Any] = {
        "exclude_env": excluded_env_vars,
        "timeout_s": raw_script_timeout,
        "stdin_devnull": True,
    }

    def emit(msg: str) -> None:
        safe = redact_patterns(str(msg), eff_secrets)
        eff_output(safe)
        _append_staging_log(staging_log_path, safe)

    def emit_content(msg: str) -> None:
        raw = str(msg)
        eff_output(redact_secrets(raw, eff_secrets))
        _append_staging_log(staging_log_path, redact_patterns(raw, eff_secrets))

    if provider is None:
        eff_provider = provider_loader.load_provider(config, environ=environ)
    else:
        eff_provider = provider

    if not callable(getattr(eff_provider, "send", None)):
        raise FatalError("Provider privo del metodo 'send'.")

    safe_system = redact_secrets(system_instruction, eff_secrets)
    safe_initial = redact_secrets(initial_content, eff_secrets)
    messages: list[dict[str, Any]] = [{"role": "user", "content": safe_initial}]

    state = BridgeState.SEND_BUNDLE
    state_history: list[BridgeState] = []
    turns = 0
    auto_context_turns = 0
    consecutive_fix_attempts = 0
    applied_zip_count = 0
    last_response_text = ""
    last_classification: ClassificationResult | None = None

    final_stop_reason = ""
    provider_name = str(config.get("provider", "")).strip().lower()

    emit(f"=== gateway-bridge v1.4 (provider={config.get('provider')}, model={model_name}) ===")
    emit(f"Staging isolato: {eff_staging_dir}")
    emit(f"Log isolato    : {staging_log_path}")
    if provider_name == "gemini":
        emit(GEMINI_PRIVACY_WARNING)

    def finish(
        *,
        ok: bool,
        exit_code: int,
        stop_reason: str,
        error: str | None = None,
    ) -> BridgeRunResult:
        nonlocal final_stop_reason
        final_stop_reason = stop_reason
        safe_error = redact_patterns(error, eff_secrets) if error is not None else None
        return BridgeRunResult(
            ok=ok,
            exit_code=exit_code,
            final_state=state,
            stop_reason=stop_reason,
            turns=turns,
            auto_context_turns=auto_context_turns,
            consecutive_fix_attempts=consecutive_fix_attempts,
            applied_zip_count=applied_zip_count,
            staging_dir=eff_staging_dir,
            messages=copy.deepcopy(messages),
            state_history=list(state_history),
            last_classification=last_classification,
            error=safe_error,
        )

    try:
        while True:
            state_history.append(state)

            if state in (BridgeState.SEND_BUNDLE, BridgeState.SEND_TO_LLM_AUTO):
                turns += 1
                request = ProviderRequest(
                    model=model_name,
                    system_instruction=safe_system,
                    messages=copy.deepcopy(messages),
                    timeout_s=timeout_s,
                    metadata={},
                )
                emit(f"==> Turno {turns}: invio richiesta ({state.value})...")
                try:
                    response = eff_provider.send(request)
                except KeyboardInterrupt:
                    emit("==> Interruzione utente (Ctrl+C) durante la chiamata al provider. Uscita pulita.")
                    return finish(
                        ok=True,
                        exit_code=EXIT_OK,
                        stop_reason="user_interrupt",
                    )
                except ProviderError as exc:
                    err_msg = redact_patterns(f"Errore provider ({type(exc).__name__}): {exc}", eff_secrets)
                    emit(f"ERRORE: {err_msg}")
                    return finish(
                        ok=False,
                        exit_code=EXIT_ERROR,
                        stop_reason="provider_error",
                        error=err_msg,
                    )
                except Exception as exc:
                    err_msg = redact_patterns(f"Errore imprevisto provider ({type(exc).__name__}): {exc}", eff_secrets)
                    emit(f"ERRORE: {err_msg}")
                    return finish(
                        ok=False,
                        exit_code=EXIT_ERROR,
                        stop_reason="unexpected_error",
                        error=err_msg,
                    )

                if not isinstance(response, ProviderResponse):
                    err_msg = f"Risposta provider non valida: atteso ProviderResponse, ricevuto {type(response).__name__}."
                    emit(f"ERRORE: {err_msg}")
                    return finish(
                        ok=False,
                        exit_code=EXIT_ERROR,
                        stop_reason="invalid_provider_response",
                        error=err_msg,
                    )

                safe_text = redact_secrets(response.text, eff_secrets)
                assistant_msg: dict[str, Any] = {
                    "role": "assistant",
                    "content": safe_text,
                }
                if response.provider_steps is not None:
                    assistant_msg["provider_steps"] = copy.deepcopy(response.provider_steps)
                messages.append(assistant_msg)
                last_response_text = safe_text

                meta_bits = [f"model={response.model}"]
                if response.finish_reason:
                    meta_bits.append(f"finish={response.finish_reason}")
                if response.usage:
                    meta_bits.append(f"usage={response.usage}")
                emit(f"==> Risposta ricevuta ({', '.join(meta_bits)}).")
                state = BridgeState.CLASSIFY_RESPONSE
                continue

            if state == BridgeState.CLASSIFY_RESPONSE:
                last_classification = classify_response(
                    last_response_text,
                    staging_dir=eff_staging_dir,
                    solution_root=eff_solution_root,
                    description=f"turn-{turns}",
                )
                _track_run_file(
                    last_classification.staged_zip_path,
                    staging_dir=eff_staging_dir,
                    staging_log_path=staging_log_path,
                    preexisting_files=preexisting_files,
                    run_created_files=run_created_files,
                )
                emit(f"==> Classificazione: {last_classification.kind.value} ({last_classification.reason})")
                kind_to_state = {
                    ResponseKind.AMBIGUOUS_FAIL_SAFE: BridgeState.AMBIGUOUS_FAIL_SAFE,
                    ResponseKind.USER_QUESTION_STOP: BridgeState.USER_QUESTION_STOP,
                    ResponseKind.ZIP_DELIVERY_MITM: BridgeState.ZIP_DELIVERY_MITM,
                    ResponseKind.CONTEXT_REQUEST_AUTO: BridgeState.CONTEXT_REQUEST_AUTO,
                    ResponseKind.TEXT_ONLY_STOP: BridgeState.TEXT_ONLY_STOP,
                }
                state = kind_to_state[last_classification.kind]
                continue

            if state == BridgeState.CONTEXT_REQUEST_AUTO:
                assert last_classification is not None
                if auto_context_turns >= max_auto_context_turns:
                    emit(
                        f"==> STOP: raggiunto limite max_auto_context_turns ({max_auto_context_turns}). "
                        "Intervento utente richiesto."
                    )
                    return finish(
                        ok=True,
                        exit_code=EXIT_LIMIT,
                        stop_reason="max_auto_context_turns_reached",
                    )

                cr_text = redact_secrets(last_classification.context_request_text or "", eff_secrets)
                if not cr_text.strip():
                    err_msg = "Context-request priva di contenuto eseguibile."
                    emit(f"ERRORE: {err_msg}")
                    return finish(
                        ok=False,
                        exit_code=EXIT_ERROR,
                        stop_reason="context_request_empty",
                        error=err_msg,
                    )

                cr_paths = _extract_request_paths(last_classification, cr_text)
                try:
                    sensitive_paths = find_sensitive_request_paths(
                        cr_paths,
                        eff_solution_root,
                        exclude_env=excluded_env_vars,
                    )
                except KeyboardInterrupt:
                    emit("==> Interruzione utente (Ctrl+C) durante la verifica sensibilita' della context-request. Uscita pulita.")
                    return finish(
                        ok=True,
                        exit_code=EXIT_OK,
                        stop_reason="user_interrupt",
                    )
                if sensitive_paths:
                    state = BridgeState.SENSITIVE_CONTEXT_GATE
                    state_history.append(state)
                    approved, stop_reason = _prompt_sensitive_gate(
                        title="CONTEXT-REQUEST SENSIBILE (pre-ContextBundler)",
                        lines=[f"{path}: {reason}" for path, reason in sensitive_paths],
                        non_interactive=non_interactive,
                        non_interactive_reason="sensitive_context_request_non_interactive",
                        input_fn=input_fn,
                        emit=emit,
                        emit_detail=emit_content,
                    )
                    if not approved:
                        return finish(
                            ok=True,
                            exit_code=EXIT_OK,
                            stop_reason=stop_reason,
                        )
                    emit("==> Approvazione utente ricevuta per context-request sensibile.")

                auto_context_turns += 1
                req_path = _sanitize_cr_target(
                    last_classification.context_request_name,
                    auto_context_turns,
                    eff_staging_dir,
                )
                _track_run_file(
                    req_path,
                    staging_dir=eff_staging_dir,
                    staging_log_path=staging_log_path,
                    preexisting_files=preexisting_files,
                    run_created_files=run_created_files,
                )
                req_path.write_text(cr_text, encoding="utf-8", newline="\n")
                bundle_out = _unique_staging_file(eff_staging_dir, f"context-bundle-turn-{turns}", ".md")
                _track_run_file(
                    bundle_out,
                    staging_dir=eff_staging_dir,
                    staging_log_path=staging_log_path,
                    preexisting_files=preexisting_files,
                    run_created_files=run_created_files,
                )

                emit(
                    f"==> CONTEXT_REQUEST_AUTO ({auto_context_turns}/{max_auto_context_turns}): "
                    f"{req_path.name}"
                )
                pre_len = staging_log_path.stat().st_size if staging_log_path.exists() else 0
                try:
                    req_extra = _filter_supported_kwargs(eff_req_runner, runner_guardrails)
                    req_res = eff_req_runner(
                        req_path,
                        solution_root=eff_solution_root,
                        output_path=bundle_out,
                        log_file=staging_log_path,
                        write_tolllm_log=True,
                        **req_extra,
                    )
                except KeyboardInterrupt:
                    _scrub_and_read_log_delta(staging_log_path, pre_len, eff_secrets)
                    err_msg = (
                        "Interruzione utente (Ctrl+C) durante ContextBundler. "
                        "Albero processi terminato (via kill_process_tree). "
                        "Attenzione: il repository puo' essere stato modificato in parte."
                    )
                    emit(f"ERRORE: {err_msg}")
                    return finish(
                        ok=False,
                        exit_code=EXIT_ERROR,
                        stop_reason="user_interrupt",
                        error=err_msg,
                    )
                except Exception as exc:
                    _scrub_and_read_log_delta(staging_log_path, pre_len, eff_secrets)
                    err_msg = redact_patterns(f"Errore esecuzione process_context_request: {exc}", eff_secrets)
                    emit(f"ERRORE: {err_msg}")
                    return finish(
                        ok=False,
                        exit_code=EXIT_ERROR,
                        stop_reason="context_request_failed",
                        error=err_msg,
                    )

                log_delta = _scrub_and_read_log_delta(staging_log_path, pre_len, eff_secrets)
                if not getattr(req_res, "ok", False) or int(getattr(req_res, "returncode", 1)) != 0:
                    detail = redact_patterns(
                        str(getattr(req_res, "error", None) or log_delta or "\n".join(getattr(req_res, "output_lines", ()))),
                        eff_secrets,
                    ).strip()
                    err_msg = (
                        f"ContextBundler fallito (exit code {getattr(req_res, 'returncode', 1)}): "
                        f"{detail or '(nessun dettaglio)'}"
                    )
                    emit(f"ERRORE: {err_msg}")
                    return finish(
                        ok=False,
                        exit_code=EXIT_ERROR,
                        stop_reason="context_request_failed",
                        error=err_msg,
                    )

                bundle_path = getattr(req_res, "bundle_path", None)
                _track_run_file(
                    bundle_path,
                    staging_dir=eff_staging_dir,
                    staging_log_path=staging_log_path,
                    preexisting_files=preexisting_files,
                    run_created_files=run_created_files,
                )
                if bundle_path is None or not Path(bundle_path).is_file():
                    raw_lines = getattr(req_res, "output_lines", None) or ()
                    detail = redact_patterns(log_delta or "\n".join(str(x) for x in raw_lines), eff_secrets).strip()
                    err_msg = (
                        "ContextBundler terminato con exit code 0 ma nessun bundle leggibile e' stato prodotto "
                        f"(limitazione contratto ContextBundler.exe). Output: {detail or '(vuoto)'}"
                    )
                    emit(f"ERRORE: {err_msg}")
                    return finish(
                        ok=False,
                        exit_code=EXIT_ERROR,
                        stop_reason="context_bundle_missing",
                        error=err_msg,
                    )

                try:
                    bundle_text = Path(bundle_path).read_text(encoding="utf-8")
                except (OSError, UnicodeDecodeError) as exc:
                    err_msg = redact_patterns(f"Impossibile leggere il bundle '{bundle_path}': {exc}", eff_secrets)
                    emit(f"ERRORE: {err_msg}")
                    return finish(
                        ok=False,
                        exit_code=EXIT_ERROR,
                        stop_reason="context_bundle_unreadable",
                        error=err_msg,
                    )

                header_warnings = parse_bundle_header_warnings(bundle_text)
                if header_warnings.has_secret_warnings:
                    state = BridgeState.SENSITIVE_CONTEXT_GATE
                    state_history.append(state)
                    warn_total = max(
                        header_warnings.secret_warning_count,
                        len(header_warnings.secret_warnings),
                    )
                    gate_lines = list(header_warnings.secret_warnings) or [
                        f"{warn_total} avviso/i # SecretWarnings segnalato/i nell'header (dettaglio non disponibile)"
                    ]
                    approved, stop_reason = _prompt_sensitive_gate(
                        title=f"AVVISI SEGRETI NEL BUNDLE (# SecretWarnings: {warn_total})",
                        lines=gate_lines,
                        non_interactive=non_interactive,
                        non_interactive_reason="secret_warnings_non_interactive",
                        input_fn=input_fn,
                        emit=emit,
                        emit_detail=emit_content,
                    )
                    if not approved:
                        return finish(
                            ok=True,
                            exit_code=EXIT_OK,
                            stop_reason=stop_reason,
                        )
                    emit("==> Approvazione utente ricevuta per invio bundle con # SecretWarnings.")

                safe_bundle = redact_secrets(bundle_text, eff_secrets)
                messages.append(
                    {
                        "role": "user",
                        "content": f"[AUTO CONTEXT BUNDLE: {req_path.name}]\n\n{safe_bundle}",
                    }
                )
                emit(f"==> Bundle caricato da {Path(bundle_path).name}, invio automatico al modello.")
                state = BridgeState.SEND_TO_LLM_AUTO
                continue

            if state == BridgeState.USER_QUESTION_STOP:
                emit("=== STOP MitM: DOMANDA / CONFERMA UTENTE ===")
                emit_content(last_response_text)
                if non_interactive:
                    emit("==> Modalita' --non-interactive: uscita pulita in attesa di risposta utente.")
                    return finish(
                        ok=True,
                        exit_code=EXIT_OK,
                        stop_reason="user_question_non_interactive",
                    )
                while True:
                    raw = _read_user_input(
                        "Risposta per il modello ([I]nterrompi per uscire): ",
                        input_fn,
                    )
                    if raw is None:
                        emit("==> EOF/interruzione utente: uscita pulita.")
                        return finish(ok=True, exit_code=EXIT_OK, stop_reason="user_eof")
                    stripped = raw.strip()
                    if not stripped:
                        emit("Inserisci una risposta oppure [I]nterrompi.")
                        continue
                    if stripped.lower() in _ABORT_TOKENS:
                        emit("==> Sessione interrotta dall'utente.")
                        return finish(ok=True, exit_code=EXIT_OK, stop_reason="user_abort")
                    messages.append({"role": "user", "content": redact_secrets(stripped, eff_secrets)})
                    state = BridgeState.SEND_TO_LLM_AUTO
                    break
                continue

            if state == BridgeState.ZIP_DELIVERY_MITM:
                assert last_classification is not None
                _emit_zip_inspection(last_classification, eff_solution_root, emit, emit_content=emit_content)
                if non_interactive:
                    emit("==> Modalita' --non-interactive: ZIP lasciato in staging, nessuna applicazione eseguita.")
                    return finish(
                        ok=True,
                        exit_code=EXIT_OK,
                        stop_reason="zip_mitm_non_interactive",
                    )
                while True:
                    raw = _read_user_input(
                        "[A]pprova / [R]ifiuta con nota / [I]nterrompi: ",
                        input_fn,
                    )
                    if raw is None:
                        emit("==> EOF/interruzione utente: ZIP non applicato.")
                        return finish(ok=True, exit_code=EXIT_OK, stop_reason="user_eof")
                    stripped = raw.strip()
                    lower = stripped.lower()
                    if lower in _APPROVE_TOKENS:
                        state = BridgeState.APPLY_APPROVED_ZIP
                        break
                    if lower in _ABORT_TOKENS:
                        emit("==> Consegna ZIP interrotta dall'utente. Repository non modificato.")
                        return finish(ok=True, exit_code=EXIT_OK, stop_reason="user_abort")
                    inline_note: str | None = None
                    if lower in _REJECT_TOKENS:
                        inline_note = ""
                    elif lower.startswith(("r:", "r ")):
                        inline_note = stripped[2:].strip()
                    if inline_note is not None:
                        note = inline_note
                        while not note:
                            raw_note = _read_user_input("Nota di rifiuto per il modello: ", input_fn)
                            if raw_note is None:
                                emit("==> EOF/interruzione utente: ZIP non applicato.")
                                return finish(ok=True, exit_code=EXIT_OK, stop_reason="user_eof")
                            note = raw_note.strip()
                            if not note:
                                emit("La nota di rifiuto non puo' essere vuota.")
                        safe_note = redact_secrets(note, eff_secrets)
                        messages.append(
                            {
                                "role": "user",
                                "content": f"ZIP rifiutato in revisione MitM. Nota utente:\n{safe_note}",
                            }
                        )
                        emit("==> Rifiuto registrato: invio nota al modello (la prossima patch ripassera' da MitM).")
                        state = BridgeState.SEND_TO_LLM_AUTO
                        break
                    emit("Scelta non valida. Usa [A]pprova, [R]ifiuta con nota oppure [I]nterrompi.")
                continue

            if state == BridgeState.APPLY_APPROVED_ZIP:
                assert last_classification is not None
                staged_zip = last_classification.staged_zip_path
                if staged_zip is None:
                    err_msg = "Stato APPLY_APPROVED_ZIP raggiunto senza staged_zip_path."
                    emit(f"ERRORE: {err_msg}")
                    return finish(
                        ok=False,
                        exit_code=EXIT_ERROR,
                        stop_reason="missing_staged_zip",
                        error=err_msg,
                    )

                emit(f"==> Applicazione ZIP approvato: {staged_zip}")
                pre_len = staging_log_path.stat().st_size if staging_log_path.exists() else 0
                try:
                    zip_extra = _filter_supported_kwargs(eff_zip_runner, runner_guardrails)
                    zip_res = eff_zip_runner(
                        staged_zip,
                        solution_root=eff_solution_root,
                        log_file=staging_log_path,
                        write_tolllm_log=True,
                        **zip_extra,
                    )
                except KeyboardInterrupt:
                    _scrub_and_read_log_delta(staging_log_path, pre_len, eff_secrets)
                    err_msg = (
                        "Interruzione utente (Ctrl+C) durante l'esecuzione dello script ZIP. "
                        "Albero processi terminato (via kill_process_tree); "
                        "eventuale script estratto in .turbo-ai/temp/ rimosso dal finally (T2.3). "
                        "Attenzione: il repository puo' essere stato modificato in parte."
                    )
                    emit(f"ERRORE: {err_msg}")
                    return finish(
                        ok=False,
                        exit_code=EXIT_ERROR,
                        stop_reason="user_interrupt",
                        error=err_msg,
                    )
                except Exception as exc:
                    _scrub_and_read_log_delta(staging_log_path, pre_len, eff_secrets)
                    err_msg = redact_patterns(f"Errore esecuzione process_zip_file: {exc}", eff_secrets)
                    emit(f"ERRORE: {err_msg}")
                    return finish(
                        ok=False,
                        exit_code=EXIT_ERROR,
                        stop_reason="zip_runner_exception",
                        error=err_msg,
                    )

                log_delta = _scrub_and_read_log_delta(staging_log_path, pre_len, eff_secrets)
                rc = int(getattr(zip_res, "returncode", 1))
                ok_flag = bool(getattr(zip_res, "ok", rc == 0))
                if rc == 0 and ok_flag:
                    applied_zip_count += 1
                    emit(
                        "==> ZIP applicato con successo (exit code 0). "
                        "Verifica utente richiesta: il bridge non esegue mai advance, commit o push."
                    )
                    return finish(
                        ok=True,
                        exit_code=EXIT_OK,
                        stop_reason="zip_applied_ok",
                    )

                consecutive_fix_attempts += 1
                feedback = _build_fix_feedback(zip_res, log_delta, eff_secrets)
                emit(feedback)
                if consecutive_fix_attempts > max_consecutive_fix_attempts:
                    emit(
                        f"==> STOP: superato limite max_consecutive_fix_attempts "
                        f"({max_consecutive_fix_attempts}). Intervento utente richiesto."
                    )
                    return finish(
                        ok=False,
                        exit_code=EXIT_LIMIT,
                        stop_reason="max_consecutive_fix_attempts_reached",
                        error=f"Script ZIP fallito (exit code {rc}); cap tentativi fix superato.",
                    )

                emit(
                    f"==> Fix-after-fail ({consecutive_fix_attempts}/{max_consecutive_fix_attempts}): "
                    "re-invio output redatto al modello."
                )
                messages.append({"role": "user", "content": feedback})
                state = BridgeState.SEND_TO_LLM_AUTO
                continue

            if state == BridgeState.TEXT_ONLY_STOP:
                emit("=== STOP MitM: RISPOSTA SOLO TESTUALE ===")
                emit_content(last_response_text)
                if non_interactive:
                    emit("==> Modalita' --non-interactive: uscita pulita dopo risposta testuale.")
                    return finish(
                        ok=True,
                        exit_code=EXIT_OK,
                        stop_reason="text_only_non_interactive",
                    )
                while True:
                    raw = _read_user_input(
                        "Replica al modello ([I]nterrompi per uscire): ",
                        input_fn,
                    )
                    if raw is None:
                        emit("==> EOF/interruzione utente: uscita pulita.")
                        return finish(ok=True, exit_code=EXIT_OK, stop_reason="user_eof")
                    stripped = raw.strip()
                    if not stripped:
                        emit("Inserisci un messaggio oppure [I]nterrompi.")
                        continue
                    if stripped.lower() in _ABORT_TOKENS:
                        emit("==> Sessione interrotta dall'utente.")
                        return finish(ok=True, exit_code=EXIT_OK, stop_reason="user_abort")
                    messages.append({"role": "user", "content": redact_secrets(stripped, eff_secrets)})
                    state = BridgeState.SEND_TO_LLM_AUTO
                    break
                continue

            if state == BridgeState.AMBIGUOUS_FAIL_SAFE:
                assert last_classification is not None
                emit("=== STOP IMMEDIATO: AMBIGUOUS_FAIL_SAFE ===")
                emit(f"Diagnosi: {last_classification.reason}")
                for warning in last_classification.warnings:
                    emit(f"WARNING: {warning}")
                emit("Nessuna azione automatica eseguita.")
                return finish(
                    ok=False,
                    exit_code=EXIT_AMBIGUOUS,
                    stop_reason="ambiguous_fail_safe",
                    error=last_classification.reason,
                )

            err_msg = f"Stato FSM non gestito: {state!r}"
            emit(f"ERRORE: {err_msg}")
            return finish(
                ok=False,
                exit_code=EXIT_ERROR,
                stop_reason="invalid_fsm_state",
                error=err_msg,
            )
    finally:
        preserve_files: set[Path] = {staging_log_path.resolve()}
        if (
            non_interactive
            and final_stop_reason == "zip_mitm_non_interactive"
            and last_classification is not None
            and last_classification.staged_zip_path is not None
        ):
            preserve_files.add(Path(last_classification.staged_zip_path).resolve())
        _cleanup_staging_files(
            eff_staging_dir,
            run_created_files,
            preexisting_files=preexisting_files,
            preserve_files=preserve_files,
            emit_warning=lambda msg: emit(f"WARNING: {msg}"),
        )

def build_arg_parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(
        description="Runner/Bridge locale MitM per il canale G (TurboAI)."
    )
    parser.add_argument(
        "--config",
        type=Path,
        default=gateway_config.DEFAULT_CONFIG_PATH,
        help="Path file gateway-config.json (default: .turbo-ai/gateway-config.json).",
    )
    source_group = parser.add_mutually_exclusive_group(required=True)
    source_group.add_argument(
        "--bundle",
        type=Path,
        default=None,
        help="Path file contenente il bundle/prompt iniziale UTF-8.",
    )
    source_group.add_argument(
        "--prompt",
        type=str,
        default=None,
        help="Testo del prompt iniziale.",
    )
    parser.add_argument(
        "--system-file",
        type=Path,
        default=None,
        help="Path opzionale del file di system instruction UTF-8.",
    )
    parser.add_argument(
        "--staging-dir",
        type=Path,
        default=None,
        help="Directory di staging isolata (mai dentro Downloads).",
    )
    parser.add_argument(
        "--non-interactive",
        action="store_true",
        default=False,
        help="Non blocca su input(); termina pulito agli stop MitM.",
    )
    return parser


def main(
    argv: list[str] | None = None,
    *,
    provider: Any | None = None,
    input_fn: Callable[[str], str] | None = None,
    output_fn: Callable[[str], None] | None = None,
    request_runner: Callable[..., Any] | None = None,
    zip_runner: Callable[..., Any] | None = None,
    solution_root: Path | None = None,
    environ: Mapping[str, str] | None = None,
) -> int:
    configure_utf8_stdio()
    eff_output = output_fn if output_fn is not None else print
    eff_env = os.environ if environ is None else environ
    secrets: tuple[str, ...] = ()

    def emit_error(msg: str) -> None:
        safe = redact_patterns(msg, secrets)
        if output_fn is not None:
            eff_output(safe)
        else:
            print(safe, file=sys.stderr)

    try:
        args = build_arg_parser().parse_args(argv)
    except SystemExit as exc:
        code = exc.code
        return int(code) if isinstance(code, int) else EXIT_CONFIG_ERROR

    try:
        if args.bundle is not None:
            bundle_path = Path(args.bundle)
            if not bundle_path.is_file():
                raise FatalError(f"File --bundle non trovato: '{bundle_path}'")
            initial_content = bundle_path.read_text(encoding="utf-8")
        else:
            initial_content = str(args.prompt or "")
        if not initial_content.strip():
            raise FatalError("Il contenuto iniziale (--bundle / --prompt) non puo' essere vuoto.")

        system_instruction = ""
        if args.system_file is not None:
            sys_path = Path(args.system_file)
            if not sys_path.is_file():
                raise FatalError(f"File --system-file non trovato: '{sys_path}'")
            system_instruction = sys_path.read_text(encoding="utf-8")

        config = gateway_config.load_gateway_config(args.config)
        secrets = _collect_secrets(config, environ=eff_env)

        if args.staging_dir is not None:
            _resolve_staging_dir(args.staging_dir)

        eff_provider = provider
        if eff_provider is None:
            eff_provider = provider_loader.load_provider(config, environ=eff_env)

        result = run_bridge(
            config,
            initial_content,
            system_instruction=system_instruction,
            provider=eff_provider,
            input_fn=(input_fn if input_fn is not None else input),
            output_fn=output_fn,
            request_runner=request_runner,
            zip_runner=zip_runner,
            solution_root=solution_root,
            staging_dir=args.staging_dir,
            non_interactive=bool(args.non_interactive),
            environ=eff_env,
        )
        return int(result.exit_code)
    except KeyboardInterrupt:
        emit_error("==> Interruzione utente (Ctrl+C). Uscita pulita.")
        return EXIT_OK
    except ProviderError as exc:
        emit_error(f"ERRORE configurazione/provider ({type(exc).__name__}): {exc}")
        return EXIT_CONFIG_ERROR
    except (OSError, UnicodeDecodeError) as exc:
        emit_error(f"ERRORE I/O: {exc}")
        return EXIT_CONFIG_ERROR
    except Exception as exc:
        emit_error(f"ERRORE imprevisto ({type(exc).__name__}): {exc}")
        return EXIT_ERROR


if __name__ == "__main__":
    sys.exit(main())