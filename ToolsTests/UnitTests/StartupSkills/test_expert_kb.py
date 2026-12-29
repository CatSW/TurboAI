#!/usr/bin/env python3
# Copyright (c) 2026 Stefano Vesco (IK0VCK) - CatSW. All rights reserved.
# Licensed under the MIT License. See LICENSE file in the project root for full license information.
"""Test 7.11: freschezza della KB primaria e auto-inclusione per expert-system."""

from __future__ import annotations

import importlib.util
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path

ARTIFACTS = Path(__file__).resolve().parents[3] / ".turbo-ai" / "artifacts"


def _load(name: str, file_name: str):
    spec = importlib.util.spec_from_file_location(name, ARTIFACTS / file_name)
    mod = importlib.util.module_from_spec(spec)
    sys.modules[name] = mod
    spec.loader.exec_module(mod)
    return mod


K = _load("expert_kb", "expert_kb.py")
S = _load("startup_llm_session_kb", "startup-llm-session.py")


class RepoCase(unittest.TestCase):
    def setUp(self):
        self._td = tempfile.TemporaryDirectory()
        self.addCleanup(self._td.cleanup)
        self.root = Path(self._td.name)
        self.git("init", "-q")
        self.base = self.commit({"src/app.py": "1\n"})

    def git(self, *args: str) -> str:
        cmd = ["git", "-c", "user.name=t", "-c", "user.email=t@t", "-c", "commit.gpgsign=false", *args]
        return subprocess.run(cmd, cwd=self.root, check=True, capture_output=True, text=True).stdout.strip()

    def commit(self, files: dict[str, str]) -> str:
        for rel, text in files.items():
            path = self.root / rel
            path.parent.mkdir(parents=True, exist_ok=True)
            path.write_text(text, encoding="utf-8", newline="\n")
        self.git("add", "-A")
        self.git("commit", "-q", "-m", "c")
        return self.git("rev-parse", "HEAD")

    def marker(self, sha: str) -> str:
        return f"# KB\n<!-- expert-kb-baseline: {sha} -->\n"

    def state(self) -> str:
        return K.kb_status(self.root).state


class FreshnessTests(RepoCase):
    def test_missing(self):
        self.assertEqual(self.state(), "missing")
        self.assertIn("ERROR K01", K.diag_text(K.kb_status(self.root)))

    def test_commit_introducing_marker_is_covered(self):
        self.commit({K.KB_REL: self.marker(self.base), "src/app.py": "2\n"})
        self.assertEqual(self.state(), "fresh")
        self.assertEqual(K.diag_text(K.kb_status(self.root)), "")

    def test_noise_stays_fresh(self):
        self.commit({K.KB_REL: self.marker(self.base)})
        self.commit({
            "Documentation/Changelog.md": "x\n",
            "Documentation/guida.md": "x\n",
            ".ai-context/Piano-Multi-Task.md": "x\n",
            ".ai-context/tai-state.json": "{}\n",
            ".ai-context/doc-notes/A-1.md": "x\n",
            "Tools/X/.ai-context/EXPERT_KB.md": "x\n",
        })
        self.assertEqual(self.state(), "fresh")

    def test_logic_or_data_is_stale(self):
        self.commit({K.KB_REL: self.marker(self.base)})
        for rel in ("src/app.py", "data/a.csv", ".turbo-ai/skills/default/x.md", ".ai-context/spec/s.md"):
            with self.subTest(rel=rel):
                self.assertFalse(K.is_noise(rel))
        self.commit({"src/app.py": "3\n"})
        status = K.kb_status(self.root)
        self.assertEqual((status.state, len(status.commits)), ("stale", 1))
        self.assertIn("WARNING K01", K.diag_text(status))

    def test_later_kb_edit_does_not_hide_logic_commit(self):
        self.commit({K.KB_REL: self.marker(self.base)})
        self.commit({"src/app.py": "3\n"})
        self.commit({K.KB_REL: self.marker(self.base) + "nota\n"})
        self.assertEqual(self.state(), "stale")

    def test_missing_or_unknown_marker_is_stale(self):
        for text in ("# KB\n", self.marker("0" * 40)):
            with self.subTest(text=text):
                self.commit({K.KB_REL: text})
                self.assertEqual(self.state(), "stale")


class InclusionTests(RepoCase):
    def test_only_expert_system_gets_primary_kb(self):
        self.commit({K.KB_REL: self.marker(self.base), "Tools/X/.ai-context/EXPERT_KB.md": "x\n"})
        kb_rel, state, _, diag = S.resolve_expert_kb(self.root, "expert-system", ARTIFACTS)
        self.assertEqual((kb_rel, state, diag), (K.KB_REL, "fresh", ""))
        self.assertIsNone(S.resolve_expert_kb(self.root, "plan-executor", ARTIFACTS)[0])
        lines = S.build_manifest_lines([], "expert-system", None, [], kb_rel=kb_rel)
        self.assertEqual([x for x in lines if x.endswith("EXPERT_KB.md")], [K.KB_REL])

    def test_secondary_kbs_dropped(self):
        files = [K.KB_REL, "Tools/X/.ai-context/EXPERT_KB.md", "a.py"]
        self.assertEqual(S.drop_secondary_kbs(files), [K.KB_REL, "a.py"])

    def test_missing_kb_not_included(self):
        kb_rel, state, _, diag = S.resolve_expert_kb(self.root, "expert-system", ARTIFACTS)
        self.assertEqual((kb_rel, state), (None, "missing"))
        self.assertIn("[ERROR K01]", S.build_diagnostics_block(diag))


if __name__ == "__main__":
    unittest.main()
