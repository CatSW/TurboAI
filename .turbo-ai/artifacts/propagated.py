#!/usr/bin/env python3
# Copyright (c) 2026 Stefano Vesco (IK0VCK) - CatSW. All rights reserved.
# Licensed under the MIT License. See LICENSE file in the project root for full license information.
# Version 1.0
"""
Automatic propagation of values between plan tasks (TDM 1.5). Importable library, stdlib only.

The plan keeps only the declaration `PROPAGATE TO <tid>[, <tid>...]: <what>`.
The real values live in `.ai-context/propagated/<plan-alias>-<tid>.md`
(one file per plan alias and origin tid, never appended):

    tid: <tid>
    plan: <plan-alias>            (optional)
    ## TO <tid>[, <tid>...]
    - <value or decision written in full>

`<plan-alias>` is the kebab-case slug of `Alias` under `## Active Plan` of
SOLUTION_GOVERNANCE.md (ZebraVerde -> zebra-verde).
A destination `5.10` is also reached by its sub-tasks (`5.10.1`), component-wise.
"""

from __future__ import annotations

import re
from dataclasses import dataclass, field
from pathlib import Path
from typing import List, Optional, Tuple

_COMP = r"(?:0|[1-9]\d*)"
_TID = rf"{_COMP}(?:\.{_COMP})*"
TID_RE = re.compile(rf"^{_TID}$")
_DECL_RE = re.compile(rf"PROPAGATE[ \t]+TO[ \t]+(?P<tids>{_TID}(?:[ \t]*,[ \t]*{_TID})*)[ \t]*:")
_SECTION_RE = re.compile(rf"^##[ \t]+TO[ \t]+(?P<tids>{_TID}(?:[ \t]*,[ \t]*{_TID})*)[ \t]*$")
_ITEM_RE = re.compile(r"^[ \t]*[-*][ \t]+(?P<v>\S.*?)[ \t]*$")
_FIELD_RE = re.compile(r"^(?P<k>tid|plan):[ \t]*(?P<v>\S.*?)[ \t]*$")
_FENCE_RE = re.compile(r"^[ \t]{0,3}(?:`{3,}|~{3,})")
_ACTIVE_PLAN_RE = re.compile(r"^\s{0,3}#{1,6}\s+Active\s+Plan\s*$", re.IGNORECASE)
_ANY_HEADING_RE = re.compile(r"^\s{0,3}#{1,6}\s+\S")

BLOCK_HEADING = "##### Ereditato dai task chiusi"


class PlanAliasError(ValueError):
    """Plan alias not resolvable."""


@dataclass(frozen=True)
class Declaration:
    dests: Tuple[str, ...]
    text: str


@dataclass
class Section:
    dests: Tuple[str, ...]
    items: List[str] = field(default_factory=list)


@dataclass
class PropagatedFile:
    tid: Optional[str]
    plan: Optional[str]
    sections: List[Section]


def tid_key(tid: str) -> Tuple[int, ...]:
    return tuple(int(p) for p in tid.split("."))


def _split_tids(raw: str) -> Tuple[str, ...]:
    return tuple(p.strip() for p in raw.split(","))


def applies_to(dest: str, tid: str) -> bool:
    """True when `dest` is `tid` or an ancestor of it (component-wise: 5.1 does not reach 5.10)."""
    return tid == dest or tid.startswith(dest + ".")


def slugify_alias(alias: str) -> str:
    """ZebraVerde -> zebra-verde."""
    s = re.sub(r"(?<=[a-z0-9])(?=[A-Z])", "-", alias or "")
    s = re.sub(r"(?<=[A-Z])(?=[A-Z][a-z])", "-", s)
    s = re.sub(r"[^A-Za-z0-9]+", "-", s).strip("-").lower()
    if not s:
        raise PlanAliasError(f"alias del piano non utilizzabile: {alias!r}")
    return s


def _read_governance_alias(root: Path) -> Optional[str]:
    gov = Path(root) / ".ai-context" / "SOLUTION_GOVERNANCE.md"
    try:
        text = gov.read_text(encoding="utf-8-sig")
    except OSError:
        return None
    field_re = re.compile(r"""^\s*(?:[-*+]\s+)?Alias\s*[:=]\s*[`'"]?([^\s`'"]+)[`'"]?""", re.IGNORECASE)
    in_block = False
    for line in text.splitlines():
        if _ACTIVE_PLAN_RE.match(line):
            in_block = True
            continue
        if in_block and _ANY_HEADING_RE.match(line):
            break
        if in_block:
            m = field_re.match(line)
            if m:
                return m.group(1)
    return None


