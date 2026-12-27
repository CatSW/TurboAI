#!/usr/bin/env python3
# Copyright (c) 2026 Stefano Vesco (IK0VCK) - CatSW. All rights reserved.
# Licensed under the MIT License. See LICENSE file in the project root for full license information.
# Version 1.4
"""
Validate and apply a plan change, then print the tai-state command to run next.

Usage:
    plan-apply.py (--edits FILE | --candidate FILE) [--plan PATH] [--init]
                  [--tid X] [--no-restore] [--allow-completed-changes] [--dry-run]

All paths are relative to TurboAiWorkingRoot. --plan defaults to the governance
Active Plan. --edits: JSON list of {"old", "new"} applied in order, each `old` must
occur exactly once at that point (an empty list only validates). --candidate: the
complete new plan. --init: the plan does not exist yet (plan-definer).

Order: build candidate -> extract-next-task diagnostics (0 errors) -> completed-task
guard -> backup + atomic write -> remove candidate/edits file and the handoff ->
print the `.\tais set`, `git add` and `git commit` commands. Any failure before the write leaves everything
untouched. Output goes to stdout and to Downloads/ToLlm.txt (override: env
TURBOAI_TOLLM_PATH).

State command: a suspended task (`tid-recover`, set when bug-hunter-killer was entered)
is never carried over: the printed command clears it, because the plan change ends the
suspension. With role-recover bug-hunter-killer the diagnosis resumes instead: the command
keeps bug-hunter-killer, sets role-recover plan-executor and moves both `tid` and
`tid-recover` to the next task (`end`: tid-recover stays empty).

Exit codes: 0 ok; 1 usage or environment error; 2 validation failed (nothing written).
"""

from __future__ import annotations

import argparse
import importlib.util
import json
import os
import re
import sys
import tempfile
from pathlib import Path
from typing import Dict, List, Optional

_HERE = Path(__file__).resolve().parent

HANDOFF_REL = ".ai-context/temp/for-plan-updater.md"
BACKUP_REL = ".ai-context/temp/plan-prev.md"
TEMP_DIR_REL = ".ai-context/temp"
DEFAULT_PLAN_REL = ".ai-context/Piano-Multi-Task.md"
DEFAULT_ROLE = "plan-executor"
FINAL_ROLE = "prepare-expert-system"
END_TID = "end"
SUSPENDER_ROLE = "bug-hunter-killer"

TO_LLM_PATH = Path(os.environ.get("TURBOAI_TOLLM_PATH") or (Path.home() / "Downloads" / "ToLlm.txt"))


class ApplyError(Exception):
    def __init__(self, message: str, code: int = 2):
        super().__init__(message)
        self.message = message
        self.code = code


def log(msg: str = "") -> None:
    print(msg)
    with TO_LLM_PATH.open("a", encoding="utf-8", newline="\n") as f:
        f.write(msg + "\n")


def _load_sibling(mod_name: str, file_name: str):
    mod = sys.modules.get(mod_name)
    if mod is not None:
        return mod
    path = _HERE / file_name
    if not path.is_file():
        raise ApplyError(f"{file_name} non trovato in {_HERE}", 1)
    spec = importlib.util.spec_from_file_location(mod_name, path)
    mod = importlib.util.module_from_spec(spec)
    sys.modules[mod_name] = mod  # required by dataclass + annotations
    spec.loader.exec_module(mod)
    return mod


def discover_working_root(start: Path) -> Path:
    for candidate in (start, *start.parents):
        if (candidate / ".turbo-ai").is_dir() and (candidate / ".ai-context").is_dir():
            return candidate
    raise ApplyError(
        f"TurboAiWorkingRoot non trovato: nessun antenato di {start} contiene "
        "sia .turbo-ai che .ai-context.",
        1,
    )


