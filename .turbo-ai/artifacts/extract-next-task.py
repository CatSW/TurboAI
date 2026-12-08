#!/usr/bin/env python3
# Copyright (c) 2026 Stefano Vesco (IK0VCK) - CatSW. All rights reserved.
# Licensed under the MIT License. See LICENSE file in the project root for full license information.
# Version 2.0
"""
Extract a task from a plan file (<task tid="..."> blocks, legacy <next_task>).

Tags are recognized only when alone on their own line (spaces/tabs allowed)
and outside fenced code blocks (``` / ~~~). Structural problems are reported
on stderr as `[TAI-DIAG] ...` lines; the payload goes to stdout.

Usage:
    extract-next-task.py <Piano.md> [--state <tai-state.json>] [--tid X]
    extract-next-task.py <Piano.md> --diagnose [--state ...]
    extract-next-task.py <Piano.md> --list
    extract-next-task.py <Piano.md> --next-after X

Exit codes: 0 payload produced (warnings allowed); 2 at least one ERROR
diagnostic (payload may still be present); 1 wrong usage / plan not found.
"""

from __future__ import annotations

import argparse
import json
import re
import sys
from dataclasses import dataclass, field
from pathlib import Path
from typing import List, Optional, Tuple

TID_RE = re.compile(r"^(0|[1-9]\d*)(\.(0|[1-9]\d*))*$")
TASK_OPEN_RE = re.compile(r'^[ \t]*<task tid="(?P<tid>[^"<>]*)">[ \t]*$')
TASK_CLOSE_RE = re.compile(r"^[ \t]*</task>[ \t]*$")
NEXT_OPEN_RE = re.compile(r"^[ \t]*<next_task>[ \t]*$")
NEXT_CLOSE_RE = re.compile(r"^[ \t]*</next_task>[ \t]*$")
LAX_TAG_RE = re.compile(
    r"^\s*<(?P<slash>/?)(?P<name>task|next_task)\b.*>\s*$", re.IGNORECASE
)
FENCE_OPEN_RE = re.compile(r"^[ \t]{0,3}(?P<fence>`{3,}|~{3,})(?P<info>.*)$")
FENCE_CLOSE_RE = re.compile(r"^[ \t]{0,3}(?P<fence>`{3,}|~{3,})[ \t]*$")

ACTION_ERROR = "il piano ha problemi: passare alla modalità plan-updater e correggerlo"
ACTION_LEGACY = "switch a plan-updater per convertire <next_task> ai tag <task>"
ACTION_W04 = "allineare tai-state.json oppure convertire il piano con plan-updater"


@dataclass
class Diag:
    severity: str  # "ERROR" | "WARNING"
    code: str
    line: Optional[int]
    message: str


@dataclass
class Block:
    kind: str  # "task" | "next_task"
    tid: Optional[str]  # None se assente/non valido
    open_line: int  # 1-based
    close_line: Optional[int] = None
    parent: Optional["Block"] = None
    bad: bool = False  # tag malformato, non chiuso, annidamento illecito


@dataclass
class PlanModel:
    lines: List[str]
    blocks: List[Block] = field(default_factory=list)  # ordine di documento
    diags: List[Diag] = field(default_factory=list)


@dataclass
class Selection:
    tid_label: str
    body: Optional[str]
    diags: List[Diag] = field(default_factory=list)
    reason: str = ""


def tid_key(tid: str) -> Tuple[int, ...]:
    return tuple(int(p) for p in tid.split("."))


def _classify(line: str):
    """Return (event, name, tid, malformed) or None."""
    m = TASK_OPEN_RE.match(line)
    if m:
        return ("open", "task", m.group("tid"), False)
    if TASK_CLOSE_RE.match(line):
        return ("close", "task", None, False)
    if NEXT_OPEN_RE.match(line):
        return ("open", "next_task", None, False)
    if NEXT_CLOSE_RE.match(line):
        return ("close", "next_task", None, False)
    m = LAX_TAG_RE.match(line)
    if m:
        return ("close" if m.group("slash") else "open", m.group("name").lower(), None, True)
    return None


