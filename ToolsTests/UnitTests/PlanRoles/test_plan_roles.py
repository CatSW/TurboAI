#!/usr/bin/env python3
# Copyright (c) 2026 Stefano Vesco (IK0VCK) - CatSW. All rights reserved.
# Licensed under the MIT License. See LICENSE file in the project root for full license information.
# Version 1.4
"""Tests for plan-definer / plan-updater skills, the handoff manifest and plan-apply.py.

Run: python -m unittest ToolsTests/UnitTests/PlanRoles/test_plan_roles.py   (or pytest)
Tool tests run in a temporary solution copy; nothing in the real repo is modified.
"""

from __future__ import annotations

import contextlib
import importlib.util
import io
import json
import os
import re
import shutil
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path


def _find_root() -> Path:
    here = Path(__file__).resolve()
    for c in (here.parent, *here.parents):
        if (c / ".turbo-ai").is_dir() and (c / ".ai-context").is_dir():
            return c
    raise RuntimeError("TurboAiWorkingRoot non trovato")


ROOT = _find_root()
ART = ROOT / ".turbo-ai" / "artifacts"
SKILLS = ROOT / ".turbo-ai" / "skills"
TOOLS = ("plan-apply.py", "extract-next-task.py", "tai-state.py", "startup-llm-session.py", "propagated.py", "downloads_path.py")


def _load(mod_name: str, file_name: str):
    mod = sys.modules.get(mod_name)
    if mod is not None:
        return mod
    spec = importlib.util.spec_from_file_location(mod_name, ART / file_name)
    mod = importlib.util.module_from_spec(spec)
    sys.modules[mod_name] = mod
    spec.loader.exec_module(mod)
    return mod


PLAN = """# Plan

## M1 — Base

### First
<task tid="1.0">
Title: First
</task>

### Second
<task tid="1.1">
Title: Second
Objective: x
</task>

## M2 — Next

### Third
<task tid="2.0">
Title: Third
</task>
"""

NEW_TASKS = """### New part
<task tid="1.1.1">
Title: New part
</task>

### Complete Second
<task tid="1.1.2">
Title: Complete Second
Remaining: the rest of 1.1
</task>

"""

STATE = {"channel": "B", "role": "plan-updater", "tid": "1.1", "role-recover": "plan-executor", "solution-id": "TAI"}


def handoff_text(tid: str, done: str | None = None, remaining: str | None = None) -> str:
    parts = [f"tid: {tid}", "## Problem", "x"]
    if done is not None:
        parts += ["## Done (what the current task already completed)", done]
    parts += ["## Remaining", remaining if remaining is not None else f"the rest of {tid}"]
    return "\n".join(parts) + "\n"


class Solution:
    """Temporary solution with copies of the tools; plan, state and handoff are configurable."""

    def __init__(self, tmp: str, plan: str = PLAN, state=None, handoff: str | None = None):
        self.root = Path(tmp)
        art = self.root / ".turbo-ai" / "artifacts"
        art.mkdir(parents=True)
        for name in TOOLS:
            shutil.copy2(ART / name, art / name)
        (self.root / ".ai-context" / "temp").mkdir(parents=True)
        self.plan = self.root / ".ai-context" / "Piano-Multi-Task.md"
        self.plan.write_text(plan, encoding="utf-8", newline="\n")
        self.state = self.root / ".ai-context" / "tai-state.json"
        self.state.write_text(json.dumps(state or STATE) + "\n", encoding="utf-8", newline="\n")
        self.handoff = self.root / ".ai-context" / "temp" / "for-plan-updater.md"
        if handoff is not None:
            self.handoff.write_text(handoff, encoding="utf-8", newline="\n")

    def write_temp(self, name: str, content: str) -> str:
        p = self.root / ".ai-context" / "temp" / name
        p.write_text(content, encoding="utf-8", newline="\n")
        return f".ai-context/temp/{name}"

    def apply(self, *args: str) -> subprocess.CompletedProcess:
        env = {**os.environ, "PYTHONUTF8": "1", "PYTHONIOENCODING": "utf-8",
               "TURBOAI_TOLLM_PATH": str(self.root / "ToLlm.txt")}
        return subprocess.run(
            [sys.executable, str(self.root / ".turbo-ai" / "artifacts" / "plan-apply.py"), *args],
            cwd=self.root, env=env, capture_output=True, text=True, encoding="utf-8",
        )

    def edits(self, pairs) -> str:
        return self.write_temp("plan-edits.json", json.dumps([{"old": o, "new": n} for o, n in pairs]))

    def write_governance(self, alias: str = "ZebraVerde", plan_rel: str = ".ai-context/Piano-Multi-Task.md") -> None:
        gov = self.root / ".ai-context" / "SOLUTION_GOVERNANCE.md"
        gov.write_text(f"# Gov\n\n## Active Plan\n- File: `{plan_rel}`\n- Alias: {alias}\n",
                       encoding="utf-8", newline="\n")

    def state_data(self) -> dict:
        return json.loads(self.state.read_text(encoding="utf-8"))

    def run_printed_command(self, out: str) -> None:
        m = re.search(r"^\s*(?:\.\\tais|python artifacts/tai-state\.py) (set .*)$", out, re.M)
        assert m, out
        subprocess.run(
            [sys.executable, str(self.root / ".turbo-ai" / "artifacts" / "tai-state.py"), *m.group(1).split()],
            cwd=self.root / ".turbo-ai", check=True, capture_output=True, text=True,
        )


