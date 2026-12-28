#!/usr/bin/env python3
# Copyright (c) 2026 Stefano Vesco (IK0VCK) - CatSW. All rights reserved.
# Licensed under the MIT License.
"""Riconoscimento dei download AI Studio `Generated File *.x-python`."""
import importlib.util
import sys
import tempfile
import unittest
from pathlib import Path

_PATH = Path(__file__).resolve().parents[2] / ".turbo-ai" / "artifacts" / "aistudio-rename.py"
_SPEC = importlib.util.spec_from_file_location("aistudio_rename_xpy", _PATH)
mod = importlib.util.module_from_spec(_SPEC)
sys.modules[_SPEC.name] = mod
_SPEC.loader.exec_module(mod)

NAME = "Generated File December 28, 2026 - 11_00PM.x-python"


class XPythonCandidateTests(unittest.TestCase):
    def test_accepted_names(self):
        for name in (NAME, "Generated File abc (1).x-python"):
            with self.subTest(name=name):
                self.assertTrue(mod.is_candidate_name(name))

    def test_rejected_names(self):
        for name in ("Generated File a.octet-stream", "Generated File a.py",
                     "Generated File a.x-python.crdownload", "altro.x-python",
                     "ai_studio_code.x-python"):
            with self.subTest(name=name):
                self.assertFalse(mod.is_candidate_name(name))

    def test_marker_renames_to_fromc(self):
        with tempfile.TemporaryDirectory() as tmp:
            body = b"# filename: FromC-demo.py\nprint(1)\n"
            (Path(tmp) / NAME).write_bytes(body)
            results = mod.process(Path(tmp))
            self.assertEqual([r.error for r in results], [None])
            self.assertEqual((Path(tmp) / "FromC-demo.py").read_bytes(), body)
            self.assertFalse((Path(tmp) / NAME).exists())

    def test_without_marker_is_untouched(self):
        with tempfile.TemporaryDirectory() as tmp:
            (Path(tmp) / NAME).write_bytes(b"print(1)\n")
            self.assertEqual(mod.process(Path(tmp)), [])
            self.assertTrue((Path(tmp) / NAME).exists())


if __name__ == "__main__":
    unittest.main()
