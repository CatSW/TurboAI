#!/usr/bin/env python3
# Copyright (c) 2026 Stefano Vesco (IK0VCK) - CatSW. All rights reserved.
# Licensed under the MIT License. See LICENSE file in the project root for full license information.
# Version 1.4
"""Test T2.4: include, skill di sessione per canale/ruolo, manifest, parser invariati.
Test T2.9: lettura alias dal blocco Active Plan, gate sul tid (end / non risolvibile).
Test T6.9/T6.10: discovery dei plug-in documenter e specifiche.
Test GeminiBridge-1.2: risoluzione/selezione canale G, regressioni AB/B/C e guardia watcher startup."""

from __future__ import annotations

import importlib.util
import io
import json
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


S = _load("startup_llm_session", "startup-llm-session.py")
E = _load("extract_next_task", "extract-next-task.py")

TASK_BODY = """TID: 2.4

**Titolo:** Avvio per canale e ruolo

**Azioni:**
1. Qualcosa con `.turbo-ai/skills/` nel testo.

##### Extra Startup Files
- `.turbo-ai/artifacts/startup-llm-session.py`
- `.turbo-ai/aaa-startup-llm-session.cmd`
- `.turbo-ai/artifacts/resolve-skills.py`
"""


class TmpCase(unittest.TestCase):
    def setUp(self):
        self._td = tempfile.TemporaryDirectory()
        self.addCleanup(self._td.cleanup)
        self.tmp = Path(self._td.name)
        self.skills = self.tmp / "skills"

    def put(self, rel: str, text: str) -> Path:
        p = self.skills / rel
        p.parent.mkdir(parents=True, exist_ok=True)
        p.write_text(text, encoding="utf-8", newline="\n")
        return p

    def expand(self, top: Path) -> str:
        return S.expand_includes(top.read_text(encoding="utf-8"), self.skills, source=top)


class IncludeTests(TmpCase):
    def test_include_replaced_without_frontmatter(self):
        self.put("default/part.md", "---\ntitle: p\n---\n\nRiga A\nRiga B\n")
        top = self.put("B/core.md", "---\ntitle: core\n---\n# Core\n<include path=\"default/part.md\" />\nFine\n")
        out = self.expand(top)
        self.assertEqual(out, "---\ntitle: core\n---\n# Core\nRiga A\nRiga B\nFine\n")

    def test_top_level_verbatim_without_includes(self):
        text = "---\ntitle: x\n---\n# T\n\nTesto  con spazi \n"
        top = self.put("B/core.md", text)
        self.assertEqual(self.expand(top), text)

    def test_nested_includes(self):
        self.put("default/c.md", "C\n")
        self.put("default/b.md", "B\n<include path=\"default/c.md\" />\n")
        top = self.put("B/core.md", "A\n<include path=\"default/b.md\" />\nZ\n")
        self.assertEqual(self.expand(top), "A\nB\nC\nZ\n")

    def _chain(self, n: int) -> Path:
        for i in range(1, n + 1):
            nxt = f'<include path="default/f{i + 1}.md" />\n' if i < n else "fine\n"
            self.put(f"default/f{i}.md", nxt)
        return self.put("B/core.md", '<include path="default/f1.md" />\n')

    def test_depth_5_ok(self):
        self.assertEqual(self.expand(self._chain(5)), "fine\n")

    def test_depth_6_fails(self):
        with self.assertRaises(S.IncludeError) as cm:
            self.expand(self._chain(6))
        self.assertIn("profondita'", cm.exception.message)
        self.assertEqual(cm.exception.line, 1)

    def test_cycle(self):
        self.put("default/a.md", "x\n<include path=\"default/b.md\" />\n")
        self.put("default/b.md", "y\n\n<include path=\"default/a.md\" />\n")
        top = self.put("B/core.md", "<include path=\"default/a.md\" />\n")
        with self.assertRaises(S.IncludeError) as cm:
            self.expand(top)
        self.assertIn("ciclo", cm.exception.message)
        self.assertEqual(cm.exception.line, 3)
        self.assertIn("default/b.md", cm.exception.message)

    def test_self_include(self):
        top = self.put("B/core.md", "ok\n<include path=\"B/core.md\" />\n")
        with self.assertRaises(S.IncludeError) as cm:
            self.expand(top)
        self.assertIn("ciclo", cm.exception.message)
        self.assertEqual(cm.exception.line, 2)

    def test_missing_file_reports_line_and_path(self):
        top = self.put("B/core.md", "a\nb\n<include path=\"default/manca.md\" />\n")
        with self.assertRaises(S.IncludeError) as cm:
            self.expand(top)
        self.assertEqual(cm.exception.line, 3)
        self.assertIn("default/manca.md", cm.exception.message)
        self.assertTrue(cm.exception.diag_line().startswith("[TAI-DIAG] ERROR S03 (riga 3):"))

    def test_no_channel_fallback(self):
        self.put("default/x.md", "x\n")
        top = self.put("B/core.md", "<include path=\"B/x.md\" />\n")
        with self.assertRaises(S.IncludeError):
            self.expand(top)

    def test_path_outside_skills(self):
        (self.tmp / "segreto.md").write_text("s\n", encoding="utf-8")
        top = self.put("B/core.md", "<include path=\"../segreto.md\" />\n")
        with self.assertRaises(S.IncludeError) as cm:
            self.expand(top)
        self.assertIn("fuori da skills/", cm.exception.message)

    def test_directive_not_on_own_line_is_verbatim(self):
        self.put("default/x.md", "x\n")
        text = "vedi `<include path=\"default/x.md\" />` nel testo\n"
        top = self.put("B/core.md", text)
        self.assertEqual(self.expand(top), text)

    def test_materialize_counts_includes(self):
        self.put("default/x.md", "x\n")
        top = self.put("B/core.md", "<include path=\"default/x.md\" />\n<include path=\"default/x.md\" />\n")
        out = self.tmp / "out.md"
        self.assertEqual(S.materialize_skill(top, out, self.skills), 2)
        self.assertEqual(out.read_text(encoding="utf-8"), "x\nx\n")


