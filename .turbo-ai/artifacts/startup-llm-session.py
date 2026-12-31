#!/usr/bin/env python3
# Copyright (c) 2026 Stefano Vesco (IK0VCK) - CatSW. All rights reserved.
# Licensed under the MIT License. See LICENSE file in the project root for full license information.
# Version 2.11

from __future__ import annotations

import importlib.util
import os
import re
import subprocess
import sys
from datetime import datetime
from pathlib import Path

VERSION = "2.11"


def configure_utf8_stdio() -> None:
    for stream_name in ("stdin", "stdout", "stderr"):
        stream = getattr(sys, stream_name, None)
        if stream is not None and hasattr(stream, "reconfigure"):
            stream.reconfigure(encoding="utf-8", errors="strict")


def utf8_child_env() -> dict[str, str]:
    env = os.environ.copy()
    env["PYTHONUTF8"] = "1"
    env["PYTHONIOENCODING"] = "utf-8"
    return env


def discover_working_root(start: Path) -> Path:
    for candidate in (start, *start.parents):
        if (candidate / ".turbo-ai").is_dir() and (candidate / ".ai-context").is_dir():
            return candidate
    raise RuntimeError(
        f"TurboAiWorkingRoot non trovato: nessun antenato di {start} contiene "
        "sia .turbo-ai che .ai-context."
    )


def _parse_boolish(raw: str) -> bool | None:
    if raw is None:
        return None
    val = raw.strip().lower()
    if not val:
        return None
    if val in ("true", "1", "yes"):
        return True
    if val in ("false", "0", "no"):
        return False
    return None


def _read_governance_key(solution_root: Path, key_name: str) -> str | None:
    gov_path = solution_root / ".ai-context" / "SOLUTION_GOVERNANCE.md"
    if not gov_path.is_file():
        return None
    try:
        text = gov_path.read_text(encoding="utf-8")
    except OSError:
        return None

    key_re = re.compile(
        rf"{re.escape(key_name)}\s*[:=]\s*[`'\"]?([^\s`'\"]+)[`'\"]?",
        re.IGNORECASE,
    )
    for line in text.splitlines():
        m = key_re.search(line)
        if m:
            return m.group(1)
    return None


CORE_SKILL = "turbo-core"
DEFAULT_ROLE = "plan-executor"
DOCUMENTER_ROLE = "documenter"
DOCUMENTERS_SUBDIR = Path("aux-skills") / "documenters"
DOCUMENTER_INDEX_FILENAME = "info_documenter_plugins.md"
PLAN_ROLES = ("plan-definer", "plan-updater")
UPDATER_ROLE = "plan-updater"
EXPERT_ROLE = "expert-system"
HANDOFF_REL = ".ai-context/temp/for-plan-updater.md"
DEFAULT_PLAN_REL = ".ai-context/Piano-Multi-Task.md"
SKILL_OUT_PREFIX = "info_skill_"
MAX_INCLUDE_DEPTH = 5
STATE_EXIT_CODE = 3

_ACTIVE_PLAN_HEADING_RE = re.compile(r"^\s{0,3}#{1,6}\s+Active\s+Plan\s*$", re.IGNORECASE)
_ANY_HEADING_RE = re.compile(r"^\s{0,3}#{1,6}\s+\S")


def read_active_plan_field(solution_root: Path, field: str) -> str | None:
    """Valore di `field` (File, Alias, ...) nel solo blocco `## Active Plan`, sola lettura
    (nessun match fuori dal blocco)."""
    gov_path = solution_root / ".ai-context" / "SOLUTION_GOVERNANCE.md"
    try:
        text = gov_path.read_text(encoding="utf-8-sig")
    except OSError:
        return None
    field_re = re.compile(
        rf"""^\s*(?:[-*+]\s+)?{re.escape(field)}\s*[:=]\s*[`'\"]?([^\s`'\"]+)[`'\"]?""", re.IGNORECASE
    )
    in_block = False
    for line in text.splitlines():
        if _ACTIVE_PLAN_HEADING_RE.match(line):
            in_block = True
            continue
        if in_block and _ANY_HEADING_RE.match(line):
            break
        if in_block:
            m = field_re.match(line)
            if m:
                return m.group(1)
    return None


def _read_governance_active_plan(solution_root: Path) -> str | None:
    return read_active_plan_field(solution_root, "File")


def resolve_active_plan(solution_root: Path) -> tuple[str, str]:
    """(path relativo con '/', source): governance, default o invalid-governance."""
    raw = _read_governance_active_plan(solution_root)
    if raw is None:
        return DEFAULT_PLAN_REL, "default"
    rel = raw.strip().replace("\\", "/")
    if (
        _is_plausible_relpath(rel)
        and not rel.startswith("/")
        and not re.match(r"^[A-Za-z]:", rel)
        and ".." not in rel.split("/")
    ):
        return rel, "governance"
    return DEFAULT_PLAN_REL, "invalid-governance"


def _read_governance_base64(solution_root: Path) -> bool | None:
    raw = _read_governance_key(solution_root, "ContextBundler_output_base64")
    return _parse_boolish(raw) if raw is not None else None


def resolve_base64_mode(solution_root: Path | None = None) -> tuple[bool, str]:
    env_val = os.environ.get("TURBOAI_CONTEXTBUNDLER_OUTPUT_BASE64")
    parsed = _parse_boolish(env_val) if env_val is not None else None
    if parsed is not None:
        return parsed, "env"

    if solution_root is None:
        solution_root = discover_working_root(Path(__file__).resolve().parent)
    gov_val = _read_governance_base64(solution_root)
    if gov_val is not None:
        return gov_val, "governance"

    return False, "default"


_CHANGELOG_FILENAMES = ("Changelog.md", "ChangeLog.md", "CHANGELOG.md")

_PLACEHOLDER_RE = re.compile(
    r"^(<[^>]*>|path|xxx|yyy|value|relpath|relative.?path)$",
    re.IGNORECASE,
)


def _is_plausible_relpath(value: str) -> bool:
    if not value or not value.strip():
        return False
    v = value.strip().strip("`'")
    if not v:
        return False
    if "<" in v or ">" in v:
        return False
    if _PLACEHOLDER_RE.match(v.rstrip("/\\")):
        return False
    if "/" in v or "\\" in v:
        return True
    if Path(v).suffix:
        return True
    return v.replace("_", "").replace("-", "").isalnum()