class SkillMaterializationTests(unittest.TestCase):
    def _materialize(self, role: str):
        startup = _load("startup_llm_session", "startup-llm-session.py")
        real = json.loads((ROOT / ".ai-context" / "tai-state.json").read_text(encoding="utf-8-sig"))
        with tempfile.TemporaryDirectory() as tmp:
            state = Path(tmp) / "state.json"
            state.write_text(json.dumps({**STATE, "channel": real.get("channel", "B"), "role": role,
                                         "tid": "", "role-recover": ""}), encoding="utf-8")
            out = Path(tmp) / "out"
            res = startup.prepare_session_skills(state, ART, SKILLS, out)
            files = {n: (out / n).read_text(encoding="utf-8") for n in res.outputs}
        return res, files

    def test_roles_expand_include_without_errors(self):
        for role in ("plan-definer", "plan-updater"):
            with self.subTest(role=role):
                res, files = self._materialize(role)
                self.assertEqual(res.diag_text, "", res.diag_text)  # no S02
                self.assertEqual(res.outputs[1], f"info_skill_{role}.md")
                body = files[f"info_skill_{role}.md"]
                self.assertIn("## Plan format", body)
                self.assertNotIn("<include", body)
                self.assertNotIn("title: plan-common", body)  # frontmatter of the module is stripped

    def test_core_defines_cr_and_state_commit_order(self):
        startup = _load("startup_llm_session", "startup-llm-session.py")
        for ch in ("B", "AB", "C"):
            with self.subTest(channel=ch), tempfile.TemporaryDirectory() as tmp:
                state = Path(tmp) / "state.json"
                state.write_text(json.dumps({**STATE, "channel": ch, "role": "plan-executor",
                                             "tid": "", "role-recover": ""}), encoding="utf-8")
                out = Path(tmp) / "out"
                res = startup.prepare_session_skills(state, ART, SKILLS, out)
                core = (out / "info_skill_turbo-core.md").read_text(encoding="utf-8")
                self.assertEqual(res.diag_text, "", res.diag_text)
                self.assertIn("Never amend to recover", core)
                if ch in ("B", "AB"):
                    self.assertIn("`cr`", core)

    def test_plan_updater_closes_with_commit_after_state(self):
        _res, files = self._materialize("plan-updater")
        body = files["info_skill_plan-updater.md"]
        self.assertIn("git commit", body)
        self.assertIn("never amend", body)

    def test_plan_definer_defaults_to_root_plan_and_archive_previous(self):
        _res, files = self._materialize("plan-definer")
        body = files["info_skill_plan-definer.md"]
        self.assertIn(".ai-context/Piano-Multi-Task.md", body)
        self.assertIn("--archive-previous", body)

    def test_executor_has_deviation_handoff(self):
        _res, files = self._materialize("plan-executor")
        body = files["info_skill_plan-executor.md"]
        self.assertIn("for-plan-updater.md", body)
        self.assertIn("--role plan-updater --role-recover plan-executor", body)


class HandoffManifestTests(unittest.TestCase):
    def test_resolve_handoff(self):
        startup = _load("startup_llm_session", "startup-llm-session.py")
        with tempfile.TemporaryDirectory() as tmp:
            sol = Solution(tmp, handoff=handoff_text("1.1"))
            self.assertEqual(startup.resolve_handoff(sol.root, "plan-updater"), startup.HANDOFF_REL)
            self.assertIsNone(startup.resolve_handoff(sol.root, "plan-executor"))
            sol.handoff.unlink()
            self.assertIsNone(startup.resolve_handoff(sol.root, "plan-updater"))

    def test_manifest_includes_handoff_after_plan(self):
        startup = _load("startup_llm_session", "startup-llm-session.py")
        lines = startup.build_manifest_lines(
            ["info_skill_turbo-core.md", "info_skill_plan-updater.md"], "plan-updater",
            ".ai-context/Piano-Multi-Task.md", ["a/b.md"], startup.HANDOFF_REL)
        self.assertLess(lines.index(".ai-context/Piano-Multi-Task.md"), lines.index(startup.HANDOFF_REL))
        self.assertLess(lines.index(startup.HANDOFF_REL), lines.index("a/b.md"))

    def test_manifest_backward_compatible(self):
        startup = _load("startup_llm_session", "startup-llm-session.py")
        lines = startup.build_manifest_lines(["info_skill_turbo-core.md"], "plan-executor", None, [])
        self.assertNotIn(startup.HANDOFF_REL, lines)


class PlanFormatTests(unittest.TestCase):
    def test_fixture_follows_plan_common_and_diagnoses_clean(self):
        ent = _load("extract_next_task", "extract-next-task.py")
        with tempfile.TemporaryDirectory() as tmp:
            plan = Path(tmp) / "plan.md"
            plan.write_text(PLAN, encoding="utf-8", newline="\n")
            state = Path(tmp) / "tai-state.json"
            state.write_text(json.dumps(STATE), encoding="utf-8")
            err, out = io.StringIO(), io.StringIO()
            with contextlib.redirect_stderr(err), contextlib.redirect_stdout(out):
                rc = ent.main([str(plan), "--diagnose", "--state", str(state)])
            self.assertEqual(rc, 0, err.getvalue())
            self.assertIn("0 error", out.getvalue())
            out = io.StringIO()
            with contextlib.redirect_stdout(out), contextlib.redirect_stderr(io.StringIO()):
                ent.main([str(plan), "--list"])
            self.assertEqual(out.getvalue().split(), ["1.0", "1.1", "2.0"])


