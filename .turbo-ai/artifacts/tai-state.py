#!/usr/bin/env python3
# Copyright (c) 2026 Stefano Vesco (IK0VCK) - CatSW. All rights reserved.
# Licensed under the MIT License. See LICENSE file in the project root for full license information.
# Version 2.4
"""
Read, validate and update .ai-context/tai-state.json (schema v1).

Schema v1 (keys and order fixed; unknown keys are preserved after the known ones):
    {"channel": "B", "role": "plan-executor", "tid": "2.2", "role-recover": "", "solution-id": "TAI"}

Usage:
    tai-state.py show     [--state PATH]
    tai-state.py validate [--state PATH]
    tai-state.py set      [--state PATH] [--channel X] [--role X] [--tid X]
                          [--role-recover X] [--tid-recover X] [--solution-id X]
    tai-state.py advance  [--state PATH] [--root PATH] [--plan PATH] [--dry-run]
    tai-state.py enter-role ROLE [--recover X] [--state PATH] [--root PATH] [--plan PATH]
    tai-state.py restore  [--state PATH] [--root PATH] [--plan PATH]
    tai-state.py tag      [--tid X] [--state PATH] [--root PATH]
    tai-state.py check-commit --tid X [--ref REF] [--state PATH] [--root PATH]

`advance` (role plan-executor or documenter[:<plug-in>], plan without ERROR and without <next_task>):
tid <- next tid of the active plan, or `end`; prints COMPLETED_TID, NEXT_TID,
COMMIT_TAG (`[<solution-id>-<alias>-<completed tid>]`) and, with `end`, OPTIONS and
TRANSITION: `end` also sets role=prepare-expert-system, role-recover=expert-system and
empties a set `tid-recover`. With role documenter[:<plug-in>] the plug-ins in
`.turbo-ai/aux-skills/documenters/` are listed (DOCUMENTER_PLUGINS).
Active plan and alias are read (read-only) from SOLUTION_GOVERNANCE.md,
`## Active Plan`; solution-id comes from the state. On any refusal the state
is left untouched (exit 2).
If the current task declares `PROPAGATE TO <tid>[, ...]: ...` (TDM 1.5), `advance`
also requires `.ai-context/propagated/<plan-alias>-<tid>.md` with a non-empty
`## TO <dest>` section for every declared destination that exists in the plan and
is still open (S09 otherwise); unknown or already closed destinations only warn
(`[TAI-DIAG] WARNING S10`). `<plan-alias>` is the kebab-case slug of the alias.
`enter-role`: bug-hunter-killer saves the current role in `role-recover`
(unless --recover is given) and the suspended `tid` in `tid-recover` (unless
already set); prepare-expert-system defaults --recover to expert-system.
`restore`: role <- role-recover, role-recover emptied; if `tid-recover` is set,
tid <- tid-recover and tid-recover emptied.
Entering plan-executor (also via restore) with tid end, empty or absent from
the plan is refused (exit 2, options printed). `check-commit` PASS only if the
commit subject starts with the expected tag.

Exit codes: 0 ok; 1 wrong usage; 2 refused or invalid (`[TAI-DIAG] ERROR Sxx: ...`
on stderr, always followed by an ACTION line when a role change is the way out):
S01 state absent/unreadable/invalid, S04 command not allowed in the current state,
S05 solution-id or alias missing, S06 active plan missing/unusable,
S07 git failure, S08 commit subject without the expected tag, S09 PROPAGATE TO values missing.
`set` writes only if the resulting state is valid, atomically (temp file +
replace), UTF-8 without BOM, LF.
"""

from __future__ import annotations

import argparse
import importlib.util
import json
import os
import re
import subprocess
import sys
import tempfile
from pathlib import Path
from typing import Dict, List, Optional, Tuple

_HERE = Path(__file__).resolve().parent
VERSION = "2.4"