_NO_EXTRA_FILES_RE = re.compile(
    r"^(none|nessuno|nessun|no|n/a|-)?(\s+beyond\s+target\s+paths|\s+oltre\s+ai\s+target\s+paths)?\.?$",
    re.IGNORECASE,
)


def extract_extra_startup_files(next_task_text: str) -> list[str]:
    if not next_task_text:
        return []

    pattern = re.compile(
        r"(?:^|\n)[ \t]*(?:#+\s*|\d+\.\s*)?(?:Extra\s+Startup\s+Files|CONTEXT\s+REQUEST)[^\n]*\n(?P<body>.*?)(?=\n[ \t]*(?:\d+\.|\#+)[ \t]+|\Z)",
        re.IGNORECASE | re.DOTALL,
    )

    extra_files: list[str] = []

    for match in pattern.finditer(next_task_text):
        body = match.group("body")
        for line in body.splitlines():
            line_str = line.strip()
            if not line_str:
                continue
            cleaned = re.sub(r"^[ \t]*[-*+]\s*", "", line_str).strip()
            cleaned = cleaned.strip("`'\"")

            if not cleaned:
                continue

            if _NO_EXTRA_FILES_RE.match(cleaned):
                continue

            if _is_plausible_relpath(cleaned):
                rel = cleaned.replace("\\", "/")
                if rel not in extra_files:
                    extra_files.append(rel)

    return extra_files


def _extract_override_changelog_path(next_task_text: str) -> str | None:
    for m in re.finditer(
        r"OverrideChangeLogPath\s*[:=]\s*[`'\"]?([^\s`'\"]+)[`'\"]?",
        next_task_text,
        re.IGNORECASE,
    ):
        candidate = m.group(1).strip()
        if _is_plausible_relpath(candidate):
            return candidate
    return None


def _normalize_changelog_file(solution_root: Path, rel_value: str) -> Path:
    rel = rel_value.strip().strip("`'")
    rel_clean = rel.rstrip("/\\")
    base = solution_root / rel_clean

    looks_like_dir = (
        rel.endswith(("/", "\\"))
        or not Path(rel_clean).suffix
        or (base.exists() and base.is_dir())
    )

    if looks_like_dir:
        for name in _CHANGELOG_FILENAMES:
            candidate = base / name
            if candidate.is_file():
                return candidate
        return base / _CHANGELOG_FILENAMES[0]

    return base


def resolve_changelog_path(
    solution_root: Path, next_task_text: str
) -> tuple[Path | None, str, str | None]:
    override = _extract_override_changelog_path(next_task_text)
    if override:
        return _normalize_changelog_file(solution_root, override), "task override", override

    default = _read_governance_key(solution_root, "DefaultChangeLogPath")
    if default:
        if not _is_plausible_relpath(default):
            return None, "invalid-governance", default
        return _normalize_changelog_file(solution_root, default), "governance default", default

    return None, "unset", None


configure_utf8_stdio()


def log(msg: str) -> None:
    print(msg)
    with TO_LLM_PATH.open("a", encoding="utf-8") as f:
        f.write(msg + "\n")


def format_critical_outcome(
    op: str,
    status: str,
    exit_code: int,
    diag: str = "none",
    detail: str = "",
) -> str:
    """Formatta in modo deterministico l'esito di un'operazione critica per ToLlm.txt."""
    norm_status = status.strip().upper()
    norm_diag = diag.strip() if diag and diag.strip() else "none"
    line = (
        f"[TAI-OUTCOME] op={op} status={norm_status} "
        f"exit_code={exit_code} diag={norm_diag}"
    )
    if detail and detail.strip():
        return f"{line} detail={detail.strip()}"
    return line


def log_critical_outcome(
    op: str,
    status: str,
    exit_code: int,
    diag: str = "none",
    detail: str = "",
) -> str:
    """Registra su stdout e ToLlm.txt l'esito delle operazioni critiche (omette OK senza diagnostica)."""
    norm_status = status.strip().upper()
    norm_diag = diag.strip() if diag and diag.strip() else "none"
    if norm_status == "OK" and norm_diag.lower() == "none":
        return ""
    line = format_critical_outcome(op, norm_status, exit_code, diag=norm_diag, detail=detail)
    log(line)
    return line


def run(cmd: list[str], cwd: Path | None = None) -> str:
    result = subprocess.run(
        cmd,
        cwd=cwd,
        capture_output=True,
        text=True,
        encoding="utf-8",
        errors="replace",
    )
    if result.returncode != 0:
        raise RuntimeError(
            f"Command failed ({result.returncode}): {' '.join(cmd)}\n{result.stderr}"
        )
    return result.stdout


def find_script(script_name: str, artefacts_root: Path) -> Path | None:
    candidates = [
        artefacts_root / script_name,
        Path.cwd() / script_name,
        Path.cwd() / "artifacts" / script_name,
        Path(__file__).resolve().parent / script_name,
    ]
    for path in candidates:
        if path.exists():
            return path
    return None


_DIAG_RE = re.compile(
    r"^\[TAI-DIAG\]\s+(?P<sev>ERROR|WARNING)\s+(?P<code>\w+)"
    r"(?:\s+\(riga\s+(?P<line>\d+)\))?:\s*(?P<msg>.*)$"
)
_DIAG_ACTION_RE = re.compile(r"^\[TAI-DIAG\]\s+ACTION:\s*(?P<act>.*)$")


def build_diagnostics_block(stderr_text: str) -> str:
    """Render extractor stderr as a block appended to info_next_task.md.

    Kept out of the task body so Extra Startup Files / OverrideChangeLogPath
    parsers never see it. Returns "" when there is nothing to report.
    """
    entries: list[str] = []
    actions: list[str] = []
    for raw in stderr_text.splitlines():
        line = raw.strip()
        if not line:
            continue
        m = _DIAG_RE.match(line)
        if m:
            where = f" riga {m.group('line')}" if m.group("line") else ""
            entries.append(f"- [{m.group('sev')} {m.group('code')}]{where}: {m.group('msg')}")
            continue
        m = _DIAG_ACTION_RE.match(line)
        if m:
            if m.group("act") not in actions:
                actions.append(m.group("act"))
            continue
        entries.append(f"- {line}")
    if not entries and not actions:
        return ""
    lines = ["---", "## TAI-DIAGNOSTICS (generato dal tool, NON fa parte del piano)"]
    lines += entries
    lines += [f"- ACTION: {a}" for a in actions]
    return "\n".join(lines) + "\n"


