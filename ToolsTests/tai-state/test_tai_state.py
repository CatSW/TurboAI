#!/usr/bin/env python3
# Copyright (c) 2026 Stefano Vesco (IK0VCK) - CatSW. All rights reserved.
"""Test per tai-state.py (schema v1 di .ai-context/tai-state.json, T2.1; avanzamento, ruoli e tag di commit, T2.9)."""

import importlib.util
import json
import os
import re
import shutil
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path
from unittest import mock

ROOT = Path(__file__).resolve().parents[2]
SCRIPT = ROOT / ".turbo-ai" / "artifacts" / "tai-state.py"

_spec = importlib.util.spec_from_file_location("tai_state", SCRIPT)
ts = importlib.util.module_from_spec(_spec)
sys.modules["tai_state"] = ts  # richiesto da dataclass + annotations
_spec.loader.exec_module(ts)

ENV = dict(os.environ, PYTHONUTF8="1", PYTHONIOENCODING="utf-8")

VALID = {"channel": "B", "role": "plan-executor", "tid": "2.2", "role-recover": "", "solution-id": "TAI"}
VALID_TEXT = '{"channel": "B", "role": "plan-executor", "tid": "2.2", "role-recover": "", "solution-id": "TAI"}\n'


def valid(**over):
    d = dict(VALID)
    d.update(over)
    return d


class StateCase(unittest.TestCase):
    def setUp(self):
        self._tmp = tempfile.TemporaryDirectory()
        self.dir = Path(self._tmp.name)
        self.path = self.dir / "tai-state.json"

    def tearDown(self):
        self._tmp.cleanup()

    def put(self, obj=None, raw=None):
        self.path.write_bytes(raw if raw is not None else json.dumps(obj).encode("utf-8"))

    def run_cli(self, *args):
        r = subprocess.run([sys.executable, str(SCRIPT), *map(str, args)],
                           capture_output=True, text=True, encoding="utf-8", env=ENV)
        return r.returncode, r.stdout, r.stderr

    def diag_codes(self, stderr):
        return re.findall(r"\[TAI-DIAG\] ERROR (\w+):", stderr)


class Validate(unittest.TestCase):
    def test_valido(self):
        self.assertEqual(ts.validate(VALID), [])

    def test_role_ammessi(self):
        for r in ts.ROLES:
            self.assertEqual(ts.validate(valid(role=r)), [], r)

    def test_role_invalido_o_vuoto(self):
        self.assertTrue(ts.validate(valid(role="boh")))
        self.assertTrue(ts.validate(valid(role="")))

    def test_channel_ab_b_c_e_g_validi(self):
        for ch in ("AB", "B", "C", "G"):
            self.assertEqual(ts.validate(valid(channel=ch)), [], ch)

    def test_channel_vuoto_o_non_stringa(self):
        self.assertTrue(ts.validate(valid(channel="")))
        self.assertTrue(ts.validate(valid(channel="  ")))
        self.assertTrue(ts.validate(valid(channel=1)))

    def test_tid_ammessi(self):
        for t in ("", "end", "0", "1.0", "2.10", "10.2.3"):
            self.assertEqual(ts.validate(valid(tid=t)), [], t)

    def test_tid_invalidi(self):
        for t in ("01", "1.", ".1", "1.x", "END", " 2.1", "2.1 ", "T2.1"):
            self.assertTrue(ts.validate(valid(tid=t)), t)

    def test_role_recover(self):
        self.assertEqual(ts.validate(valid(**{"role-recover": "bug-hunter-killer"})), [])
        self.assertTrue(ts.validate(valid(**{"role-recover": "boh"})))

    def test_solution_id(self):
        for s in ("", "TAI", "abc123"):
            self.assertEqual(ts.validate(valid(**{"solution-id": s})), [], s)
        for s in ("TA-I", "T AI", "TAÌ", "T_AI"):
            self.assertTrue(ts.validate(valid(**{"solution-id": s})), s)

    def test_chiave_mancante(self):
        d = valid()
        del d["solution-id"]
        self.assertEqual(len(ts.validate(d)), 1)

    def test_radice_non_oggetto(self):
        self.assertTrue(ts.validate([1]))

    def test_chiavi_sconosciute_ammesse(self):
        self.assertEqual(ts.validate(valid(extra={"a": 1})), [])

    def test_riuso_tid_re_estrattore(self):
        ent = sys.modules["extract_next_task"]
        self.assertIs(ts.TID_RE, ent.TID_RE)
        self.assertIs(ts.tid_key, ent.tid_key)