def _load_extractor():
    mod = sys.modules.get("extract_next_task")
    if mod is not None:
        return mod
    spec = importlib.util.spec_from_file_location("extract_next_task", _HERE / "extract-next-task.py")
    mod = importlib.util.module_from_spec(spec)
    sys.modules["extract_next_task"] = mod  # required by dataclass + annotations
    spec.loader.exec_module(mod)
    return mod


def _load_propagated():
    mod = sys.modules.get("propagated")
    if mod is not None:
        return mod
    spec = importlib.util.spec_from_file_location("propagated", _HERE / "propagated.py")
    mod = importlib.util.module_from_spec(spec)
    sys.modules["propagated"] = mod  # required by dataclass + annotations
    spec.loader.exec_module(mod)
    return mod


_ent = _load_extractor()
TID_RE = _ent.TID_RE
tid_key = _ent.tid_key

EXTRACTOR = _HERE / "extract-next-task.py"

KEYS = ("channel", "role", "tid", "role-recover", "solution-id")
TID_RECOVER_KEY = "tid-recover"
BASE_ROLES = (
    "plan-executor",
    "plan-definer",
    "plan-updater",
    "prepare-expert-system",
    "expert-system",
    "bug-hunter-killer",
    "documenter",
)
ROLES = BASE_ROLES
PARAMETRIC_ROLES = ("documenter",)
END_TID = "end"
EXECUTOR_ROLE = "plan-executor"
DOCUMENTER_ROLE = "documenter"
ADVANCE_ROLES = (EXECUTOR_ROLE, DOCUMENTER_ROLE)
NO_TASK_ROLES = ("plan-updater", "plan-definer", "prepare-expert-system", "bug-hunter-killer")
NO_TASK_OPTIONS = " | ".join(NO_TASK_ROLES)
_SOLUTION_ID_RE = re.compile(r"^[A-Za-z0-9]*$")
_ALIAS_RE = re.compile(r"^[A-Za-z0-9_.-]+$")
_PLUGIN_NAME_RE = re.compile(r"^[A-Za-z0-9_-]+$")
_DIAG_CODE_RE = re.compile(r"^\[TAI-DIAG\] (ERROR|WARNING) (\w+)", re.MULTILINE)
LEGACY_CODES = ("W01", "W02", "W03")


def split_role_plugin(role_value: str) -> Tuple[str, Optional[str], Optional[str]]:
    """Parse `<role>` or `<role>:<plugin>` into `(base_role, plugin_name, error_msg)` ."""
    if not isinstance(role_value, str) or not role_value.strip():
        return "", None, "ruolo vuoto"
    if ":" not in role_value:
        return role_value, None, None
    base, sep, plugin = role_value.partition(":")
    if not sep or not plugin:
        return base, None, f"sintassi ruolo parametrico non valida: {role_value!r} (atteso <ruolo>:<plug-in>)"
    if ":" in plugin:
        return base, None, f"sintassi ruolo parametrico non valida: {role_value!r} (atteso un solo ':')"
    if base not in PARAMETRIC_ROLES:
        return base, None, f"il ruolo {base!r} non supporta il parametro :<plug-in>"
    if not _PLUGIN_NAME_RE.match(plugin):
        return base, None, f"nome plug-in non valido in {role_value!r}"
    return base, plugin, None


def role_validation_error(field_name: str, value: str, allow_empty: bool = False) -> Optional[str]:
    if not value:
        if allow_empty:
            return None
        return f"'{field_name}' non puo' essere vuoto"
    base, _plugin, err = split_role_plugin(value)
    if err:
        return f"'{field_name}' non valido: {err}"
    if base not in BASE_ROLES:
        allowed = ", ".join(BASE_ROLES)
        return f"'{field_name}' non valido: {value!r} (ammessi: {allowed})"
    return None


def base_role_of(role_value: str) -> str:
    base, _plugin, err = split_role_plugin(role_value or "")
    return "" if err else base


def is_advance_role(role_value: str) -> bool:
    return base_role_of(role_value) in ADVANCE_ROLES