def inspect_tai_state(state_path: Path, artefacts_root: Path) -> tuple[str, str, str]:
    """Read tai-state.json through tai-state.py.

    Returns (log line, extra diagnostics in extractor-stderr format, outcome line).
    """
    script = find_script("tai-state.py", artefacts_root)
    if script is None:
        outcome = format_critical_outcome(
            "inspect-state", "ERROR", 1, diag="S01", detail="tai-state.py non trovato"
        )
        return "tai-state: tool tai-state.py non trovato", "", outcome
    try:
        spec = importlib.util.spec_from_file_location("tai_state", script)
        mod = importlib.util.module_from_spec(spec)
        sys.modules["tai_state"] = mod
        spec.loader.exec_module(mod)
        data, problems = mod.load_state(state_path)
    except Exception as exc:
        outcome = format_critical_outcome(
            "inspect-state", "ERROR", 1, diag="S01", detail=f"tool non utilizzabile: {exc}"
        )
        return f"tai-state: tool non utilizzabile: {exc}", "", outcome
    if data is None:
        reason = problems[0] if problems else "stato assente o non leggibile"
        outcome = format_critical_outcome(
            "inspect-state", "ERROR", 2, diag="S01", detail=reason
        )
        return f"tai-state: {reason}", "", outcome
    if problems:
        text = "\n".join(mod.diag_lines(problems)) + "\n"
        text += "[TAI-DIAG] ACTION: correggere tai-state.json (tai-state.py validate)\n"
        outcome = format_critical_outcome(
            "inspect-state",
            "ERROR",
            2,
            diag="S01",
            detail=f"schema invalido ({len(problems)} errori)",
        )
        return (
            f"tai-state: schema invalido ({len(problems)} errori S01, vedi TAI-DIAGNOSTICS)",
            text,
            outcome,
        )
    summary_text = mod.summary(data)
    suspended_tid = _get_suspended_tid(data)
    role_recover = str(data.get("role-recover") or "").strip()
    detail_parts = [summary_text]
    if role_recover:
        detail_parts.append(f"role-recover={role_recover}")
    if suspended_tid:
        detail_parts.append(f"tid-recover={suspended_tid}")
    detail_text = " ".join(detail_parts)
    return f"tai-state: {detail_text}", "", ""


NO_TASK_OPTIONS = "plan-updater | plan-definer | prepare-expert-system | bug-hunter-killer"
EXPERT_AVAILABLE_ROLES = "bug-hunter-killer | plan-updater | plan-definer"


def _get_suspended_tid(state: dict) -> str:
    """Restituisce il tid sospeso (`tid-recover`) se presente e non vuoto nello stato."""
    if not isinstance(state, dict):
        return ""
    for key in ("tid-recover", "tid_recover"):
        val = state.get(key)
        if isinstance(val, str) and val.strip():
            return val.strip()
    return ""


def task_gate(state: dict, plan_text: str | None, ent) -> tuple[str, str, str] | None:
    """Casi in cui NON si estrae: (etichetta TID, motivo, righe [TAI-DIAG]) oppure None.

    - tid = end (qualunque ruolo): salta sempre l'estrazione (evita E08); WARNING N01 e
      relativo action/TAI-OUTCOME sono emessi solo per plan-executor.
    - ruolo bug-hunter-killer con tid-recover valido: sospensione valida del task principale,
      nessun falso errore N02.
    - ruolo plan-executor, piano senza <next_task> con almeno un <task>, tid vuoto o assente
      dal piano: tid non risolvibile.
    Un piano legacy (<next_task>) o senza tag non passa di qui: resta all'estrattore."""
    role = state.get("role")
    raw = state.get("tid")
    tid = raw.strip() if isinstance(raw, str) else ""
    if tid == "end":
        reason = "tid = end: il piano non ha altri task da eseguire"
        if role == DEFAULT_ROLE:
            return "end", reason, (
                f"[TAI-DIAG] WARNING N01: {reason}\n"
                f"[TAI-DIAG] ACTION: proporre il cambio ruolo ({NO_TASK_OPTIONS}), "
                "da eseguire con .\\tais enter-role <ruolo>\n"
            )
        return "end", reason, ""
    suspended_tid = _get_suspended_tid(state)
    if role == "bug-hunter-killer" and suspended_tid:
        if plan_text is None or ent is None:
            return None
        model = ent.analyze(plan_text)
        if any(b.kind == "next_task" for b in model.blocks):
            return None
        tids = [b.tid for b in model.blocks if b.kind == "task" and b.tid is not None]
        if not tids or suspended_tid in tids:
            return None
    if role != "plan-executor" or plan_text is None:
        return None
    model = ent.analyze(plan_text)
    if any(b.kind == "next_task" for b in model.blocks):
        return None
    tids = [b.tid for b in model.blocks if b.kind == "task" and b.tid is not None]
    if not tids:
        return None
    if tid and tid in tids:
        return None
    reason = "tid vuoto in tai-state.json" if not tid else f"tid {tid!r} non presente nel piano ({len(tids)} task)"
    return "(nessuno)", reason, (
        f"[TAI-DIAG] ERROR N02: tid non risolvibile: {reason}\n"
        f"[TAI-DIAG] ACTION: proporre il cambio ruolo ({NO_TASK_OPTIONS}) con .\\tais enter-role <ruolo>, "
        "oppure correggere il tid con .\\tais set --tid <tid>\n"
    )


def _startup_task_gate(state_path: Path, plan_path: Path, artefacts_root: Path):
    try:
        ts = _load_sibling("tai_state", "tai-state.py", artefacts_root)
        data, _problems = ts.load_state(Path(state_path))
        if data is None:
            return None
        ent = _load_sibling("extract_next_task", "extract-next-task.py", artefacts_root)
        plan_text = Path(plan_path).read_text(encoding="utf-8-sig") if Path(plan_path).is_file() else None
        return task_gate(data, plan_text, ent)
    except Exception as exc:
        log(f"ATTENZIONE: controllo tid non eseguito: {exc}")
        log_critical_outcome("task-gate", "WARNING", 0, diag="none", detail=f"controllo non eseguito: {exc}")
        return None


