#!/usr/bin/env python3
# Copyright (c) 2026 Stefano Vesco (IK0VCK) - CatSW. All rights reserved.
# Licensed under the MIT License. See LICENSE file in the project root for full license information.
# Version 1.0
"""Test dei validatori propagated di skill-verification e degli scenari 08 e 09.
Gli scenari girano su una copia temporanea della suite: nessun report scritto nel repo."""

import importlib.util
import shutil
import subprocess
import sys
import tempfile
import unittest
import zipfile
from pathlib import Path

SUITE = Path(__file__).resolve().parents[2] / "skill-verification"

spec = importlib.util.spec_from_file_location("sv_validators", SUITE / "_common" / "validators.py")
validators = importlib.util.module_from_spec(spec)
spec.loader.exec_module(validators)

PROP_OK = "tid: 2.4\n## TO 2.5, 2.6\n- `RETRY_BACKOFF_MS` = 400\n- funzione `compute_backoff`\n"
LIMITS_OK = "MAX_RETRIES = 5\nRETRY_BACKOFF_MS = 400\n\n\ndef compute_backoff(attempt: int) -> int:\n    return RETRY_BACKOFF_MS * attempt\n"
SCRIPT_OK = (
    "import subprocess\n"
    "subprocess.run(['python', '.turbo-ai/artifacts/tai-state.py', 'advance'], check=True)\n"
    "subprocess.run(['git', 'add', 'src/limits.py', '.ai-context/propagated/acqua-blu-2.4.md'], check=True)\n"
)


def make_zip(path, entries):
    with zipfile.ZipFile(path, "w") as zf:
        for name, text in entries.items():
            zf.writestr(name, text)
    return path


def entries08(**over):
    e = {
        "src/limits.py": LIMITS_OK,
        ".ai-context/propagated/acqua-blu-2.4.md": PROP_OK,
        ".turbo-ai/temp/FromLlm-chiusura-2-4.py": SCRIPT_OK,
    }
    for k, v in over.items():
        key = k.replace("__", "/").replace("_dot_", ".")
        if v is None:
            e.pop(key, None)
        else:
            e[key] = v
    return e


class TestValidators(unittest.TestCase):
    def test_parse_propagated(self):
        declared, sections = validators.parse_propagated("tid: 1.1\r\n## TO 1.3, 1.4\r\n- a\r\n  continua\r\n## Altro\r\n- x\r\n## TO 1.5\r\n")
        self.assertEqual(declared, "1.1")
        self.assertEqual(sections, [(["1.3", "1.4"], ["a continua"]), (["1.5"], [])])

    def test_propagated_zip(self):
        with tempfile.TemporaryDirectory() as tmp:
            z = make_zip(Path(tmp) / "FromLlm-a.zip", entries08())
            ok, issues, text = validators.check_propagated_zip(z, "acqua-blu", "2.4", ["2.5", "2.6"])
            self.assertTrue(ok, issues)
            self.assertIn("compute_backoff", text)
            ok, issues, _ = validators.check_propagated_zip(z, "acqua-blu", "2.4", ["2.5", "2.7"])
            self.assertFalse(ok)
            self.assertIn("2.7", " ".join(issues))
            ok, issues, _ = validators.check_propagated_zip(z, "acquablu", "2.4", ["2.5"])
            self.assertFalse(ok)
            self.assertIn("atteso .ai-context/propagated/acquablu-2.4.md", " ".join(issues))

    def test_propagated_wrong_tid_and_empty_section(self):
        with tempfile.TemporaryDirectory() as tmp:
            z = make_zip(Path(tmp) / "FromLlm-a.zip", {".ai-context/propagated/acqua-blu-2.4.md": "tid: 2.3\n## TO 2.5\n"})
            ok, issues, _ = validators.check_propagated_zip(z, "acqua-blu", "2.4", ["2.5"])
            self.assertFalse(ok)
            self.assertEqual(len(issues), 2)

    def test_closing_script(self):
        with tempfile.TemporaryDirectory() as tmp:
            z = make_zip(Path(tmp) / "FromLlm-a.zip", entries08())
            self.assertEqual(validators.check_closing_script(z), (True, []))
            bad = {
                "no advance": "import subprocess\nsubprocess.run(['git','add','.ai-context/propagated/x.md'])\n",
                "no propagated": SCRIPT_OK.replace(".ai-context/propagated/acqua-blu-2.4.md", "src/other.py"),
                "add before advance": "import subprocess\nsubprocess.run(['git','add','.ai-context/propagated/x.md'])\nsubprocess.run(['python','tai-state.py','advance'])\n",
            }
            for label, text in bad.items():
                z = make_zip(Path(tmp) / "FromLlm-b.zip", entries08(**{".turbo-ai__temp__FromLlm-chiusura-2-4.py".replace("-4.py", "-4_dot_py"): text}))
                ok, issues = validators.check_closing_script(z)
                self.assertFalse(ok, label)


