#!/usr/bin/env python3
# Copyright (c) 2026 Stefano Vesco (IK0VCK) - CatSW. All rights reserved.
# Licensed under the MIT License. See LICENSE file in the project root for full license information.
# Version 1.2
"""
Ricava le versioni da registrare nei report a partire dal front-matter di
file esistenti, senza mai chiederle interattivamente:

- versione TurboAI: campo `versione-turbo-ai` nel front-matter di
  <TurboAiWorkingRoot>/.turbo-ai/README.md
- versione skill di sessione: campo `version` nel front-matter dei file
  info_skill_<nome>.md (turbo-core e ruolo, risolti per canale) messi in
  golden/ da `run_test.py setup`

ASSUNZIONE DA CONFERMARE: il path esatto di .turbo-ai/README.md.
Se la versione TurboAI vive altrove, aggiorna solo TURBO_README_REL sotto.
"""

from __future__ import annotations

import re
from pathlib import Path
from typing import Iterable

TURBO_README_REL = Path(".turbo-ai") / "README.md"
TURBO_VERSION_KEY = "versione-turbo-ai"
SKILL_VERSION_KEY = "version"
SKILL_FILE_PREFIX = "info_skill_"

FRONTMATTER_RE = re.compile(r"^---\s*\n(.*?)\n---\s*\n", re.DOTALL)


def _read_frontmatter(path: Path) -> dict[str, str]:
    if not path.is_file():
        return {}
    text = path.read_text(encoding="utf-8-sig").replace("\r\n", "\n")
    m = FRONTMATTER_RE.match(text)
    if not m:
        return {}
    fm: dict[str, str] = {}
    for line in m.group(1).splitlines():
        if ":" in line:
            key, _, value = line.partition(":")
            fm[key.strip()] = value.strip().strip('"').strip("'")
    return fm


def get_turbo_version(turbo_ai_working_root: Path) -> str:
    """Legge 'versione-turbo-ai' dal front-matter di .turbo-ai/README.md.
    Ritorna stringa vuota se il file o il campo non ci sono (mai un'eccezione)."""
    readme = turbo_ai_working_root / TURBO_README_REL
    return _read_frontmatter(readme).get(TURBO_VERSION_KEY, "")


def get_skill_version(skill_file: Path) -> str:
    """Legge 'version' dal front-matter del file skill indicato.
    Ritorna stringa vuota se il file o il campo non ci sono (mai un'eccezione)."""
    return _read_frontmatter(skill_file).get(SKILL_VERSION_KEY, "")


def get_skills_versions(skill_files: Iterable[Path], channel: str = "") -> str:
    """Versioni delle skill di sessione, es. 'canale B: turbo-core 3.0.2, plan-executor 1.1.0'.
    Il nome e' ricavato da info_skill_<nome>.md. Stringa vuota se non ci sono file."""
    parts: list[str] = []
    for f in skill_files:
        f = Path(f)
        name = f.stem[len(SKILL_FILE_PREFIX):] if f.stem.startswith(SKILL_FILE_PREFIX) else f.stem
        version = get_skill_version(f)
        parts.append(f"{name} {version}" if version else f"{name} (versione non rilevata)")
    text = ", ".join(parts)
    return f"canale {channel}: {text}" if channel and text else text