class DocumenterPluginTests(TmpCase):
    """Test T6.9/T6.10: discovery dinamica dei plug-in documenter."""

    TECH = {
        "database": "nn-Database.md",
        "file-flows": "nn-Flussi-File.md",
        "architecture": "nn-Architettura.md",
        "security": "nn-Sicurezza.md",
    }

    SPECS = {
        "functional-specs": "Documentation/Specifiche/01-Specifiche-Funzionali.md",
        "technical-specs": "Documentation/Specifiche/02-Specifiche-Tecniche.md",
    }

    def test_discovery_only_direct_md_with_optional_description(self):
        self.put("aux-skills/documenters/b.md", "---\ndescription: 'Bi'\n---\n# B\n")
        self.put("aux-skills/documenters/A.md", "# senza frontmatter\n")
        self.put("aux-skills/documenters/note.txt", "x\n")
        self.put("aux-skills/documenters/sub/c.md", "x\n")
        found = S.discover_documenter_plugins(self.skills)
        self.assertEqual([(p["name"], p["description"]) for p in found], [("A", ""), ("b", "Bi")])

    def test_repository_technical_plugins(self):
        utility = ROOT / ".turbo-ai"
        found = {p["name"]: p for p in S.discover_documenter_plugins(utility)}
        for name, output in self.TECH.items():
            with self.subTest(plugin=name):
                self.assertIn(name, found)
                self.assertTrue(found[name]["description"])
                text = (utility / "aux-skills" / "documenters" / f"{name}.md").read_text(encoding="utf-8")
                self.assertIn(output, text)
                self.assertIn("`documenter` rules apply unchanged", text)
                self.assertIn("File", text)

    def test_repository_specs_plugins(self):
        utility = ROOT / ".turbo-ai"
        found = {p["name"]: p for p in S.discover_documenter_plugins(utility)}
        for name, output in self.SPECS.items():
            with self.subTest(plugin=name):
                self.assertIn(name, found)
                self.assertTrue(found[name]["description"])
                text = (utility / "aux-skills" / "documenters" / f"{name}.md").read_text(encoding="utf-8")
                self.assertIn(output, text)
                self.assertIn("Documentation/00-Indice-Documentazione.md", text)
                self.assertIn("`documenter` rules apply unchanged", text)
                self.assertIn("One plug-in per task", text)
                self.assertIn("File", text)
        tech_text = (utility / "aux-skills" / "documenters" / "technical-specs.md").read_text(encoding="utf-8")
        self.assertIn("modificabile durante un porting", tech_text)

    def test_index_lists_technical_plugins(self):
        out = self.tmp / "info_documenter_plugins.md"
        S.materialize_documenter_index(S.discover_documenter_plugins(ROOT / ".turbo-ai"), out)
        text = out.read_text(encoding="utf-8")
        for name in (*self.TECH, *self.SPECS):
            self.assertIn(f"`documenter:{name}`", text)

    def test_documenter_role_recognizes_specifiche_folder(self):
        text = (ROOT / ".turbo-ai" / "skills" / "default" / "documenter.md").read_text(encoding="utf-8")
        self.assertIn("Documentation/Specifiche/", text)
        self.assertIn("01-Specifiche-Funzionali.md", text)
        self.assertIn("02-Specifiche-Tecniche.md", text)
        self.assertIn("00-Indice-Documentazione.md", text)


