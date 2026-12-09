#!/usr/bin/env python3
# Copyright (c) 2026 Stefano Vesco (IK0VCK) - CatSW. All rights reserved.
# Licensed under the MIT License. See LICENSE file in the project root for full license information.
# Version 1.0
"""
Resolve a skill file by channel: skills/<channel>/<name>.md, else skills/default/<name>.md.

Usage:
    resolve-skills.py --channel C --name N [--skills-dir DIR]
    resolve-skills.py --list-channels [--skills-dir DIR]

--channel/--name print the resolved path. --list-channels prints the
subfolders of skills/ except `default`, sorted.
Importable: resolve(channel, name, skills_dir=None), list_channels(skills_dir=None).

Exit codes: 0 ok; 1 wrong usage; 2 error (`[TAI-DIAG] ERROR Rnn: ...` on stderr):
R01 not resolved, R02 invalid channel or name, R03 skills folder missing.
"""

from __future__ import annotations

import argparse
import re
import sys
from pathlib import Path
from typing import List, Optional

DEFAULT = "default"
_TOKEN_RE = re.compile(r"^[A-Za-z0-9][A-Za-z0-9._-]*$")


class ResolveError(Exception):
    def __init__(self, code: str, message: str):
        super().__init__(f"{code}: {message}")
        self.code = code
        self.message = message


def default_skills_dir() -> Path:
    return Path(__file__).resolve().parent.parent / "skills"


def _skills_dir(skills_dir: Optional[Path]) -> Path:
    d = Path(skills_dir) if skills_dir else default_skills_dir()
    if not d.is_dir():
        raise ResolveError("R03", f"cartella skills assente: {d}")
    return d


def list_channels(skills_dir: Optional[Path] = None) -> List[str]:
    d = _skills_dir(skills_dir)
    return sorted(p.name for p in d.iterdir()
                  if p.is_dir() and p.name != DEFAULT and not p.name.startswith("."))


def resolve(channel: str, name: str, skills_dir: Optional[Path] = None) -> Path:
    if isinstance(name, str) and name.endswith(".md"):
        name = name[:-3]
    for label, value in (("channel", channel), ("name", name)):
        if not isinstance(value, str) or not _TOKEN_RE.match(value):
            raise ResolveError("R02", f"{label} non valido: {value!r}")
    d = _skills_dir(skills_dir)
    for folder in (channel, DEFAULT):
        p = d / folder / f"{name}.md"
        if p.is_file():
            return p
    raise ResolveError(
        "R01",
        f"skill {name!r} non risolta per il canale {channel!r}: "
        f"assente in skills/{channel}/ e in skills/{DEFAULT}/",
    )


class _Parser(argparse.ArgumentParser):
    def error(self, message):  # exit 1 (2 means resolution error)
        self.print_usage(sys.stderr)
        print(f"{self.prog}: error: {message}", file=sys.stderr)
        sys.exit(1)


def build_parser() -> argparse.ArgumentParser:
    p = _Parser(prog="resolve-skills.py", description="Resolve skills by channel with default fallback.")
    p.add_argument("--channel", help="channel (subfolder of skills/)")
    p.add_argument("--name", help="skill name without extension")
    p.add_argument("--list-channels", action="store_true", help="list channels (skills/ subfolders except default)")
    p.add_argument("--skills-dir", help="skills folder (default: <.turbo-ai>/skills)")
    return p


def main(argv=None) -> int:
    p = build_parser()
    args = p.parse_args(argv)
    if args.list_channels:
        if args.channel or args.name:
            p.error("--list-channels non si combina con --channel/--name")
    elif not (args.channel and args.name):
        p.error("servono --channel e --name (oppure --list-channels)")
    try:
        if args.list_channels:
            for c in list_channels(args.skills_dir):
                print(c)
        else:
            print(resolve(args.channel, args.name, args.skills_dir))
    except ResolveError as e:
        print(f"[TAI-DIAG] ERROR {e.code}: {e.message}", file=sys.stderr)
        return 2
    return 0


def _setup_streams() -> None:
    for s in (sys.stdout, sys.stderr):
        if hasattr(s, "reconfigure"):
            s.reconfigure(encoding="utf-8")


if __name__ == "__main__":
    _setup_streams()
    sys.exit(main())