def format_outcome(
    cmd: str,
    status: str,
    exit_code: int,
    diag: str = "none",
    detail: str = "",
) -> str:
    """Formatta in modo deterministico l'esito di un'operazione su tai-state."""
    norm_status = status.strip().upper()
    norm_diag = diag.strip() if diag and diag.strip() else "none"
    line = (
        f"[TAI-OUTCOME] op={cmd} status={norm_status} "
        f"exit_code={exit_code} diag={norm_diag}"
    )
    if detail and detail.strip():
        return f"{line} detail={detail.strip()}"
    return line


def _extract_diag_from_lines(lines: List[str]) -> str:
    for ln in lines:
        m = _DIAG_CODE_RE.match(ln.strip())
        if m:
            return m.group(2)
    return "none"


def discover_working_root(start: Path) -> Path:
    for candidate in (start, *start.parents):
        if (candidate / ".turbo-ai").is_dir() and (candidate / ".ai-context").is_dir():
            return candidate
    raise RuntimeError(
        f"TurboAiWorkingRoot non trovato: nessun antenato di {start} contiene "
        "sia .turbo-ai che .ai-context."
    )


def default_state_path() -> Path:
    return discover_working_root(_HERE) / ".ai-context" / "tai-state.json"


def validate(data: object) -> List[str]:
    """Return the list of schema problems (empty = valid)."""
    if not isinstance(data, dict):
        return ["la radice non è un oggetto JSON"]
    problems: List[str] = []
    for key in KEYS:
        if key not in data:
            problems.append(f"chiave mancante: {key!r}")
            continue
        v = data[key]
        if not isinstance(v, str):
            problems.append(f"{key!r} deve essere una stringa (trovato {type(v).__name__})")
            continue
        if key == "channel":
            if not v.strip():
                problems.append("'channel' non può essere vuoto")
        elif key == "role":
            err = role_validation_error("role", v, allow_empty=False)
            if err:
                problems.append(err)
        elif key == "tid":
            if v and v != END_TID and not TID_RE.match(v):
                problems.append(f"'tid' non valido: {v!r} (atteso tid, 'end' o vuoto)")
        elif key == "role-recover":
            err = role_validation_error("role-recover", v, allow_empty=True)
            if err:
                problems.append(err)
        elif key == "solution-id":
            if not _SOLUTION_ID_RE.match(v):
                problems.append(f"'solution-id' non valido: {v!r} (solo alfanumerico, vuoto ammesso)")
    if TID_RECOVER_KEY in data:
        tr = data[TID_RECOVER_KEY]
        if not isinstance(tr, str):
            problems.append(f"{TID_RECOVER_KEY!r} deve essere una stringa (trovato {type(tr).__name__})")
        elif tr and (tr == END_TID or not TID_RE.match(tr)):
            problems.append(f"'{TID_RECOVER_KEY}' non valido: {tr!r} (atteso tid o vuoto)")
    return problems


def load_state(path: Path) -> Tuple[Optional[dict], List[str]]:
    """Return (data, problems). data is None when the file is absent or unreadable
    (problems then holds the reason); otherwise problems are schema problems."""
    path = Path(path)
    if not path.is_file():
        return None, [f"file assente: {path}"]
    try:
        data = json.loads(path.read_text(encoding="utf-8-sig"))
    except (OSError, ValueError) as e:  # UnicodeDecodeError is a ValueError
        return None, [f"{path}: non leggibile o JSON invalido: {e}"]
    if not isinstance(data, dict):
        return None, [f"{path}: la radice non è un oggetto JSON"]
    return data, validate(data)


def canonical(data: Dict[str, object]) -> Dict[str, object]:
    """Known keys in schema order, then unknown keys in their original order."""
    out: Dict[str, object] = {k: data[k] for k in KEYS if k in data}
    for k, v in data.items():
        if k not in out:
            out[k] = v
    return out


def serialize(data: Dict[str, object]) -> str:
    return json.dumps(canonical(data), ensure_ascii=False) + "\n"