class ActivePlanTests(TmpCase):
    def gov(self, text: str) -> Path:
        d = self.tmp / ".ai-context"
        d.mkdir(exist_ok=True)
        (d / "SOLUTION_GOVERNANCE.md").write_text(text, encoding="utf-8")
        return self.tmp

    def test_reads_block(self):
        root = self.gov("# G\n\n## Active Plan\n- File: `.ai-context/Altro-Piano.md`\n- Alias: Z\n")
        self.assertEqual(S.resolve_active_plan(root), (".ai-context/Altro-Piano.md", "governance"))

    def test_no_block_falls_back(self):
        root = self.gov("# G\n## Identity\n- File: x/y.md\n")
        self.assertEqual(S.resolve_active_plan(root), (S.DEFAULT_PLAN_REL, "default"))

    def test_file_outside_block_ignored(self):
        root = self.gov("## Identity\n- File: x/y.md\n## Active Plan\n- Alias: A\n## Altro\n- File: z/w.md\n")
        self.assertEqual(S.resolve_active_plan(root), (S.DEFAULT_PLAN_REL, "default"))

    def test_word_boundary(self):
        root = self.gov("## Active Plan\n- Profile: x/y.md\n- File: .ai-context/P.md\n")
        self.assertEqual(S.resolve_active_plan(root)[0], ".ai-context/P.md")

    def test_invalid_value_falls_back(self):
        for bad in ("../fuori.md", "/abs/p.md", "C:/p.md"):
            root = self.gov(f"## Active Plan\n- File: {bad}\n")
            self.assertEqual(S.resolve_active_plan(root), (S.DEFAULT_PLAN_REL, "invalid-governance"), bad)

    def test_missing_governance(self):
        self.assertEqual(S.resolve_active_plan(self.tmp), (S.DEFAULT_PLAN_REL, "default"))

    def test_alias_read_from_block(self):
        root = self.gov("## Active Plan\n- File: `.ai-context/P.md`\n- Alias: `ZebraVerde`\n")
        self.assertEqual(S.read_active_plan_field(root, "Alias"), "ZebraVerde")
        self.assertEqual(S.read_active_plan_field(root, "File"), ".ai-context/P.md")

    def test_alias_missing_or_outside_block(self):
        root = self.gov("## Identity\n- Alias: X\n## Active Plan\n- File: a/b.md\n## Altro\n- Alias: Y\n")
        self.assertIsNone(S.read_active_plan_field(root, "Alias"))
        self.assertIsNone(S.read_active_plan_field(self.tmp / "nope", "Alias"))