def resolve_rel(root: Path, rel: str, what: str) -> Path:
    rel = rel.strip().replace("\\", "/")
    parts = rel.split("/")
    if not rel or rel.startswith("/") or re.match(r"^[A-Za-z]:", rel) or ".." in parts:
        raise ApplyError(f"{what}: path non valido (atteso relativo a TurboAiWorkingRoot): {rel!r}", 1)
    return root / rel


def read_text_nl(path: Path):
    """(text with \\n, newline style of the file)."""
    raw = path.read_bytes()
    nl = "\r\n" if b"\r\n" in raw else "\n"
    return raw.decode("utf-8-sig").replace("\r\n", "\n").replace("\r", "\n"), nl


def write_atomic(path: Path, text: str, nl: str) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    fd, tmp = tempfile.mkstemp(prefix=path.name + ".", suffix=".tmp", dir=str(path.parent))
    try:
        with os.fdopen(fd, "wb") as f:
            f.write(text.replace("\n", nl).encode("utf-8"))
        os.replace(tmp, path)
    except BaseException:
        try:
            os.unlink(tmp)
        except OSError:
            pass
        raise


def apply_edits(text: str, edits: object) -> str:
    if not isinstance(edits, list):
        raise ApplyError("edits: atteso un array JSON di {old, new}")
    for i, e in enumerate(edits, 1):
        if not (isinstance(e, dict) and isinstance(e.get("old"), str) and isinstance(e.get("new"), str)):
            raise ApplyError(f"edit {i}: attesi i campi stringa 'old' e 'new'")
        old = e["old"].replace("\r\n", "\n")
        new = e["new"].replace("\r\n", "\n")
        if not old:
            raise ApplyError(f"edit {i}: 'old' vuoto")
        n = text.count(old)
        if n != 1:
            preview = old.strip().splitlines()[0][:70] if old.strip() else repr(old[:70])
            raise ApplyError(f"edit {i}: 'old' compare {n} volte (atteso 1): {preview!r}")
        text = text.replace(old, new, 1)
    return text


def diag_lines(diags) -> List[str]:
    out = []
    for d in diags:
        loc = f" (riga {d.line})" if d.line else ""
        out.append(f"[TAI-DIAG] {d.severity} {d.code}{loc}: {d.message}")
    return out


def task_bodies(model) -> Dict[str, str]:
    bodies: Dict[str, str] = {}
    for b in model.blocks:
        if b.kind == "task" and b.tid and not b.bad and b.close_line:
            bodies.setdefault(b.tid, "\n".join(model.lines[b.open_line:b.close_line - 1]))
    return bodies


def task_tids(model) -> List[str]:
    return [b.tid for b in model.blocks if b.kind == "task" and b.tid and not b.bad]


def completed_problems(ent, old_model, new_model, current: str, inclusive: bool) -> List[str]:
    if not ent.TID_RE.match(current or ""):
        return []
    ck = ent.tid_key(current)
    old_b, new_b = task_bodies(old_model), task_bodies(new_model)
    problems = []
    for tid, body in old_b.items():
        k = ent.tid_key(tid)
        if k < ck or (inclusive and k == ck):
            if tid not in new_b:
                problems.append(f"task {tid} rimosso")
            elif new_b[tid] != body:
                problems.append(f"task {tid} modificato")
    return problems


_EMPTY_DONE_RE = re.compile(
    r"^(none|nessuno|nessuna|nothing|no|n/a|null|vuoto|-+|—+)$",
    re.IGNORECASE,
)


def read_handoff(root: Path):
    """(path or None, tid declared on its `tid:` line or None)."""
    p = root / HANDOFF_REL
    if not p.is_file():
        return None, None
    m = re.search(r"^tid:\s*(\S+)\s*$", p.read_text(encoding="utf-8-sig"), re.M)
    return p, (m.group(1) if m else None)


