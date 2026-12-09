#!/usr/bin/env python3
# Copyright (c) 2026 Stefano Vesco (IK0VCK) - CatSW. All rights reserved.
# Licensed under the MIT License. See LICENSE file in the project root for full license information.
# Version 1.0
"""
Read, validate and update .ai-context/tai-state.json (schema v1).

Schema v1 (keys and order fixed; unknown keys are preserved after the known ones):
    {"channel": "B", "role": "plan-executor", "tid": "2.2", "role-recover": "", "solution-id": "TAI"}

Usage:
    tai-state.py show     [--state PATH]
    tai-state.py validate [--state PATH]
    tai-state.py set      [--state PATH] [--channel X] [--role X] [--tid X]
                          [--role-recover X] [--solution-id X]

Exit codes: 0 ok; 1 wrong usage; 2 state absent, unreadable or invalid
(`[TAI-DIAG] ERROR S01: ...` on stderr). `set` writes only if the resulting
state is valid, atomically (temp file + replace), UTF-8 without BOM, LF.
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
from typing import Dict, List, Optional, Tuple

_HERE = Path(__file__).resolve().parent


def _load_extractor():
    mod = sys.modules.get("extract_next_task")
    if mod is not None:
        return mod
    spec = importlib.util.spec_from_file_location("extract_next_task", _HERE / "extract-next-task.py")
    mod = importlib.util.module_from_spec(spec)
    sys.modules["extract_next_task"] = mod  # required by dataclass + annotations
    spec.loader.exec_module(mod)
    return mod


_ent = _load_extractor()
TID_RE = _ent.TID_RE
tid_key = _ent.tid_key

KEYS = ("channel", "role", "tid", "role-recover", "solution-id")
ROLES = (
    "plan-executor",
    "plan-definer",
    "plan-updater",
    "prepare-expert-system",
    "expert-system",
    "bug-hunter-killer",
)
END_TID = "end"
_SOLUTION_ID_RE = re.compile(r"^[A-Za-z0-9]*$")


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
            if v not in ROLES:
                problems.append(f"'role' non valido: {v!r} (ammessi: {', '.join(ROLES)})")
        elif key == "tid":
            if v and v != END_TID and not TID_RE.match(v):
                problems.append(f"'tid' non valido: {v!r} (atteso tid, 'end' o vuoto)")
        elif key == "role-recover":
            if v and v not in ROLES:
                problems.append(f"'role-recover' non valido: {v!r} (vuoto o un role valido)")
        elif key == "solution-id":
            if not _SOLUTION_ID_RE.match(v):
                problems.append(f"'solution-id' non valido: {v!r} (solo alfanumerico, vuoto ammesso)")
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
    s.add_argument("--solution-id", dest="solution_id")
    return p


def _fail(problems: List[str]) -> int:
    for line in diag_lines(problems):
        print(line, file=sys.stderr)
    return 2


def main(argv=None) -> int:
    args = build_parser().parse_args(argv)
    path = Path(args.state) if args.state else default_state_path()

    if args.cmd == "show":
        data, problems = load_state(path)
        if data is None:
            return _fail(problems)
        print(json.dumps(canonical(data), ensure_ascii=False))
        return 0

    if args.cmd == "validate":
        data, problems = load_state(path)
        if data is None or problems:
            return _fail(problems)
        print(f"OK: {summary(data)}")
        return 0

    changes = {
        k.replace("_", "-"): v
        for k, v in (
            ("channel", args.channel),
            ("role", args.role),
            ("tid", args.tid),
            ("role_recover", args.role_recover),
            ("solution_id", args.solution_id),
        )
        if v is not None
    }
    if not changes:
        build_parser().error("set richiede almeno una opzione tra --channel --role --tid --role-recover --solution-id")

    data, problems = load_state(path)
    if data is None:
        if path.is_file():  # exists but unreadable: never overwrite it blindly
            return _fail(problems)
        data = {}
    if not path.parent.is_dir():
        return _fail([f"cartella inesistente: {path.parent}"])

    new = apply_set(data, changes)
    new_problems = validate(new)
    if new_problems:
        return _fail(new_problems)
    write_state(path, new)
    print(f"OK: {summary(new)}")
    return 0


def _setup_streams() -> None:
    for s in (sys.stdout, sys.stderr):
        if hasattr(s, "reconfigure"):
            s.reconfigure(encoding="utf-8")


if __name__ == "__main__":
    _setup_streams()
    sys.exit(main())