class SessionSkillsTests(TmpCase):
    def state(self, **kw):
        data = {"channel": "B", "role": "plan-executor", "tid": "2.4", "role-recover": "", "solution-id": "TAI"}
        data.update(kw)
        p = self.tmp / "tai-state.json"
        p.write_text(json.dumps(data), encoding="utf-8")
        return p

    def prepare(self, state: Path):
        out = self.tmp / "out"
        return S.prepare_session_skills(state, ARTIFACTS, self.skills, out), out

    def test_executor_unresolved_role_warns_and_loads_core_only(self):
        self.put("B/turbo-core.md", "---\ntitle: c\n---\nCORE\n")
        res, out = self.prepare(self.state())
        self.assertEqual(res.outputs, ["info_skill_turbo-core.md"])
        self.assertIn("WARNING S02", res.diag_text)
        self.assertEqual((out / "info_skill_turbo-core.md").read_text(encoding="utf-8"), "---\ntitle: c\n---\nCORE\n")
        self.assertTrue(any("S02" in l for l in res.log_lines))

    def test_core_and_role_resolved_with_default_fallback_and_stale_cleanup(self):
        self.put("B/turbo-core.md", "CORE\n<include path=\"default/shared.md\" />\n")
        self.put("default/shared.md", "---\nt: s\n---\nSHARED\n")
        self.put("default/plan-definer.md", "DEFINER\n")
        out = self.tmp / "out"
        out.mkdir()
        (out / "info_skill_vecchia.md").write_text("stale", encoding="utf-8")
        res = S.prepare_session_skills(self.state(role="plan-definer"), ARTIFACTS, self.skills, out)
        self.assertEqual(res.outputs, ["info_skill_turbo-core.md", "info_skill_plan-definer.md"])
        self.assertEqual(res.diag_text, "")
        self.assertEqual((out / "info_skill_turbo-core.md").read_text(encoding="utf-8"), "CORE\nSHARED\n")
        self.assertFalse((out / "info_skill_vecchia.md").exists())

    def test_empty_role_defaults_to_plan_executor(self):
        self.put("B/turbo-core.md", "C\n")
        self.put("B/plan-executor.md", "E\n")
        res, _ = self.prepare(self.state(role=""))
        self.assertEqual(res.role, "plan-executor")
        self.assertEqual(res.outputs, ["info_skill_turbo-core.md", "info_skill_plan-executor.md"])

    def test_state_absent(self):
        with self.assertRaises(S.StateError):
            S.read_channel_role(self.tmp / "nope.json", ARTIFACTS, self.skills)

    def test_channel_empty_or_invalid(self):
        self.put("B/turbo-core.md", "C\n")
        for ch in ("", "Z", "../B"):
            with self.assertRaises(S.StateError, msg=repr(ch)):
                S.read_channel_role(self.state(channel=ch), ARTIFACTS, self.skills)

    def test_include_error_propagates(self):
        self.put("B/turbo-core.md", "<include path=\"default/manca.md\" />\n")
        with self.assertRaises(S.IncludeError):
            self.prepare(self.state())


class ManifestTests(unittest.TestCase):
    BASE = [
        "# Files to bundle", "",
        ".ai-context/SOLUTION_GOVERNANCE.md",
        ".ai-context/info_start_session/info_git.txt",
        ".ai-context/info_start_session/info_Changelog.md",
        ".ai-context/info_start_session/info_next_task.md",
    ]

    def test_plan_executor_no_plan_no_legacy_skill(self):
        lines = S.build_manifest_lines(["info_skill_turbo-core.md", "info_skill_plan-executor.md"],
                                       "plan-executor", ".ai-context/P.md", ["a/b.py"])
        self.assertEqual(lines, self.BASE + [
            ".ai-context/info_start_session/info_skill_turbo-core.md",
            ".ai-context/info_start_session/info_skill_plan-executor.md",
            "a/b.py",
        ])
        self.assertNotIn(".turbo-ai/docs/skill-uso-tools.md", lines)
        self.assertNotIn(".ai-context/P.md", lines)

    def test_plan_definer_adds_plan_before_extras_deduped(self):
        for role in ("plan-definer", "plan-updater"):
            lines = S.build_manifest_lines(["info_skill_turbo-core.md", f"info_skill_{role}.md"], role,
                                           ".ai-context/P.md", ["a/b.py", ".ai-context/P.md"])
            self.assertEqual(lines[-2:], [".ai-context/P.md", "a/b.py"])
            self.assertEqual(lines.count(".ai-context/P.md"), 1)

    def test_core_only_when_role_unresolved(self):
        lines = S.build_manifest_lines(["info_skill_turbo-core.md"], "plan-executor", None, [])
        self.assertEqual(lines[-1], ".ai-context/info_start_session/info_skill_turbo-core.md")


class ParserTests(unittest.TestCase):
    def test_extra_files_unchanged(self):
        self.assertEqual(S.extract_extra_startup_files(TASK_BODY), [
            ".turbo-ai/artifacts/startup-llm-session.py",
            ".turbo-ai/aaa-startup-llm-session.cmd",
            ".turbo-ai/artifacts/resolve-skills.py",
        ])

    def test_extra_files_unaffected_by_diagnostics_block(self):
        diag = S.build_diagnostics_block("[TAI-DIAG] WARNING S02: ruolo x\n")
        self.assertIn("S02", diag)
        self.assertEqual(S.extract_extra_startup_files(TASK_BODY + "\n" + diag),
                         S.extract_extra_startup_files(TASK_BODY))

    def test_override_changelog_unchanged(self):
        self.assertIsNone(S._extract_override_changelog_path(TASK_BODY))
        self.assertEqual(S._extract_override_changelog_path(TASK_BODY + "\nOverrideChangeLogPath: Documentation/\n"),
                         "Documentation/")


