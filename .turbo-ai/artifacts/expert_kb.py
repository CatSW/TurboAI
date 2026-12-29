#!/usr/bin/env python3
# Copyright (c) 2026 Stefano Vesco (IK0VCK) - CatSW. All rights reserved.
# Licensed under the MIT License. See LICENSE file in the project root for full license information.
# Version 1.0
"""Freshness della KB primaria della solution: missing | fresh | stale (filtro anti-rumore)."""

from __future__ import annotations

import re
import subprocess
import sys
from dataclasses import dataclass
from pathlib import Path, PurePosixPath

KB_REL = ".ai-context/EXPERT_KB.md"
DIAG_CODE = "K01"
MARKER_RE = re.compile(r"^<!--[ \t]*expert-kb-baseline:[ \t]*([0-9a-fA-F]{7,40})[ \t]*-->[ \t]*$", re.MULTILINE)

_DOC_SUFFIXES = {".md", ".txt", ".pdf", ".png", ".jpg", ".jpeg"}
_NOISE_NAMES = {"expert_kb.md", "tai-state.json", "ls.txt", "tollm.txt", "license"}
_NOISE_NAME_RE = re.compile(r"^(changelog.*\.md|readme.*\.md|piano.*\.md|context-(request|out)-.*\.md)$")
_NOISE_PREFIXES = (
    ".ai-context/info_start_session/",
    ".ai-context/propagated/",
    ".ai-context/doc-notes/",
    ".ai-context/temp/",
    ".ai-context/pianicompletati/",
    ".turbo-ai/temp/",
    ".turbo-ai/history/",
    ".turbo-ai/output/",
)
# cartelle di milestone accanto al piano (.ai-context/<alias>/...); spec/ resta rilevante
_PLAN_FOLDER_RE = re.compile(r"^\.ai-context/(?!spec/)[^/]+/")


@dataclass(frozen=True)
class KbStatus:
    state: str
    reason: str
    baseline: str = ""
    commits: tuple[str, ...] = ()


def is_noise(rel: str) -> bool:
    path = PurePosixPath(rel.replace("\\", "/").lower())
    text = path.as_posix()
    if path.name in _NOISE_NAMES or _NOISE_NAME_RE.match(path.name):
        return True
    if text.startswith(_NOISE_PREFIXES) or _PLAN_FOLDER_RE.match(text):
        return True
    return path.suffix in _DOC_SUFFIXES and bool({"documentation", "docs"} & set(path.parts[:-1]))


def _git(root: Path, *args: str) -> str:
    result = subprocess.run(
        ["git", "-c", "core.quotepath=false", *args],
        cwd=root,
        capture_output=True,
        text=True,
        encoding="utf-8",
        errors="replace",
    )
    if result.returncode != 0:
        raise RuntimeError(result.stderr.strip() or f"git exit {result.returncode}")
    return result.stdout


def kb_status(root: Path, kb_rel: str = KB_REL) -> KbStatus:
    kb_path = Path(root) / kb_rel
    if not kb_path.is_file():
        return KbStatus("missing", f"{kb_rel} assente")
    try:
        match = MARKER_RE.search(kb_path.read_text(encoding="utf-8-sig"))
        if match is None:
            return KbStatus("stale", "marker baseline assente")
        baseline = match.group(1)
        _git(root, "merge-base", "--is-ancestor", baseline, "HEAD")
        # il commit che ha introdotto il marker allinea la KB: non puo' citare il proprio SHA
        covered = set(
            _git(root, "log", "--format=%H", f"-Sexpert-kb-baseline: {baseline}", f"{baseline}..HEAD", "--", kb_rel)
            .split()[-1:]
        )
        log = _git(
            root, "log", "--relative", "--no-renames", "--name-only",
            "--format=%x01%H%x09%h %s", f"{baseline}..HEAD",
        )
    except (OSError, UnicodeDecodeError, RuntimeError) as exc:
        return KbStatus("stale", f"baseline non verificabile: {' '.join(str(exc).split())}")

    relevant: list[str] = []
    for chunk in log.split("\x01")[1:]:
        head, *files = chunk.splitlines()
        full, _, label = head.partition("\t")
        if full not in covered and any(f and not is_noise(f) for f in files):
            relevant.append(label)
    if relevant:
        return KbStatus(
            "stale", f"{len(relevant)} commit su logica/dati dopo {baseline}", baseline, tuple(relevant)
        )
    return KbStatus("fresh", f"nessun commit su logica/dati dopo {baseline}", baseline)


def diag_text(status: KbStatus) -> str:
    """Righe [TAI-DIAG] per missing/stale; "" se fresh."""
    if status.state == "fresh":
        return ""
    severity = "ERROR" if status.state == "missing" else "WARNING"
    detail = status.reason
    if status.commits:
        detail += ": " + "; ".join(status.commits[:5])
    return (
        f"[TAI-DIAG] {severity} {DIAG_CODE}: KB primaria {status.state}: {detail}\n"
        "[TAI-DIAG] ACTION: chiedere conferma per .\\tais enter-role prepare-expert-system\n"
    )


def main() -> int:
    for stream in (sys.stdout, sys.stderr):
        stream.reconfigure(encoding="utf-8")
    status = kb_status(Path(__file__).resolve().parents[2])
    print(f"expert-kb: {status.state} - {status.reason}")
    for commit in status.commits:
        print(f"  {commit}")
    return 0


if __name__ == "__main__":
    sys.exit(main())
