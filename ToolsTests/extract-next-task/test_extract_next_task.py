#!/usr/bin/env python3
# Copyright (c) 2026 Stefano Vesco (IK0VCK) - CatSW. All rights reserved.
"""Test di accettazione per extract-next-task.py v2.0 (Specifica T1.0 §11)."""

import importlib.util
import json
import os
import re
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
SCRIPT = ROOT / ".turbo-ai" / "artifacts" / "extract-next-task.py"

_spec = importlib.util.spec_from_file_location("extract_next_task", SCRIPT)
ent = importlib.util.module_from_spec(_spec)
sys.modules["extract_next_task"] = ent  # richiesto da dataclass + annotations
_spec.loader.exec_module(ent)

# Riferimento: regex della v1.1, per verificare la retrocompatibilità del corpo.
V11_RE = re.compile(
    r"^[ \t]*<next_task>[ \t]*$\r?\n(?P<body>.*?)^[ \t]*</next_task>[ \t]*$",
    re.DOTALL | re.MULTILINE,
)

ENV = dict(os.environ, PYTHONUTF8="1", PYTHONIOENCODING="utf-8")


def codes(text):
    return [d.code for d in ent.analyze(text).diags]


class CliCase(unittest.TestCase):
    def setUp(self):
        self._tmp = tempfile.TemporaryDirectory()
        self.dir = Path(self._tmp.name)

    def tearDown(self):
        self._tmp.cleanup()

    def plan(self, text, raw=None):
        p = self.dir / "Piano.md"
        p.write_bytes(raw if raw is not None else text.encode("utf-8"))
        return p

    def state(self, obj=None, raw=None):
        p = self.dir / "tai-state.json"
        p.write_bytes(raw if raw is not None else json.dumps(obj).encode("utf-8"))
        return p

    def run_cli(self, *args):
        r = subprocess.run([sys.executable, str(SCRIPT), *map(str, args)],
                           capture_output=True, text=True, encoding="utf-8", env=ENV)
        return r.returncode, r.stdout, r.stderr

    def diag_codes(self, stderr):
        return re.findall(r"\[TAI-DIAG\] (?:ERROR|WARNING) (\w+)", stderr)


class T01_Legacy(CliCase):
    def test_legacy_identico_v11(self):
        text = "# Piano\nIl tag <next_task> serve a...\n<next_task>\n**T1**\n\nriga\n</next_task>\ncoda\n"
        p = self.plan(text)
        rc, out, err = self.run_cli(p)
        expected = V11_RE.search(text).group("body").strip("\n")
        self.assertEqual(rc, 0)
        self.assertEqual(out, "TID: (legacy)\n\n" + expected + "\n")
        self.assertEqual(self.diag_codes(err), ["W01"])

    def test_solo_path_retrocompatibile(self):
        rc, out, _ = self.run_cli(self.plan("<next_task>\nx\n</next_task>\n"))
        self.assertEqual(rc, 0)
        self.assertTrue(out.startswith("TID: (legacy)"))


class T02_NessunTag(CliCase):
    def test_e10(self):
        rc, out, err = self.run_cli(self.plan("solo prosa\n"))
        self.assertEqual(rc, 2)
        self.assertTrue(out.startswith("TID: (nessuno)\n\n"))
        self.assertEqual(self.diag_codes(err), ["E10"])


class T03_Transitorio(CliCase):
    def test_un_task_interno(self):
        p = self.plan('<next_task>\n<task tid="1.0">\ncorpo\n</task>\n</next_task>\n')
        rc, out, err = self.run_cli(p)
        self.assertEqual(rc, 0)
        self.assertEqual(out, "TID: 1.0\n\ncorpo\n")
        self.assertEqual(self.diag_codes(err), ["W01"])

    def test_due_task_interni_w02(self):
        p = self.plan('<next_task>\n<task tid="1.0">\na\n</task>\n<task tid="1.1">\nb\n</task>\n</next_task>\n')
        rc, out, err = self.run_cli(p)
        self.assertEqual(rc, 0)
        self.assertTrue(out.startswith("TID: (legacy)"))
        self.assertIn('<task tid="1.1">', out)
        self.assertEqual(self.diag_codes(err), ["W01", "W02"])


NEW = '<task tid="1.0">\nuno\n</task>\n<task tid="1.1">\ndue\n</task>\n'


