#!/usr/bin/env python3
# Copyright (c) 2026 Stefano Vesco (IK0VCK) - CatSW. All rights reserved.
# Licensed under the MIT License. See LICENSE file in the project root for full license information.
# Version 1.0
"""Tests for propagated.py, the `advance` guard of tai-state.py and the injection of
startup-llm-session.py. Everything runs on temporary directories and copies: never on real plan or state."""

import contextlib
import importlib.util
import io
import json
import sys
import tempfile
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parents[3]
ARTIFACTS = ROOT / ".turbo-ai" / "artifacts"


def _load(name, filename):
    mod = sys.modules.get(name)
    if mod is not None:
        return mod
    spec = importlib.util.spec_from_file_location(name, ARTIFACTS / filename)
    mod = importlib.util.module_from_spec(spec)
    sys.modules[name] = mod
    spec.loader.exec_module(mod)
    return mod


prop = _load("propagated", "propagated.py")
ts = _load("tai_state", "tai-state.py")
startup = _load("startup_llm_session", "startup-llm-session.py")

PLAN = """---
title: plan di prova
---
## M1 - Prova [DETTAGLIATA]

### Uno
<task tid="1.1">
Title 1.1
Acceptance criteria:
- PROPAGATE TO 1.3: il valore A. PROPAGATE TO 1.4, 1.5: il valore B
</task>

### Due
<task tid="1.2">
Title 1.2 (nessuna dichiarazione; cita `PROPAGATE TO` e `PROPAGATE TO <tid>: x` solo in prosa)
</task>

### Tre
<task tid="1.3">
Title 1.3
- PROPAGATE TO 1.1: destinazione gia' chiusa; PROPAGATE TO 9.9: destinazione inesistente
</task>

### Quattro
<task tid="1.4">
Title 1.4
</task>

### Cinque
<task tid="1.5">
Title 1.5
</task>
"""

GOVERNANCE = """# Gov

## Active Plan
- File: `.ai-context/Piano-Multi-Task.md`
- Alias: ZebraVerde

## Altro
- Alias: NonQui
"""


def make_root(tmp, tid="1.1", plan=PLAN):
    root = Path(tmp)
    (root / ".ai-context").mkdir(parents=True)
    (root / ".turbo-ai").mkdir()
    (root / ".ai-context" / "SOLUTION_GOVERNANCE.md").write_text(GOVERNANCE, encoding="utf-8", newline="\n")
    (root / ".ai-context" / "Piano-Multi-Task.md").write_text(plan, encoding="utf-8", newline="\n")
    state = {"channel": "B", "role": "plan-executor", "tid": tid, "role-recover": "", "solution-id": "TAI"}
    (root / ".ai-context" / "tai-state.json").write_text(json.dumps(state) + "\n", encoding="utf-8", newline="\n")
    return root


def write_prop(root, name, text, newline="\n"):
    d = root / ".ai-context" / "propagated"
    d.mkdir(parents=True, exist_ok=True)
    (d / name).write_text(text, encoding="utf-8", newline=newline)
    return d / name


class TestAliasAndNames(unittest.TestCase):
    def test_slug(self):
        self.assertEqual(prop.slugify_alias("ZebraVerde"), "zebra-verde")
        self.assertEqual(prop.slugify_alias("zebra-verde"), "zebra-verde")
        self.assertEqual(prop.slugify_alias("Agosto_Rosso.2"), "agosto-rosso-2")

    def test_filename(self):
        self.assertEqual(prop.propagated_filename("zebra-verde", "5.6"), "zebra-verde-5.6.md")
        with self.assertRaises(ValueError):
            prop.propagated_filename("zebra-verde", "5.06")

    def test_resolve_from_governance(self):
        with tempfile.TemporaryDirectory() as tmp:
            root = make_root(tmp)
            plan = root / ".ai-context" / "Piano-Multi-Task.md"
            self.assertEqual(prop.resolve_plan_alias(plan, None), "zebra-verde")
            self.assertEqual(prop.resolve_plan_alias(None, None, root=root), "zebra-verde")
            (root / ".ai-context" / "SOLUTION_GOVERNANCE.md").write_text("## Active Plan\n- File: x.md\n", encoding="utf-8")
            with self.assertRaises(prop.PlanAliasError):
                prop.resolve_plan_alias(plan, None)