class Lettura(StateCase):
    def test_assente(self):
        data, problems = ts.load_state(self.path)
        self.assertIsNone(data)
        self.assertTrue(problems)

    def test_json_invalido(self):
        self.put(raw=b"{non json")
        data, problems = ts.load_state(self.path)
        self.assertIsNone(data)
        self.assertTrue(problems)

    def test_radice_array(self):
        self.put([1, 2])
        self.assertIsNone(ts.load_state(self.path)[0])

    def test_bom_e_crlf(self):
        text = '{\r\n  "channel": "B",\r\n  "role": "plan-executor",\r\n  "tid": "2.2",\r\n' \
               '  "role-recover": "",\r\n  "solution-id": "TAI"\r\n}\r\n'
        self.put(raw=b"\xef\xbb\xbf" + text.encode("utf-8"))
        data, problems = ts.load_state(self.path)
        self.assertEqual((data, problems), (VALID, []))

    def test_schema_invalido_restituisce_dati_e_problemi(self):
        self.put(valid(tid="x"))
        data, problems = ts.load_state(self.path)
        self.assertEqual(data["tid"], "x")
        self.assertEqual(len(problems), 1)


class Scrittura(StateCase):
    def test_set_tid_cambia_solo_tid(self):
        self.put(valid(tid="2.1", extra=[1, {"a": "è"}], altro="x"))
        before = json.loads(self.path.read_text(encoding="utf-8"))
        rc, out, err = self.run_cli("set", "--state", self.path, "--tid", "2.2")
        self.assertEqual((rc, err), (0, ""))
        self.assertEqual(out, "OK: channel=B role=plan-executor tid=2.2\n")
        after = json.loads(self.path.read_text(encoding="utf-8"))
        expected = dict(before)
        expected["tid"] = "2.2"
        self.assertEqual(after, expected)
        self.assertEqual(after["extra"], [1, {"a": "è"}])

    def test_chiavi_sconosciute_in_coda_ordine_preservato(self):
        self.put({"zeta": 1, "tid": "1", "channel": "B", "alfa": 2, "role": "plan-executor",
                  "role-recover": "", "solution-id": "TAI"})
        self.assertEqual(self.run_cli("set", "--state", self.path, "--tid", "2")[0], 0)
        self.assertEqual(list(json.loads(self.path.read_text(encoding="utf-8"))),
                         ["channel", "role", "tid", "role-recover", "solution-id", "zeta", "alfa"])

    def test_formato_file_utf8_lf_senza_bom(self):
        self.put(raw=b"\xef\xbb\xbf" + VALID_TEXT.replace("\n", "\r\n").encode("utf-8"))
        self.assertEqual(self.run_cli("set", "--state", self.path, "--tid", "3.0")[0], 0)
        raw = self.path.read_bytes()
        self.assertFalse(raw.startswith(b"\xef\xbb\xbf"))
        self.assertNotIn(b"\r", raw)
        self.assertTrue(raw.endswith(b"\n"))
        self.assertEqual(raw.decode("utf-8"), VALID_TEXT.replace("2.2", "3.0"))

    def test_set_channel_g_e_ritorno_a_b(self):
        self.put(valid(channel="B", tid="1.2"))
        for ch in ("AB", "C", "G", "B"):
            rc, out, err = self.run_cli("set", "--state", self.path, "--channel", ch)
            self.assertEqual((rc, err), (0, ""), ch)
            self.assertEqual(out, f"OK: channel={ch} role=plan-executor tid=1.2\n")
            data = json.loads(self.path.read_text(encoding="utf-8"))
            self.assertEqual(data["channel"], ch)
            self.assertEqual(data["tid"], "1.2")

    def test_set_identico_non_altera_i_byte(self):
        self.path.write_bytes(VALID_TEXT.encode("utf-8"))
        self.assertEqual(self.run_cli("set", "--state", self.path, "--tid", "2.2")[0], 0)
        self.assertEqual(self.path.read_bytes(), VALID_TEXT.encode("utf-8"))

    def test_set_valore_vuoto_ammesso(self):
        self.put(valid())
        self.assertEqual(self.run_cli("set", "--state", self.path, "--tid", "", "--role-recover", "")[0], 0)
        self.assertEqual(json.loads(self.path.read_text(encoding="utf-8"))["tid"], "")

    def test_set_valore_invalido_non_scrive(self):
        self.path.write_bytes(VALID_TEXT.encode("utf-8"))
        rc, _, err = self.run_cli("set", "--state", self.path, "--tid", "01")
        self.assertEqual((rc, self.diag_codes(err)), (2, ["S01"]))
        self.assertIn("[TAI-OUTCOME] op=set status=INVALID exit_code=2 diag=S01", err)
        self.assertEqual(self.path.read_bytes(), VALID_TEXT.encode("utf-8"))

    def test_set_senza_opzioni_exit1(self):
        self.put(valid())
        self.assertEqual(self.run_cli("set", "--state", self.path)[0], 1)

    def test_set_file_assente_crea_se_completo(self):
        args = ["set", "--state", self.path, "--channel", "B", "--role", "plan-executor",
                "--tid", "1.0", "--role-recover", "", "--solution-id", "TAI"]
        self.assertEqual(self.run_cli(*args)[0], 0)
        self.assertEqual(ts.load_state(self.path), (valid(tid="1.0"), []))

    def test_set_file_assente_incompleto_non_crea(self):
        rc, _, err = self.run_cli("set", "--state", self.path, "--tid", "1.0")
        self.assertEqual((rc, self.diag_codes(err)[0]), (2, "S01"))
        self.assertFalse(self.path.exists())

    def test_set_file_illeggibile_non_sovrascritto(self):
        self.put(raw=b"{non json")
        rc, _, _ = self.run_cli("set", "--state", self.path, "--tid", "1.0")
        self.assertEqual(rc, 2)
        self.assertEqual(self.path.read_bytes(), b"{non json")

    def test_scrittura_atomica_nessun_temp_residuo(self):
        self.path.write_bytes(VALID_TEXT.encode("utf-8"))
        self.assertEqual(self.run_cli("set", "--state", self.path, "--tid", "9")[0], 0)
        self.assertEqual([p.name for p in self.dir.iterdir()], ["tai-state.json"])

    def test_scrittura_atomica_replace_fallito_lascia_originale(self):
        self.path.write_bytes(VALID_TEXT.encode("utf-8"))
        with mock.patch.object(ts.os, "replace", side_effect=OSError("boom")):
            with self.assertRaises(OSError):
                ts.write_state(self.path, valid(tid="9"))
        self.assertEqual(self.path.read_bytes(), VALID_TEXT.encode("utf-8"))
        self.assertEqual([p.name for p in self.dir.iterdir()], ["tai-state.json"])