def resolve_plan_alias(plan_path=None, state=None, root=None) -> str:
    """Slug of the active plan alias. The alias lives only in SOLUTION_GOVERNANCE.md
    (`## Active Plan`, `Alias`): not in the state schema v1, not in the plan file name.
    `root` defaults to the nearest ancestor of `plan_path` holding .ai-context/SOLUTION_GOVERNANCE.md.
    `state` is accepted for API symmetry and not used."""
    if root is None and plan_path is not None:
        for cand in Path(plan_path).resolve().parents:
            if (cand / ".ai-context" / "SOLUTION_GOVERNANCE.md").is_file():
                root = cand
                break
    alias = _read_governance_alias(Path(root)) if root is not None else None
    if not alias:
        raise PlanAliasError("alias del piano assente in SOLUTION_GOVERNANCE.md, sezione Active Plan")
    return slugify_alias(alias)


def propagated_filename(plan_alias: str, tid: str) -> str:
    if not TID_RE.match(tid or ""):
        raise ValueError(f"tid non valido: {tid!r}")
    return f"{plan_alias}-{tid}.md"


def parse_declarations(task_text: str) -> List[Declaration]:
    """`PROPAGATE TO <tid>[, <tid>...]: <text>` declarations, several per line allowed,
    fenced blocks ignored. Placeholders such as `<tid>` do not match."""
    out: List[Declaration] = []
    fence = False
    for line in (task_text or "").replace("\r\n", "\n").split("\n"):
        if _FENCE_RE.match(line):
            fence = not fence
            continue
        if fence:
            continue
        matches = list(_DECL_RE.finditer(line))
        for i, m in enumerate(matches):
            end = matches[i + 1].start() if i + 1 < len(matches) else len(line)
            out.append(Declaration(_split_tids(m.group("tids")), line[m.end():end].strip()))
    return out


def declared_destinations(task_text: str) -> List[str]:
    seen: List[str] = []
    for d in parse_declarations(task_text):
        for t in d.dests:
            if t not in seen:
                seen.append(t)
    return seen


def parse_file(path) -> PropagatedFile:
    """Sections `## TO <tid>[, ...]` with their `- ` items. Raises OSError when unreadable."""
    text = Path(path).read_text(encoding="utf-8-sig").replace("\r\n", "\n")
    tid = plan = None
    sections: List[Section] = []
    cur: Optional[Section] = None
    for line in text.split("\n"):
        m = _SECTION_RE.match(line)
        if m:
            cur = Section(_split_tids(m.group("tids")))
            sections.append(cur)
            continue
        if line.startswith("#"):
            cur = None
            continue
        if cur is None:
            f = _FIELD_RE.match(line)
            if f and not sections:
                if f.group("k") == "tid" and tid is None:
                    tid = f.group("v")
                elif f.group("k") == "plan" and plan is None:
                    plan = f.group("v")
            continue
        it = _ITEM_RE.match(line)
        if it:
            cur.items.append(it.group("v"))
        elif cur.items and line.strip() and line[0] in " \t":
            cur.items[-1] += "\n" + line.rstrip()
    return PropagatedFile(tid, plan, sections)


def missing_destinations(task_text: str, file_path) -> List[str]:
    """Declared destinations without a non-empty section in the file (all of them if the file is absent)."""
    declared = declared_destinations(task_text)
    if not declared:
        return []
    p = Path(file_path)
    if not p.is_file():
        return declared
    covered = {d for sec in parse_file(p).sections if sec.items for d in sec.dests}
    return [d for d in declared if d not in covered]


def collect_for(tid: str, propagated_dir, plan_alias: str) -> str:
    """Block to inject for `tid`: only `<plan-alias>-<tid>.md` files, ordered by origin tid,
    sections whose destination is `tid` or an ancestor. Empty string when nothing applies."""
    d = Path(propagated_dir)
    if not d.is_dir() or not TID_RE.match(tid or ""):
        return ""
    name_re = re.compile(rf"^{re.escape(plan_alias)}-(?P<tid>{_TID})\.md$")
    files = []
    for p in d.iterdir():
        m = name_re.match(p.name)
        if m and p.is_file():
            files.append((tid_key(m.group("tid")), m.group("tid"), p))
    files.sort(key=lambda t: t[0])
    parts: List[str] = []
    for _key, origin, p in files:
        for sec in parse_file(p).sections:
            if sec.items and any(applies_to(dest, tid) for dest in sec.dests):
                parts.append(f"Da {origin}:\n" + "\n".join(f"- {it}" for it in sec.items))
    if not parts:
        return ""
    return BLOCK_HEADING + "\n\n" + "\n\n".join(parts) + "\n"


def inject_block(text: str, block: str) -> str:
    """Insert `block` right after the `TID:` line, before the task text."""
    if not block:
        return text
    first, _sep, rest = text.partition("\n")
    if not first.startswith("TID:"):
        return text
    return first + "\n\n" + block.rstrip("\n") + "\n\n" + rest.lstrip("\n")