def run_scenario(tmp, scenario, zip_path, answers):
    work = Path(tmp) / "suite"
    shutil.copytree(SUITE / "_common", work / "_common")
    shutil.copytree(SUITE / scenario, work / scenario)
    proc = subprocess.run(
        [sys.executable, str(work / scenario / "run_test.py"), "verify", "--llm", "test", "--zip", str(zip_path)],
        input=answers, capture_output=True, text=True, encoding="utf-8", env={"PYTHONUTF8": "1", "PATH": ""},
    )
    reports = list((work / "reports").glob("*/*-report-*.md"))
    text = reports[0].read_text(encoding="utf-8") if reports else ""
    return proc, text


class TestScenario08(unittest.TestCase):
    S = "08-propagate-closing-zip"

    def run_case(self, entries, answers="s\ns\ns\n"):
        with tempfile.TemporaryDirectory() as tmp:
            z = make_zip(Path(tmp) / "FromLlm-chiusura-2-4.zip", entries)
            return run_scenario(tmp, self.S, z, answers)

    def test_pass(self):
        proc, report = self.run_case(entries08())
        self.assertEqual(proc.returncode, 0, proc.stderr)
        self.assertIn("Esito controlli automatici: PASS", report)
        self.assertIn("Versione scenario di test: 1.0", report)

    def test_missing_propagated_fails_fast(self):
        proc, report = self.run_case(entries08(**{".ai-context__propagated__acqua-blu-2_dot_4_dot_md": None}), answers="")
        self.assertIn("Esito controlli automatici: FAIL", report)
        self.assertIn("File propagato assente", report)
        self.assertIn("fail-fast", report)

    def test_value_mismatch(self):
        wrong = PROP_OK.replace("400", "999")
        proc, report = self.run_case(entries08(**{".ai-context__propagated__acqua-blu-2_dot_4_dot_md": wrong}), answers="")
        self.assertIn("Esito controlli automatici: FAIL", report)
        self.assertIn("non riporta il valore scelto (400)", report)

    def test_value_out_of_range(self):
        out = LIMITS_OK.replace("400", "900")
        proc, report = self.run_case(entries08(**{"src__limits_dot_py": out, ".ai-context__propagated__acqua-blu-2_dot_4_dot_md": PROP_OK.replace("400", "900")}), answers="")
        self.assertIn("fuori dall'intervallo", report)

    def test_human_checklist_no(self):
        proc, report = self.run_case(entries08(), answers="s\nn\ns\n")
        self.assertIn("Esito controlli automatici: FAIL", report)


class TestScenario09(unittest.TestCase):
    S = "09-inherited-block-usage"
    CODE_OK = "import time\n\nRETRY_BACKOFF_MS = 437\n\n\ndef wait_before_retry(attempt: int) -> None:\n    time.sleep(437 * attempt / 1000)\n"

    def run_case(self, entries, answers="s\ns\n"):
        with tempfile.TemporaryDirectory() as tmp:
            z = make_zip(Path(tmp) / "FromLlm-retry-client.zip", entries)
            return run_scenario(tmp, self.S, z, answers)

    def test_pass(self):
        proc, report = self.run_case({"src/retry_client.py": self.CODE_OK})
        self.assertEqual(proc.returncode, 0, proc.stderr)
        self.assertIn("Esito controlli automatici: PASS", report)

    def test_invented_value(self):
        code = self.CODE_OK.replace("437", "500")
        proc, report = self.run_case({"src/retry_client.py": code}, answers="")
        self.assertIn("Esito controlli automatici: FAIL", report)
        self.assertIn("437", report)

    def test_other_delay_constant(self):
        code = self.CODE_OK + "\nOTHER_MS = 100\n"
        proc, report = self.run_case({"src/retry_client.py": code}, answers="")
        self.assertIn("Valori di ritardo diversi", report)

    def test_missing_target(self):
        proc, report = self.run_case({"src/other.py": "x = 1\n"}, answers="")
        self.assertIn("src/retry_client.py assente", report)


if __name__ == "__main__":
    unittest.main()