def _has_ancestor(blk: Block, anc: Block) -> bool:
    p = blk.parent
    while p is not None:
        if p is anc:
            return True
        p = p.parent
    return False


def analyze(text: str) -> PlanModel:
    """Single pass, O(n) line scanner. Returns blocks and structural diagnostics."""
    text = text.lstrip("\ufeff").replace("\r\n", "\n").replace("\r", "\n")
    lines = text.split("\n")
    model = PlanModel(lines=lines)
    diags = model.diags
    stack: List[Block] = []
    fence: Optional[Tuple[str, int]] = None

    for n, line in enumerate(lines, 1):
        if fence is not None:
            m = FENCE_CLOSE_RE.match(line)
            if m and m.group("fence")[0] == fence[0] and len(m.group("fence")) >= fence[1]:
                fence = None
            continue
        m = FENCE_OPEN_RE.match(line)
        if m:
            f = m.group("fence")
            if not (f[0] == "`" and "`" in m.group("info")):
                fence = (f[0], len(f))
                continue

        ev = _classify(line)
        if ev is None:
            continue
        event, name, tid, malformed = ev

        if event == "open":
            if name == "task" and not malformed and not TID_RE.match(tid or ""):
                diags.append(Diag("ERROR", "E01", n, f"<task> con tid non valido: {tid!r}"))
                malformed, tid = True, None
            elif malformed:
                diags.append(Diag("ERROR", "E01", n, f"tag malformato: {line.strip()}"))
            blk = Block(name, tid if not malformed else None, n,
                        parent=stack[-1] if stack else None, bad=malformed)
            illegal = (name == "task" and any(b.kind == "task" for b in stack)) or (
                name == "next_task" and bool(stack)
            )
            if illegal:
                top = stack[-1]
                diags.append(Diag("ERROR", "E06", n,
                                  f"annidamento non ammesso: <{name}> dentro <{top.kind}> aperto a riga {top.open_line}"))
                blk.bad = True
                for b in stack:
                    b.bad = True
            model.blocks.append(blk)
            stack.append(blk)
        else:
            if malformed:
                diags.append(Diag("ERROR", "E01", n, f"tag di chiusura malformato: {line.strip()}"))
            idx = next((i for i in range(len(stack) - 1, -1, -1) if stack[i].kind == name), None)
            if idx is None:
                if not malformed:
                    diags.append(Diag("ERROR", "E05", n, f"chiusura </{name}> orfana (nessun <{name}> aperto)"))
                continue
            for skipped in reversed(stack[idx + 1:]):
                diags.append(Diag("ERROR", "E04", skipped.open_line,
                                  f"<{skipped.kind}> aperto a riga {skipped.open_line} e non chiuso "
                                  f"(scavalcato da </{name}> a riga {n})"))
                skipped.bad = True
            match = stack[idx]
            if idx < len(stack) - 1 or malformed:
                match.bad = True
            match.close_line = n
            del stack[idx:]

    for b in stack:
        diags.append(Diag("ERROR", "E04", b.open_line, f"<{b.kind}> aperto a riga {b.open_line} e mai chiuso"))
        b.bad = True

    tasks = [b for b in model.blocks if b.kind == "task"]
    nexts = [b for b in model.blocks if b.kind == "next_task"]

    for extra in nexts[1:]:
        diags.append(Diag("ERROR", "E07", extra.open_line,
                          f"più di un <next_task> (vince il primo, riga {nexts[0].open_line})"))

    seen = {}
    prev: Optional[Tuple[Tuple[int, ...], str]] = None
    for b in tasks:
        if b.tid is None:
            continue
        key = tid_key(b.tid)
        if key in seen:
            diags.append(Diag("ERROR", "E02", b.open_line,
                              f"tid duplicato {b.tid!r} (già a riga {seen[key]})"))
            continue
        seen[key] = b.open_line
        if prev is not None and key < prev[0]:
            diags.append(Diag("ERROR", "E03", b.open_line,
                              f"tid {b.tid!r} non strettamente crescente (segue {prev[1]!r})"))
        prev = (key, b.tid)

    if nexts:
        first = nexts[0]
        inner = [t for t in tasks if _has_ancestor(t, first)]
        external = [t for t in tasks if not _has_ancestor(t, first)]
        diags.append(Diag("WARNING", "W01", first.open_line,
                          "<next_task> legacy presente: proporre conversione ai tag <task> con plan-updater"))
        if len(inner) > 1:
            diags.append(Diag("WARNING", "W02", first.open_line,
                              "<next_task> contiene più di un <task>: transitorio ambiguo, nessun TID dedotto"))
        if external:
            ids = ", ".join(repr(t.tid) if t.tid else f"riga {t.open_line}" for t in external)
            diags.append(Diag("WARNING", "W03", first.open_line,
                              f"<next_task> coesiste con <task> esterni a esso: {ids}"))

    if not model.blocks:
        diags.append(Diag("ERROR", "E10", None, "nessun tag <task> o <next_task> riconoscibile nel piano"))

    diags.sort(key=lambda d: (d.line is None, d.line or 0))
    return model


