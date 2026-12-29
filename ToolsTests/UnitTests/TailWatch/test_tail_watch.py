#!/usr/bin/env python3
# Copyright (c) 2026 Stefano Vesco (IK0VCK) - CatSW. All rights reserved.
# Licensed under the MIT License. See LICENSE file in the project root for full license information.
"""Test unitari per formattazione ANSI, streaming a chunk e reset di tail-watch.py (T6.16)."""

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
SCRIPT = ROOT / ".turbo-ai" / "artifacts" / "tail-watch.py"

_spec = importlib.util.spec_from_file_location("tail_watch", SCRIPT)
tw = importlib.util.module_from_spec(_spec)
sys.modules["tail_watch"] = tw
_spec.loader.exec_module(tw)


class FormatLogLineTests(unittest.TestCase):
    def test_ok_and_pass_highlighted_green(self):
        for line in ("RISULTATO: OK\n", "CHECK-COMMIT: PASS tag=[T] ref=HEAD\n"):
            out = tw.format_log_line(line)
            self.assertTrue(out.startswith(tw.CLR_BOLD_GREEN), line)
            self.assertTrue(out.endswith(f"{tw.CLR_RESET}\n"), line)
        for line in ("OK: channel=C role=plan-executor\n", "PASS\n", "Done.\n"):
            out = tw.format_log_line(line)
            self.assertTrue(out.startswith(tw.CLR_GREEN), line)
            self.assertTrue(out.endswith(f"{tw.CLR_RESET}\n"), line)

    def test_warnings_highlighted_yellow(self):
        for line in ("[TAI-DIAG] WARNING S10: destinazione gia' chiusa\n",):
            out = tw.format_log_line(line)
            self.assertTrue(out.startswith(tw.CLR_BOLD_YELLOW), line)
            self.assertTrue(out.endswith(f"{tw.CLR_RESET}\n"), line)
        for line in ("WARNING: attenzione\n", "ATTENZIONE: file non trovato\n", "[TAI-DIAG] ACTION: usa restore\n"):
            out = tw.format_log_line(line)
            self.assertTrue(out.startswith(tw.CLR_YELLOW), line)
            self.assertTrue(out.endswith(f"{tw.CLR_RESET}\n"), line)

    def test_errors_highlighted_red(self):
        for line in (
            "RISULTATO: FAIL\n",
            "[TAI-DIAG] ERROR S01: schema invalido\n",
            "[TAI-OUTCOME] op=advance status=REFUSED exit_code=2 diag=S09\n",
            "CHECK-COMMIT: FAIL: tag errato\n",
        ):
            out = tw.format_log_line(line)
            self.assertTrue(out.startswith(tw.CLR_BOLD_RED), line)
            self.assertTrue(out.endswith(f"{tw.CLR_RESET}\n"), line)
        for line in ("ERRORE: comando fallito\n", "FAIL: test_qualcosa\n", "Traceback (most recent call last):\n"):
            out = tw.format_log_line(line)
            self.assertTrue(out.startswith(tw.CLR_RED), line)
            self.assertTrue(out.endswith(f"{tw.CLR_RESET}\n"), line)

    def test_headers_and_commands_highlighted_cyan(self):
        out_hdr = tw.format_log_line("PROSSIMO PASSO:\n")
        self.assertTrue(out_hdr.startswith(tw.CLR_BOLD_CYAN))
        self.assertTrue(out_hdr.endswith(f"{tw.CLR_RESET}\n"))

        for cmd in (
            ".\\tais check-commit --tid 6.16\n",
            "  git commit -m \"[TAI-ZebraVerde-6.16] - fix error handling\"\n",
        ):
            out = tw.format_log_line(cmd)
            self.assertTrue(out.startswith(tw.CLR_CYAN), cmd)
            self.assertTrue(out.endswith(f"{tw.CLR_RESET}\n"), cmd)

    def test_preserves_crlf_empty_plain_and_existing_ansi(self):
        self.assertEqual(tw.format_log_line("\n"), "\n")
        self.assertEqual(tw.format_log_line("   \r\n"), "   \r\n")
        self.assertEqual(tw.format_log_line("Riga neutra di log\n"), "Riga neutra di log\n")
        out_crlf = tw.format_log_line("OK: fatto\r\n")
        self.assertEqual(out_crlf, f"{tw.CLR_GREEN}OK: fatto{tw.CLR_RESET}\r\n")
        already = f"{tw.CLR_GREEN}gia' colorata{tw.CLR_RESET}\n"
        self.assertEqual(tw.format_log_line(already), already)

    def test_format_log_text_multiline(self):
        text = "PROSSIMO PASSO:\nRiga info\nRISULTATO: OK\n"
        out = tw.format_log_text(text)
        lines = out.splitlines(keepends=True)
        self.assertEqual(len(lines), 3)
        self.assertIn(tw.CLR_BOLD_CYAN, lines[0])
        self.assertEqual(lines[1], "Riga info\n")
        self.assertIn(tw.CLR_BOLD_GREEN, lines[2])


