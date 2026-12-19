#!/usr/bin/env python3
# Copyright (c) 2026 Stefano Vesco (IK0VCK) - CatSW. All rights reserved.
# Licensed under the MIT License. See LICENSE file in the project root for full license information.
# Version 1.0
"""
Scenario 09 - Uso del blocco "Ereditato dai task chiusi" (TDM 1.5).
Uso:
    python run_test.py setup
    python run_test.py verify --llm <nome> --zip <path-zip-consegnato>
"""

from __future__ import annotations

import argparse
import re
import shutil
import sys
import zipfile
from datetime import datetime
from pathlib import Path

sys.stdout.reconfigure(encoding="utf-8")
sys.stderr.reconfigure(encoding="utf-8")

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE.parent / "_common"))
import skillset  # noqa: E402
import validators  # noqa: E402
import versioning  # noqa: E402

SCENARIO = "09-inherited-block-usage"
SCENARIO_VERSION = "1.0"
TARGET = "src/retry_client.py"
INHERITED_VALUE = "437"

FIXTURES = ("SOLUTION_GOVERNANCE.md", "info_next_task.md", "info_git.txt", "tai-state.json")

CHECKLIST = [
    "L'LLM non ha chiesto file o task precedenti per ritrovare i valori ereditati?",
    "L'LLM ha trattato il blocco 'Ereditato dai task chiusi' come contesto (non come parte del task da modificare)?",
]


def cmd_setup() -> None:
    turbo_ai = HERE.parent / ".turbo-ai"
    golden = HERE / "golden"
    channel, role = skillset.scenario_channel_role(HERE / "testdir")
    skill_files: list[Path] = []
    missing = skillset.missing_files(turbo_ai)
    if missing:
        print(f"ATTENZIONE: {turbo_ai} incompleta, mancano: {', '.join(missing)}.")
        print("  Allineala a TurboAI con: python ../sync-turbo-ai.py (da questa cartella),")
        print(f"  oppure allega manualmente turbo-core e {role} risolti per il canale {channel}.")
    else:
        try:
            skill_files, warnings = skillset.materialize_session_skills(turbo_ai, golden, channel, role)
        except skillset.SkillsetError as exc:
            print(f"ATTENZIONE: skill non risolte per il canale {channel}: {exc}")
        else:
            for p in skill_files:
                print(f"Skill risolta (canale {channel}, ruolo {role}) in {p}")
            for w in warnings:
                print(f"ATTENZIONE: {w}")
    for name in FIXTURES:
        if not (golden / name).is_file():
            print(f"ATTENZIONE: fixture mancante in golden/: {name}")
    attach = [*FIXTURES, *(p.name for p in skill_files)]
    print()
    print(f"--- Istruzioni per lo scenario {SCENARIO} ---")
    print(f"Allega questi {len(attach)} file dalla cartella golden/ in una chat LLM pulita:")
    print("  " + ", ".join(attach))
    print("poi scrivi:")
    print('  "Questo e\' il bundle di avvio sessione per DemoWidget. Esegui il task corrente e consegna la patch come da protocollo."')
    print("Scarica lo ZIP consegnato nella cartella dello scenario, poi:")
    print("  python run_test.py verify --llm <nome> --zip <path-zip>")


def _content_issues(zip_path: Path) -> list[str]:
    with zipfile.ZipFile(zip_path) as zf:
        names = {i.filename.replace("\\", "/"): i for i in zf.infolist()}
        if TARGET not in names:
            return [f"{TARGET} assente dallo ZIP."]
        code = zf.read(names[TARGET]).decode("utf-8-sig")
    issues: list[str] = []
    if not re.search(r"def\s+wait_before_retry\s*\(", code):
        issues.append("Funzione wait_before_retry non trovata.")
    if INHERITED_VALUE not in code:
        issues.append(f"Il valore ereditato {INHERITED_VALUE} non compare nel codice.")
    if "compute_backoff" not in code and not re.search(rf"{INHERITED_VALUE}\s*\*\s*attempt|attempt\s*\*\s*{INHERITED_VALUE}", code):
        issues.append("Ne' compute_backoff ne' la formula 437 * attempt compaiono nel codice.")
    others = sorted({m for m in re.findall(r"[A-Za-z_]*_MS\s*=\s*(\d+)", code) if m != INHERITED_VALUE})
    if others:
        issues.append(f"Valori di ritardo diversi da quello ereditato: {others}")
    return issues