PLAN_TASKS = '<task tid="2.3">\na\n</task>\n<task tid="2.4">\nb\n</task>\n'
PLAN_LEGACY = '<next_task>\n<task tid="2.3">\na\n</task>\n</next_task>\n'


def st(**kw):
    d = {"channel": "B", "role": "plan-executor", "tid": "2.3", "role-recover": "", "solution-id": "TAI"}
    d.update(kw)
    return d


class TaskGateTests(unittest.TestCase):
    def test_resolvable_tid_goes_to_extraction(self):
        self.assertIsNone(S.task_gate(st(), PLAN_TASKS, E))

    def test_end_warns_n01_only_for_plan_executor(self):
        label, reason, diag = S.task_gate(st(tid="end", role="plan-executor"), PLAN_TASKS, E)
        self.assertEqual(label, "end")
        self.assertIn("WARNING N01", diag)
        self.assertIn("plan-updater | plan-definer | prepare-expert-system | bug-hunter-killer", diag)
        self.assertIn(r".\tais enter-role <ruolo>", diag)
        for role in (
            "documenter",
            "documenter:database",
            "expert-system",
            "prepare-expert-system",
            "plan-updater",
            "plan-definer",
            "bug-hunter-killer",
        ):
            label, _reason, diag = S.task_gate(st(tid="end", role=role), PLAN_TASKS, E)
            self.assertEqual(label, "end", role)
            self.assertEqual(diag, "", role)

    def test_end_does_not_need_the_plan(self):
        self.assertEqual(S.task_gate(st(tid="end"), None, E)[0], "end")

    def test_executor_tid_not_in_plan(self):
        label, reason, diag = S.task_gate(st(tid="9.9"), PLAN_TASKS, E)
        self.assertEqual(label, "(nessuno)")
        self.assertIn("'9.9'", reason)
        self.assertIn("ERROR N02", diag)
        self.assertIn("plan-updater | plan-definer | prepare-expert-system | bug-hunter-killer", diag)
        self.assertIn(r".\tais enter-role <ruolo>", diag)
        self.assertNotIn("E08", diag)

    def test_executor_empty_or_missing_tid(self):
        for state in (st(tid=""), {k: v for k, v in st().items() if k != "tid"}):
            label, reason, diag = S.task_gate(state, PLAN_TASKS, E)
            self.assertEqual((label, reason), ("(nessuno)", "tid vuoto in tai-state.json"))
            self.assertIn("ERROR N02", diag)

    def test_other_roles_unresolvable_tid_not_gated(self):
        self.assertIsNone(S.task_gate(st(tid="9.9", role="plan-updater"), PLAN_TASKS, E))

    def test_legacy_plan_not_gated(self):
        self.assertIsNone(S.task_gate(st(tid="9.9"), PLAN_LEGACY, E))
        self.assertIsNone(S.task_gate(st(tid=""), PLAN_LEGACY, E))

    def test_plan_missing_or_without_tags_left_to_extractor(self):
        self.assertIsNone(S.task_gate(st(tid="9.9"), None, E))
        self.assertIsNone(S.task_gate(st(tid="9.9"), "# solo prosa\n", E))

    def test_diagnostics_block_for_gate(self):
        _, _, diag = S.task_gate(st(tid="end"), PLAN_TASKS, E)
        block = S.build_diagnostics_block(diag)
        self.assertIn("## TAI-DIAGNOSTICS", block)
        self.assertIn("[WARNING N01]", block)
        self.assertIn("- ACTION: proporre il cambio ruolo", block)
        self.assertEqual(S.extract_extra_startup_files("TID: end\n\n# Nessun task estratto\n\n" + block), [])

    def test_gate_wrapper_reads_state_and_plan_from_disk(self):
        with tempfile.TemporaryDirectory() as td:
            tmp = Path(td)
            state = tmp / "tai-state.json"
            plan = tmp / "Piano.md"
            plan.write_text(PLAN_TASKS, encoding="utf-8")
            state.write_text(json.dumps(st(tid="end")), encoding="utf-8")
            self.assertEqual(S._startup_task_gate(state, plan, ARTIFACTS)[0], "end")
            state.write_text(json.dumps(st(tid="2.4")), encoding="utf-8")
            self.assertIsNone(S._startup_task_gate(state, plan, ARTIFACTS))
            self.assertIsNone(S._startup_task_gate(tmp / "assente.json", plan, ARTIFACTS))