def load_state(path: Optional[str]):
    """Return (status, tid, detail); status in ok|absent|invalid|notid."""
    if path is None:
        return "absent", None, "percorso di stato non indicato"
    p = Path(path)
    if not p.is_file():
        return "absent", None, f"file assente: {p}"
    try:
        data = json.loads(p.read_text(encoding="utf-8-sig"))
    except (OSError, ValueError) as e:  # UnicodeDecodeError è ValueError
        return "invalid", None, f"{p}: {e}"
    if not isinstance(data, dict):
        return "invalid", None, f"{p}: la radice non è un oggetto JSON"
    tid = data.get("tid")
    if isinstance(tid, str) and tid.strip():
        return "ok", tid.strip(), ""
    return "notid", None, f"{p}: campo 'tid' assente o non stringa"


def _fail(reason: str, diags: List[Diag]) -> Selection:
    return Selection("(nessuno)", None, diags, reason)


def select(model: PlanModel, tid: Optional[str] = None, state_path: Optional[str] = None) -> Selection:
    """Select the task to extract. Order: --tid, <next_task>, tai-state.json."""
    lines = model.lines
    diags: List[Diag] = []
    tasks = [b for b in model.blocks if b.kind == "task"]
    nexts = [b for b in model.blocks if b.kind == "next_task"]

    def body_of(b: Block, skip: Tuple[int, ...] = ()) -> str:
        sel = [ln for i, ln in enumerate(lines, 1)
               if b.open_line < i < (b.close_line or 0) and i not in skip]
        return "\n".join(sel).strip("\n")

    def task_by_tid(want: str) -> Selection:
        cands = [t for t in tasks if t.tid == want]
        if not cands:
            diags.append(Diag("ERROR", "E08", None, f"tid richiesto {want!r} non presente nel piano"))
            return _fail(f"tid {want!r} non presente nel piano", diags)
        b = cands[0]
        if b.bad or b.close_line is None:
            return _fail(f"il blocco <task tid=\"{want}\"> è malformato (vedi diagnostica)", diags)
        return Selection(want, body_of(b), diags)

    if tid is not None:
        return task_by_tid(tid)

    if nexts:
        first = nexts[0]
        inner = [t for t in tasks if _has_ancestor(t, first)]
        if first.bad or first.close_line is None or any(t.bad for t in inner):
            return _fail("il blocco <next_task> è malformato (vedi diagnostica)", diags)
        status, state_tid, detail = load_state(state_path)
        if status == "invalid":
            diags.append(Diag("ERROR", "E11", None, f"tai-state.json non leggibile o JSON invalido: {detail}"))
        if len(inner) == 1:
            t = inner[0]
            if status == "ok" and state_tid != t.tid:
                diags.append(Diag("WARNING", "W04", first.open_line,
                                  f"tid di tai-state.json ({state_tid!r}) diverso da quello del <next_task> "
                                  f"({t.tid!r}): vince <next_task>"))
            return Selection(t.tid, body_of(first, (t.open_line, t.close_line)), diags)
        return Selection("(legacy)", body_of(first), diags)

    if tasks:
        status, state_tid, detail = load_state(state_path)
        if status == "invalid":
            diags.append(Diag("ERROR", "E11", None, f"tai-state.json non leggibile o JSON invalido: {detail}"))
            return _fail("tai-state.json non leggibile", diags)
        if status in ("absent", "notid"):
            diags.append(Diag("ERROR", "E09", None,
                              f"tai-state.json assente o senza tid con task presenti nel piano ({detail})"))
            return _fail("tai-state.json assente o senza tid", diags)
        return task_by_tid(state_tid)

    return _fail("nessun tag riconoscibile nel piano", diags)