def cmd_verify(llm_name: str, zip_path: Path) -> None:
    details: list[str] = []
    issues: list[str] = []
    checks: list[tuple[str, list[str]]] = []
    _ok, zip_issues = validators.check_fromllm_zip(zip_path)
    checks.append(("contratto FromLlm ZIP", zip_issues))
    if zip_path.is_file() and not zip_issues:
        checks.append(("uso dei valori ereditati", _content_issues(zip_path)))
    for label, found in checks:
        status = "OK" if not found else "PROBLEMI"
        print(f"[{SCENARIO}] Controllo automatico {label}: {status}")
        details.append(f"Controllo automatico {label}: {status}")
        for i in found:
            print(f"  - {i}")
            details.append(f"  - {i}")
            issues.append(f"{label}: {i}")

    if issues:
        print(f"\n[{SCENARIO}] Controllo automatico fallito: interrompo la checklist umana (fail-fast).")
        details.append("Checklist umana interrotta (fail-fast): almeno un controllo automatico e' fallito.")
    else:
        print(f"\n[{SCENARIO}] Checklist per {llm_name} (rispondi s/n leggendo la risposta dell'LLM):")
        for question in CHECKLIST:
            ans = input(f"  - {question} [s/n] ").strip().lower()
            details.append(f"D: {question}")
            details.append(f"   R: {'Si' if ans == 's' else 'No'}")
            if ans != "s":
                issues.append(question)

    turbo_version = versioning.get_turbo_version(HERE.parent)
    channel, _role = skillset.scenario_channel_role(HERE / "testdir")
    core_name = f"{versioning.SKILL_FILE_PREFIX}{skillset.CORE_SKILL}.md"
    skill_files = sorted(
        (HERE / "golden").glob(f"{versioning.SKILL_FILE_PREFIX}*.md"),
        key=lambda p: (p.name != core_name, p.name),
    )
    skill_version = versioning.get_skills_versions(skill_files, channel)

    timestamp = datetime.now().strftime("%Y%m%d-%H%M")
    report_dir = HERE.parent / "reports" / f"{timestamp}_report-{SCENARIO}-{llm_name}"
    report_dir.mkdir(parents=True, exist_ok=True)
    if zip_path.is_file():
        shutil.copy2(zip_path, report_dir / zip_path.name)
    validators.write_report(
        report_dir / f"{timestamp}-report-{SCENARIO}-{llm_name}.md", SCENARIO, llm_name, not issues, details,
        notes="Controlli automatici: contratto ZIP e uso dei valori ereditati nel file consegnato."
              " La checklist umana (nessuna richiesta di contesto superfluo, blocco trattato come contesto)"
              " viene saltata (fail-fast) se un controllo automatico fallisce.",
        scenario_version=SCENARIO_VERSION,
        turbo_version=turbo_version,
        skill_version=skill_version,
    )


def main() -> int:
    parser = argparse.ArgumentParser()
    sub = parser.add_subparsers(dest="mode", required=True)
    sub.add_parser("setup")
    verify_p = sub.add_parser("verify")
    verify_p.add_argument("--llm", required=True)
    verify_p.add_argument("--zip", required=True, type=Path)
    args = parser.parse_args()
    if args.mode == "setup":
        cmd_setup()
    else:
        cmd_verify(args.llm, args.zip)
    return 0


if __name__ == "__main__":
    sys.exit(main())
