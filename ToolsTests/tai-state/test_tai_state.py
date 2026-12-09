#!/usr/bin/env python3
# Copyright (c) 2026 Stefano Vesco (IK0VCK) - CatSW. All rights reserved.
"""Test per tai-state.py v1.0 (schema v1 di .ai-context/tai-state.json, T2.1)."""

import importlib.util
import json
import os
import re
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
        self.assertEqual((rc, out, err), (0, "OK: channel=B role=plan-executor tid=2.2\n", ""))

    def test_validate_errori_s01_exit2(self):
        self.put(valid(role="boh", tid="x"))
        rc, _, err = self.run_cli("validate", "--state", self.path)
        self.assertEqual((rc, self.diag_codes(err)), (2, ["S01", "S01"]))
        self.assertRegex(err, r"(?m)^\[TAI-DIAG\] ERROR S01: ")

    def test_validate_assente_exit2(self):
        rc, _, err = self.run_cli("validate", "--state", self.path)
        self.assertEqual((rc, self.diag_codes(err)), (2, ["S01"]))

    def test_show(self):
        self.put(valid(extra=1))
        rc, out, _ = self.run_cli("show", "--state", self.path)
        self.assertEqual(rc, 0)
        self.assertEqual(json.loads(out), valid(extra=1))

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


if __name__ == "__main__":
    unittest.main()
