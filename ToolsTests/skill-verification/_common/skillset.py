#!/usr/bin/env python3
# Copyright (c) 2026 Stefano Vesco (IK0VCK) - CatSW. All rights reserved.
# Licensed under the MIT License. See LICENSE file in the project root for full license information.
# Version 1.1
"""
Risoluzione delle skill di sessione per gli scenari di skill-verification
(layout M2: skills/<canale>/<nome>.md con fallback su skills/default/).

Riusa resolve-skills.py e startup-llm-session.py (espansione degli <include>)
della .turbo-ai indicata, senza reimplementarli: le skill materializzate
sono quelle che l'avvio reale produrrebbe (info_skill_<nome>.md).
"""

from __future__ import annotations

import importlib.util
import json
import sys
from pathlib import Path

CORE_SKILL = "turbo-core"
DEFAULT_CHANNEL = "B"
DEFAULT_ROLE = "plan-executor"
SKILL_OUT_PREFIX = "info_skill_"

# Necessari al setup (risoluzione + espansione include).
SETUP_FILES = (
    "artifacts/resolve-skills.py",
    "artifacts/startup-llm-session.py",
)
SETUP_DIRS = ("skills",)

# Insieme completo di M2 richiesto dall'avvio (usato da sync-turbo-ai.py).
SYNC_FILES = (
    "README.md",
    "artifacts/resolve-skills.py",
    "artifacts/tai-state.py",
    "artifacts/propagated.py",
    "artifacts/startup-llm-session.py",
    "artifacts/extract-next-task.py",
    "artifacts/extract-latest-changelog.py",
)
SYNC_DIRS = ("skills",)


class SkillsetError(Exception):
    pass


def missing_files(turbo_ai: Path) -> list[str]:
    """Elementi necessari al setup assenti in `turbo_ai` (vuoto = tutto presente)."""
    missing = [rel for rel in SETUP_FILES if not (turbo_ai / rel).is_file()]
    missing += [f"{d}/" for d in SETUP_DIRS if not (turbo_ai / d).is_dir()]
    return missing


def scenario_channel_role(testdir: Path) -> tuple[str, str]:
    """(channel, role) dello scenario: da <testdir>/.ai-context/tai-state.json se presente
    e leggibile, altrimenti i default (canale B, ruolo plan-executor)."""
    channel, role = DEFAULT_CHANNEL, DEFAULT_ROLE
    state = Path(testdir) / ".ai-context" / "tai-state.json"
    if not state.is_file():
        return channel, role
    try:
        data = json.loads(state.read_text(encoding="utf-8-sig"))
    except (OSError, ValueError):
        return channel, role
    if isinstance(data, dict):
        c, r = data.get("channel"), data.get("role")
        if isinstance(c, str) and c.strip():
            channel = c.strip()
        if isinstance(r, str) and r.strip():
            role = r.strip()
    return channel, role


def _load(path: Path, mod_name: str):
    spec = importlib.util.spec_from_file_location(mod_name, path)
    mod = importlib.util.module_from_spec(spec)
    sys.modules[mod_name] = mod  # richiesto da dataclass + annotations
    spec.loader.exec_module(mod)
    return mod


def materialize_session_skills(
    turbo_ai: Path, out_dir: Path, channel: str, role: str
) -> tuple[list[Path], list[str]]:
    """Scrive in out_dir info_skill_turbo-core.md e info_skill_<role>.md (include espansi)
    risolti per `channel`. Ritorna (file scritti, avvisi). Il ruolo non risolvibile e'
    un avviso (solo il core), come all'avvio; core non risolvibile o include invalido
    e' SkillsetError."""
    turbo_ai = Path(turbo_ai)
    skills_dir = turbo_ai / "skills"
    try:
        rs = _load(turbo_ai / "artifacts" / "resolve-skills.py", "tv_resolve_skills")
        ss = _load(turbo_ai / "artifacts" / "startup-llm-session.py", "tv_startup_llm_session")
    except Exception as exc:  # noqa: BLE001 - qualunque errore di import e' bloccante
        raise SkillsetError(f"script di avvio non caricabili: {exc}") from exc

    out_dir = Path(out_dir)
    out_dir.mkdir(parents=True, exist_ok=True)
    for old in out_dir.glob(f"{SKILL_OUT_PREFIX}*.md"):
        old.unlink()

    written: list[Path] = []
    warnings: list[str] = []
    names = [CORE_SKILL] if role == CORE_SKILL else [CORE_SKILL, role]
    for name in names:
        try:
            src = rs.resolve(channel, name, skills_dir)
        except rs.ResolveError as exc:
            if name == CORE_SKILL:
                raise SkillsetError(f"{CORE_SKILL} non risolta per il canale {channel!r}: {exc.message}") from exc
            warnings.append(f"ruolo {role!r} non risolto per il canale {channel!r}: caricato solo {CORE_SKILL}")
            continue
        out = out_dir / f"{SKILL_OUT_PREFIX}{name}.md"
        try:
            ss.materialize_skill(src, out, skills_dir)
        except ss.IncludeError as exc:
            raise SkillsetError(exc.diag_line()) from exc
        written.append(out)
    return written, warnings