class Cli(StateCase):
    def test_validate_ok(self):
        self.put(valid())
        rc, out, err = self.run_cli("validate", "--state", self.path)
        self.assertEqual(rc, 0)
        self.assertEqual(out, "OK: channel=B role=plan-executor tid=2.2\n")
        self.assertNotIn("[TAI-OUTCOME]", out)
        self.assertEqual(err, "")

    def test_validate_errori_s01_exit2(self):
        self.put(valid(role="boh", tid="x"))
        rc, _, err = self.run_cli("validate", "--state", self.path)
        self.assertEqual((rc, self.diag_codes(err)), (2, ["S01", "S01"]))
        self.assertRegex(err, r"(?m)^\[TAI-DIAG\] ERROR S01: ")
        self.assertIn("[TAI-OUTCOME] op=validate status=INVALID exit_code=2 diag=S01", err)

    def test_validate_assente_exit2(self):
        rc, _, err = self.run_cli("validate", "--state", self.path)
        self.assertEqual((rc, self.diag_codes(err)), (2, ["S01"]))

    def test_show(self):
        self.put(valid(extra=1))
        rc, out, _ = self.run_cli("show", "--state", self.path)
        self.assertEqual(rc, 0)
        self.assertEqual(len(out.splitlines()), 1)
        self.assertEqual(json.loads(out.splitlines()[0]), valid(extra=1))

    def test_show_assente_exit2(self):
        self.assertEqual(self.run_cli("show", "--state", self.path)[0], 2)

    def test_uso_scorretto_exit1(self):
        self.assertEqual(self.run_cli()[0], 1)
        self.assertEqual(self.run_cli("boh")[0], 1)

    def test_path_di_default_dalla_posizione_dello_script(self):
        self.assertEqual(ts.default_state_path(), ROOT / ".ai-context" / "tai-state.json")