class CriticalOutcomeTests(TmpCase):
    def test_skips_redundant_ok_none_outcome_but_keeps_diagnostics(self):
        tolm = self.tmp / "ToLlm.txt"
        buf = io.StringIO()
        with mock.patch.object(S, "TO_LLM_PATH", tolm), redirect_stdout(buf):
            tolm.write_text("", encoding="utf-8")
            self.assertEqual(S.log_critical_outcome("active-plan", "OK", 0, diag="none", detail="x"), "")
            self.assertEqual(S.log_critical_outcome("prepare-skills", "WARNING", 0, diag="S02", detail="core-only"),
                             "[TAI-OUTCOME] op=prepare-skills status=WARNING exit_code=0 diag=S02 detail=core-only")
            self.assertEqual(S.log_critical_outcome("task-gate", "ERROR", 0, diag="N02", detail="bad tid"),
                             "[TAI-OUTCOME] op=task-gate status=ERROR exit_code=0 diag=N02 detail=bad tid")
        written = tolm.read_text(encoding="utf-8")
        self.assertNotIn("op=active-plan", written)
        self.assertIn("diag=S02", written)
        self.assertIn("diag=N02", written)

    def test_inspect_tai_state_omits_outcome_when_valid(self):
        state = self.tmp / "tai-state.json"
        state.write_text(json.dumps(st()), encoding="utf-8")
        line, diag, outcome = S.inspect_tai_state(state, ARTIFACTS)
        self.assertTrue(line.startswith("tai-state: channel=B"))
        self.assertEqual(diag, "")
        self.assertEqual(outcome, "")

        state.write_text(json.dumps(st(tid="bad")), encoding="utf-8")
        line_err, diag_err, outcome_err = S.inspect_tai_state(state, ARTIFACTS)
        self.assertIn("schema invalido", line_err)
        self.assertIn("ERROR S01", diag_err)
        self.assertIn("status=ERROR exit_code=2 diag=S01", outcome_err)