class TestDeclarations(unittest.TestCase):
    def test_multiple_per_line_and_lists(self):
        decls = prop.parse_declarations("- PROPAGATE TO 1.3: valore A. PROPAGATE TO 1.4, 1.5: valore B\n")
        self.assertEqual([d.dests for d in decls], [("1.3",), ("1.4", "1.5")])
        self.assertEqual(decls[0].text, "valore A.")
        self.assertEqual(decls[1].text, "valore B")
        self.assertEqual(prop.declared_destinations("PROPAGATE TO 1.3: a\nPROPAGATE TO 1.3, 2.1: b"), ["1.3", "2.1"])

    def test_none_and_placeholders(self):
        txt = "usa `PROPAGATE TO`, `PROPAGATE TO <tid>: x`, PROPAGATE TO T5.2: y, PROPAGATE TO 5.06: z\n"
        self.assertEqual(prop.parse_declarations(txt), [])
        self.assertEqual(prop.declared_destinations(""), [])

    def test_fenced_block_ignored(self):
        txt = "```\nPROPAGATE TO 1.3: nel blocco\n```\nPROPAGATE TO 1.4: fuori\n"
        self.assertEqual(prop.declared_destinations(txt), ["1.4"])


class TestFileAndMissing(unittest.TestCase):
    TASK = "PROPAGATE TO 1.3: a\nPROPAGATE TO 1.4, 1.5: b\n"

    def test_absent_file_all_missing(self):
        with tempfile.TemporaryDirectory() as tmp:
            self.assertEqual(prop.missing_destinations(self.TASK, Path(tmp) / "no.md"), ["1.3", "1.4", "1.5"])

    def test_no_declaration_nothing_missing(self):
        with tempfile.TemporaryDirectory() as tmp:
            self.assertEqual(prop.missing_destinations("niente", Path(tmp) / "no.md"), [])

    def test_section_absent_empty_complete(self):
        with tempfile.TemporaryDirectory() as tmp:
            p = Path(tmp) / "f.md"
            p.write_text("tid: 1.1\n## TO 1.3\n- v1\n", encoding="utf-8", newline="\n")
            self.assertEqual(prop.missing_destinations(self.TASK, p), ["1.4", "1.5"])
            p.write_text("tid: 1.1\n## TO 1.3\n- v1\n## TO 1.4, 1.5\n\n", encoding="utf-8", newline="\n")
            self.assertEqual(prop.missing_destinations(self.TASK, p), ["1.4", "1.5"])
            p.write_text("tid: 1.1\r\n## TO 1.3\r\n- v1\r\n## TO 1.4, 1.5\r\n- v2\r\n  continua\r\n", encoding="utf-8", newline="")
            self.assertEqual(prop.missing_destinations(self.TASK, p), [])
            pf = prop.parse_file(p)
            self.assertEqual(pf.tid, "1.1")
            self.assertEqual(pf.sections[1].items, ["v2\n  continua"])

    def test_plan_field_and_ignored_headers(self):
        with tempfile.TemporaryDirectory() as tmp:
            p = Path(tmp) / "f.md"
            p.write_text("tid: 1.1\nplan: zebra-verde\n## Note\n- ignorato\n## TO 1.3\n- v\n", encoding="utf-8", newline="\n")
            pf = prop.parse_file(p)
            self.assertEqual((pf.tid, pf.plan), ("1.1", "zebra-verde"))
            self.assertEqual([(s.dests, s.items) for s in pf.sections], [(("1.3",), ["v"])])