class T05_08_Stato(CliCase):
    def test_nuovo_formato_stato_valido(self):
        rc, out, err = self.run_cli(self.plan(NEW), "--state", self.state({"tid": "1.1", "x": 1}))
        self.assertEqual((rc, out, err), (0, "TID: 1.1\n\ndue\n", ""))

    def test_stato_assente_e09(self):
        rc, out, err = self.run_cli(self.plan(NEW), "--state", self.dir / "nope.json")
        self.assertEqual((rc, self.diag_codes(err)), (2, ["E09"]))
        self.assertTrue(out.startswith("TID: (nessuno)"))

    def test_stato_senza_tid_e09(self):
        rc, _, err = self.run_cli(self.plan(NEW), "--state", self.state({"altro": 1}))
        self.assertEqual((rc, self.diag_codes(err)), (2, ["E09"]))

    def test_stato_senza_argomento_e09(self):
        rc, _, err = self.run_cli(self.plan(NEW))
        self.assertEqual((rc, self.diag_codes(err)), (2, ["E09"]))

    def test_stato_json_invalido_e11(self):
        rc, _, err = self.run_cli(self.plan(NEW), "--state", self.state(raw=b"{non json"))
        self.assertEqual((rc, self.diag_codes(err)), (2, ["E11"]))

    def test_stato_tid_inesistente_e08(self):
        rc, _, err = self.run_cli(self.plan(NEW), "--state", self.state({"tid": "9.9"}))
        self.assertEqual((rc, self.diag_codes(err)), (2, ["E08"]))

    def test_next_task_con_stato_diverso_w04(self):
        p = self.plan('<next_task>\n<task tid="1.0">\ncorpo\n</task>\n</next_task>\n')
        rc, out, err = self.run_cli(p, "--state", self.state({"tid": "2.0"}))
        self.assertEqual(rc, 0)
        self.assertTrue(out.startswith("TID: 1.0"))
        self.assertEqual(self.diag_codes(err), ["W01", "W04"])

    def test_next_task_stato_assente_nessun_errore(self):
        p = self.plan("<next_task>\nx\n</next_task>\n")
        rc, _, err = self.run_cli(p, "--state", self.dir / "nope.json")
        self.assertEqual((rc, self.diag_codes(err)), (0, ["W01"]))


class T09_TidEsplicito(CliCase):
    def test_tid_vince_su_next_task(self):
        text = '<next_task>\nlegacy\n</next_task>\n' + NEW
        rc, out, err = self.run_cli(self.plan(text), "--tid", "1.0")
        self.assertEqual(out, "TID: 1.0\n\nuno\n")
        self.assertIn("W01", self.diag_codes(err))
        self.assertIn("W03", self.diag_codes(err))
        self.assertEqual(rc, 0)

    def test_tid_inesistente_e08(self):
        rc, out, err = self.run_cli(self.plan(NEW), "--tid", "7")
        self.assertEqual((rc, self.diag_codes(err)), (2, ["E08"]))
        self.assertTrue(out.startswith("TID: (nessuno)"))


class T10_11_Ordine(unittest.TestCase):
    def test_duplicato_solo_e02(self):
        self.assertEqual(codes('<task tid="1.1">\n</task>\n<task tid="1.1">\n</task>\n'), ["E02"])

    def test_ordine_e03(self):
        self.assertEqual(codes('<task tid="1.2">\n</task>\n<task tid="1.1">\n</task>\n'), ["E03"])

    def test_confronto_numerico(self):
        self.assertEqual(codes('<task tid="1.2">\n</task>\n<task tid="1.10">\n</task>\n<task tid="2">\n</task>\n'), [])

    def test_zero_valido_e_ordine_1_prima_di_1_0(self):
        self.assertEqual(codes('<task tid="1">\n</task>\n<task tid="1.0">\n</task>\n<task tid="1.1">\n</task>\n'), [])

    def test_ordine_include_task_in_next_task(self):
        t = '<task tid="1.2">\n</task>\n<next_task>\n<task tid="1.1">\n</task>\n</next_task>\n'
        self.assertIn("E03", codes(t))


class T12_NonChiuso(CliCase):
    PLAN = '<task tid="1.0">\na\n</task>\n<task tid="1.1">\nb\n'

    def test_richiesto_non_chiuso(self):
        rc, out, err = self.run_cli(self.plan(self.PLAN), "--tid", "1.1")
        self.assertEqual((rc, self.diag_codes(err)), (2, ["E04"]))
        self.assertTrue(out.startswith("TID: (nessuno)"))

    def test_non_chiuso_altrove(self):
        rc, out, err = self.run_cli(self.plan(self.PLAN), "--tid", "1.0")
        self.assertEqual(out, "TID: 1.0\n\na\n")
        self.assertEqual((rc, self.diag_codes(err)), (2, ["E04"]))

    def test_chiusura_scavalcante(self):
        t = '<next_task>\n<task tid="1.0">\nx\n</next_task>\n'
        self.assertEqual(codes(t), ["W01", "E04"])

    def test_chiusura_orfana_e05(self):
        self.assertEqual(codes('</task>\n<task tid="1.0">\n</task>\n'), ["E05"])