_TID_LINE_RE = re.compile(r"^TID:[ \t]*(\S+)[ \t]*$")


def apply_inherited_block(
    body: str,
    repo_root: Path,
    plan_src: Path,
    artefacts_root: Path,
    propagated_dir: Path | None = None,
) -> str:
    """Insert the `##### Ereditato dai task chiusi` block (values written by closed tasks via
    PROPAGATE TO, files `<plan-alias>-*.md` of the current plan only) right after the `TID:` line.
    Unchanged when the task is not a plain tid or nothing applies."""
    m = _TID_LINE_RE.match(body.split("\n", 1)[0])
    if not m:
        return body
    prop = _load_sibling("propagated", "propagated.py", artefacts_root)
    tid = m.group(1)
    if not prop.TID_RE.match(tid):
        return body
    alias = prop.resolve_plan_alias(plan_src, None, root=repo_root)
    pdir = Path(propagated_dir) if propagated_dir else Path(repo_root) / ".ai-context" / "propagated"
    return prop.inject_block(body, prop.collect_for(tid, pdir, alias))


class StateError(Exception):
    """Stato assente o channel mancante/non valido (exit 3: serve switch-skill)."""


class IncludeError(Exception):
    """Direttiva <include> non espandibile (S03)."""

    def __init__(self, line: int, message: str):
        super().__init__(message)
        self.line = line
        self.message = message

    def diag_line(self) -> str:
        return f"[TAI-DIAG] ERROR S03 (riga {self.line}): {self.message}"


_INCLUDE_RE = re.compile(r'^[ \t]*<include\s+path="([^"]*)"\s*/>[ \t]*$')
_FRONTMATTER_RE = re.compile(r"\A---[ \t]*\n(?:.*?\n)?---[ \t]*(?:\n|\Z)", re.DOTALL)


def _load_sibling(mod_name: str, file_name: str, artefacts_root: Path):
    mod = sys.modules.get(mod_name)
    if mod is not None:
        return mod
    script = find_script(file_name, artefacts_root)
    if script is None:
        raise RuntimeError(f"{file_name} non trovato")
    spec = importlib.util.spec_from_file_location(mod_name, script)
    mod = importlib.util.module_from_spec(spec)
    sys.modules[mod_name] = mod
    spec.loader.exec_module(mod)
    return mod


TO_LLM_PATH = (
    _load_sibling("downloads_path", "downloads_path.py", Path(__file__).resolve().parent).get_downloads_path()
    / "ToLlm.txt"
)


def _label(path: Path, skills_root: Path) -> str:
    try:
        return Path(path).resolve().relative_to(skills_root).as_posix()
    except ValueError:
        return Path(path).name


def strip_frontmatter(text: str) -> str:
    m = _FRONTMATTER_RE.match(text)
    return text[m.end():].lstrip("\n") if m else text


def parse_role_spec(role_raw: str | None) -> tuple[str, str | None]:
    """Return `(base_role, plugin_name)` for a role string."""
    val = role_raw.strip() if isinstance(role_raw, str) and role_raw.strip() else DEFAULT_ROLE
    if ":" not in val:
        return val, None
    base, _sep, plugin = val.partition(":")
    return base, (plugin or None)


def extract_plugin_description(plugin_path: Path) -> str:
    """Extract optional `description:` from YAML front matter of a plug-in file."""
    try:
        raw = Path(plugin_path).read_text(encoding="utf-8-sig").replace("\r\n", "\n")
    except OSError:
        return ""
    m = _FRONTMATTER_RE.match(raw)
    if not m:
        return ""
    block = raw[m.start():m.end()]
    for line in block.splitlines()[1:]:
        if line.strip() == "---":
            break
        m_desc = re.match(r"^\s*description\s*:\s*(.+?)\s*$", line, re.IGNORECASE)
        if m_desc:
            return m_desc.group(1).strip().strip("'\"")
    return ""


def discover_documenter_plugins(utility_root: Path) -> list[dict[str, str]]:
    """Dynamically discover `*.md` plug-ins directly under `.turbo-ai/aux-skills/documenters/`."""
    plugins_dir = Path(utility_root) / DOCUMENTERS_SUBDIR
    if not plugins_dir.is_dir():
        return []
    discovered: list[dict[str, str]] = []
    for entry in sorted(plugins_dir.iterdir(), key=lambda p: p.name.lower()):
        if entry.is_file() and entry.suffix.lower() == ".md":
            name = entry.stem
            desc = extract_plugin_description(entry)
            rel_path = f".turbo-ai/aux-skills/documenters/{entry.name}"
            discovered.append({
                "name": name,
                "description": desc,
                "path": rel_path,
            })
    return discovered


def materialize_documenter_index(plugins: list[dict[str, str]], out_path: Path) -> str:
    """Write `.ai-context/info_start_session/info_documenter_plugins.md` and return its relpath."""
    lines = [
        f"# Documenter Plug-ins Index – generated {datetime.now().isoformat(timespec='seconds')}",
        "",
    ]
    if not plugins:
        lines.append("Nessun plug-in trovato in `.turbo-ai/aux-skills/documenters/`.")
    else:
        for item in plugins:
            name = item["name"]
            desc = item.get("description", "").strip()
            suffix = f" — {desc}" if desc else ""
            lines.append(f"- `documenter:{name}` (`{item['path']}`){suffix}")
    lines.append("")
    Path(out_path).write_text("\n".join(lines), encoding="utf-8", newline="\n")
    return f".ai-context/info_start_session/{Path(out_path).name}"