class TestAdvanceGuard(unittest.TestCase):
    def run_advance(self, root, dry_run=False):
        state = root / ".ai-context" / "tai-state.json"
        err = io.StringIO()
        with contextlib.redirect_stderr(err), contextlib.redirect_stdout(io.StringIO()) as out:
            argv = ["advance", "--state", str(state), "--root", str(root)] + (["--dry-run"] if dry_run else [])
            code = ts.main(argv)
        return code, out.getvalue(), err.getvalue()

    def state_bytes(self, root):
        return (root / ".ai-context" / "tai-state.json").read_bytes()

    def test_blocked_without_file(self):
        with tempfile.TemporaryDirectory() as tmp:
            root = make_root(tmp, "1.1")
            before = self.state_bytes(root)
            code, _out, err = self.run_advance(root)
            self.assertEqual(code, 2)
            self.assertIn("S09", err)
            self.assertIn(".ai-context/propagated/zebra-verde-1.1.md", err)
            for d in ("1.3", "1.4", "1.5"):
                self.assertIn(d, err)
            self.assertEqual(self.state_bytes(root), before)
            code, _out, _err = self.run_advance(root, dry_run=True)
            self.assertEqual(code, 2)
            self.assertEqual(self.state_bytes(root), before)

    def test_blocked_with_empty_or_partial_section(self):
        with tempfile.TemporaryDirectory() as tmp:
            root = make_root(tmp, "1.1")
            before = self.state_bytes(root)
            write_prop(root, "zebra-verde-1.1.md", "tid: 1.1\n## TO 1.3\n- A\n## TO 1.4, 1.5\n")
            code, _out, err = self.run_advance(root)
            self.assertEqual(code, 2)
            self.assertIn("1.4, 1.5", err)
            self.assertNotIn("per 1.3", err)
            self.assertEqual(self.state_bytes(root), before)

    def test_allowed_with_complete_file(self):
        with tempfile.TemporaryDirectory() as tmp:
            root = make_root(tmp, "1.1")
            write_prop(root, "zebra-verde-1.1.md", "tid: 1.1\n## TO 1.3\n- A\n## TO 1.4, 1.5\n- B\n")
            code, out, _err = self.run_advance(root)
            self.assertEqual(code, 0)
            self.assertIn("COMPLETED_TID: 1.1", out)
            self.assertIn("NEXT_TID: 1.2", out)
            self.assertEqual(json.loads(self.state_bytes(root))["tid"], "1.2")

    def test_task_without_declaration_unaffected(self):
        with tempfile.TemporaryDirectory() as tmp:
            root = make_root(tmp, "1.2")
            code, out, _err = self.run_advance(root)
            self.assertEqual(code, 0)
            self.assertIn("NEXT_TID: 1.3", out)

    def test_unknown_or_closed_destinations_only_warn(self):
        with tempfile.TemporaryDirectory() as tmp:
            root = make_root(tmp, "1.3")
            code, out, _err = self.run_advance(root)
            self.assertEqual(code, 0)
            self.assertIn("WARNING S10: PROPAGATE TO 1.1", out)
            self.assertIn("WARNING S10: PROPAGATE TO 9.9", out)
            self.assertEqual(json.loads(self.state_bytes(root))["tid"], "1.4")

    def test_no_retroactivity_other_plan_file_does_not_satisfy(self):
        with tempfile.TemporaryDirectory() as tmp:
            root = make_root(tmp, "1.1")
            write_prop(root, "altro-piano-1.1.md", "tid: 1.1\n## TO 1.3, 1.4, 1.5\n- X\n")
            code, _out, err = self.run_advance(root)
            self.assertEqual(code, 2)
            self.assertIn("S09", err)


def make_propagated_dir(tmp):
    d = Path(tmp) / "propagated"
    d.mkdir()
    (d / "zebra-verde-5.4.md").write_text("tid: 5.4\n## TO 5.10\n- da quattro\n## TO 5.1\n- solo 5.1\n", encoding="utf-8", newline="\n")
    (d / "zebra-verde-5.6.md").write_text("tid: 5.6\n## TO 5.10, 5.12, 5.13\n- da sei A\n- da sei B\n", encoding="utf-8", newline="\n")
    (d / "zebra-verde-5.10.md").write_text("tid: 5.10\n## TO 5.12\n- da dieci\n", encoding="utf-8", newline="\n")
    (d / "altro-piano-5.6.md").write_text("tid: 5.6\n## TO 5.10\n- ALTRO PIANO\n", encoding="utf-8", newline="\n")
    (d / "zebra-verde-bis-5.4.md").write_text("tid: 5.4\n## TO 5.10\n- ALTRO ALIAS\n", encoding="utf-8", newline="\n")
    return d