class T13_Annidamento(unittest.TestCase):
    def test_task_in_task(self):
        self.assertIn("E06", codes('<task tid="1.0">\n<task tid="1.1">\n</task>\n</task>\n'))

    def test_next_task_in_task(self):
        self.assertIn("E06", codes('<task tid="1.0">\n<next_task>\n</next_task>\n</task>\n'))

    def test_next_task_in_next_task(self):
        self.assertIn("E06", codes('<next_task>\n<next_task>\n</next_task>\n</next_task>\n'))

    def test_task_in_next_task_ammesso(self):
        self.assertNotIn("E06", codes('<next_task>\n<task tid="1.0">\n</task>\n</next_task>\n'))


class T14_FenceEProsa(CliCase):
    def test_ignorati(self):
        text = (
            'Il tag `<task tid="9.9">` e <next_task> sono citati in prosa.\n'
            '<task tid="1.0">\n'
            '```text\n<task tid="7.7">\n<next_task>\n```\n'
            '~~~\n</task>\n~~~\n'
            'fine\n'
            '</task>\n'
        )
        self.assertEqual(codes(text), [])
        p = self.plan(text)
        rc, out, err = self.run_cli(p, "--tid", "1.0")
        self.assertEqual((rc, err), (0, ""))
        self.assertIn('<task tid="7.7">', out)
        self.assertTrue(out.rstrip().endswith("fine"))


class T15_Malformati(unittest.TestCase):
    def test_e01(self):
        t = '<task>\nx\n</task>\n<task tid=1.0>\n</task>\n<task tid="01">\n</task>\n'
        self.assertEqual(codes(t), ["E01", "E01", "E01"])

    def test_chiusura_maiuscola(self):
        c = codes('<task tid="1.0">\n</Task>\n')
        self.assertIn("E01", c)

    def test_next_task_multipli_e07(self):
        c = codes("<next_task>\na\n</next_task>\n<next_task>\nb\n</next_task>\n")
        self.assertEqual(c, ["W01", "E07"])


class T16_ListNextAfter(CliCase):
    PLAN = '<task tid="1.0">\n</task>\n<task tid="1.2">\n</task>\n<task tid="1.10">\n</task>\n'

    def test_list(self):
        rc, out, _ = self.run_cli(self.plan(self.PLAN), "--list")
        self.assertEqual((rc, out), (0, "1.0\n1.2\n1.10\n"))

    def test_next_after_intermedio_e_ultimo(self):
        p = self.plan(self.PLAN)
        self.assertEqual(self.run_cli(p, "--next-after", "1.2")[1], "1.10\n")
        self.assertEqual(self.run_cli(p, "--next-after", "1.10")[1], "(none)\n")

    def test_next_after_inesistente(self):
        rc, out, err = self.run_cli(self.plan(self.PLAN), "--next-after", "5")
        self.assertEqual((rc, out, self.diag_codes(err)), (2, "", ["E08"]))


class T17_CrlfBom(CliCase):
    def test_crlf_e_bom(self):
        text = '<task tid="1.0">\nuno\ndue\n</task>\n'
        p = self.plan(None, raw=b"\xef\xbb\xbf" + text.replace("\n", "\r\n").encode("utf-8"))
        s = self.state(raw=b"\xef\xbb\xbf" + json.dumps({"tid": "1.0"}).encode("utf-8"))
        rc, out, err = self.run_cli(p, "--state", s)
        self.assertEqual((rc, out, err), (0, "TID: 1.0\n\nuno\ndue\n", ""))


class Cli_Varie(CliCase):
    def test_diagnose_nessun_payload(self):
        rc, out, err = self.run_cli(self.plan(NEW), "--diagnose", "--state", self.state({"tid": "1.0"}))
        self.assertEqual((rc, out, err), (0, "DIAGNOSE: 0 error, 0 warning\n", ""))

    def test_diagnose_errori(self):
        rc, out, err = self.run_cli(self.plan('<task tid="1.0">\n'), "--diagnose")
        self.assertEqual(rc, 2)
        self.assertIn("DIAGNOSE:", out)
        self.assertIn("E04", err)
        self.assertIn("ACTION: il piano ha problemi", err)

    def test_formato_diag_grepabile(self):
        _, _, err = self.run_cli(self.plan("<next_task>\nx\n</next_task>\n"))
        self.assertRegex(err, r"(?m)^\[TAI-DIAG\] WARNING W01 \(riga 1\): ")

    def test_file_non_trovato_exit1(self):
        self.assertEqual(self.run_cli(self.dir / "mancante.md")[0], 1)

    def test_uso_scorretto_exit1(self):
        self.assertEqual(self.run_cli()[0], 1)
        self.assertEqual(self.run_cli(self.plan(NEW), "--list", "--diagnose")[0], 1)


if __name__ == "__main__":
    unittest.main()