class StatoDelRepo(unittest.TestCase):
    def test_tai_state_json_del_repo_valido(self):
        data, problems = ts.load_state(ts.default_state_path())
        self.assertIsNotNone(data)
        self.assertEqual(problems, [])

    def test_no_task_roles_e_disaccoppiamento_expert_kb(self):
        self.assertEqual(
            ts.NO_TASK_ROLES,
            ("plan-updater", "plan-definer", "prepare-expert-system", "bug-hunter-killer"),
        )
        self.assertEqual(ts.VERSION, "2.4")
        self.assertNotIn("expert_kb", SCRIPT.read_text(encoding="utf-8"))


GOV = "# G\n\n## Active Plan\n- File: `.ai-context/Piano.md`\n- Alias: Zebra\n"
PLAN = ('# Piano\n<task tid="2.3">\na\n</task>\n<task tid="2.3.1">\nb\n</task>\n'
        '<task tid="2.4">\nc\n</task>\n')
PLAN_E03 = '<task tid="2.4">\na\n</task>\n<task tid="2.3">\nb\n</task>\n'
PLAN_LEGACY = '<next_task>\n<task tid="2.3">\na\n</task>\n</next_task>\n<task tid="2.4">\nc\n</task>\n'


class FlowCase(unittest.TestCase):
    """Fixture: root temporanea con governance, piano e stato (T2.9)."""

    def setUp(self):
        self._tmp = tempfile.TemporaryDirectory()
        self.addCleanup(self._tmp.cleanup)
        self.root = Path(self._tmp.name)
        (self.root / ".ai-context").mkdir()
        self.gov = self.root / ".ai-context" / "SOLUTION_GOVERNANCE.md"
        self.plan = self.root / ".ai-context" / "Piano.md"
        self.state = self.root / ".ai-context" / "tai-state.json"
        self.gov.write_text(GOV, encoding="utf-8")
        self.plan.write_text(PLAN, encoding="utf-8")
        self.put_state()

    def put_state(self, **over):
        self.state.write_bytes(ts.serialize(valid(**{"tid": "2.3", **over})).encode("utf-8"))

    def cli(self, cmd, *args):
        r = subprocess.run([sys.executable, str(SCRIPT), cmd, *map(str, args),
                            "--root", str(self.root), "--state", str(self.state)],
                           capture_output=True, text=True, encoding="utf-8", env=ENV)
        return r.returncode, r.stdout, r.stderr

    def data(self):
        return json.loads(self.state.read_text(encoding="utf-8"))

    def assert_refused(self, rc_out_err, code, state_before=None):
        rc, out, err = rc_out_err
        self.assertEqual(rc, 2, err)
        self.assertIn(f"[TAI-DIAG] ERROR {code}:", err)
        self.assertIn(f"status=REFUSED exit_code=2 diag={code}", err)
        self.assertEqual(out, "")
        if state_before is not None:
            self.assertEqual(self.state.read_bytes(), state_before)