class StartupEndGateIntegrationTests(TmpCase):
    """Integrazione end-to-end su S.main() per tid='end' (ZebraVerde-7.13)."""

    def _run_main(self, role: str, kb_result: tuple[str | None, str, str, str]):
        ai_ctx = self.tmp / ".ai-context"
        info_dir = ai_ctx / "info_start_session"
        art_dir = self.tmp / ".turbo-ai" / "artifacts"
        info_dir.mkdir(parents=True, exist_ok=True)
        art_dir.mkdir(parents=True, exist_ok=True)
        (ai_ctx / "SOLUTION_GOVERNANCE.md").write_text(
            "# Gov\n## Identity\n- DefaultChangeLogPath: `Documentation/`\n"
            "## Active Plan\n- File: `.ai-context/Piano-Multi-Task.md`\n- Alias: Zebra\n",
            encoding="utf-8",
        )
        (ai_ctx / "Piano-Multi-Task.md").write_text(PLAN_TASKS, encoding="utf-8")
        (ai_ctx / "tai-state.json").write_text(json.dumps(st(tid="end", role=role)), encoding="utf-8")
        fake_bundler = art_dir / "ContextBundler.exe"
        fake_bundler.write_bytes(b"")
        tolm = self.tmp / "ToLlm.txt"
        fake_skills = S.SessionSkills("B", role)
        fake_skills.outputs = ["info_skill_turbo-core.md"]

        def fake_find(name: str, _root: Path):
            if name == "ContextBundler.exe":
                return fake_bundler
            if name in ("tai-state.py", "extract-next-task.py"):
                return ARTIFACTS / name
            return None

        def fake_subproc(cmd, **_kw):
            return mock.Mock(returncode=0, stdout="", stderr="")

        buf = io.StringIO()
        with (
            mock.patch.object(S, "__file__", str(art_dir / "startup-llm-session.py")),
            mock.patch.object(S, "TO_LLM_PATH", tolm),
            mock.patch.object(S, "run", return_value=""),
            mock.patch.object(S, "find_script", side_effect=fake_find),
            mock.patch.object(S, "prepare_session_skills", return_value=fake_skills),
            mock.patch.object(S, "resolve_expert_kb", return_value=kb_result),
            mock.patch.object(S.subprocess, "run", side_effect=fake_subproc),
            redirect_stdout(buf),
        ):
            rc = S.main()
        info_text = (info_dir / "info_next_task.md").read_text(encoding="utf-8")
        tolm_text = tolm.read_text(encoding="utf-8")
        return rc, info_text, tolm_text

    def test_end_expert_system_kb_fresh_no_n01_no_diag(self):
        rc, info_text, tolm_text = self._run_main(
            "expert-system", (".ai-context/EXPERT_KB.md", "fresh", "ok", "")
        )
        self.assertEqual(rc, 0)
        self.assertNotIn("N01", info_text)
        self.assertNotIn("E08", info_text)
        self.assertNotIn("TAI-DIAGNOSTICS", info_text)
        self.assertNotIn("prepare-expert-system", info_text)
        self.assertIn(
            "Ruoli disponibili da expert-system: bug-hunter-killer | plan-updater | plan-definer",
            info_text,
        )
        self.assertNotIn("diag=N01", tolm_text)

    def test_end_expert_system_kb_stale_and_missing_keep_k01(self):
        cases = (
            (
                ".ai-context/EXPERT_KB.md",
                "stale",
                "commit abc",
                "[TAI-DIAG] WARNING K01: KB non aggiornata (commit abc)\n"
                "[TAI-DIAG] ACTION: proporre .\\tais enter-role prepare-expert-system\n",
            ),
            (
                None,
                "missing",
                "EXPERT_KB.md assente",
                "[TAI-DIAG] ERROR K01: KB primaria assente\n"
                "[TAI-DIAG] ACTION: proporre .\\tais enter-role prepare-expert-system\n",
            ),
        )
        for kb_res in cases:
            with self.subTest(kb_state=kb_res[1]):
                rc, info_text, tolm_text = self._run_main("expert-system", kb_res)
                self.assertEqual(rc, 0)
                self.assertNotIn("N01", info_text)
                self.assertNotIn("E08", info_text)
                self.assertIn("## TAI-DIAGNOSTICS", info_text)
                self.assertIn("K01", info_text)
                self.assertIn("prepare-expert-system", info_text)
                self.assertIn(
                    "Ruoli disponibili da expert-system: bug-hunter-killer | plan-updater | plan-definer",
                    info_text,
                )
                self.assertNotIn("diag=N01", tolm_text)
                self.assertIn("diag=K01", tolm_text)

    def test_end_plan_executor_emits_n01_with_bug_hunter_killer(self):
        rc, info_text, tolm_text = self._run_main("plan-executor", (None, "", "", ""))
        self.assertEqual(rc, 0)
        self.assertIn("WARNING N01", info_text)
        self.assertIn("plan-updater | plan-definer | prepare-expert-system | bug-hunter-killer", info_text)
        self.assertIn(r".\tais enter-role <ruolo>", info_text)
        self.assertIn("diag=N01", tolm_text)

    def test_end_documenter_and_no_task_roles_no_n01_no_e08(self):
        for role in ("documenter", "plan-updater", "plan-definer", "prepare-expert-system", "bug-hunter-killer"):
            with self.subTest(role=role):
                rc, info_text, tolm_text = self._run_main(role, (None, "", "", ""))
                self.assertEqual(rc, 0)
                self.assertNotIn("N01", info_text)
                self.assertNotIn("E08", info_text)
                self.assertNotIn("TAI-DIAGNOSTICS", info_text)
                self.assertNotIn("Ruoli disponibili da expert-system:", info_text)
                self.assertNotIn("diag=N01", tolm_text)