def handoff_completed_work(path: Path) -> bool:
    """Return True if the handoff declares non-empty completed work under `## Done`."""
    text = path.read_text(encoding="utf-8-sig").replace("\r\n", "\n").replace("\r", "\n")
    in_done = False
    collected: List[str] = []
    for line in text.splitlines():
        if not in_done:
            m = re.match(r"^\s*#{1,6}\s+Done\b(.*)$", line, re.IGNORECASE)
            if m:
                in_done = True
                rest = m.group(1).strip()
                if rest.startswith(":"):
                    val = rest[1:].strip()
                    if val:
                        collected.append(val)
        else:
            if re.match(r"^\s*#{1,6}\s+\S", line):
                break
            collected.append(line)
    if not in_done:
        return False
    for raw in collected:
        cleaned = re.sub(r"^\s*[-*+]\s*", "", raw).strip(" `'\".\t")
        if cleaned and not _EMPTY_DONE_RE.match(cleaned):
            return True
    return False


def first_tid_after(ent, tids: List[str], current: str) -> Optional[str]:
    ck = ent.tid_key(current)
    return next((t for t in tids if ent.tid_key(t) > ck), None)


def format_git_path(rel: str) -> str:
    return f'"{rel}"' if any(ch.isspace() for ch in rel) else rel


def build_commit_tag(ts, ent, state: dict, root: Path, tag_tid: str) -> str:
    solution_id = str(state.get("solution-id") or "").strip()
    alias: Optional[str] = None
    try:
        startup = _load_sibling("startup_llm_session", "startup-llm-session.py")
        candidate = startup.read_active_plan_field(root, "Alias")
        if candidate and ts._ALIAS_RE.match(candidate):
            alias = candidate
    except ApplyError:
        alias = None
    tid_valid = bool(tag_tid and tag_tid != END_TID and ent.TID_RE.match(tag_tid))
    if solution_id and alias and tid_valid:
        return ts.commit_tag(solution_id, alias, tag_tid)
    sid_part = solution_id or "<solution-id>"
    alias_part = alias or "<alias>"
    tid_part = tag_tid if tid_valid else "<tid>"
    return f"[{sid_part}-{alias_part}-{tid_part}]"


def under_temp(root: Path, path: Path) -> bool:
    try:
        path.resolve().relative_to((root / TEMP_DIR_REL).resolve())
        return True
    except ValueError:
        return False


def state_command(ts, role: str, tid: str, tid_recover: str) -> str:
    """The `tais set` command that leaves plan-updater.

    A suspended task (`tid-recover`) is never carried over to the new state. Returning to
    bug-hunter-killer keeps the suspension, moved to the new tid (empty for `end`).
    """
    if ts.base_role_of(role) == SUSPENDER_ROLE:
        suspended = "" if tid == END_TID else tid
        return (f".\\tais set --role {SUSPENDER_ROLE} --role-recover {DEFAULT_ROLE}"
                f" --tid {tid} --tid-recover={suspended}")
    if tid == END_TID:
        role = FINAL_ROLE
    command = f".\\tais set --role {role} --role-recover= --tid {tid}"
    if tid_recover:
        command += " --tid-recover="
    return command