def write_state(path: Path, data: Dict[str, object]) -> None:
    """Atomic write: temp file in the same directory, then os.replace."""
    path = Path(path)
    fd, tmp = tempfile.mkstemp(prefix=path.name + ".", suffix=".tmp", dir=str(path.parent))
    try:
        with os.fdopen(fd, "w", encoding="utf-8", newline="\n") as f:
            f.write(serialize(data))
        os.replace(tmp, path)
    except BaseException:
        try:
            os.unlink(tmp)
        except OSError:
            pass
        raise


def apply_set(data: Optional[dict], changes: Dict[str, str]) -> Dict[str, object]:
    """Copy of data with only the requested keys changed."""
    new = dict(data) if data else {}
    new.update(changes)
    return new


def diag_lines(problems: List[str]) -> List[str]:
    return [f"[TAI-DIAG] ERROR S01: {p}" for p in problems]


def summary(data: dict) -> str:
    return f"channel={data.get('channel')} role={data.get('role')} tid={data.get('tid')}"


class Refused(Exception):
    """Command refused: state untouched. Carries the [TAI-DIAG] lines for stderr."""

    def __init__(self, code: str, message: str, action: Optional[str] = None, extra: Optional[List[str]] = None):
        super().__init__(message)
        self.code = code
        self.lines: List[str] = list(extra or [])
        self.lines.append(f"[TAI-DIAG] ERROR {code}: {message}")
        if action:
            self.lines.append(f"[TAI-DIAG] ACTION: {action}")


def _load_startup():
    """startup-llm-session.py, loaded lazily: single source for active plan resolution (T2.4)."""
    mod = sys.modules.get("startup_llm_session")
    if mod is None or not hasattr(mod, "read_active_plan_field"):
        spec = importlib.util.spec_from_file_location("startup_llm_session", _HERE / "startup-llm-session.py")
        mod = importlib.util.module_from_spec(spec)
        sys.modules["startup_llm_session"] = mod
        spec.loader.exec_module(mod)
    return mod


def _utf8_env() -> Dict[str, str]:
    return dict(os.environ, PYTHONUTF8="1", PYTHONIOENCODING="utf-8")


def resolve_paths(root_arg: Optional[str], state_arg: Optional[str]) -> Tuple[Path, Path]:
    try:
        root = Path(root_arg).resolve() if root_arg else discover_working_root(_HERE)
    except RuntimeError as e:
        raise Refused("S06", str(e))
    state = Path(state_arg) if state_arg else root / ".ai-context" / "tai-state.json"
    return root, state


def load_valid_state(path: Path) -> dict:
    data, problems = load_state(path)
    if data is None or problems:
        raise Refused("S01", "; ".join(problems))
    return data


def active_plan(root: Path, plan_arg: Optional[str]) -> Path:
    if plan_arg:
        plan = Path(plan_arg)
    else:
        rel, _source = _load_startup().resolve_active_plan(root)
        plan = root / rel
    if not plan.is_file():
        raise Refused("S06", f"piano attivo non trovato: {plan}", "enter-role plan-definer oppure correggere Active Plan in governance")
    return plan


def tag_sources(data: dict, root: Path) -> Tuple[str, str]:
    solution_id = data.get("solution-id", "")
    if not solution_id:
        raise Refused("S05", "solution-id assente nello stato", "tai-state.py set --solution-id TAI")
    alias = _load_startup().read_active_plan_field(root, "Alias")
    if not alias or not _ALIAS_RE.match(alias):
        raise Refused("S05", "alias del piano assente (o non valido) in SOLUTION_GOVERNANCE.md, sezione Active Plan",
                      "aggiungere la riga `- Alias: <nome>` sotto `## Active Plan` (a mano: la governance non si modifica con questo tool)")
    return solution_id, alias


def commit_tag(solution_id: str, alias: str, tid: str) -> str:
    return f"[{solution_id}-{alias}-{tid}]"