class Avanzamento(FlowCase):
    def test_sotto_livelli_e_fine_piano(self):
        rc, out, err = self.cli("advance")
        self.assertEqual((rc, err), (0, ""))
        self.assertIn("COMPLETED_TID: 2.3", out)
        self.assertIn("NEXT_TID: 2.3.1", out)
        self.assertIn("COMMIT_TAG: [TAI-Zebra-2.3]", out)
        self.assertNotIn("[TAI-OUTCOME]", out)
        self.assertEqual(self.data()["tid"], "2.3.1")
        rc, out, _ = self.cli("advance")
        self.assertIn("COMPLETED_TID: 2.3.1", out)
        self.assertIn("NEXT_TID: 2.4", out)
        self.assertIn("COMMIT_TAG: [TAI-Zebra-2.3.1]", out)
        self.assertEqual(self.data()["tid"], "2.4")
        rc, out, _ = self.cli("advance")
        self.assertEqual(rc, 0)
        self.assertIn("COMPLETED_TID: 2.4", out)
        self.assertIn("NEXT_TID: end", out)
        self.assertIn("COMMIT_TAG: [TAI-Zebra-2.4]", out)
        self.assertIn("OPTIONS: plan-updater | plan-definer | prepare-expert-system | bug-hunter-killer", out)
        self.assertIn("TRANSITION: role=prepare-expert-system role-recover=expert-system", out)
        self.assertNotIn("DOCUMENTER_PLUGINS", out)
        self.assertEqual(self.data()["tid"], "end")
        self.assertEqual(self.data()["role"], "prepare-expert-system")
        self.assertEqual(self.data()["role-recover"], "expert-system")

    def _plugin(self):
        d = self.root / ".turbo-ai" / "aux-skills" / "documenters"
        d.mkdir(parents=True)
        (d / "database.md").write_text("# db\n", encoding="utf-8")

    def test_documenter_task_intermedio_non_cambia_ruolo(self):
        self._plugin()
        self.put_state(role="documenter:database")
        rc, out, err = self.cli("advance")
        self.assertEqual((rc, err), (0, ""))
        self.assertIn("DOCUMENTER_PLUGINS: documenter:database", out)
        self.assertNotIn("TRANSITION", out)
        self.assertEqual(self.data()["role"], "documenter:database")
        self.assertEqual(self.data()["tid"], "2.3.1")

    def test_documenter_ultimo_task_passa_a_prepare_expert_system(self):
        self._plugin()
        self.put_state(role="documenter:database", tid="2.4", **{"tid-recover": "2.3"})
        rc, out, err = self.cli("advance")
        self.assertEqual((rc, err), (0, ""))
        self.assertIn("DOCUMENTER_PLUGINS: documenter:database", out)
        data = self.data()
        self.assertEqual(
            (data["tid"], data["role"], data["role-recover"], data["tid-recover"]),
            ("end", "prepare-expert-system", "expert-system", ""))

    def test_cambia_solo_tid_formato_invariato(self):
        self.state.write_bytes(ts.serialize(valid(tid="2.3", extra=[1, "è"])).encode("utf-8"))
        before = self.data()
        self.assertEqual(self.cli("advance")[0], 0)
        expected = dict(before, tid="2.3.1")
        self.assertEqual(self.data(), expected)
        raw = self.state.read_bytes()
        self.assertNotIn(b"\r", raw)
        self.assertEqual(raw.decode("utf-8"), ts.serialize(expected))

    def test_dry_run_non_scrive(self):
        before = self.state.read_bytes()
        rc, out, _ = self.cli("advance", "--dry-run")
        self.assertEqual(rc, 0)
        self.assertIn("NEXT_TID: 2.3.1", out)
        self.assertIn("DRY-RUN", out)
        self.assertNotIn("[TAI-OUTCOME]", out)
        self.assertEqual(self.state.read_bytes(), before)

    def test_piano_con_E03_stato_intatto(self):
        self.plan.write_text(PLAN_E03, encoding="utf-8")
        before = self.state.read_bytes()
        rc, out, err = self.cli("advance")
        self.assertEqual((rc, out), (2, ""))
        self.assertIn("ERROR E03", err)
        self.assertIn("[TAI-DIAG] ERROR S06:", err)
        self.assertIn("ACTION: enter-role plan-updater", err)
        self.assertEqual(self.state.read_bytes(), before)

    def test_piano_legacy_rifiutato(self):
        self.plan.write_text(PLAN_LEGACY, encoding="utf-8")
        before = self.state.read_bytes()
        rc, out, err = self.cli("advance")
        self.assertEqual((rc, out), (2, ""))
        self.assertIn("WARNING W01", err)
        self.assertIn("piano legacy", err)
        self.assertIn("ACTION: enter-role plan-updater", err)
        self.assertEqual(self.state.read_bytes(), before)

    def test_tid_non_presente_nel_piano(self):
        self.put_state(tid="9.9")
        before = self.state.read_bytes()
        rc, out, err = self.cli("advance")
        self.assertEqual((rc, out), (2, ""))
        self.assertIn("ERROR E08", err)
        self.assertEqual(self.state.read_bytes(), before)

    def test_solo_con_ruolo_plan_executor(self):
        self.put_state(role="plan-updater")
        before = self.state.read_bytes()
        self.assert_refused(self.cli("advance"), "S04", before)

    def test_tid_end_o_vuoto_rifiutato(self):
        for t in ("end", ""):
            self.put_state(tid=t)
            before = self.state.read_bytes()
            rc, out, err = self.cli("advance")
            self.assertEqual((rc, out), (2, ""), t)
            self.assertIn("S04", err)
            self.assertIn("plan-updater | plan-definer | prepare-expert-system | bug-hunter-killer", err)
            self.assertEqual(self.state.read_bytes(), before)

    def test_solution_id_mancante_indica_il_comando(self):
        self.put_state(**{"solution-id": ""})
        before = self.state.read_bytes()
        rc, _, err = self.cli("advance")
        self.assertEqual(rc, 2)
        self.assertIn("[TAI-DIAG] ERROR S05:", err)
        self.assertIn("tai-state.py set --solution-id TAI", err)
        self.assertEqual(self.state.read_bytes(), before)

    def test_alias_mancante_governance_intatta(self):
        gov = "# G\n\n## Active Plan\n- File: `.ai-context/Piano.md`\n"
        self.gov.write_text(gov, encoding="utf-8")
        before = self.state.read_bytes()
        rc, _, err = self.cli("advance")
        self.assertEqual(rc, 2)
        self.assertIn("S05", err)
        self.assertIn("Alias", err)
        self.assertEqual(self.state.read_bytes(), before)
        self.assertEqual(self.gov.read_text(encoding="utf-8"), gov)

    def test_alias_fuori_dal_blocco_ignorato(self):
        self.gov.write_text("## Identity\n- Alias: Altro\n## Active Plan\n- File: `.ai-context/Piano.md`\n",
                            encoding="utf-8")
        self.assertIn("S05", self.cli("advance")[2])

    def test_piano_attivo_da_governance_e_assente(self):
        self.plan.unlink()
        before = self.state.read_bytes()
        self.assert_refused(self.cli("advance"), "S06", before)

    def test_piano_attivo_altro_file_da_governance(self):
        other = self.root / ".ai-context" / "Altro.md"
        other.write_text('<task tid="2.3">\na\n</task>\n<task tid="7">\nz\n</task>\n', encoding="utf-8")
        self.gov.write_text("## Active Plan\n- File: `.ai-context/Altro.md`\n- Alias: Zebra\n", encoding="utf-8")
        self.assertIn("NEXT_TID: 7", self.cli("advance")[1])

    def test_opzione_plan_esplicita(self):
        other = self.root / "x.md"
        other.write_text('<task tid="2.3">\na\n</task>\n<task tid="8">\nz\n</task>\n', encoding="utf-8")
        self.assertIn("NEXT_TID: 8", self.cli("advance", "--plan", other)[1])

    def test_stato_invalido_rifiutato(self):
        self.state.write_bytes(b"{non json")
        self.assert_refused(self.cli("advance"), "S01", b"{non json")