def expand_includes(
    text: str,
    skills_dir: Path,
    source: Path | None = None,
    _chain: tuple = (),
    _depth: int = 0,
    _stats: dict | None = None,
) -> str:
    skills_root = Path(skills_dir).resolve()
    label = _label(source, skills_root) if source else "<testo>"
    chain = _chain or ((Path(source).resolve(),) if source else ())
    out: list[str] = []
    for lineno, line in enumerate(text.replace("\r\n", "\n").split("\n"), 1):
        m = _INCLUDE_RE.match(line)
        if not m:
            out.append(line)
            continue
        rel = m.group(1).strip()
        if not rel:
            raise IncludeError(lineno, f"{label}: <include> con path vuoto")
        if _depth + 1 > MAX_INCLUDE_DEPTH:
            raise IncludeError(
                lineno, f"{label}: profondita' massima {MAX_INCLUDE_DEPTH} superata da {rel!r}"
            )
        if Path(rel).is_absolute() or rel.startswith(("/", "\\")):
            raise IncludeError(lineno, f"{label}: path non relativo a skills/: {rel!r}")
        target = (skills_root / rel).resolve()
        try:
            target.relative_to(skills_root)
        except ValueError:
            raise IncludeError(lineno, f"{label}: path fuori da skills/: {rel!r}") from None
        if target in chain:
            cycle = " -> ".join(
                [*(_label(c, skills_root) for c in chain[chain.index(target):]), _label(target, skills_root)]
            )
            raise IncludeError(lineno, f"{label}: ciclo di include su {rel!r} ({cycle})")
        if not target.is_file():
            raise IncludeError(lineno, f"{label}: file incluso mancante: {rel!r}")
        try:
            included = target.read_text(encoding="utf-8-sig")
        except (OSError, UnicodeDecodeError) as exc:
            raise IncludeError(lineno, f"{label}: file incluso illeggibile: {rel!r} ({exc})") from exc
        body = expand_includes(
            strip_frontmatter(included.replace("\r\n", "\n")),
            skills_dir,
            source=target,
            _chain=(*chain, target),
            _depth=_depth + 1,
            _stats=_stats,
        ).rstrip("\n")
        if _stats is not None:
            _stats["includes"] = _stats.get("includes", 0) + 1
        if body:
            out.append(body)
    return "\n".join(out)


def materialize_skill(skill_path: Path, out_path: Path, skills_dir: Path) -> int:
    text = Path(skill_path).read_text(encoding="utf-8-sig")
    stats: dict = {}
    expanded = expand_includes(text, skills_dir, source=Path(skill_path), _stats=stats)
    Path(out_path).write_text(expanded, encoding="utf-8", newline="\n")
    return stats.get("includes", 0)


def read_channel_role(state_path: Path, artefacts_root: Path, skills_dir: Path):
    ts = _load_sibling("tai_state", "tai-state.py", artefacts_root)
    rs = _load_sibling("resolve_skills", "resolve-skills.py", artefacts_root)
    data, problems = ts.load_state(Path(state_path))
    if data is None:
        raise StateError(f"stato assente o illeggibile: {problems[0]}")
    channel = data.get("channel")
    if not isinstance(channel, str) or not channel.strip():
        raise StateError("'channel' mancante nello stato")
    channel = channel.strip()
    role = data.get("role")
    role = role.strip() if isinstance(role, str) and role.strip() else DEFAULT_ROLE
    try:
        core = rs.resolve(channel, CORE_SKILL, skills_dir)
    except rs.ResolveError as exc:
        raise StateError(f"channel {channel!r} non valido: {exc.message}") from exc
    return channel, role, core


class SessionSkills:
    def __init__(self, channel: str, role: str):
        self.channel = channel
        self.role = role
        self.outputs: list[str] = []
        self.log_lines: list[str] = []
        self.diag_text = ""
        self.extra_manifest_files: list[str] = []


def prepare_session_skills(
    state_path: Path, artefacts_root: Path, skills_dir: Path, out_dir: Path
) -> SessionSkills:
    channel, role, core_path = read_channel_role(state_path, artefacts_root, skills_dir)
    rs = _load_sibling("resolve_skills", "resolve-skills.py", artefacts_root)
    skills_root = Path(skills_dir).resolve()
    out_dir = Path(out_dir)
    out_dir.mkdir(parents=True, exist_ok=True)
    for old in out_dir.glob(f"{SKILL_OUT_PREFIX}*.md"):
        old.unlink()
    stale_index = out_dir / DOCUMENTER_INDEX_FILENAME
    if stale_index.exists():
        stale_index.unlink()

    res = SessionSkills(channel, role)
    res.log_lines.append(f"Skill di sessione (channel={channel}, role={role}):")

    def emit(name: str, path: Path, out_stem: str | None = None) -> None:
        stem = out_stem or name
        out_name = f"{SKILL_OUT_PREFIX}{stem}.md"
        n = materialize_skill(path, out_dir / out_name, skills_dir)
        res.outputs.append(out_name)
        res.log_lines.append(
            f"  {name} <- skills/{_label(path, skills_root)} (include espansi: {n}) -> {out_name}"
        )

    emit(CORE_SKILL, core_path)
    base_role, plugin_name = parse_role_spec(role)
    try:
        role_path = rs.resolve(channel, base_role, skills_dir)
    except rs.ResolveError as exc:
        res.diag_text += (
            f"[TAI-DIAG] WARNING S02: ruolo {role!r} non risolto per il canale {channel!r} "
            f"({exc.code}): caricato solo {CORE_SKILL}\n"
        )
        res.log_lines.append(f"  {role}: NON risolto (S02), caricato solo {CORE_SKILL}")
        return res

    emit(base_role, role_path)

    if base_role == DOCUMENTER_ROLE:
        plugins = discover_documenter_plugins(skills_root.parent)
        if plugin_name:
            matched = next((p for p in plugins if p["name"] == plugin_name), None)
            if matched is not None:
                plugin_file = skills_root.parent / "aux-skills" / "documenters" / f"{plugin_name}.md"
                plugin_text = plugin_file.read_text(encoding="utf-8-sig")
                expanded_plugin = expand_includes(plugin_text, skills_dir, source=plugin_file)
                out_name = f"{SKILL_OUT_PREFIX}{base_role}_{plugin_name}.md"
                (out_dir / out_name).write_text(expanded_plugin, encoding="utf-8", newline="\n")
                res.outputs.append(out_name)
                res.log_lines.append(
                    f"  plug-in {plugin_name} <- {matched['path']} -> {out_name}"
                )
            else:
                res.diag_text += (
                    f"[TAI-DIAG] WARNING S02: plug-in {plugin_name!r} non trovato in "
                    f".turbo-ai/aux-skills/documenters/ per il ruolo {role!r}\n"
                )
                res.log_lines.append(
                    f"  plug-in {plugin_name}: NON trovato in .turbo-ai/aux-skills/documenters/"
                )
        else:
            index_rel = materialize_documenter_index(plugins, out_dir / DOCUMENTER_INDEX_FILENAME)
            res.extra_manifest_files.append(index_rel)
            res.log_lines.append(
                f"  indice plug-in documenter ({len(plugins)} trovati) -> {index_rel}"
            )

    return res