def run_extractor(plan: Path, *args: str) -> Tuple[int, str, str]:
    r = subprocess.run([sys.executable, str(EXTRACTOR), str(plan), *args],
                       capture_output=True, text=True, encoding="utf-8", env=_utf8_env())
    return r.returncode, r.stdout, r.stderr


def plan_tids(plan: Path) -> List[str]:
    rc, out, _err = run_extractor(plan, "--list")
    if rc not in (0, 2):
        raise Refused("S06", f"estrazione dei tid dal piano fallita (exit {rc}): {plan}")
    return [ln.strip() for ln in out.splitlines() if ln.strip()]


def next_tid_after(plan: Path, tid: str) -> str:
    """Next tid in document order, or END_TID. Refuses on plan ERROR, legacy <next_task>, unknown tid."""
    rc, out, err = run_extractor(plan, "--next-after", tid)
    if rc not in (0, 2):
        raise Refused("S06", f"extract-next-task.py --next-after fallito (exit {rc}): {err.strip()}")
    diags = _DIAG_CODE_RE.findall(err)
    forwarded = [ln for ln in err.splitlines() if ln.startswith("[TAI-DIAG]")]
    if any(sev == "ERROR" for sev, _ in diags):
        raise Refused("S06", "piano con errori: avanzamento rifiutato, stato intatto",
                      "enter-role plan-updater e correggere il piano", forwarded)
    if any(code in LEGACY_CODES for _, code in diags):
        raise Refused("S06", "piano legacy (<next_task>): avanzamento rifiutato, stato intatto",
                      "enter-role plan-updater per convertire il piano ai tag <task>", forwarded)
    lines = [ln.strip() for ln in out.splitlines() if ln.strip()]
    if not lines:
        raise Refused("S06", "extract-next-task.py --next-after senza output")
    return END_TID if lines[0] == "(none)" else lines[0]


def check_propagation(root: Path, plan: Path, alias: str, tid: str) -> List[str]:
    """Guard for `PROPAGATE TO` of the task `tid`: Refused S09 when the propagated file or a
    required destination section is missing. Returns warning lines (unknown or closed destinations)."""
    prop = _load_propagated()
    rc, out, err = run_extractor(plan, "--tid", tid)
    if rc not in (0, 2):
        raise Refused("S06", f"extract-next-task.py --tid fallito (exit {rc}): {err.strip()}")
    task_text = out.split("\n", 1)[1] if out.startswith("TID:") else out
    declared = prop.declared_destinations(task_text)
    if not declared:
        return []
    known = set(plan_tids(plan))
    cur = tid_key(tid)
    warnings: List[str] = []
    required: List[str] = []
    for dest in declared:
        if dest not in known:
            warnings.append(f"[TAI-DIAG] WARNING S10: PROPAGATE TO {dest}: destinazione assente dal piano, nessun valore richiesto")
        elif tid_key(dest) <= cur:
            warnings.append(f"[TAI-DIAG] WARNING S10: PROPAGATE TO {dest}: destinazione gia' chiusa, nessun valore richiesto")
        else:
            required.append(dest)
    rel = f".ai-context/propagated/{prop.propagated_filename(prop.slugify_alias(alias), tid)}"
    missing = [d for d in prop.missing_destinations(task_text, root / rel) if d in required]
    if missing:
        listed = ", ".join(missing)
        raise Refused(
            "S09",
            f"PROPAGATE TO senza valori in {rel}: sezione mancante o vuota per {listed}",
            f"scrivere {rel} (prima riga `tid: {tid}`; per ogni destinazione mancante `## TO <tid>` seguita da righe `- <valore>`), "
            "includerlo nello ZIP di chiusura e rieseguire advance",
            warnings,
        )
    return warnings


