#!/usr/bin/env python3
# Copyright (c) 2026 Stefano Vesco (IK0VCK) - CatSW. All rights reserved.
# Licensed under the MIT License. See LICENSE file in the project root for full license information.
"""Test di non-duplicazione su ToLlm.txt tra process-from-llm, process-zip-and-scripts e script figlio."""

from __future__ import annotations

import importlib.util
import io
import os
import sys
import tempfile
import unittest
from contextlib import redirect_stdout
from pathlib import Path
from unittest import mock

ROOT = Path(__file__).resolve().parents[3]
ARTIFACTS = ROOT / ".turbo-ai" / "artifacts"


def _load(name: str, file_name: str):
    spec = importlib.util.spec_from_file_location(name, ARTIFACTS / file_name)
    mod = importlib.util.module_from_spec(spec)
    sys.modules[name] = mod
    spec.loader.exec_module(mod)
    return mod


PZ = _load("process_zip_and_scripts_from_llm", "process-zip-and-scripts-from-llm.py")


class ProcessToLlmDedupTests(unittest.TestCase):
    def test_child_overwriting_to_llm_does_not_duplicate_output(self):
        with tempfile.TemporaryDirectory() as td:
            tmp = Path(td)
            to_llm = tmp / "ToLlm.txt"
            to_llm.write_text("=== header ===\n", encoding="utf-8", newline="\n")

            child = tmp / "child.py"
            child.write_text(
                "from pathlib import Path\n"
                "lines = ['COMPLETED_TID: 7.4', 'M  a.json', 'M  b.md', '.\\\\tais check-commit --tid 7.4']\n"
                "for l in lines:\n"
                "    print(l, flush=True)\n"
                f"Path({str(to_llm)!r}).write_text('\\n'.join(lines) + '\\n', encoding='utf-8')\n",
                encoding="utf-8",
                newline="\n",
            )

            buf = io.StringIO()
            with mock.patch.object(PZ, "TO_LLM_PATH", to_llm), redirect_stdout(buf):
                rc = PZ.run_and_capture([sys.executable, str(child)], cwd=tmp)

            self.assertEqual(rc, 0)
            content = to_llm.read_text(encoding="utf-8")
            self.assertTrue(content.startswith("=== header ==="))
            self.assertEqual(content.count("COMPLETED_TID: 7.4"), 1)
            self.assertEqual(content.count("M  a.json"), 1)
            self.assertEqual(content.count(".\\tais check-commit --tid 7.4"), 1)

    def test_managed_env_flag_set_for_child(self):
        with tempfile.TemporaryDirectory() as td:
            tmp = Path(td)
            to_llm = tmp / "ToLlm.txt"
            to_llm.write_text("=== header ===\n", encoding="utf-8", newline="\n")

            child = tmp / "child.py"
            child.write_text(
                "import os\n"
                "print('MANAGED=' + os.environ.get('TURBOAI_TO_LLM_MANAGED', ''))\n",
                encoding="utf-8",
                newline="\n",
            )
            buf = io.StringIO()
            with mock.patch.object(PZ, "TO_LLM_PATH", to_llm), redirect_stdout(buf):
                rc = PZ.run_and_capture([sys.executable, str(child)], cwd=tmp)
            self.assertEqual(rc, 0)
            self.assertIn("MANAGED=1", to_llm.read_text(encoding="utf-8"))

    def test_orchestrated_mode_preserves_header_and_skips_duplicate_completion(self):
        with tempfile.TemporaryDirectory() as td:
            tmp = Path(td)
            dl = tmp / "Downloads"
            dl.mkdir()
            to_llm = dl / "ToLlm.txt"
            to_llm.write_text("=== process-from-llm ===\n", encoding="utf-8", newline="\n")
            script = dl / "FromLlm-demo.py"
            script.write_text("print('HELLO_FROM_SCRIPT')\n", encoding="utf-8", newline="\n")
            temp_dir = tmp / "temp"

            buf = io.StringIO()
            with mock.patch.object(PZ, "DOWNLOADS_PATH", dl), \
                 mock.patch.object(PZ, "TO_LLM_PATH", to_llm), \
                 mock.patch.object(PZ, "TEMP_DIR", temp_dir), \
                 mock.patch.dict(os.environ, {"TURBOAI_ORCHESTRATED": "1"}), \
                 redirect_stdout(buf):
                rc = PZ.main()

            self.assertEqual(rc, 0)
            content = to_llm.read_text(encoding="utf-8")
            self.assertTrue(content.startswith("=== process-from-llm ==="))
            self.assertEqual(content.count("HELLO_FROM_SCRIPT"), 1)
            self.assertEqual(content.count("==> Esecuzione completata."), 0)


if __name__ == "__main__":
    unittest.main()
