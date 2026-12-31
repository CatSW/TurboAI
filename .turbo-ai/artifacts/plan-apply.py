#!/usr/bin/env python3
# Copyright (c) 2026 Stefano Vesco (IK0VCK) - CatSW. All rights reserved.
# Licensed under the MIT License. See LICENSE file in the project root for full license information.
# Version 1.9
"""
Validate and apply a plan change, then print the tai-state command to run next.

Usage:
    plan-apply.py (--edits FILE | --candidate FILE) [--plan PATH] [--init] [--archive-previous]
                  [--tid X] [--message DESC] [--no-restore] [--allow-completed-changes] [--dry-run]

All paths are relative to TurboAiWorkingRoot (the printed `git add` paths are
prefixed with `../` because the user runs it from .turbo-ai). --plan defaults to the governance
Active Plan (or .ai-context/Piano-Multi-Task.md with --init). --edits: JSON list
of {old, new} applied in order, each `old` must occur exactly once at that point
(an empty list only validates). --candidate: the complete new plan. --init: the
plan does not exist yet (plan-definer). --archive-previous (with --init): archives
the outgoing Active Plan (and any .ai-context/<old-alias>/ and
.ai-context/propagated/<old-plan-alias>-*.md) into .ai-context/PianiCompletati/
before writing the new plan.

Order: build candidate -> extract-next-task diagnostics (0 errors) -> completed-task
guard -> (optional archive-previous preflight) -> backup + atomic write -> remove
candidate/edits file and the handoff -> print the `.\tais set`, `git add` and
`git commit` commands. Any failure before the write leaves everything untouched.
Output goes to stdout and to Downloads/ToLlm.txt (override: env TURBOAI_TOLLM_PATH).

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
import shutil
import sys
import tempfile
from dataclasses import dataclass
from pathlib import Path
from typing import Dict, List, Optional, Tuple

_HERE = Path(__file__).resolve().parent

VERSION = "1.9"
HANDOFF_REL = ".ai-context/temp/for-plan-updater.md"
BACKUP_REL = ".ai-context/temp/plan-prev.md"
TEMP_DIR_REL = ".ai-context/temp"
DEFAULT_PLAN_REL = ".ai-context/Piano-Multi-Task.md"
GOVERNANCE_REL = ".ai-context/SOLUTION_GOVERNANCE.md"
COMPLETED_DIR_REL = ".ai-context/PianiCompletati"
PROPAGATED_DIR_REL = ".ai-context/propagated"
DEFAULT_ROLE = "plan-executor"
FINAL_ROLE = "prepare-expert-system"
END_TID = "end"
SUSPENDER_ROLE = "bug-hunter-killer"

_COMP = r"(?:0|[1-9]\d*)"
_TID_PAT = rf"{_COMP}(?:\.{_COMP})*"
_ACTIVE_PLAN_RE = re.compile(r"^\s{0,3}#{1,6}\s+Active\s+Plan\s*$", re.IGNORECASE)
_ANY_HEADING_RE = re.compile(r"^\s{0,3}#{1,6}\s+\S")
_GOV_FIELD_RE = re.compile(r"^\s*(?:[-*+]\s+)?(?P<k>File|Alias)\s*[:=]\s*(?P<v>.+?)\s*$", re.IGNORECASE)
_RESERVED_ALIAS_DIRS = {
    "pianicompletati",
    "propagated",
    "temp",
    "doc-notes",
    "info_start_session",
    "spec",
    "canale-a",
}


class ApplyError(Exception):
    def __init__(self, message: str, code: int = 2):
        super().__init__(message)
        self.message = message
        self.code = code


@dataclass
class ArchivePlan:
    old_alias: str
    old_plan_alias: str
    old_plan_path: Path
    old_plan_rel: str
    dest_plan_path: Path
    dest_plan_rel: str
    old_alias_dir: Optional[Path]
    dest_alias_dir: Optional[Path]
    move_alias_dir: bool
    cleanup_empty_alias_dir: bool
    alias_file_moves: List[Tuple[str, str]]
    prop_files: List[Path]
    dest_prop_dir: Optional[Path]
    prop_file_moves: List[Tuple[str, str]]


def log(msg: str = "") -> None:
    print(msg)
    with TO_LLM_PATH.open("a", encoding="utf-8", newline="\n") as f:
        f.write(msg + "\n")


def sanitize_commit_message(message: Optional[str]) -> str:
    if message is None:
        return "<descrizione>"
    collapsed = re.sub(r"\s+", " ", message.replace("\r\n", " ").replace("\r", " ")).strip()
    if not collapsed:
        return "<descrizione>"
    return collapsed.replace("\\", "\\\\").replace('"', '\\"')


def _load_sibling(mod_name: str, file_name: str):
    mod = sys.modules.get(mod_name)
    if mod is not None:
        return mod
    path = _HERE / file_name
    if not path.is_file():
        raise ApplyError(f"{file_name} non trovato in {_HERE}", 1)
    spec = importlib.util.spec_from_file_location(mod_name, path)
    mod = importlib.util.module_from_spec(spec)
    sys.modules[mod_name] = mod
    spec.loader.exec_module(mod)
    return mod


def _default_to_llm_path() -> Path:
    env_path = os.environ.get("TURBOAI_TOLLM_PATH")
    if env_path:
        return Path(env_path)
    return _load_sibling("downloads_path", "downloads_path.py").get_downloads_path() / "ToLlm.txt"


TO_LLM_PATH = _default_to_llm_path()


def _slugify_alias(alias: str) -> str:
    if (_HERE / "propagated.py").is_file():
        prop = _load_sibling("propagated", "propagated.py")
        try:
            return prop.slugify_alias(alias)
        except ValueError as exc:
            raise ApplyError(str(exc), 1) from exc
    s = re.sub(r"(?<=[a-z0-9])(?=[A-Z])", "-", alias or "")
    s = re.sub(r"(?<=[A-Z])(?=[A-Z][a-z])", "-", s)
    s = re.sub(r"[^A-Za-z0-9]+", "-", s).strip("-").lower()
    if not s:
        raise ApplyError(f"alias del piano non utilizzabile: {alias!r}", 1)
    return s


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


def normalize_rel(rel: str) -> str:
    return Path(rel.strip().replace("\\", "/")).as_posix()


def read_text_nl(path: Path):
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
    plan_closed = current == END_TID  # every existing task is completed
    if not plan_closed and not ent.TID_RE.match(current or ""):
        return []
    ck = None if plan_closed else ent.tid_key(current)
    old_b, new_b = task_bodies(old_model), task_bodies(new_model)
    problems = []
    for tid, body in old_b.items():
        k = None if plan_closed else ent.tid_key(tid)
        if plan_closed or k < ck or (inclusive and k == ck):
            if tid not in new_b:
                problems.append(f"task {tid} rimosso")
            elif new_b[tid] != body:
                problems.append(f"task {tid} modificato")
    return problems


_EMPTY_DONE_RE = re.compile(
    r"^(none|nessuno|nessuna|nothing|no|n/a|null|vuoto|-+|-+)$",
    re.IGNORECASE,
)


def read_handoff(root: Path):
    p = root / HANDOFF_REL
    if not p.is_file():
        return None, None
    m = re.search(r"^tid:\s*(\S+)\s*$", p.read_text(encoding="utf-8-sig"), re.M)
    return p, (m.group(1) if m else None)


def handoff_completed_work(path: Path) -> bool:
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
    if current == END_TID:
        return None
    ck = ent.tid_key(current)
    return next((t for t in tids if ent.tid_key(t) > ck), None)


def format_git_path(rel: str) -> str:
    """Root-relative path as typed from .turbo-ai."""
    rel = f"../{rel}"
    return f'"{rel}"' if any(ch.isspace() for ch in rel) else rel


def build_commit_tag(
    ts, ent, state: dict, root: Path, tag_tid: str, ignore_governance_alias: bool = False
) -> str:
    solution_id = str(state.get("solution-id") or "").strip()
    alias: Optional[str] = None
    if not ignore_governance_alias:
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
    if ts.base_role_of(role) == SUSPENDER_ROLE:
        suspended = "" if tid == END_TID else tid
        return (f".\\tais set --role {SUSPENDER_ROLE} --role-recover {DEFAULT_ROLE}"
                f" --tid {tid} --tid-recover={suspended}")
    if tid == END_TID:
        role = FINAL_ROLE
    recover = " expert-system" if tid == END_TID else "="
    command = f".\\tais set --role {role} --role-recover{recover} --tid {tid}"
    if tid_recover:
        command += " --tid-recover="
    return command


def read_active_plan_governance(root: Path) -> Tuple[str, str]:
    gov_path = root / GOVERNANCE_REL
    if not gov_path.is_file():
        raise ApplyError(f"--archive-previous: {GOVERNANCE_REL} non trovato", 1)
    try:
        text = gov_path.read_text(encoding="utf-8-sig")
    except OSError as exc:
        raise ApplyError(f"--archive-previous: impossibile leggere {GOVERNANCE_REL}: {exc}", 1) from exc

    fields: Dict[str, str] = {}
    in_block = False
    for line in text.splitlines():
        if _ACTIVE_PLAN_RE.match(line):
            in_block = True
            continue
        if in_block and _ANY_HEADING_RE.match(line):
            break
        if in_block:
            m = _GOV_FIELD_RE.match(line)
            if m:
                key = m.group("k").lower()
                val = m.group("v").strip()
                if len(val) >= 2 and val[0] == val[-1] and val[0] in "`'\"":
                    val = val[1:-1].strip()
                if val and key not in fields:
                    fields[key] = val

    old_alias = fields.get("alias", "")
    old_file = fields.get("file", "")
    if not old_alias:
        raise ApplyError(
            f"--archive-previous: Alias mancante in '## Active Plan' di {GOVERNANCE_REL}",
            1,
        )
    if not old_file:
        raise ApplyError(
            f"--archive-previous: File mancante in '## Active Plan' di {GOVERNANCE_REL}",
            1,
        )
    return old_file, old_alias


def prepare_archive_previous(root: Path, ts, new_plan_path: Path, new_plan_rel: str) -> ArchivePlan:
    old_plan_raw, old_alias = read_active_plan_governance(root)
    if (
        not ts._ALIAS_RE.match(old_alias)
        or "/" in old_alias
        or "\\" in old_alias
        or ".." in old_alias
        or old_alias.lower() in _RESERVED_ALIAS_DIRS
    ):
        raise ApplyError(f"--archive-previous: Alias non valido per archiviazione: {old_alias!r}", 1)
    old_plan_alias = _slugify_alias(old_alias)

    old_plan_path = resolve_rel(root, old_plan_raw, "Active Plan File")
    if not old_plan_path.is_file():
        raise ApplyError(f"--archive-previous: piano uscente non trovato: {old_plan_raw}", 1)
    old_plan_rel = normalize_rel(old_plan_raw)

    if new_plan_path.exists() and new_plan_path.resolve() != old_plan_path.resolve():
        raise ApplyError(
            f"--init: il piano esiste gia ({new_plan_rel}); usare plan-updater o spostarlo",
            1,
        )

    completed_dir = root / COMPLETED_DIR_REL
    if completed_dir.exists() and not completed_dir.is_dir():
        raise ApplyError(f"--archive-previous: {COMPLETED_DIR_REL} non e una directory", 1)

    dest_plan_rel = f"{COMPLETED_DIR_REL}/Piano-Multi-Task-{old_alias}.md"
    dest_plan_path = root / dest_plan_rel
    if dest_plan_path.exists() or dest_plan_path.is_symlink():
        raise ApplyError(f"--archive-previous: destinazione gia esistente: {dest_plan_rel}", 1)

    old_alias_dir = root / ".ai-context" / old_alias
    move_alias_dir = False
    cleanup_empty_alias_dir = False
    dest_alias_dir: Optional[Path] = None
    alias_file_moves: List[Tuple[str, str]] = []

    if old_alias_dir.is_symlink() or (old_alias_dir.exists() and not old_alias_dir.is_dir()):
        raise ApplyError(
            f"--archive-previous: .ai-context/{old_alias} esiste ma non e una directory",
            1,
        )
    if old_alias_dir.is_dir():
        old_plan_resolved = old_plan_path.resolve()
        other_files = sorted(
            (
                p
                for p in old_alias_dir.rglob("*")
                if (p.is_file() or p.is_symlink()) and p.resolve() != old_plan_resolved
            ),
            key=lambda p: p.relative_to(root).as_posix(),
        )
        if other_files:
            move_alias_dir = True
            dest_alias_dir = completed_dir / old_alias
            if dest_alias_dir.exists() or dest_alias_dir.is_symlink():
                raise ApplyError(
                    f"--archive-previous: destinazione gia esistente: {COMPLETED_DIR_REL}/{old_alias}",
                    1,
                )
            for p in other_files:
                src_rel = p.relative_to(root).as_posix()
                dst_rel = f"{COMPLETED_DIR_REL}/{old_alias}/{p.relative_to(old_alias_dir).as_posix()}"
                alias_file_moves.append((src_rel, dst_rel))
        else:
            cleanup_empty_alias_dir = True

    propagated_dir = root / PROPAGATED_DIR_REL
    prop_re = re.compile(rf"^{re.escape(old_plan_alias)}-{_TID_PAT}\.md$")
    prop_files: List[Path] = []
    if propagated_dir.is_dir():
        prop_files = sorted(
            (p for p in propagated_dir.iterdir() if p.is_file() and prop_re.match(p.name)),
            key=lambda p: p.name,
        )

    dest_prop_dir: Optional[Path] = None
    prop_file_moves: List[Tuple[str, str]] = []
    if prop_files:
        alias_archive_root = completed_dir / old_alias
        dest_prop_dir = alias_archive_root / "propagated"
        if not move_alias_dir:
            if alias_archive_root.exists() and not alias_archive_root.is_dir():
                raise ApplyError(
                    f"--archive-previous: {COMPLETED_DIR_REL}/{old_alias} esiste e non e una directory",
                    1,
                )
            if dest_prop_dir.exists() or dest_prop_dir.is_symlink():
                raise ApplyError(
                    f"--archive-previous: destinazione gia esistente: {COMPLETED_DIR_REL}/{old_alias}/propagated",
                    1,
                )
        else:
            inner_prop = old_alias_dir / "propagated"
            if inner_prop.is_symlink() or (inner_prop.exists() and not inner_prop.is_dir()):
                raise ApplyError(
                    f"--archive-previous: conflitto destinazione {COMPLETED_DIR_REL}/{old_alias}/propagated",
                    1,
                )
            if inner_prop.is_dir():
                for pf in prop_files:
                    if (inner_prop / pf.name).exists() or (inner_prop / pf.name).is_symlink():
                        raise ApplyError(
                            f"--archive-previous: destinazione gia esistente: "
                            f"{COMPLETED_DIR_REL}/{old_alias}/propagated/{pf.name}",
                            1,
                        )
        for pf in prop_files:
            prop_file_moves.append(
                (
                    f"{PROPAGATED_DIR_REL}/{pf.name}",
                    f"{COMPLETED_DIR_REL}/{old_alias}/propagated/{pf.name}",
                )
            )

    return ArchivePlan(
        old_alias=old_alias,
        old_plan_alias=old_plan_alias,
        old_plan_path=old_plan_path,
        old_plan_rel=old_plan_rel,
        dest_plan_path=dest_plan_path,
        dest_plan_rel=dest_plan_rel,
        old_alias_dir=old_alias_dir if old_alias_dir.is_dir() else None,
        dest_alias_dir=dest_alias_dir,
        move_alias_dir=move_alias_dir,
        cleanup_empty_alias_dir=cleanup_empty_alias_dir,
        alias_file_moves=alias_file_moves,
        prop_files=prop_files,
        dest_prop_dir=dest_prop_dir,
        prop_file_moves=prop_file_moves,
    )


def _ensure_dir_tracked(path: Path, created_dirs: List[Path]) -> None:
    missing: List[Path] = []
    cur = path
    while not cur.exists():
        missing.append(cur)
        cur = cur.parent
    for d in reversed(missing):
        d.mkdir(exist_ok=True)
        created_dirs.append(d)


def apply_archive_and_write(
    archive: ArchivePlan, plan_path: Path, new_text: str, nl: str
) -> None:
    moved: List[Tuple[Path, Path]] = []
    created_dirs: List[Path] = []
    try:
        _ensure_dir_tracked(archive.dest_plan_path.parent, created_dirs)
        shutil.move(str(archive.old_plan_path), str(archive.dest_plan_path))
        moved.append((archive.old_plan_path, archive.dest_plan_path))

        if archive.move_alias_dir and archive.old_alias_dir and archive.dest_alias_dir:
            _ensure_dir_tracked(archive.dest_alias_dir.parent, created_dirs)
            shutil.move(str(archive.old_alias_dir), str(archive.dest_alias_dir))
            moved.append((archive.old_alias_dir, archive.dest_alias_dir))
        elif archive.cleanup_empty_alias_dir and archive.old_alias_dir and archive.old_alias_dir.is_dir():
            remaining = [p for p in archive.old_alias_dir.rglob("*") if p.is_file() or p.is_symlink()]
            if not remaining:
                shutil.rmtree(archive.old_alias_dir)

        if archive.prop_files and archive.dest_prop_dir:
            _ensure_dir_tracked(archive.dest_prop_dir, created_dirs)
            for pf in archive.prop_files:
                dst = archive.dest_prop_dir / pf.name
                shutil.move(str(pf), str(dst))
                moved.append((pf, dst))

        write_atomic(plan_path, new_text, nl)
    except BaseException:
        for src, dst in reversed(moved):
            try:
                src.parent.mkdir(parents=True, exist_ok=True)
                shutil.move(str(dst), str(src))
            except OSError:
                pass
        for d in reversed(created_dirs):
            try:
                d.rmdir()
            except OSError:
                pass
        raise


def run(args) -> int:
    ent = _load_sibling("extract_next_task", "extract-next-task.py")
    ts = _load_sibling("tai_state", "tai-state.py")
    root = discover_working_root(_HERE)
    state_path = root / ".ai-context" / "tai-state.json"

    if args.archive_previous and not args.init:
        raise ApplyError("--archive-previous richiede --init", 1)

    if args.plan:
        plan_rel = normalize_rel(args.plan)
    elif args.init:
        plan_rel = DEFAULT_PLAN_REL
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

    log(f"plan-apply v{VERSION} | piano: {plan_rel} | modalita: {mode}{' (init)' if args.init else ''}")

    archive_plan: Optional[ArchivePlan] = None
    if args.init:
        if mode != "candidate":
            raise ApplyError("--init richiede --candidate", 1)
        if args.archive_previous:
            archive_plan = prepare_archive_previous(root, ts, plan_path, plan_rel)
        elif plan_path.exists():
            raise ApplyError(f"--init: il piano esiste gia ({plan_rel}); usare plan-updater o spostarlo", 1)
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
            raise ApplyError("--edits non e ammesso con --init", 1)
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
            done_label = "si" if handoff_done else "no"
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
            raise ApplyError("modifiche a task gia completati (usare --allow-completed-changes solo se voluto)")
        log("guard task completati: OK")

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
            if current == END_TID:  # plan reopened: resume from the first added task
                nxt = next((t for t in tids if t not in old_tids_set), None)
            new_task_after = nxt is not None and nxt not in old_tids_set
            current_modified = (
                current in old_b and current in new_b and new_b[current] != old_b[current]
            )
            if current == END_TID:
                tid = nxt or END_TID
            elif current not in new_b or handoff_done:
                tid = nxt or END_TID
            elif new_task_after and not current_modified:
                tid = nxt
            else:
                tid = current
        else:
            tid = current
        role = str(state.get("role-recover", "")).strip() or DEFAULT_ROLE
        if current == END_TID and tid != END_TID:
            role = DEFAULT_ROLE  # role-recover still points to expert-system
    if args.tid is not None and not args.no_restore:
        if args.tid != END_TID and not ent.TID_RE.match(args.tid):
            raise ApplyError(f"--tid non valido: {args.tid!r}", 1)
        tid = args.tid
    if tid is not None:
        command = state_command(ts, role, tid, tid_recover)

    if args.dry_run:
        if archive_plan is not None:
            log(f"dry-run archivio piano uscente: {archive_plan.old_plan_rel} -> {archive_plan.dest_plan_rel}")
            if archive_plan.move_alias_dir:
                log(f"dry-run archivio cartella alias: .ai-context/{archive_plan.old_alias} -> {COMPLETED_DIR_REL}/{archive_plan.old_alias}")
            if archive_plan.prop_files:
                log(f"dry-run archivio propagated: {len(archive_plan.prop_files)} file -> {COMPLETED_DIR_REL}/{archive_plan.old_alias}/propagated")
        log("dry-run: nessuna modifica scritta")
    else:
        if archive_plan is not None:
            apply_archive_and_write(archive_plan, plan_path, new_text, nl)
            log(f"archivio piano uscente: {archive_plan.old_plan_rel} -> {archive_plan.dest_plan_rel}")
            if archive_plan.move_alias_dir:
                log(f"archivio cartella alias: .ai-context/{archive_plan.old_alias} -> {COMPLETED_DIR_REL}/{archive_plan.old_alias}")
            if archive_plan.prop_files:
                log(f"archivio propagated: {len(archive_plan.prop_files)} file -> {COMPLETED_DIR_REL}/{archive_plan.old_alias}/propagated")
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
            git_files.insert(1, GOVERNANCE_REL)
        if archive_plan is not None:
            if archive_plan.old_plan_rel != plan_rel:
                git_files.append(archive_plan.old_plan_rel)
            git_files.append(archive_plan.dest_plan_rel)
            for old_rel, new_rel in archive_plan.alias_file_moves:
                git_files.append(old_rel)
                git_files.append(new_rel)
            for old_rel, new_rel in archive_plan.prop_file_moves:
                git_files.append(old_rel)
                git_files.append(new_rel)
        git_add_cmd = "git add " + " ".join(format_git_path(p) for p in dict.fromkeys(git_files))
        tag = build_commit_tag(
            ts, ent, state, root, tag_tid, ignore_governance_alias=bool(archive_plan is not None)
        )
        msg_desc = sanitize_commit_message(args.message)
        git_commit_cmd = f'git commit -m "{tag} - {msg_desc}"'
        log("PROSSIMO PASSO:")
        if args.init:
            log("  impostare '## Active Plan' (File, Alias) in .ai-context/SOLUTION_GOVERNANCE.md")
        log("  (da .turbo-ai):")
        log(f"  {command}")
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
    p.add_argument("--plan", help="plan path (default: governance Active Plan, or .ai-context/Piano-Multi-Task.md with --init)")
    p.add_argument("--init", action="store_true", help="the plan does not exist yet")
    p.add_argument("--archive-previous", action="store_true", help="with --init, archive the previous active plan in .ai-context/PianiCompletati/")
    p.add_argument("--tid", help="explicit tid for the printed state command")
    p.add_argument("-m", "--message", help="short commit description for PROSSIMO PASSO")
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
    except SystemExit as exc:
        return 1 if exc.code else 0
    TO_LLM_PATH.parent.mkdir(parents=True, exist_ok=True)
    TO_LLM_PATH.write_text("", encoding="utf-8")
    try:
        return run(args)
    except ApplyError as exc:
        log(f"ERRORE: {exc.message}")
        log(f"RISULTATO: FAIL ({exc.message})")
        return exc.code
    except Exception as exc:
        log(f"ERRORE inatteso: {exc}")
        log("RISULTATO: FAIL (errore inatteso)")
        return 1


if __name__ == "__main__":
    sys.exit(main())