def advance(state_path: Path, root: Path, plan_arg: Optional[str], dry_run: bool) -> List[str]:
    data = load_valid_state(state_path)
    role_val = data["role"]
    if not is_advance_role(role_val):
        raise Refused(
            "S04",
            f"advance richiede role {EXECUTOR_ROLE} oppure {DOCUMENTER_ROLE}[:<plug-in>] (stato: {role_val})",
        )
    tid = data["tid"]
    if not tid or tid == END_TID:
        state_tid = tid or "vuoto"
        raise Refused("S04", f"advance richiede un tid da completare (stato: {state_tid})",
                      f"cambiare ruolo: tai-state.py enter-role <{NO_TASK_OPTIONS}>")
    solution_id, alias = tag_sources(data, root)
    plan = active_plan(root, plan_arg)
    nxt = next_tid_after(plan, tid)
    tag = commit_tag(solution_id, alias, tid)
    warnings = check_propagation(root, plan, alias, tid)
    out = [f"COMPLETED_TID: {tid}", f"NEXT_TID: {nxt}", f"COMMIT_TAG: {tag}"]
    if nxt == END_TID:
        out.append(f"OPTIONS: {NO_TASK_OPTIONS}")
    changes: Dict[str, str] = {"tid": nxt}
    if nxt == END_TID:
        changes.update({"role": "prepare-expert-system", "role-recover": "expert-system"})
        if data.get(TID_RECOVER_KEY):
            changes[TID_RECOVER_KEY] = ""
        out.append("TRANSITION: role=prepare-expert-system role-recover=expert-system")
    if base_role_of(role_val) == DOCUMENTER_ROLE:
        plugins = _load_startup().discover_documenter_plugins(root / ".turbo-ai")
        names = " | ".join(f"documenter:{p['name']}" for p in plugins) or "none"
        out.append(f"DOCUMENTER_PLUGINS: {names}")
    out.extend(warnings)
    if dry_run:
        out.append("DRY-RUN: stato non modificato")
    else:
        write_state(state_path, apply_set(data, changes))
    return out


def guard_executor(data: dict, root: Path, plan_arg: Optional[str]) -> None:
    """Entering plan-executor needs a tid that exists in the active plan."""
    tid = data.get("tid", "")
    options = f"cambiare ruolo: tai-state.py enter-role <{NO_TASK_OPTIONS}>"
    if not tid:
        raise Refused("S04", "plan-executor senza tid (vuoto): stato intatto", options)
    if tid == END_TID:
        raise Refused("S04", "plan-executor con tid end: il piano non ha altri task, stato intatto", options)
    if tid not in plan_tids(active_plan(root, plan_arg)):
        raise Refused("S04", f"tid {tid!r} non presente nel piano: stato intatto", options)


def enter_role(state_path: Path, root: Path, plan_arg: Optional[str], role: str, recover: Optional[str]) -> dict:
    data = load_valid_state(state_path)
    changes: Dict[str, str] = {"role": role}
    if recover is not None:
        changes["role-recover"] = recover
    elif role == "bug-hunter-killer" and data["role"] != role:
        changes["role-recover"] = data["role"]
    elif role == "prepare-expert-system":
        changes["role-recover"] = "expert-system"

    if role == "bug-hunter-killer":
        existing_tid_recover = str(data.get(TID_RECOVER_KEY) or "")
        current_tid = str(data.get("tid") or "")
        if not existing_tid_recover and current_tid and current_tid != END_TID:
            changes[TID_RECOVER_KEY] = current_tid
        elif TID_RECOVER_KEY not in data:
            changes[TID_RECOVER_KEY] = ""

    new = apply_set(data, changes)
    problems = validate(new)
    if problems:
        raise Refused("S01", "; ".join(problems))
    if base_role_of(role) == EXECUTOR_ROLE:
        guard_executor(new, root, plan_arg)
    write_state(state_path, new)
    return new