class PlanApplyTests(unittest.TestCase):
    def setUp(self):
        self._tmp = tempfile.TemporaryDirectory()
        self.addCleanup(self._tmp.cleanup)
        self.tmp = self._tmp.name

    def test_handoff_edits_roundtrip(self):
        sol = Solution(self.tmp, handoff=handoff_text("1.1"))
        edits = sol.edits([("## M2 — Next", NEW_TASKS + "## M2 — Next")])
        r = sol.apply("--edits", edits)
        self.assertEqual(r.returncode, 0, r.stdout + r.stderr)
        self.assertIn('<task tid="1.1.1">', sol.plan.read_text(encoding="utf-8"))
        self.assertTrue((sol.root / ".ai-context" / "temp" / "plan-prev.md").is_file())
        self.assertFalse(sol.handoff.exists())
        self.assertFalse((sol.root / edits).exists())
        self.assertIn("--role plan-executor --role-recover= --tid 1.1.1", r.stdout)
        sol.run_printed_command(r.stdout)
        self.assertEqual(sol.state_data(), {"channel": "B", "role": "plan-executor", "tid": "1.1.1",
                                            "role-recover": "", "solution-id": "TAI"})

    def test_no_handoff_keeps_current_tid(self):
        sol = Solution(self.tmp)
        r = sol.apply("--edits", sol.edits([]))
        self.assertEqual(r.returncode, 0, r.stdout)
        self.assertIn("--tid 1.1", r.stdout)

    def test_stale_handoff_is_ignored_and_removed(self):
        sol = Solution(self.tmp, handoff=handoff_text("1.0"))
        r = sol.apply("--edits", sol.edits([]))
        self.assertEqual(r.returncode, 0, r.stdout)
        self.assertIn("obsoleto", r.stdout)
        self.assertIn("--tid 1.1", r.stdout)
        self.assertFalse(sol.handoff.exists())

    def test_empty_role_recover_defaults_to_executor(self):
        sol = Solution(self.tmp, state={**STATE, "role-recover": ""})
        r = sol.apply("--edits", sol.edits([]))
        self.assertIn("--role plan-executor", r.stdout)

    def test_last_task_gives_end(self):
        sol = Solution(self.tmp, state={**STATE, "tid": "2.0"},
                       handoff=handoff_text("2.0", done="checks made", remaining="none"))
        r = sol.apply("--edits", sol.edits([]))
        self.assertEqual(r.returncode, 0, r.stdout)
        self.assertIn("--role prepare-expert-system --role-recover expert-system --tid end", r.stdout)

    def test_current_end_stays_end(self):
        state = {**STATE, "tid": "end", "role-recover": "expert-system"}
        sol = Solution(self.tmp, state=state, handoff=handoff_text("end"))
        r = sol.apply("--edits", sol.edits([]))
        self.assertEqual(r.returncode, 0, r.stdout + r.stderr)
        self.assertIn("--role prepare-expert-system --role-recover expert-system --tid end", r.stdout)

    def test_current_end_with_new_task_resumes_executor(self):
        state = {**STATE, "tid": "end", "role-recover": "expert-system"}
        sol = Solution(self.tmp, state=state, handoff=handoff_text("end"))
        new = PLAN + '\n<task tid="3.0">\nn\n</task>\n'
        r = sol.apply("--candidate", sol.write_temp("plan-candidate.md", new))
        self.assertEqual(r.returncode, 0, r.stdout + r.stderr)
        self.assertIn("--role plan-executor --role-recover= --tid 3.0", r.stdout)

    def test_no_restore_prints_no_command(self):
        sol = Solution(self.tmp, handoff=handoff_text("1.1"))
        r = sol.apply("--edits", sol.edits([]), "--no-restore")
        self.assertEqual(r.returncode, 0, r.stdout)
        self.assertNotIn("tai-state.py set", r.stdout)
        self.assertNotIn("tais set", r.stdout)
        self.assertFalse(sol.handoff.exists())

    def test_completed_task_guard(self):
        for handoff in (
            handoff_text("1.1"),
            handoff_text("1.1", done="none"),
            handoff_text("1.1", done="implemented part A"),
        ):
            with self.subTest(case="tid < current", handoff=handoff), tempfile.TemporaryDirectory() as subtmp:
                sol = Solution(subtmp, handoff=handoff)
                before = sol.plan.read_text(encoding="utf-8")
                r = sol.apply("--edits", sol.edits([("Title: First\n", "Title: First\nchanged\n")]))
                self.assertEqual(r.returncode, 2, r.stdout)
                self.assertIn("[GUARD]", r.stdout)
                self.assertEqual(sol.plan.read_text(encoding="utf-8"), before)
                self.assertTrue(sol.handoff.exists())

        with self.subTest(case="tid == current with completed work"), tempfile.TemporaryDirectory() as subtmp:
            sol = Solution(subtmp, handoff=handoff_text("1.1", done="implemented part A"))
            before = sol.plan.read_text(encoding="utf-8")
            r = sol.apply("--edits", sol.edits([("Objective: x\n", "Objective: x\nchanged\n")]))
            self.assertEqual(r.returncode, 2, r.stdout)
            self.assertIn("[GUARD]", r.stdout)
            self.assertEqual(sol.plan.read_text(encoding="utf-8"), before)
            self.assertTrue(sol.handoff.exists())

    def test_current_task_editable_with_handoff_when_not_executed(self):
        for done_val in (None, "none", "- `none`."):
            with self.subTest(done=done_val), tempfile.TemporaryDirectory() as subtmp:
                sol = Solution(subtmp, handoff=handoff_text("1.1", done=done_val))
                r = sol.apply("--edits", sol.edits([("Objective: x\n", "Objective: revised\n")]))
                self.assertEqual(r.returncode, 0, r.stdout + r.stderr)
                self.assertIn("Objective: revised", sol.plan.read_text(encoding="utf-8"))
                self.assertFalse(sol.handoff.exists())
                self.assertIn("--role plan-executor --role-recover= --tid 1.1", r.stdout)
                sol.run_printed_command(r.stdout)
                self.assertEqual(sol.state_data()["tid"], "1.1")

    def test_handoff_done_none_with_new_task_advances_to_x1(self):
        sol = Solution(self.tmp, handoff=handoff_text("1.1", done="none"))
        edits = sol.edits([("## M2 — Next", NEW_TASKS + "## M2 — Next")])
        r = sol.apply("--edits", edits)
        self.assertEqual(r.returncode, 0, r.stdout + r.stderr)
        self.assertIn('<task tid="1.1.1">', sol.plan.read_text(encoding="utf-8"))
        self.assertIn("--role plan-executor --role-recover= --tid 1.1.1", r.stdout)

    def test_handoff_updates_current_and_adds_x1_keeps_current_tid(self):
        sol = Solution(self.tmp, handoff=handoff_text("1.1", done="none"))
        edits = sol.edits([
            ("Objective: x\n", "Objective: revised\n"),
            ("## M2 — Next", NEW_TASKS + "## M2 — Next"),
        ])
        r = sol.apply("--edits", edits)
        self.assertEqual(r.returncode, 0, r.stdout + r.stderr)
        self.assertIn("--role plan-executor --role-recover= --tid 1.1", r.stdout)

    def test_last_task_updated_directly_with_handoff_keeps_tid(self):
        sol = Solution(self.tmp, state={**STATE, "tid": "2.0"},
                       handoff=handoff_text("2.0", done="none"))
        r = sol.apply("--edits", sol.edits([("Title: Third\n", "Title: Third revised\n")]))
        self.assertEqual(r.returncode, 0, r.stdout + r.stderr)
        self.assertIn("Title: Third revised", sol.plan.read_text(encoding="utf-8"))
        self.assertIn("--role plan-executor --role-recover= --tid 2.0", r.stdout)

    def test_current_task_editable_without_handoff(self):
        sol = Solution(self.tmp)
        r = sol.apply("--edits", sol.edits([("Objective: x\n", "Objective: y\n")]))
        self.assertEqual(r.returncode, 0, r.stdout)

    def test_edit_anchor_must_be_unique(self):
        sol = Solution(self.tmp)
        before = sol.plan.read_text(encoding="utf-8")
        for old in ("<task tid=", "no such text"):
            with self.subTest(old=old):
                r = sol.apply("--edits", sol.edits([(old, "x")]))
                self.assertEqual(r.returncode, 2, r.stdout)
                self.assertEqual(sol.plan.read_text(encoding="utf-8"), before)

    def test_invalid_candidate_leaves_plan_and_handoff(self):
        sol = Solution(self.tmp, handoff=handoff_text("1.1"))
        before = sol.plan.read_text(encoding="utf-8")
        cand = sol.write_temp("plan-candidate.md", PLAN + '\n### Broken\n<task tid="3.0">\nTitle: x\n')
        r = sol.apply("--candidate", cand)
        self.assertEqual(r.returncode, 2, r.stdout)
        self.assertIn("E04", r.stdout)
        self.assertEqual(sol.plan.read_text(encoding="utf-8"), before)
        self.assertTrue(sol.handoff.exists())

    def test_full_plan_candidate_mode(self):
        sol = Solution(self.tmp, handoff=handoff_text("1.1"))
        cand = sol.write_temp("plan-candidate.md", PLAN.replace("## M2 — Next", NEW_TASKS + "## M2 — Next"))
        r = sol.apply("--candidate", cand)
        self.assertEqual(r.returncode, 0, r.stdout)
        self.assertIn("--tid 1.1.1", r.stdout)
        self.assertFalse((sol.root / cand).exists())

    def test_init_creates_plan_and_prints_first_tid(self):
        sol = Solution(self.tmp)
        cand = sol.write_temp("plan-candidate.md", PLAN)
        target = ".ai-context/Alpha/Piano-Multi-Task.md"
        r = sol.apply("--plan", target, "--candidate", cand, "--init")
        self.assertEqual(r.returncode, 0, r.stdout)
        self.assertEqual((sol.root / target).read_text(encoding="utf-8"), PLAN)
        self.assertIn("--role plan-executor --role-recover= --tid 1.0", r.stdout)
        r = sol.apply("--plan", target, "--candidate", sol.write_temp("c2.md", PLAN), "--init")
        self.assertEqual(r.returncode, 1, r.stdout)  # never overwrite an existing plan

    def test_dry_run_writes_nothing(self):
        sol = Solution(self.tmp, handoff=handoff_text("1.1"))
        before = sol.plan.read_text(encoding="utf-8")
        r = sol.apply("--edits", sol.edits([("## M2 — Next", NEW_TASKS + "## M2 — Next")]), "--dry-run")
        self.assertEqual(r.returncode, 0, r.stdout)
        self.assertEqual(sol.plan.read_text(encoding="utf-8"), before)
        self.assertTrue(sol.handoff.exists())

    def test_crlf_plan_keeps_its_newlines(self):
        sol = Solution(self.tmp)
        sol.plan.write_bytes(PLAN.replace("\n", "\r\n").encode("utf-8"))
        r = sol.apply("--edits", sol.edits([("Objective: x\n", "Objective: y\n")]))
        self.assertEqual(r.returncode, 0, r.stdout)
        raw = sol.plan.read_bytes()
        self.assertNotIn(b"\n", raw.replace(b"\r\n", b""))
        self.assertIn(b"Objective: y", raw)

    def test_invalid_state_aborts_before_writing(self):
        sol = Solution(self.tmp, state={**STATE, "role": "bogus"})
        before = sol.plan.read_text(encoding="utf-8")
        r = sol.apply("--edits", sol.edits([("Objective: x\n", "Objective: y\n")]))
        self.assertEqual(r.returncode, 1, r.stdout)
        self.assertEqual(sol.plan.read_text(encoding="utf-8"), before)

    def test_suspended_current_task_updated_directly_preserves_tid(self):
        sol = Solution(
            self.tmp,
            state={**STATE, "role-recover": "bug-hunter-killer", "tid-recover": "1.1"},
            handoff=handoff_text("1.1", done="none"),
        )
        r = sol.apply("--edits", sol.edits([("Objective: x\n", "Objective: revised\n")]))
        self.assertEqual(r.returncode, 0, r.stdout + r.stderr)
        self.assertIn(
            ".\\tais set --role bug-hunter-killer --role-recover plan-executor --tid 1.1 --tid-recover=1.1",
            r.stdout,
        )

    def test_next_step_prints_set_add_and_commit_with_handoff_tag(self):
        sol = Solution(self.tmp, handoff=handoff_text("1.1"))
        sol.write_governance(alias="ZebraVerde")
        edits = sol.edits([("## M2 — Next", NEW_TASKS + "## M2 — Next")])
        r = sol.apply("--edits", edits)
        self.assertEqual(r.returncode, 0, r.stdout + r.stderr)
        self.assertIn("PROSSIMO PASSO:", r.stdout)
        self.assertIn(".\\tais set --role plan-executor --role-recover= --tid 1.1.1", r.stdout)
        self.assertIn("git add ../.ai-context/Piano-Multi-Task.md ../.ai-context/tai-state.json", r.stdout)
        self.assertIn('git commit -m "[TAI-ZebraVerde-1.1] - ', r.stdout)

    def test_next_step_without_handoff_uses_current_tid_in_tag(self):
        sol = Solution(self.tmp)
        sol.write_governance(alias="ZebraVerde")
        r = sol.apply("--edits", sol.edits([]))
        self.assertEqual(r.returncode, 0, r.stdout + r.stderr)
        self.assertIn("git add ../.ai-context/Piano-Multi-Task.md ../.ai-context/tai-state.json", r.stdout)
        self.assertIn('git commit -m "[TAI-ZebraVerde-1.1] - ', r.stdout)

    def test_next_step_stale_handoff_uses_current_tid_in_tag(self):
        sol = Solution(self.tmp, handoff=handoff_text("1.0"))
        sol.write_governance(alias="ZebraVerde")
        r = sol.apply("--edits", sol.edits([]))
        self.assertEqual(r.returncode, 0, r.stdout + r.stderr)
        self.assertIn('git commit -m "[TAI-ZebraVerde-1.1] - ', r.stdout)

    def test_next_step_init_includes_governance_in_git_add(self):
        sol = Solution(self.tmp)
        cand = sol.write_temp("plan-candidate.md", PLAN)
        target = ".ai-context/Alpha/Piano-Multi-Task.md"
        r = sol.apply("--plan", target, "--candidate", cand, "--init")
        self.assertEqual(r.returncode, 0, r.stdout + r.stderr)
        self.assertIn(
            "git add ../.ai-context/Alpha/Piano-Multi-Task.md ../.ai-context/SOLUTION_GOVERNANCE.md ../.ai-context/tai-state.json",
            r.stdout,
        )
        self.assertIn('git commit -m "[TAI-<alias>-1.0] - ', r.stdout)


    def test_message_flag_replaces_placeholder(self):
        sol = Solution(self.tmp)
        sol.write_governance(alias="ZebraVerde")
        r = sol.apply("--edits", sol.edits([]), "--message", "Aggiornamento M6")
        self.assertEqual(r.returncode, 0, r.stdout + r.stderr)
        self.assertIn('git commit -m "[TAI-ZebraVerde-1.1] - Aggiornamento M6"', r.stdout)
        self.assertNotIn("<descrizione>", r.stdout)

    def test_message_omitted_or_empty_keeps_placeholder(self):
        sol = Solution(self.tmp)
        sol.write_governance(alias="ZebraVerde")
        for args in ((), ("-m", ""), ("--message", "   ")):
            with self.subTest(args=args):
                r = sol.apply("--edits", sol.edits([]), *args)
                self.assertEqual(r.returncode, 0, r.stdout + r.stderr)
                self.assertIn('git commit -m "[TAI-ZebraVerde-1.1] - <descrizione>"', r.stdout)

    def test_message_sanitizes_newlines_and_escapes_quotes(self):
        sol = Solution(self.tmp)
        sol.write_governance(alias="ZebraVerde")
        raw = 'Line1\nLine2 "quoted" \\ path'
        r = sol.apply("--edits", sol.edits([]), "-m", raw)
        self.assertEqual(r.returncode, 0, r.stdout + r.stderr)
        self.assertIn('Line1 Line2 \\"quoted\\" \\\\ path', r.stdout)



    def test_init_archive_previous_reuses_default_plan_with_folder_and_propagated(self):
        sol = Solution(self.tmp)
        old_plan = PLAN
        new_plan = PLAN.replace("Title: First", "Title: NewFirst")
        sol.plan.write_text(old_plan, encoding="utf-8", newline="\n")
        sol.write_governance(alias="ZebraVerde", plan_rel=".ai-context/Piano-Multi-Task.md")

        alias_dir = sol.root / ".ai-context" / "ZebraVerde"
        (alias_dir / "sub").mkdir(parents=True)
        (alias_dir / "notes.md").write_text("note", encoding="utf-8", newline="\n")
        (alias_dir / "sub" / "extra.md").write_text("extra", encoding="utf-8", newline="\n")

        prop_dir = sol.root / ".ai-context" / "propagated"
        prop_dir.mkdir(parents=True)
        (prop_dir / "zebra-verde-1.1.md").write_text("tid: 1.1\n", encoding="utf-8", newline="\n")
        (prop_dir / "zebra-verde-2.0.md").write_text("tid: 2.0\n", encoding="utf-8", newline="\n")
        (prop_dir / "altro-piano-1.0.md").write_text("tid: 1.0\n", encoding="utf-8", newline="\n")

        cand = sol.write_temp("plan-candidate.md", new_plan)
        r = sol.apply("--plan", ".ai-context/Piano-Multi-Task.md", "--candidate", cand,
                      "--message", "Inizializzazione nuovo piano", "--init", "--archive-previous")
        self.assertEqual(r.returncode, 0, r.stdout + r.stderr)
        self.assertEqual(sol.plan.read_text(encoding="utf-8"), new_plan)
        self.assertFalse((sol.root / cand).exists())

        archived_plan = sol.root / ".ai-context" / "PianiCompletati" / "Piano-Multi-Task-ZebraVerde.md"
        self.assertEqual(archived_plan.read_text(encoding="utf-8"), old_plan)
        self.assertFalse(alias_dir.exists())
        self.assertEqual((sol.root / ".ai-context" / "PianiCompletati" / "ZebraVerde" / "notes.md").read_text(encoding="utf-8"), "note")
        self.assertEqual((sol.root / ".ai-context" / "PianiCompletati" / "ZebraVerde" / "sub" / "extra.md").read_text(encoding="utf-8"), "extra")

        self.assertFalse((prop_dir / "zebra-verde-1.1.md").exists())
        self.assertFalse((prop_dir / "zebra-verde-2.0.md").exists())
        self.assertTrue((prop_dir / "altro-piano-1.0.md").is_file())
        self.assertTrue((sol.root / ".ai-context" / "PianiCompletati" / "ZebraVerde" / "propagated" / "zebra-verde-1.1.md").is_file())
        self.assertTrue((sol.root / ".ai-context" / "PianiCompletati" / "ZebraVerde" / "propagated" / "zebra-verde-2.0.md").is_file())

        self.assertIn(".\\tais set --role plan-executor --role-recover= --tid 1.0", r.stdout)
        self.assertIn('git commit -m "[TAI-<alias>-1.0] - Inizializzazione nuovo piano"', r.stdout)
        git_add_line = next(line for line in r.stdout.splitlines() if line.strip().startswith("git add "))
        for expected in (
            ".ai-context/Piano-Multi-Task.md",
            ".ai-context/SOLUTION_GOVERNANCE.md",
            ".ai-context/tai-state.json",
            ".ai-context/PianiCompletati/Piano-Multi-Task-ZebraVerde.md",
            ".ai-context/ZebraVerde/notes.md",
            ".ai-context/ZebraVerde/sub/extra.md",
            ".ai-context/PianiCompletati/ZebraVerde/notes.md",
            ".ai-context/PianiCompletati/ZebraVerde/sub/extra.md",
            ".ai-context/propagated/zebra-verde-1.1.md",
            ".ai-context/propagated/zebra-verde-2.0.md",
            ".ai-context/PianiCompletati/ZebraVerde/propagated/zebra-verde-1.1.md",
            ".ai-context/PianiCompletati/ZebraVerde/propagated/zebra-verde-2.0.md",
        ):
            self.assertIn(f"../{expected}", git_add_line)

    def test_init_archive_previous_old_plan_inside_alias_subfolder(self):
        for with_extra in (True, False):
            with self.subTest(with_extra=with_extra), tempfile.TemporaryDirectory() as subtmp:
                sol = Solution(subtmp)
                sol.plan.unlink()  # old plan lives inside .ai-context/AlphaBeta/
                old_dir = sol.root / ".ai-context" / "AlphaBeta"
                old_dir.mkdir(parents=True)
                old_plan_path = old_dir / "Piano-Multi-Task.md"
                old_plan_path.write_text(PLAN, encoding="utf-8", newline="\n")
                if with_extra:
                    (old_dir / "report.md").write_text("report", encoding="utf-8", newline="\n")
                sol.write_governance(alias="AlphaBeta", plan_rel=".ai-context/AlphaBeta/Piano-Multi-Task.md")

                new_plan = PLAN.replace("Title: First", "Title: NextPlan")
                cand = sol.write_temp("plan-candidate.md", new_plan)
                r = sol.apply("--candidate", cand, "--init", "--archive-previous")
                self.assertEqual(r.returncode, 0, r.stdout + r.stderr)
                self.assertEqual(sol.plan.read_text(encoding="utf-8"), new_plan)
                self.assertFalse(old_dir.exists())
                archived_plan = sol.root / ".ai-context" / "PianiCompletati" / "Piano-Multi-Task-AlphaBeta.md"
                self.assertEqual(archived_plan.read_text(encoding="utf-8"), PLAN)
                self.assertFalse((sol.root / ".ai-context" / "PianiCompletati" / "AlphaBeta" / "Piano-Multi-Task.md").exists())

                git_add_line = next(line for line in r.stdout.splitlines() if line.strip().startswith("git add "))
                self.assertIn("../.ai-context/AlphaBeta/Piano-Multi-Task.md", git_add_line)
                self.assertIn("../.ai-context/PianiCompletati/Piano-Multi-Task-AlphaBeta.md", git_add_line)
                self.assertIn("../.ai-context/Piano-Multi-Task.md", git_add_line)
                if with_extra:
                    self.assertTrue((sol.root / ".ai-context" / "PianiCompletati" / "AlphaBeta" / "report.md").is_file())
                    self.assertIn("../.ai-context/AlphaBeta/report.md", git_add_line)
                    self.assertIn("../.ai-context/PianiCompletati/AlphaBeta/report.md", git_add_line)
                else:
                    self.assertFalse((sol.root / ".ai-context" / "PianiCompletati" / "AlphaBeta").exists())

    def test_init_archive_previous_without_subfolder_or_propagated(self):
        sol = Solution(self.tmp)
        sol.write_governance(alias="SoloPiano", plan_rel=".ai-context/Piano-Multi-Task.md")
        new_plan = PLAN.replace("Title: First", "Title: Fresh")
        cand = sol.write_temp("plan-candidate.md", new_plan)
        r = sol.apply("--plan", ".ai-context/Piano-Multi-Task.md", "--candidate", cand, "--init", "--archive-previous")
        self.assertEqual(r.returncode, 0, r.stdout + r.stderr)
        self.assertEqual(sol.plan.read_text(encoding="utf-8"), new_plan)
        self.assertEqual(
            (sol.root / ".ai-context" / "PianiCompletati" / "Piano-Multi-Task-SoloPiano.md").read_text(encoding="utf-8"),
            PLAN,
        )
        self.assertFalse((sol.root / ".ai-context" / "PianiCompletati" / "SoloPiano").exists())
        git_add_line = next(line for line in r.stdout.splitlines() if line.strip().startswith("git add "))
        self.assertIn("../.ai-context/Piano-Multi-Task.md", git_add_line)
        self.assertIn("../.ai-context/PianiCompletati/Piano-Multi-Task-SoloPiano.md", git_add_line)

    def test_init_archive_previous_missing_governance_alias_or_plan_aborts(self):
        cases = ("no_gov", "no_alias", "no_file", "missing_old_plan", "without_init")
        for case in cases:
            with self.subTest(case=case), tempfile.TemporaryDirectory() as subtmp:
                sol = Solution(subtmp)
                cand = sol.write_temp("plan-candidate.md", PLAN.replace("Title: First", "Title: New"))
                if case == "no_alias":
                    (sol.root / ".ai-context" / "SOLUTION_GOVERNANCE.md").write_text(
                        "# Gov\n\n## Active Plan\n- File: `.ai-context/Piano-Multi-Task.md`\n",
                        encoding="utf-8", newline="\n",
                    )
                elif case == "no_file":
                    (sol.root / ".ai-context" / "SOLUTION_GOVERNANCE.md").write_text(
                        "# Gov\n\n## Active Plan\n- Alias: ZebraVerde\n",
                        encoding="utf-8", newline="\n",
                    )
                elif case == "missing_old_plan":
                    sol.write_governance(alias="ZebraVerde", plan_rel=".ai-context/Piano-Multi-Task.md")
                    sol.plan.unlink()
                elif case == "without_init":
                    sol.write_governance(alias="ZebraVerde", plan_rel=".ai-context/Piano-Multi-Task.md")

                args = ["--candidate", cand, "--archive-previous"]
                if case != "without_init":
                    args.append("--init")
                r = sol.apply(*args)
                self.assertNotEqual(r.returncode, 0, r.stdout + r.stderr)
                self.assertTrue((sol.root / cand).is_file())
                self.assertFalse((sol.root / ".ai-context" / "PianiCompletati").exists())
                if case != "missing_old_plan":
                    self.assertEqual(sol.plan.read_text(encoding="utf-8"), PLAN)

    def test_init_archive_previous_destination_conflicts_abort_cleanly(self):
        for conflict in ("plan_exists", "alias_dir_exists", "prop_exists", "new_target_exists"):
            with self.subTest(conflict=conflict), tempfile.TemporaryDirectory() as subtmp:
                sol = Solution(subtmp)
                sol.write_governance(alias="ZebraVerde", plan_rel=".ai-context/Piano-Multi-Task.md")
                alias_dir = sol.root / ".ai-context" / "ZebraVerde"
                alias_dir.mkdir(parents=True)
                (alias_dir / "notes.md").write_text("note", encoding="utf-8", newline="\n")
                prop_dir = sol.root / ".ai-context" / "propagated"
                prop_dir.mkdir(parents=True)
                (prop_dir / "zebra-verde-1.1.md").write_text("tid: 1.1\n", encoding="utf-8", newline="\n")

                completed = sol.root / ".ai-context" / "PianiCompletati"
                target_rel = ".ai-context/Piano-Multi-Task.md"
                if conflict == "plan_exists":
                    completed.mkdir(parents=True)
                    (completed / "Piano-Multi-Task-ZebraVerde.md").write_text("existing", encoding="utf-8")
                elif conflict == "alias_dir_exists":
                    (completed / "ZebraVerde").mkdir(parents=True)
                elif conflict == "prop_exists":
                    (completed / "ZebraVerde" / "propagated").mkdir(parents=True)
                elif conflict == "new_target_exists":
                    target_rel = ".ai-context/OtherPlan.md"
                    (sol.root / target_rel).write_text("occupied", encoding="utf-8")

                cand = sol.write_temp("plan-candidate.md", PLAN.replace("Title: First", "Title: New"))
                r = sol.apply("--plan", target_rel, "--candidate", cand, "--init", "--archive-previous")
                self.assertNotEqual(r.returncode, 0, r.stdout + r.stderr)
                self.assertEqual(sol.plan.read_text(encoding="utf-8"), PLAN)
                self.assertTrue((alias_dir / "notes.md").is_file())
                self.assertTrue((prop_dir / "zebra-verde-1.1.md").is_file())
                self.assertTrue((sol.root / cand).is_file())

    def test_init_archive_previous_dry_run_leaves_everything_untouched(self):
        sol = Solution(self.tmp)
        sol.write_governance(alias="ZebraVerde", plan_rel=".ai-context/Piano-Multi-Task.md")
        alias_dir = sol.root / ".ai-context" / "ZebraVerde"
        alias_dir.mkdir(parents=True)
        (alias_dir / "notes.md").write_text("note", encoding="utf-8", newline="\n")
        prop_dir = sol.root / ".ai-context" / "propagated"
        prop_dir.mkdir(parents=True)
        (prop_dir / "zebra-verde-1.1.md").write_text("tid: 1.1\n", encoding="utf-8", newline="\n")

        cand = sol.write_temp("plan-candidate.md", PLAN.replace("Title: First", "Title: New"))
        r = sol.apply("--plan", ".ai-context/Piano-Multi-Task.md", "--candidate", cand, "--init", "--archive-previous", "--dry-run")
        self.assertEqual(r.returncode, 0, r.stdout + r.stderr)
        self.assertEqual(sol.plan.read_text(encoding="utf-8"), PLAN)
        self.assertTrue((alias_dir / "notes.md").is_file())
        self.assertTrue((prop_dir / "zebra-verde-1.1.md").is_file())
        self.assertTrue((sol.root / cand).is_file())
        self.assertFalse((sol.root / ".ai-context" / "PianiCompletati").exists())
        git_add_line = next(line for line in r.stdout.splitlines() if line.strip().startswith("git add "))
        self.assertIn("../.ai-context/PianiCompletati/Piano-Multi-Task-ZebraVerde.md", git_add_line)