class Tag(FlowCase):
    def test_tag_dal_tid_dello_stato(self):
        rc, out, err = self.cli("tag")
        self.assertEqual(rc, 0)
        self.assertEqual(out, "[TAI-Zebra-2.3]\n")
        self.assertEqual(err, "")

    def test_tag_con_tid_esplicito(self):
        self.assertEqual(self.cli("tag", "--tid", "2.9")[1], "[TAI-Zebra-2.9]\n")

    def test_tag_senza_tid_utilizzabile(self):
        self.put_state(tid="end")
        self.assert_refused(self.cli("tag"), "S04")
        self.assertEqual(self.cli("tag", "--tid", "2.9")[1], "[TAI-Zebra-2.9]\n")
        self.assert_refused(self.cli("tag", "--tid", "x"), "S04")

    def test_tag_senza_solution_id_o_alias(self):
        self.put_state(**{"solution-id": ""})
        self.assertIn("tai-state.py set --solution-id TAI", self.cli("tag")[2])


@unittest.skipUnless(shutil.which("git"), "git non disponibile")
class CheckCommit(FlowCase):
    def git(self, *args):
        r = subprocess.run(["git", "-C", str(self.root), "-c", "user.email=t@t", "-c", "user.name=t",
                            "-c", "commit.gpgsign=false", *args],
                           capture_output=True, text=True, encoding="utf-8", env=ENV)
        self.assertEqual(r.returncode, 0, r.stderr)

    def setUp(self):
        super().setUp()
        self.git("init", "-q")
        (self.root / "f.txt").write_text("x\n", encoding="utf-8")
        self.git("add", "f.txt")

    def commit(self, msg):
        self.git("commit", "-q", "--allow-empty", "-m", msg)

    def test_tag_corretto_pass(self):
        self.commit("[TAI-Zebra-2.3] - fatto")
        rc, out, err = self.cli("check-commit", "--tid", "2.3")
        self.assertEqual((rc, err), (0, ""))
        self.assertEqual(out, "CHECK-COMMIT: PASS tag=[TAI-Zebra-2.3] ref=HEAD\n")

    def test_tag_errato_fail(self):
        self.commit("[TAI-Zebra-2.2] - fatto")
        rc, out, err = self.cli("check-commit", "--tid", "2.3")
        self.assertEqual((rc, out), (2, ""))
        self.assertIn("CHECK-COMMIT: FAIL", err)
        self.assertIn("S08", err)

    def test_sotto_livello_non_e_prefisso_valido(self):
        self.commit("[TAI-Zebra-2.3.1] - altro")
        self.assertEqual(self.cli("check-commit", "--tid", "2.3")[0], 2)

    def test_senza_tag_fail(self):
        self.commit("fix vari")
        self.assertEqual(self.cli("check-commit", "--tid", "2.3")[0], 2)

    def test_ref_esplicito(self):
        self.commit("[TAI-Zebra-2.3] - a")
        self.commit("[TAI-Zebra-2.4] - b")
        self.assertEqual(self.cli("check-commit", "--tid", "2.3", "--ref", "HEAD~1")[0], 0)
        self.assertEqual(self.cli("check-commit", "--tid", "2.3")[0], 2)

    def test_ref_inesistente_o_con_trattino(self):
        self.commit("[TAI-Zebra-2.3] - a")
        self.assert_refused(self.cli("check-commit", "--tid", "2.3", "--ref", "nonesiste"), "S07")
        self.assert_refused(self.cli("check-commit", "--tid", "2.3", "--ref=--all"), "S07")

    def test_tid_obbligatorio(self):
        self.assertEqual(self.cli("check-commit")[0], 1)

    def test_flusso_di_chiusura_completo(self):
        rc, out, _ = self.cli("advance")
        self.assertEqual(rc, 0)
        tag = re.search(r"^COMMIT_TAG: (.+)$", out, re.M).group(1)
        self.git("add", ".ai-context/tai-state.json")
        self.commit(f"{tag} - chiusura")
        self.assertEqual(self.data()["tid"], "2.3.1")
        self.assertEqual(self.cli("check-commit", "--tid", "2.3")[0], 0)


