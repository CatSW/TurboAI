#!/usr/bin/env python3
# Copyright (c) 2026 Stefano Vesco (IK0VCK) - CatSW. All rights reserved.
# Licensed under the MIT License. See LICENSE file in the project root for full license information.
# Version 1.0
"""
Allinea la copia parziale di .turbo-ai usata da skill-verification a quella di
TurboAI, limitatamente ai file che l'avvio di sessione (M2) richiede:
README.md (versione TurboAI), skills/ (sostituita per intero, niente skill
orfane) e gli script di artifacts/ per risoluzione skill, stato e avvio.
Non tocca altri file della destinazione (watcher, config, ContextBundler).

Uso:
    python sync-turbo-ai.py [--target DIR] [--dry-run]

--target: .turbo-ai da aggiornare (default: <skill-verification>/.turbo-ai;
          per una testdir isolata: <scenario>/testdir/.turbo-ai).
Exit code: 0 ok; 1 sorgente incompleta o destinazione non valida.
"""

from __future__ import annotations

import argparse
import shutil
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent / "_common"))
import skillset  # noqa: E402

for _stream in (sys.stdout, sys.stderr):
    if hasattr(_stream, "reconfigure"):
        _stream.reconfigure(encoding="utf-8")

HERE = Path(__file__).resolve().parent
SOURCE = HERE.parents[1] / ".turbo-ai"  # <TurboAiWorkingRoot>/.turbo-ai
TO_LLM_PATH = Path.home() / "Downloads" / "ToLlm.txt"


def log(msg: str) -> None:
    print(msg)
    with TO_LLM_PATH.open("a", encoding="utf-8", newline="\n") as f:
        f.write(msg + "\n")


def main() -> int:
    parser = argparse.ArgumentParser(description="Allinea la .turbo-ai parziale di skill-verification a TurboAI (M2).")
    parser.add_argument("--target", default=str(HERE / ".turbo-ai"))
    parser.add_argument("--dry-run", action="store_true")
    args = parser.parse_args()

    TO_LLM_PATH.parent.mkdir(parents=True, exist_ok=True)
    TO_LLM_PATH.write_text("", encoding="utf-8", newline="\n")

    target = Path(args.target).resolve()
    if not SOURCE.is_dir():
        log(f"ERRORE: sorgente non trovata: {SOURCE}")
        return 1
    if target == SOURCE.resolve():
        log("ERRORE: destinazione uguale alla sorgente.")
        return 1

    missing = [rel for rel in skillset.SYNC_FILES if not (SOURCE / rel).is_file()]
    missing += [f"{d}/" for d in skillset.SYNC_DIRS if not (SOURCE / d).is_dir()]
    if missing:
        log(f"ERRORE: sorgente incompleta ({SOURCE}), mancano: {', '.join(missing)}")
        return 1

    prefix = "[dry-run] " if args.dry_run else ""
    log(f"{prefix}Sorgente:      {SOURCE}")
    log(f"{prefix}Destinazione:  {target}")
    for rel in skillset.SYNC_FILES:
        dst = target / rel
        log(f"{prefix}file   {rel}" + ("" if dst.is_file() else " (nuovo)"))
        if not args.dry_run:
            dst.parent.mkdir(parents=True, exist_ok=True)
            shutil.copy2(SOURCE / rel, dst)
    for rel in skillset.SYNC_DIRS:
        dst = target / rel
        log(f"{prefix}cartella {rel}/ (sostituita per intero)")
        if not args.dry_run:
            if dst.exists():
                shutil.rmtree(dst)
            shutil.copytree(SOURCE / rel, dst)

    log("Fatto." if not args.dry_run else "Dry-run completato: nessun file modificato.")
    return 0


if __name__ == "__main__":
    sys.exit(main())