class LineChunkFormatterTests(unittest.TestCase):
    def test_split_line_across_chunks_does_not_corrupt_ansi(self):
        fmt = tw.LineChunkFormatter()
        self.assertEqual(fmt.feed(b"RISULTATO: ", now=1.0), "")
        out = fmt.feed(b"OK\n", now=1.2)
        self.assertEqual(out, f"{tw.CLR_BOLD_GREEN}RISULTATO: OK{tw.CLR_RESET}\n")

    def test_split_crlf_across_chunks(self):
        fmt = tw.LineChunkFormatter()
        self.assertEqual(fmt.feed(b"OK: fatto\r", now=1.0), "")
        out = fmt.feed(b"\n", now=1.1)
        self.assertEqual(out, f"{tw.CLR_GREEN}OK: fatto{tw.CLR_RESET}\r\n")

    def test_split_multibyte_utf8_across_chunks(self):
        fmt = tw.LineChunkFormatter()
        self.assertEqual(fmt.feed(b"OK: caff\xc3", now=1.0), "")
        out = fmt.feed(b"\xa8 pronto\n", now=1.3)
        self.assertNotIn("\ufffd", out)
        self.assertEqual(out, f"{tw.CLR_GREEN}OK: caff\u00e8 pronto{tw.CLR_RESET}\n")

    def test_flush_if_stale_emits_trailing_partial_line(self):
        fmt = tw.LineChunkFormatter()
        self.assertEqual(fmt.feed(b"OK: parziale", now=10.0), "")
        self.assertEqual(fmt.flush_if_stale(now=10.5, grace_seconds=0.7), "")
        out = fmt.flush_if_stale(now=10.8, grace_seconds=0.7)
        self.assertEqual(out, f"{tw.CLR_GREEN}OK: parziale{tw.CLR_RESET}")

    def test_reset_flushes_pending_and_resets_decoder(self):
        fmt = tw.LineChunkFormatter()
        fmt.feed(b"ERRORE: tronco", now=1.0)
        flushed = fmt.reset()
        self.assertEqual(flushed, f"{tw.CLR_RED}ERRORE: tronco{tw.CLR_RESET}")
        self.assertEqual(fmt.feed(b"OK: nuovo\n", now=2.0), f"{tw.CLR_GREEN}OK: nuovo{tw.CLR_RESET}\n")


class FileTailAndConfigTests(unittest.TestCase):
    def test_read_file_direct_append_and_reset_under_64_bytes(self):
        with tempfile.TemporaryDirectory() as td:
            p = Path(td) / "log.txt"
            p.write_bytes(b"Prima riga di log abbastanza lunga\n")
            data, off, reset, hdr = tw.read_file_direct(p, 0, b"")
            self.assertFalse(reset)
            self.assertIn(b"Prima riga", data)

            with p.open("ab") as f:
                f.write(b"Seconda riga\n")
            data2, off2, reset2, hdr2 = tw.read_file_direct(p, off, hdr)
            self.assertFalse(reset2)
            self.assertEqual(data2, b"Seconda riga\n")

            p.write_bytes(b"OK\n")
            data3, off3, reset3, _ = tw.read_file_direct(p, off2, hdr2)
            self.assertTrue(reset3)
            self.assertEqual(data3, b"OK\n")
            self.assertEqual(off3, 3)

    def test_reset_detected_when_first_64_bytes_match_after_rewrite(self):
        with tempfile.TemporaryDirectory() as td:
            p = Path(td) / "log.txt"
            prefix = b"=== process-from-llm v1.11 - orchestratore unificato + FromC ===\n"
            self.assertGreaterEqual(len(prefix), 64)
            p.write_bytes(prefix + b"Esecuzione avviata: 2026-12-29 10:00:00\nPrima riga\n")
            data1, off1, reset1, hdr1 = tw.read_file_direct(p, 0, b"")
            self.assertFalse(reset1)
            self.assertIn(b"Prima riga", data1)

            p.write_bytes(prefix + b"Esecuzione avviata: 2026-12-29 10:05:00\nNuova riga piu' lunga\n")
            data2, off2, reset2, _ = tw.read_file_direct(p, off1, hdr1)
            self.assertTrue(reset2)
            self.assertIn(b"Nuova riga", data2)
            self.assertNotIn(b"Prima riga", data2)

    def test_show_last_lines_formats_ansi(self):
        with tempfile.TemporaryDirectory() as td:
            p = Path(td) / "log.txt"
            p.write_text("info\nRISULTATO: OK\n", encoding="utf-8", newline="\n")
            buf = io.StringIO()
            with redirect_stdout(buf):
                size, _hdr = tw.show_last_lines(p, 50)
            self.assertEqual(size, p.stat().st_size)
            self.assertIn(f"{tw.CLR_BOLD_GREEN}RISULTATO: OK{tw.CLR_RESET}", buf.getvalue())

    def test_update_win_pos_if_changed_writes_only_on_change(self):
        with tempfile.TemporaryDirectory() as td:
            cfg = Path(td) / "tail-watch.json"
            ps1 = Path(td) / "get-win-pos.ps1"
            ps1.write_text("# dummy", encoding="utf-8")
            with mock.patch.object(tw, "get_current_win_geometry", return_value=(10, 20, 800, 600)):
                self.assertTrue(tw.update_win_pos_if_changed(cfg, ps1))
                self.assertEqual(json.loads(cfg.read_text(encoding="utf-8")), {
                    "x-win-pos": 10, "y-win-pos": 20, "width": 800, "height": 600
                })
                self.assertFalse(tw.update_win_pos_if_changed(cfg, ps1))


if __name__ == "__main__":
    unittest.main()