class Ruoli(FlowCase):
    def test_bug_hunter_killer_salva_il_ruolo_corrente(self):
        rc, out, err = self.cli("enter-role", "bug-hunter-killer")
        self.assertEqual((rc, err), (0, ""))
        self.assertTrue(out.startswith("OK: channel=B role=bug-hunter-killer tid=2.3 role-recover=plan-executor"), out)
        self.assertIn("tid-recover=2.3", out)
        self.assertNotIn("[TAI-OUTCOME]", out)
        d = self.data()
        self.assertEqual((d["role"], d["role-recover"], d["tid"]), ("bug-hunter-killer", "plan-executor", "2.3"))

    def test_bug_hunter_killer_due_volte_non_perde_il_recupero(self):
        self.cli("enter-role", "bug-hunter-killer")
        self.assertEqual(self.cli("enter-role", "bug-hunter-killer")[0], 0)
        self.assertEqual(self.data()["role-recover"], "plan-executor")

    def test_prepare_expert_system_recupera_expert_system(self):
        self.cli("enter-role", "prepare-expert-system")
        self.assertEqual(self.data()["role-recover"], "expert-system")
        self.cli("enter-role", "prepare-expert-system", "--recover", "plan-definer")
        self.assertEqual(self.data()["role-recover"], "plan-definer")

    def test_recover_esplicito(self):
        self.assertEqual(self.cli("enter-role", "plan-updater", "--recover", "plan-executor")[0], 0)
        d = self.data()
        self.assertEqual((d["role"], d["role-recover"]), ("plan-updater", "plan-executor"))

    def test_restore(self):
        self.cli("enter-role", "bug-hunter-killer")
        rc, out, _ = self.cli("restore")
        self.assertEqual(rc, 0)
        self.assertTrue(out.startswith("OK: channel=B role=plan-executor tid=2.3 role-recover="), out)
        self.assertNotIn("[TAI-OUTCOME]", out)
        d = self.data()
        self.assertEqual((d["role"], d["role-recover"]), ("plan-executor", ""))

    def test_restore_senza_recupero(self):
        before = self.state.read_bytes()
        self.assert_refused(self.cli("restore"), "S04", before)

    def test_ruolo_invalido_stato_intatto(self):
        before = self.state.read_bytes()
        self.assert_refused(self.cli("enter-role", "boh"), "S01", before)
        self.assert_refused(self.cli("enter-role", "plan-updater", "--recover", "boh"), "S01", before)

    def test_ruolo_sconosciuto_senza_argomento_exit1(self):
        self.assertEqual(self.cli("enter-role")[0], 1)

    def test_chiavi_sconosciute_preservate(self):
        self.state.write_bytes(ts.serialize(valid(tid="2.3", extra=[1])).encode("utf-8"))
        self.cli("enter-role", "plan-definer")
        self.assertEqual(self.data()["extra"], [1])