def restore(state_path: Path, root: Path, plan_arg: Optional[str]) -> dict:
    data = load_valid_state(state_path)
    target = data["role-recover"]
    if not target:
        raise Refused("S04", "role-recover vuoto: niente da recuperare, stato intatto")
    suspended_tid = str(data.get(TID_RECOVER_KEY) or "")
    changes: Dict[str, str] = {"role": target, "role-recover": ""}
    if suspended_tid:
        changes["tid"] = suspended_tid
        changes[TID_RECOVER_KEY] = ""
    elif TID_RECOVER_KEY in data:
        changes[TID_RECOVER_KEY] = ""
    new = apply_set(data, changes)
    problems = validate(new)
    if problems:
        raise Refused("S01", "; ".join(problems))
    if base_role_of(target) == EXECUTOR_ROLE:
        guard_executor(new, root, plan_arg)
    write_state(state_path, new)
    return new


def resolve_tag_tid(data: dict, tid_arg: Optional[str]) -> str:
    tid = tid_arg if tid_arg is not None else data.get("tid", "")
    if not tid or tid == END_TID or not TID_RE.match(tid):
        tid_label = tid or "vuoto"
        raise Refused("S04", f"tid non utilizzabile per il tag: {tid_label!r} (usare --tid X)")
    return tid


def check_commit(state_path: Path, root: Path, tid: str, ref: str) -> str:
    data = load_valid_state(state_path)
    tid = resolve_tag_tid(data, tid)
    solution_id, alias = tag_sources(data, root)
    expected = commit_tag(solution_id, alias, tid)
    if ref.startswith("-"):
        raise Refused("S07", f"ref non valido: {ref!r}")
    r = subprocess.run(["git", "-C", str(root), "log", "-1", "--format=%s", ref],
                       capture_output=True, text=True, encoding="utf-8", env=_utf8_env())
    if r.returncode != 0:
        raise Refused("S07", f"git log fallito per {ref!r}: {r.stderr.strip()}")
    subject = r.stdout.strip()
    if not subject.startswith(expected):
        raise Refused("S08", f"CHECK-COMMIT: FAIL: oggetto {subject!r} non inizia con {expected}")
    return f"CHECK-COMMIT: PASS tag={expected} ref={ref}"


class _Parser(argparse.ArgumentParser):
    def error(self, message):  # exit 1 (2 means validation failed)
        self.print_usage(sys.stderr)
        print(f"{self.prog}: error: {message}", file=sys.stderr)
        sys.exit(1)


def build_parser() -> argparse.ArgumentParser:
    p = _Parser(prog="tai-state.py", description="Read, validate and update tai-state.json.")
    sub = p.add_subparsers(dest="cmd", required=True, parser_class=_Parser)
    for name, helptext in (("show", "print the state"), ("validate", "validate the schema")):
        s = sub.add_parser(name, help=helptext)
        s.add_argument("--state", help="path to tai-state.json (default: <root>/.ai-context/tai-state.json)")
    s = sub.add_parser("set", help="change the given keys, leaving the others untouched")
    s.add_argument("--state", help="path to tai-state.json")
    s.add_argument("--channel")
    s.add_argument("--role")
    s.add_argument("--tid")
    s.add_argument("--role-recover", dest="role_recover")
    s.add_argument("--tid-recover", dest="tid_recover")
    s.add_argument("--solution-id", dest="solution_id")

    def common(sp, plan=False):
        sp.add_argument("--state", help="path to tai-state.json (default: <root>/.ai-context/tai-state.json)")
        sp.add_argument("--root", help="TurboAiWorkingRoot (default: discovered from this script)")
        if plan:
            sp.add_argument("--plan", help="plan file (default: Active Plan of SOLUTION_GOVERNANCE.md)")

    s = sub.add_parser("advance", help="move tid to the next task of the plan (or end)")
    common(s, plan=True)
    s.add_argument("--dry-run", action="store_true", help="print the result, do not write the state")
    s = sub.add_parser("enter-role", help="switch role, saving role-recover where needed")
    s.add_argument("role")
    s.add_argument("--recover", help="role to restore later (written to role-recover)")
    common(s, plan=True)
    s = sub.add_parser("restore", help="role <- role-recover, role-recover emptied")
    common(s, plan=True)
    s = sub.add_parser("tag", help="print the commit tag [<solution-id>-<alias>-<tid>]")
    s.add_argument("--tid", help="tid of the task (default: tid in the state)")
    common(s)
    s = sub.add_parser("check-commit", help="PASS if the commit subject starts with the expected tag")
    s.add_argument("--tid", required=True)
    s.add_argument("--ref", default="HEAD")
    common(s)
    return p