class TestCollect(unittest.TestCase):
    def test_direct_match_and_order(self):
        with tempfile.TemporaryDirectory() as tmp:
            d = make_propagated_dir(tmp)
            block = prop.collect_for("5.10", d, "zebra-verde")
            self.assertTrue(block.startswith("##### Ereditato dai task chiusi\n"))
            self.assertLess(block.index("Da 5.4:"), block.index("Da 5.6:"))
            self.assertIn("- da sei A\n- da sei B", block)
            self.assertNotIn("ALTRO", block)
            self.assertNotIn("solo 5.1", block)
            self.assertNotIn("da dieci", block)

    def test_order_by_numeric_origin_tid(self):
        with tempfile.TemporaryDirectory() as tmp:
            d = make_propagated_dir(tmp)
            block = prop.collect_for("5.12", d, "zebra-verde")
            self.assertLess(block.index("Da 5.6:"), block.index("Da 5.10:"))

    def test_ancestor_match(self):
        with tempfile.TemporaryDirectory() as tmp:
            d = make_propagated_dir(tmp)
            block = prop.collect_for("5.10.1", d, "zebra-verde")
            self.assertIn("da sei A", block)
            self.assertIn("da quattro", block)
            self.assertNotIn("solo 5.1", block)
            self.assertIn("solo 5.1", prop.collect_for("5.1.2", d, "zebra-verde"))

    def test_isolation_between_plans(self):
        with tempfile.TemporaryDirectory() as tmp:
            d = make_propagated_dir(tmp)
            self.assertIn("ALTRO PIANO", prop.collect_for("5.10", d, "altro-piano"))
            self.assertNotIn("da sei", prop.collect_for("5.10", d, "altro-piano"))
            self.assertIn("ALTRO ALIAS", prop.collect_for("5.10", d, "zebra-verde-bis"))

    def test_nothing_no_block(self):
        with tempfile.TemporaryDirectory() as tmp:
            d = make_propagated_dir(tmp)
            self.assertEqual(prop.collect_for("5.11", d, "zebra-verde"), "")
            self.assertEqual(prop.collect_for("5.10", Path(tmp) / "nope", "zebra-verde"), "")

    def test_inject_after_tid_line(self):
        out = prop.inject_block("TID: 5.10\n\nCorpo del task\n", "##### Ereditato dai task chiusi\n\nDa 5.6:\n- v\n")
        self.assertEqual(out.split("\n")[0], "TID: 5.10")
        self.assertLess(out.index("##### Ereditato"), out.index("Corpo del task"))
        self.assertEqual(prop.inject_block("TID: 5.10\n\nx\n", ""), "TID: 5.10\n\nx\n")


class TestStartupInjection(unittest.TestCase):
    def test_direct_ancestor_and_isolation(self):
        with tempfile.TemporaryDirectory() as tmp:
            root = make_root(tmp, "5.10")
            plan = root / ".ai-context" / "Piano-Multi-Task.md"
            d = make_propagated_dir(tmp)
            for tid in ("5.10", "5.10.1"):
                body = f"TID: {tid}\n\nCorpo\n"
                out = startup.apply_inherited_block(body, root, plan, ARTIFACTS, propagated_dir=d)
                self.assertTrue(out.startswith(f"TID: {tid}\n\n##### Ereditato dai task chiusi\n"))
                self.assertIn("da sei A", out)
                self.assertNotIn("ALTRO", out)
                self.assertTrue(out.rstrip().endswith("Corpo"))

    def test_default_dir_and_unchanged_cases(self):
        with tempfile.TemporaryDirectory() as tmp:
            root = make_root(tmp, "5.10")
            plan = root / ".ai-context" / "Piano-Multi-Task.md"
            write_prop(root, "zebra-verde-5.6.md", "tid: 5.6\n## TO 5.10\n- v\n")
            out = startup.apply_inherited_block("TID: 5.10\n\nC\n", root, plan, ARTIFACTS)
            self.assertIn("Da 5.6:\n- v", out)
            for body in ("TID: 5.11\n\nC\n", "TID: (legacy)\n\nC\n", "TID: end\n\nmotivo\n", "# Plan not found\n"):
                self.assertEqual(startup.apply_inherited_block(body, root, plan, ARTIFACTS), body)


if __name__ == "__main__":
    unittest.main()