class GuardiaPlanExecutor(FlowCase):
    def test_entrare_con_tid_end(self):
        self.put_state(role="plan-updater", tid="end")
        before = self.state.read_bytes()
        rc, out, err = self.cli("enter-role", "plan-executor")
        self.assertEqual((rc, out), (2, ""))
        self.assertIn("tid end", err)
        self.assertIn("plan-updater | plan-definer | prepare-expert-system | bug-hunter-killer", err)
        self.assertEqual(self.state.read_bytes(), before)

    def test_entrare_con_tid_vuoto(self):
        self.put_state(role="plan-updater", tid="")
        before = self.state.read_bytes()
        rc_out_err = self.cli("enter-role", "plan-executor")
        self.assert_refused(rc_out_err, "S04", before)
        self.assertIn("bug-hunter-killer", rc_out_err[2])

    def test_entrare_con_tid_assente_dal_piano(self):
        self.put_state(role="plan-updater", tid="9.9")
        before = self.state.read_bytes()
        rc, _, err = self.cli("enter-role", "plan-executor")
        self.assertEqual(rc, 2)
        self.assertIn("non presente nel piano", err)
        self.assertIn("bug-hunter-killer", err)
        self.assertEqual(self.state.read_bytes(), before)

    def test_entrare_con_tid_valido(self):
        self.put_state(role="plan-updater", tid="2.4")
        self.assertEqual(self.cli("enter-role", "plan-executor")[0], 0)
        self.assertEqual(self.data()["role"], "plan-executor")

    def test_restore_verso_plan_executor_con_tid_end_rifiutato(self):
        self.put_state(role="bug-hunter-killer", tid="end", **{"role-recover": "plan-executor"})
        before = self.state.read_bytes()
        self.assert_refused(self.cli("restore"), "S04", before)

    def test_guardia_non_si_applica_agli_altri_ruoli(self):
        self.put_state(tid="end")
        self.assertEqual(self.cli("enter-role", "plan-updater")[0], 0)

    def test_piano_assente_rifiuta_l_ingresso(self):
        self.plan.unlink()
        self.put_state(role="plan-updater", tid="2.3")
        before = self.state.read_bytes()
        self.assert_refused(self.cli("enter-role", "plan-executor"), "S06", before)


if __name__ == "__main__":
    unittest.main()