class ClosedPlanGuardTests(unittest.TestCase):
    """tid=end: every existing task is completed; only additions pass without the override."""

    def setUp(self):
        self._tmp = tempfile.TemporaryDirectory()
        self.addCleanup(self._tmp.cleanup)
        handoff = handoff_text("end")
        self.sol = Solution(self._tmp.name, state={**STATE, "tid": "end"}, handoff=handoff)

    def _assert_refused(self, pairs, expected):
        plan = self.sol.plan.read_bytes()
        handoff = self.sol.handoff.read_bytes()
        state = self.sol.state.read_bytes()
        r = self.sol.apply("--edits", self.sol.edits(pairs))
        self.assertEqual(r.returncode, 2, r.stdout + r.stderr)
        self.assertIn(expected, r.stdout)
        self.assertEqual(self.sol.plan.read_bytes(), plan)
        self.assertEqual(self.sol.handoff.read_bytes(), handoff)
        self.assertEqual(self.sol.state.read_bytes(), state)

    def test_end_refuses_modification(self):
        self._assert_refused([("Objective: x\n", "Objective: revised\n")], "task 1.1 modificato")

    def test_end_refuses_removal(self):
        self._assert_refused([('<task tid="2.0">\nTitle: Third\n</task>\n', "")], "task 2.0 rimosso")

    def test_end_allows_new_tasks_and_reopens(self):
        added = '\n### Fourth\n<task tid="2.1">\nTitle: Fourth\n</task>\n'
        r = self.sol.apply("--edits", self.sol.edits([("Title: Third\n</task>\n", "Title: Third\n</task>\n" + added)]))
        self.assertEqual(r.returncode, 0, r.stdout + r.stderr)
        self.assertIn("--role plan-executor", r.stdout)
        self.assertIn("--tid 2.1", r.stdout)

    def test_end_allows_modification_with_override(self):
        r = self.sol.apply("--edits", self.sol.edits([("Objective: x\n", "Objective: revised\n")]),
                           "--allow-completed-changes")
        self.assertEqual(r.returncode, 0, r.stdout + r.stderr)
        self.assertIn("Objective: revised", self.sol.plan.read_text(encoding="utf-8"))


if __name__ == "__main__":
    unittest.main()