def format_diags(diags: List[Diag]) -> List[str]:
    out = []
    for d in diags:
        loc = f" (riga {d.line})" if d.line else ""
        out.append(f"[TAI-DIAG] {d.severity} {d.code}{loc}: {d.message}")
        if d.severity == "ERROR":
            action = ACTION_ERROR
        elif d.code == "W04":
            action = ACTION_W04
        else:
            action = ACTION_LEGACY
        out.append(f"[TAI-DIAG] ACTION: {action}")
    return out


def _sorted(diags: List[Diag]) -> List[Diag]:
    return sorted(diags, key=lambda d: (d.line is None, d.line or 0))


class _Parser(argparse.ArgumentParser):
    def error(self, message):  # exit 1 (not argparse's 2, which means "diagnostic errors")
        self.print_usage(sys.stderr)
        print(f"{self.prog}: error: {message}", file=sys.stderr)
        sys.exit(1)


def build_parser() -> argparse.ArgumentParser:
    p = _Parser(prog="extract-next-task.py", description="Extract a task from a plan file.")
    p.add_argument("plan", help="path to the plan (Piano.md)")
    p.add_argument("--state", help="path to tai-state.json")
    p.add_argument("--tid", help="extract this tid explicitly (wins over everything)")
    mode = p.add_mutually_exclusive_group()
    mode.add_argument("--diagnose", action="store_true", help="diagnostics only, no extraction")
    mode.add_argument("--list", action="store_true", help="list tids in document order")
    mode.add_argument("--next-after", metavar="TID", help="tid following TID, or (none)")
    return p


def main(argv=None) -> int:
    args = build_parser().parse_args(argv)
    path = Path(args.plan)
    if not path.exists():
        print(f"File not found: {path}", file=sys.stderr)
        return 1
    try:
        text = path.read_text(encoding="utf-8-sig")
    except (OSError, ValueError) as e:
        print(f"Cannot read {path}: {e}", file=sys.stderr)
        return 1

    model = analyze(text)
    diags = list(model.diags)
    code = 0

    if args.list or args.next_after is not None:
        tids = [b.tid for b in model.blocks if b.kind == "task" and b.tid is not None]
        if args.list:
            for t in tids:
                print(t)
        else:
            if args.next_after not in tids:
                diags.append(Diag("ERROR", "E08", None, f"tid richiesto {args.next_after!r} non presente nel piano"))
            else:
                i = tids.index(args.next_after)
                print(tids[i + 1] if i + 1 < len(tids) else "(none)")
    else:
        sel = select(model, tid=args.tid, state_path=args.state)
        diags = _sorted(diags + sel.diags)
        if args.diagnose:
            e = sum(d.severity == "ERROR" for d in diags)
            w = len(diags) - e
            print(f"DIAGNOSE: {e} error, {w} warning")
        elif sel.body is not None:
            print(f"TID: {sel.tid_label}")
            print()
            print(sel.body)
        else:
            print("TID: (nessuno)")
            print()
            print(f"# Nessun task estratto: {sel.reason}")
            if not any(d.severity == "ERROR" for d in diags):
                diags.append(Diag("ERROR", "E10", None, sel.reason))

    for line in format_diags(diags):
        print(line, file=sys.stderr)
    if any(d.severity == "ERROR" for d in diags):
        code = 2
    return code


def _setup_streams() -> None:
    for s in (sys.stdout, sys.stderr):
        if hasattr(s, "reconfigure"):
            s.reconfigure(encoding="utf-8")


if __name__ == "__main__":
    _setup_streams()
    sys.exit(main())