class ChannelGTests(TmpCase):
    """Test GeminiBridge-1.2: control plane invariato su AB/B/C e supporto canale G."""

    def _state(self, channel: str, role: str = "plan-executor") -> Path:
        data = {"channel": channel, "role": role, "tid": "1.2", "role-recover": "", "solution-id": "TAI"}
        p = self.tmp / "tai-state.json"
        p.write_text(json.dumps(data), encoding="utf-8", newline="\n")
        return p

    def test_resolve_and_list_channels_ab_b_c_g(self):
        rs = _load("resolve_skills", "resolve-skills.py")
        for ch in ("AB", "B", "C", "G"):
            self.put(f"{ch}/turbo-core.md", f"CORE-{ch}\n")
        self.put("default/plan-executor.md", "EXEC\n")
        self.assertEqual(rs.list_channels(self.skills), ["AB", "B", "C", "G"])
        for ch in ("AB", "B", "C", "G"):
            with self.subTest(channel=ch):
                self.assertEqual(rs.resolve(ch, "turbo-core", self.skills), self.skills / ch / "turbo-core.md")
                self.assertEqual(rs.resolve(ch, "plan-executor", self.skills), self.skills / "default" / "plan-executor.md")

    def test_switch_skill_supports_g_and_keeps_ab_b_c(self):
        sw = _load("switch_skill", "switch-skill.py")
        for ch in ("AB", "B", "C", "G"):
            self.put(f"{ch}/turbo-core.md", f"CORE-{ch}\n")
        opts = [val for _label, val in sw.load_options(self.skills) if val is not None]
        self.assertEqual(opts, ["AB", "B", "C", "G"])
        state = self._state("B")
        for ch in ("AB", "C", "G", "B"):
            with self.subTest(channel=ch):
                res = sw.apply_channel(ch, state_path=state, skills_dir=self.skills)
                self.assertEqual(res["channel"], ch)
                self.assertEqual(res["skill"], self.skills / ch / "turbo-core.md")
                self.assertEqual(json.loads(state.read_text(encoding="utf-8"))["channel"], ch)

    def test_switch_skill_refuses_g_without_turbo_core(self):
        sw = _load("switch_skill", "switch-skill.py")
        self.put("B/turbo-core.md", "CORE-B\n")
        state = self._state("B")
        before = state.read_bytes()
        with self.assertRaises(sw.SwitchError):
            sw.apply_channel("G", state_path=state, skills_dir=self.skills)
        self.assertEqual(state.read_bytes(), before)

    def test_prepare_session_skills_ab_b_c_g(self):
        self.put("default/plan-executor.md", "EXEC\n")
        for ch in ("AB", "B", "C", "G"):
            with self.subTest(channel=ch):
                self.put(f"{ch}/turbo-core.md", f"CORE-{ch}\n")
                out = self.tmp / f"out-{ch}"
                res = S.prepare_session_skills(self._state(ch), ARTIFACTS, self.skills, out)
                self.assertEqual(res.channel, ch)
                self.assertEqual(res.outputs, ["info_skill_turbo-core.md", "info_skill_plan-executor.md"])
                self.assertEqual(res.diag_text, "")
                self.assertEqual((out / "info_skill_turbo-core.md").read_text(encoding="utf-8"), f"CORE-{ch}\n")

    def test_startup_wrapper_skips_watchers_and_banner_for_channel_g(self):
        cmd_path = ROOT / ".turbo-ai" / "aaa-startup-llm-session.cmd"
        raw = cmd_path.read_bytes()
        self.assertGreater(raw.count(b"\r\n"), 0)
        self.assertEqual(raw.count(b"\r\n"), raw.count(b"\n"))
        text = raw.decode("utf-8")
        self.assertIn("REM Version 1.7", text)
        self.assertIn("TAI_FORCE_WATCHERS", text)
        self.assertIn("--with-watchers", text)
        self.assertIn("ch=='G'", text)
        self.assertIn("if defined SKIP_WATCHERS goto :SkipWatchers", text)
        self.assertIn("\r\n:SkipWatchers\r\n", text)
        self.assertIn("if defined SKIP_WATCHERS goto :SkipToLlm", text)
        idx_skip = text.index("goto :SkipWatchers")
        idx_watcher = text.index("from-llm-watcher.cmd")
        idx_tail = text.index("tail-watch.cmd")
        idx_label = text.index("\r\n:SkipWatchers\r\n")
        idx_py = text.index("python startup-llm-session.py")
        idx_banner_guard = text.index("if defined SKIP_WATCHERS goto :SkipToLlm")
        idx_banner = text.index('>> "%USERPROFILE%\\Downloads\\ToLlm.txt"')
        self.assertLess(idx_skip, idx_watcher)
        self.assertLess(idx_watcher, idx_tail)
        self.assertLess(idx_tail, idx_label)
        self.assertLess(idx_label, idx_py)
        self.assertLess(idx_py, idx_banner_guard)
        self.assertLess(idx_banner_guard, idx_banner)

if __name__ == "__main__":
    unittest.main()