def run(args) -> int:
    ent = _load_sibling("extract_next_task", "extract-next-task.py")
    ts = _load_sibling("tai_state", "tai-state.py")
    root = discover_working_root(_HERE)
    state_path = root / ".ai-context" / "tai-state.json"

    if args.plan:
        plan_rel = args.plan.strip().replace("\\", "/")
    else:
        plan_rel = DEFAULT_PLAN_REL
        try:
            startup = _load_sibling("startup_llm_session", "startup-llm-session.py")
            plan_rel, _src = startup.resolve_active_plan(root)
        except ApplyError:
            pass
    plan_path = resolve_rel(root, plan_rel, "--plan")

    mode = "edits" if args.edits else "candidate"
    src_rel = args.edits or args.candidate
    src_path = resolve_rel(root, src_rel, f"--{mode}")
    if not src_path.is_file():
        raise ApplyError(f"file non trovato: {src_rel}", 1)

    log(f"plan-apply v1.4 | piano: {plan_rel} | modalità: {mode}{' (init)' if args.init else ''}")

    if args.init:
        if plan_path.exists():
            raise ApplyError(f"--init: il piano esiste già ({plan_rel}); usare plan-updater o spostarlo", 1)
        if mode != "candidate":
            raise ApplyError("--init richiede --candidate", 1)
        old_text, old_model, nl = None, None, "\n"
    else:
        if not plan_path.is_file():
            raise ApplyError(f"piano non trovato: {plan_rel}", 1)
        old_text, nl = read_text_nl(plan_path)
        old_model = ent.analyze(old_text)

    if mode == "edits":
        try:
            edits = json.loads(src_path.read_text(encoding="utf-8-sig"))
        except ValueError as exc:
            raise ApplyError(f"{src_rel}: JSON non valido: {exc}") from exc
        if old_text is None:
            raise ApplyError("--edits non è ammesso con --init", 1)
        new_text = apply_edits(old_text, edits)
        log(f"edits applicati: {len(edits)}")
    else:
        new_text = src_path.read_text(encoding="utf-8-sig").replace("\r\n", "\n").replace("\r", "\n")

    new_model = ent.analyze(new_text)
    errors = [d for d in new_model.diags if d.severity == "ERROR"]
    warns = [d for d in new_model.diags if d.severity != "ERROR"]
    for line in diag_lines(new_model.diags):
        log(line)
    log(f"diagnose: {len(errors)} errori, {len(warns)} warning")
    if errors:
        raise ApplyError("il piano candidato ha errori di diagnostica")
    tids = task_tids(new_model)
    log("--list: " + (", ".join(tids) if tids else "(nessun task)"))
    if args.init and not tids:
        raise ApplyError("--init: il piano non contiene alcun <task tid>")

    # state + handoff
    state, state_problems = ts.load_state(state_path)
    need_state = not args.init and not args.no_restore
    if state is None or state_problems:
        if need_state:
            raise ApplyError("tai-state.json non valido: " + "; ".join(state_problems), 1)
        state = state if state is not None else {}
    current = str(state.get("tid", "")) if not args.init else ""
    tid_recover = str(state.get(ts.TID_RECOVER_KEY) or "") if not args.init else ""
    if tid_recover:
        log(f"tid-recover: {tid_recover} (task sospeso da {SUSPENDER_ROLE})")

    handoff_path, handoff_tid = read_handoff(root)
    handoff_valid = False
    handoff_done = False
    if handoff_path is not None and not args.init:
        if handoff_tid and handoff_tid == current:
            handoff_valid = True
            handoff_done = handoff_completed_work(handoff_path)
            done_label = "sì" if handoff_done else "no"
            log(f"handoff: valido (tid {handoff_tid}, lavoro completato su {handoff_tid}: {done_label})")
        else:
            log(f"WARNING handoff obsoleto: tid {handoff_tid!r} diverso dallo stato {current!r}; ignorato e rimosso")
    else:
        log("handoff: assente")

    if old_model is not None and not args.allow_completed_changes:
        problems = completed_problems(ent, old_model, new_model, current, inclusive=handoff_done)
        if problems:
            for p in problems:
                log(f"[GUARD] {p}")
            raise ApplyError("modifiche a task già completati (usare --allow-completed-changes solo se voluto)")
        log("guard task completati: OK")

    # next state
    command = None
    if args.init:
        tid, role = tids[0], DEFAULT_ROLE
    elif args.no_restore:
        tid = role = None
    else:
        if handoff_valid:
            old_tids_set = set(task_tids(old_model)) if old_model is not None else set()
            old_b = task_bodies(old_model) if old_model is not None else {}
            new_b = task_bodies(new_model)
            nxt = first_tid_after(ent, tids, current)
            new_task_after = nxt is not None and nxt not in old_tids_set
            current_modified = (
                current in old_b and current in new_b and new_b[current] != old_b[current]
            )
            if current not in new_b or handoff_done:
                tid = nxt or END_TID
            elif new_task_after and not current_modified:
                tid = nxt
            else:
                tid = current
        else:
            tid = current
        role = str(state.get("role-recover", "")).strip() or DEFAULT_ROLE
    if args.tid is not None and not args.no_restore:
        if args.tid != END_TID and not ent.TID_RE.match(args.tid):
            raise ApplyError(f"--tid non valido: {args.tid!r}", 1)
        tid = args.tid
    if tid is not None:
        command = state_command(ts, role, tid, tid_recover)

    if args.dry_run:
        log("dry-run: nessuna modifica scritta")
    else:
        if plan_path.is_file():
            backup = root / BACKUP_REL
            backup.parent.mkdir(parents=True, exist_ok=True)
            backup.write_bytes(plan_path.read_bytes())
            log(f"backup: {BACKUP_REL}")
        write_atomic(plan_path, new_text, nl)
        log(f"piano scritto: {plan_rel}")
        if under_temp(root, src_path):
            src_path.unlink()
        if handoff_path is not None and not args.init:
            handoff_path.unlink()
            log("handoff rimosso")

    if command:
        tag_tid = handoff_tid if handoff_valid else (tids[0] if args.init else current)
        git_files = [plan_rel, ".ai-context/tai-state.json"]
        if args.init:
            git_files.insert(1, ".ai-context/SOLUTION_GOVERNANCE.md")
        git_add_cmd = "git add " + " ".join(format_git_path(p) for p in dict.fromkeys(git_files))
        tag = build_commit_tag(ts, ent, state, root, tag_tid)
        git_commit_cmd = f'git commit -m "{tag} - <descrizione>"'
        log("PROSSIMO PASSO:")
        if args.init:
            log("  impostare '## Active Plan' (File, Alias) in .ai-context/SOLUTION_GOVERNANCE.md")
        log("  (da .turbo-ai):")
        log(f"  {command}")
        log("  (dalla root del repository):")
        log(f"  {git_add_cmd}")
        log(f"  {git_commit_cmd}")
    else:
        log("ruolo invariato (--no-restore): nessun comando di stato")
    log("RISULTATO: OK")
    return 0