def resolve_handoff(solution_root: Path, role: str) -> str | None:
    if role != UPDATER_ROLE:
        return None
    return HANDOFF_REL if (Path(solution_root) / HANDOFF_REL).is_file() else None


def resolve_expert_kb(solution_root: Path, role: str, artefacts_root: Path) -> tuple[str | None, str, str, str]:
    """(KB primaria da includere, stato, motivo, righe [TAI-DIAG]); solo per il ruolo expert-system."""
    if role != EXPERT_ROLE:
        return None, "", "", ""
    kb = _load_sibling("expert_kb", "expert_kb.py", artefacts_root)
    status = kb.kb_status(Path(solution_root))
    kb_rel = None if status.state == "missing" else kb.KB_REL
    return kb_rel, status.state, status.reason, kb.diag_text(status)


def drop_secondary_kbs(extra_files: list[str]) -> list[str]:
    """Allo start-session di expert-system passa solo la KB primaria."""
    primary = ".ai-context/EXPERT_KB.md"
    return [f for f in extra_files if f == primary or f.rsplit("/", 1)[-1].lower() != "expert_kb.md"]


def build_manifest_lines(
    skill_names: list[str],
    role: str,
    plan_rel: str | None,
    extra_files: list[str],
    handoff_rel: str | None = None,
    session_extra_files: list[str] | None = None,
    kb_rel: str | None = None,
) -> list[str]:
    lines = [
        "# Files to bundle",
        "",
        ".ai-context/SOLUTION_GOVERNANCE.md",
        ".ai-context/info_start_session/info_git.txt",
        ".ai-context/info_start_session/info_Changelog.md",
        ".ai-context/info_start_session/info_next_task.md",
    ]
    lines += [f".ai-context/info_start_session/{n}" for n in skill_names]
    for sf in (session_extra_files or []):
        if sf not in lines:
            lines.append(sf)
    if role in PLAN_ROLES and plan_rel and plan_rel not in lines:
        lines.append(plan_rel)
    if handoff_rel and handoff_rel not in lines:
        lines.append(handoff_rel)
    if kb_rel and kb_rel not in lines:
        lines.append(kb_rel)
    for ef in extra_files:
        if ef not in lines:
            lines.append(ef)
    return lines


def check_state_main() -> int:
    try:
        artefacts_root = Path(__file__).resolve().parent
        repo_root = discover_working_root(artefacts_root)
        read_channel_role(
            repo_root / ".ai-context" / "tai-state.json", artefacts_root, artefacts_root.parent / "skills"
        )
    except StateError as exc:
        print(f"[STATE] {exc}")
        return STATE_EXIT_CODE
    except Exception as exc:
        print(f"[STATE] errore inatteso: {exc}", file=sys.stderr)
        return 1
    print("OK")
    return 0