def _fail(problems: List[str], cmd: str = "state") -> int:
    lines = diag_lines(problems)
    for line in lines:
        print(line, file=sys.stderr)
    print(format_outcome(cmd, "INVALID", 2, diag="S01", detail="; ".join(problems)), file=sys.stderr)
    return 2


def _run_refusable(fn, cmd: str) -> int:
    try:
        lines = fn()
    except Refused as e:
        for line in e.lines:
            print(line, file=sys.stderr)
        diag = _extract_diag_from_lines(e.lines) or e.code
        print(format_outcome(cmd, "REFUSED", 2, diag=diag, detail=str(e)), file=sys.stderr)
        return 2
    for line in lines:
        print(line)
    return 0


def _flow_main(args) -> int:
    def go() -> List[str]:
        root, state = resolve_paths(args.root, args.state)
        if args.cmd == "advance":
            return advance(state, root, args.plan, args.dry_run)
        if args.cmd == "enter-role":
            new = enter_role(state, root, args.plan, args.role, args.recover)
            tid_rec = new.get(TID_RECOVER_KEY, "")
            detail = f"{summary(new)} role-recover={new.get('role-recover')} tid-recover={tid_rec}"
            return [f"OK: {detail}"]
        if args.cmd == "restore":
            new = restore(state, root, args.plan)
            tid_rec = new.get(TID_RECOVER_KEY, "")
            detail = f"{summary(new)} role-recover={new.get('role-recover')} tid-recover={tid_rec}"
            return [f"OK: {detail}"]
        if args.cmd == "tag":
            data = load_valid_state(state)
            solution_id, alias = tag_sources(data, root)
            tid = resolve_tag_tid(data, args.tid)
            tag = commit_tag(solution_id, alias, tid)
            return [tag]
        msg = check_commit(state, root, args.tid, args.ref)
        return [msg]

    return _run_refusable(go, args.cmd)


def main(argv=None) -> int:
    args = build_parser().parse_args(argv)
    if args.cmd in ("advance", "enter-role", "restore", "tag", "check-commit"):
        return _flow_main(args)
    path = Path(args.state) if args.state else default_state_path()

    if args.cmd == "show":
        data, problems = load_state(path)
        if data is None:
            return _fail(problems, "show")
        print(json.dumps(canonical(data), ensure_ascii=False))
        return 0

    if args.cmd == "validate":
        data, problems = load_state(path)
        if data is None or problems:
            return _fail(problems, "validate")
        detail = summary(data)
        print(f"OK: {detail}")
        return 0

    changes = {
        k.replace("_", "-"): v
        for k, v in (
            ("channel", args.channel),
            ("role", args.role),
            ("tid", args.tid),
            ("role_recover", args.role_recover),
            ("tid_recover", args.tid_recover),
            ("solution_id", args.solution_id),
        )
        if v is not None
    }
    if not changes:
        build_parser().error("set richiede almeno una opzione tra --channel --role --tid --role-recover --tid-recover --solution-id")

    data, problems = load_state(path)
    if data is None:
        if path.is_file():  # exists but unreadable: never overwrite it blindly
            return _fail(problems, "set")
        data = {}
    if not path.parent.is_dir():
        return _fail([f"cartella inesistente: {path.parent}"], "set")

    new = apply_set(data, changes)
    new_problems = validate(new)
    if new_problems:
        return _fail(new_problems, "set")
    write_state(path, new)
    detail = summary(new)
    print(f"OK: {detail}")
    return 0


def _setup_streams() -> None:
    for s in (sys.stdout, sys.stderr):
        if hasattr(s, "reconfigure"):
            s.reconfigure(encoding="utf-8")


if __name__ == "__main__":
    _setup_streams()
    sys.exit(main())