def build_parser() -> argparse.ArgumentParser:
    p = argparse.ArgumentParser(prog="plan-apply.py", description="Validate and apply a plan change.")
    src = p.add_mutually_exclusive_group(required=True)
    src.add_argument("--edits", help="JSON list of {old, new}, relative to TurboAiWorkingRoot")
    src.add_argument("--candidate", help="complete new plan, relative to TurboAiWorkingRoot")
    p.add_argument("--plan", help="plan path (default: governance Active Plan)")
    p.add_argument("--init", action="store_true", help="the plan does not exist yet")
    p.add_argument("--tid", help="explicit tid for the printed state command")
    p.add_argument("--no-restore", action="store_true", help="stay in the current role: no state command")
    p.add_argument("--allow-completed-changes", action="store_true")
    p.add_argument("--dry-run", action="store_true")
    return p


def main(argv=None) -> int:
    for s in (sys.stdout, sys.stderr):
        if hasattr(s, "reconfigure"):
            s.reconfigure(encoding="utf-8")
    try:
        args = build_parser().parse_args(argv)
    except SystemExit as exc:  # argparse exits 2; usage errors are 1 here
        return 1 if exc.code else 0
    TO_LLM_PATH.parent.mkdir(parents=True, exist_ok=True)
    TO_LLM_PATH.write_text("", encoding="utf-8")
    try:
        return run(args)
    except ApplyError as exc:
        log(f"ERRORE: {exc.message}")
        log(f"RISULTATO: FAIL ({exc.message})")
        return exc.code
    except Exception as exc:  # noqa: BLE001 - report and fail
        log(f"ERRORE inatteso: {exc}")
        log("RISULTATO: FAIL (errore inatteso)")
        return 1


if __name__ == "__main__":
    sys.exit(main())