def main() -> int:
    TO_LLM_PATH.parent.mkdir(parents=True, exist_ok=True)
    TO_LLM_PATH.write_text("", encoding="utf-8")
    log(f"Executing startup-llm-session v{VERSION}...")

    artefacts_root = Path(__file__).resolve().parent
    utility_root = artefacts_root.parent
    repo_root = discover_working_root(artefacts_root)

    ai_context_dir = repo_root / ".ai-context"
    ai_context_dir.mkdir(exist_ok=True)

    info_start_session_dir = ai_context_dir / "info_start_session"
    info_start_session_dir.mkdir(exist_ok=True)

    try:
        git_log = run(["git", "log", "--oneline", "-5"], cwd=repo_root)
    except RuntimeError as exc:
        git_log = f"{exc}"

    try:
        git_status = run(["git", "status", "-sb"], cwd=repo_root)
    except RuntimeError as exc:
        git_status = f"{exc}"

    info_git = (
        f"# Git status – generated {datetime.now().isoformat(timespec='seconds')}\n\n"
        f"## git log --oneline -5\n{git_log.strip()}\n\n"
        f"## git status -sb\n{git_status.strip()}\n"
    )
    info_git_path = info_start_session_dir / "info_git.txt"
    info_git_path.write_text(info_git, encoding="utf-8")

    child_env = utf8_child_env()

    plan_rel, plan_source = resolve_active_plan(repo_root)
    plan_src = repo_root / plan_rel
    log(f"Piano attivo: {plan_rel} (source={plan_source})")
    if plan_source == "invalid-governance":
        log(f"ATTENZIONE: Active Plan -> File non valido in governance, uso {DEFAULT_PLAN_REL}")
        log_critical_outcome(
            "active-plan", "WARNING", 0, diag="none", detail=f"invalid-governance fallback={DEFAULT_PLAN_REL}"
        )
    else:
        log_critical_outcome(
            "active-plan", "OK", 0, diag="none", detail=f"{plan_rel} ({plan_source})"
        )

    extract_next_task_script = find_script("extract-next-task.py", artefacts_root)
    info_next_task_path = info_start_session_dir / "info_next_task.md"

    state_src = ai_context_dir / "tai-state.json"
    state_line, state_diag_text, state_outcome = inspect_tai_state(state_src, artefacts_root)
    log(state_line)
    if state_outcome:
        log(state_outcome)

    try:
        session_skills = prepare_session_skills(
            state_src, artefacts_root, utility_root / "skills", info_start_session_dir
        )
    except StateError as exc:
        log(f"ERRORE: {exc}\nEseguire switch-skill.cmd per selezionare il canale.")
        log_critical_outcome(
            "prepare-skills", "ERROR", STATE_EXIT_CODE, diag="S01", detail=str(exc)
        )
        return STATE_EXIT_CODE
    except IncludeError as exc:
        log(f"ERRORE: {exc.diag_line()}")
        log_critical_outcome(
            "prepare-skills", "ERROR", 1, diag="S03", detail=exc.message
        )
        return 1
    for line in session_skills.log_lines:
        log(line)
    if session_skills.diag_text:
        log(session_skills.diag_text.rstrip("\n"))
        log_critical_outcome(
            "prepare-skills",
            "WARNING",
            0,
            diag="S02",
            detail=f"channel={session_skills.channel} role={session_skills.role} core-only",
        )
    else:
        log_critical_outcome(
            "prepare-skills",
            "OK",
            0,
            diag="none",
            detail=f"channel={session_skills.channel} role={session_skills.role} skills={len(session_skills.outputs)}",
        )

    kb_rel, kb_diag = None, ""
    try:
        kb_rel, kb_state, kb_reason, kb_diag = resolve_expert_kb(repo_root, session_skills.role, artefacts_root)
    except Exception as exc:
        log(f"ATTENZIONE: controllo KB non eseguito: {exc}")
        log_critical_outcome("expert-kb", "WARNING", 0, diag="none", detail=f"controllo non eseguito: {exc}")
    else:
        if kb_state:
            log(f"Expert KB: {kb_state} ({kb_reason})")
        if kb_diag:
            session_skills.diag_text += kb_diag
            log_critical_outcome(
                "expert-kb", "ERROR" if kb_state == "missing" else "WARNING", 0, diag="K01", detail=kb_reason
            )

    suspended_tid = ""
    current_role_for_gate = ""
    try:
        _ts_gate = _load_sibling("tai_state", "tai-state.py", artefacts_root)
        _st_gate, _st_probs = _ts_gate.load_state(state_src)
        if isinstance(_st_gate, dict):
            suspended_tid = _get_suspended_tid(_st_gate)
            current_role_for_gate = str(_st_gate.get("role") or "").strip()
    except Exception:
        suspended_tid = ""
        current_role_for_gate = ""

    next_task_text = ""
    gate = _startup_task_gate(state_src, plan_src, artefacts_root)
    if gate is not None:
        gate_label, gate_reason, gate_diag = gate
        log(f"Nessuna estrazione: TID: {gate_label} ({gate_reason})")
        if gate_diag:
            gate_code = "N01" if gate_label == "end" else "N02"
            gate_status = "WARNING" if gate_code == "N01" else "ERROR"
            log_critical_outcome("task-gate", gate_status, 0, diag=gate_code, detail=gate_reason)
        header = f"# Next task – generated {datetime.now().isoformat(timespec='seconds')}\n\n"
        body = f"TID: {gate_label}\n\n# Nessun task estratto: {gate_reason}\n"
        if session_skills.role == EXPERT_ROLE:
            body += f"\nRuoli disponibili da expert-system: {EXPERT_AVAILABLE_ROLES}\n"
        diag_block = build_diagnostics_block(gate_diag + state_diag_text + session_skills.diag_text)
        content = header + body
        if diag_block:
            content += "\n" + diag_block
        info_next_task_path.write_text(content, encoding="utf-8")
        next_task_text = body
    elif not plan_src.exists():
        log(f"ATTENZIONE: Piano non trovato: {plan_src}")
        log_critical_outcome("extract-next-task", "ERROR", 1, diag="S06", detail=f"piano mancante: {plan_rel}")
        info_next_task_path.write_text("# Plan not found\n", encoding="utf-8")
    elif not extract_next_task_script or not extract_next_task_script.exists():
        log("ATTENZIONE: extract-next-task.py non trovato")
        log_critical_outcome("extract-next-task", "ERROR", 1, diag="none", detail="tool mancante")
        info_next_task_path.write_text("# extract tool missing\n", encoding="utf-8")
    else:
        result = subprocess.run(
            [
                sys.executable,
                str(extract_next_task_script),
                str(plan_src),
                "--state",
                str(state_src),
            ],
            capture_output=True,
            text=True,
            encoding="utf-8",
            env=child_env,
        )
        if result.stderr.strip():
            log(f"extract-next-task (exit {result.returncode}) stderr:\n{result.stderr.rstrip()}")
        if result.returncode not in (0, 2):
            log(f"Errore extract-next-task: exit {result.returncode}")
            log_critical_outcome(
                "extract-next-task", "ERROR", result.returncode, diag="none", detail="estrazione fallita"
            )
            info_next_task_path.write_text("# Extraction failed\n", encoding="utf-8")
        else:
            next_task_text = result.stdout
            header = f"# Next task – generated {datetime.now().isoformat(timespec='seconds')}\n\n"
            diag_block = build_diagnostics_block(
                result.stderr.rstrip("\n") + "\n" + state_diag_text + session_skills.diag_text
            )
            body = next_task_text.rstrip("\n") + "\n"
            try:
                inherited_body = apply_inherited_block(body, repo_root, plan_src, artefacts_root)
            except Exception as exc:
                log(f"ATTENZIONE: blocco 'Ereditato dai task chiusi' non calcolato: {exc}")
            else:
                if inherited_body != body:
                    log("Ereditato dai task chiusi: blocco inserito in info_next_task.md")
                body = inherited_body
            if session_skills.role == EXPERT_ROLE:
                body += f"\nRuoli disponibili da expert-system: {EXPERT_AVAILABLE_ROLES}\n"
            if diag_block:
                body += "\n" + diag_block
            info_next_task_path.write_text(header + body, encoding="utf-8")
            ext_status = "WARNING" if result.returncode == 2 else "OK"
            detail = f"plan={plan_rel}"
            if current_role_for_gate == "bug-hunter-killer" and suspended_tid:
                detail = f"{detail} role=bug-hunter-killer tid-recover={suspended_tid}"
                log(f"Bug-hunter-killer attivo: tid sospeso (tid-recover) = {suspended_tid}")
                cur_content = info_next_task_path.read_text(encoding="utf-8")
                susp_line = f"TID-RECOVER: {suspended_tid}" + chr(10)
                if susp_line not in cur_content:
                    lines_nt = cur_content.splitlines(keepends=True)
                    insert_idx = 1 if lines_nt and lines_nt[0].startswith("TID:") else 0
                    lines_nt.insert(insert_idx, susp_line)
                    info_next_task_path.write_text("".join(lines_nt), encoding="utf-8")
            if ext_status == "OK":
                log(f"Next task estratto: {info_next_task_path.name} ({detail})")
            log_critical_outcome(
                "extract-next-task", ext_status, result.returncode, diag="none", detail=detail
            )

    # rami senza blocco diagnostico (piano/estrattore mancanti o falliti): K01 va comunque riportato
    if kb_diag:
        current = info_next_task_path.read_text(encoding="utf-8")
        if " K01]" not in current:
            info_next_task_path.write_text(current + "\n" + build_diagnostics_block(kb_diag), encoding="utf-8")

    changelog_path, changelog_source, changelog_raw = resolve_changelog_path(
        repo_root, next_task_text
    )
    info_changelog_path = info_start_session_dir / "info_Changelog.md"

    _CHANGELOG_FORMAT_HINT = (
        "DefaultChangeLogPath (in SOLUTION_GOVERNANCE.md) oppure OverrideChangeLogPath "
        "(nel task attivo) devono essere un path relativo a TurboAiWorkingRoot.\n"
        "  Esempi validi:\n"
        "    Documentation/Changelog.md     (file esplicito)\n"
        "    Documentation/                 (directory -> appende Changelog.md)\n"
        "    Documentation                 (idem, senza trailing slash)\n"
        "  Non usare placeholder tipo <path>."
    )

    if changelog_source == "unset" or changelog_path is None:
        log("ERRORE: nessun changelog configurato.\n" + _CHANGELOG_FORMAT_HINT)
        log_critical_outcome("extract-changelog", "ERROR", 1, diag="none", detail="changelog non configurato")
    else:
        if changelog_source == "invalid-governance":
            log(
                f"ERRORE: DefaultChangeLogPath ha un valore non valido: {changelog_raw!r}\n"
                + _CHANGELOG_FORMAT_HINT
            )
            log_critical_outcome(
                "extract-changelog", "ERROR", 1, diag="none", detail=f"invalid-governance={changelog_raw!r}"
            )
            return 1

        log(
            f"Changelog path: {changelog_path} "
            f"(source={changelog_source}, raw={changelog_raw!r})"
        )

        extract_changelog_script = find_script("extract-latest-changelog.py", artefacts_root)

        if not changelog_path.is_file():
            parent = changelog_path.parent
            hint = ""
            if parent.is_dir():
                present = [p.name for p in parent.iterdir() if p.is_file()]
                hint = f" (directory presente; file trovati: {present or 'nessuno'})"
            elif not parent.exists():
                hint = f" (anche la directory padre non existe: {parent})"
            log(f"ATTENZIONE: Changelog non trovato: {changelog_path}{hint}")
            log_critical_outcome("extract-changelog", "WARNING", 0, diag="none", detail="file non trovato")
            info_changelog_path.write_text("# Changelog not found\n", encoding="utf-8")
        elif not extract_changelog_script or not extract_changelog_script.exists():
            log("ATTENZIONE: extract-latest-changelog.py non trovato")
            log_critical_outcome("extract-changelog", "ERROR", 1, diag="none", detail="tool mancante")
            info_changelog_path.write_text("# extract tool missing\n", encoding="utf-8")
        else:
            result = subprocess.run(
                [sys.executable, str(extract_changelog_script), str(changelog_path)],
                capture_output=True,
                text=True,
                encoding="utf-8",
                env=child_env,
            )
            if result.returncode != 0:
                log(f"Errore extract-latest-changelog: {result.stderr}")
                log_critical_outcome(
                    "extract-changelog", "ERROR", result.returncode, diag="none", detail=result.stderr.strip()
                )
                info_changelog_path.write_text("# Extraction failed\n", encoding="utf-8")
            else:
                header = f"# Latest Changelog section – generated {datetime.now().isoformat(timespec='seconds')}\n\n"
                info_changelog_path.write_text(header + result.stdout, encoding="utf-8")
                log_critical_outcome("extract-changelog", "OK", 0, diag="none", detail=changelog_path.name)

    timestamp = datetime.now().strftime("%Y%m%d-%H%M")
    manifest_name = f"context-request-start-session-{timestamp}.md"
    manifest_path = utility_root / manifest_name

    extra_files = extract_extra_startup_files(next_task_text)
    if session_skills.role == EXPERT_ROLE:
        extra_files = drop_secondary_kbs(extra_files)
    if extra_files:
        log(f"Extra startup files trovati nel task attivo ({len(extra_files)}):")
        for ef in extra_files:
            log(f"  + {ef}")

    plan_for_manifest = None
    if session_skills.role in PLAN_ROLES:
        if plan_src.is_file():
            plan_for_manifest = plan_rel
        else:
            log(f"ATTENZIONE: piano attivo non trovato, non incluso nel bundle: {plan_rel}")

    handoff_for_manifest = resolve_handoff(repo_root, session_skills.role)
    if handoff_for_manifest:
        log(f"Handoff per plan-updater incluso nel bundle: {handoff_for_manifest}")

    manifest_lines = build_manifest_lines(
        session_skills.outputs,
        session_skills.role,
        plan_for_manifest,
        extra_files,
        handoff_for_manifest,
        session_extra_files=session_skills.extra_manifest_files,
        kb_rel=kb_rel,
    )

    manifest_content = "\n".join(manifest_lines) + "\n"
    manifest_path.write_text(manifest_content, encoding="utf-8", newline="\n")

    bundler = find_script("ContextBundler.exe", artefacts_root)
    if not bundler or not bundler.exists():
        log(f"ERRORE: ContextBundler.exe non trovato in {artefacts_root}")
        log_critical_outcome("context-bundler", "ERROR", 1, diag="none", detail="ContextBundler.exe mancante")
        return 1

    to_base64, source = resolve_base64_mode(repo_root)
    cmd = [str(bundler)]
    if to_base64:
        cmd.append("--base64")

    log(f"ContextBundler output mode: base64={to_base64} (source={source})")
    result = subprocess.run(
        cmd,
        cwd=utility_root,
        env=utf8_child_env(),
    )
    if result.returncode != 0:
        log(f"ContextBundler ha restituito exit code {result.returncode}")
        log_critical_outcome(
            "context-bundler", "ERROR", result.returncode, diag="none", detail=f"base64={to_base64}"
        )
        return result.returncode

    log_critical_outcome(
        "context-bundler", "OK", 0, diag="none", detail=f"manifest={manifest_name} base64={to_base64}"
    )
    log("Done.")
    return 0


if __name__ == "__main__":
    if "--check-state" in sys.argv[1:]:
        sys.exit(check_state_main())
    try:
        sys.exit(main())
    except Exception as exc:
        log(f"ERRORE: {exc}")
        log_critical_outcome("startup-session", "ERROR", 1, diag="none", detail=str(exc))
        sys.exit(1)