#!/usr/bin/env python3
# Copyright (c) 2026 Stefano Vesco (IK0VCK) - CatSW. All rights reserved.
# Licensed under the MIT License. See LICENSE file in the project root for full license information.
# Version 1.0
"""Suite di test per aistudio-rename.py e per l'integrazione in from-llm-watcher.py (Task 5.5.1)."""

import importlib.util
import os
import py_compile
import shutil
import sys
import tempfile
import unittest
from pathlib import Path
from unittest import mock


class CleanTestResult(unittest.TextTestResult):
    """ResultClass per formattare l'output di esecuzione dei test senza ridondanze."""

    def startTest(self, test):
        unittest.TestResult.startTest(self, test)
        method = getattr(test, test._testMethodName)
        doc = method.__doc__.strip() if method.__doc__ else "Nessuna descrizione"
        self.stream.writeln(f"[TEST EXECUTION] {test._testMethodName}")
        self.stream.writeln(f"                 └─ {doc}")
        self.stream.flush()

    def addSuccess(self, test):
        unittest.TestResult.addSuccess(self, test)

    def addFailure(self, test, err):
        unittest.TestResult.addFailure(self, test, err)

    def addError(self, test, err):
        unittest.TestResult.addError(self, test, err)


def discover_utility_root(start: Path) -> Path:
    """Risale l'albero delle cartelle per individuare la directory .turbo-ai live."""
    for candidate in (start, *start.parents):
        target = candidate / ".turbo-ai"
        if target.is_dir():
            return target
    raise RuntimeError(f"Impossibile trovare .turbo-ai risalendo da {start}")


LIVE_UTILITY = discover_utility_root(Path(__file__).resolve())
ARTIFACTS = LIVE_UTILITY / "artifacts"
RENAME_PATH = ARTIFACTS / "aistudio-rename.py"
WATCHER_PATH = ARTIFACTS / "from-llm-watcher.py"


def load_module(name: str, path: Path):
    spec = importlib.util.spec_from_file_location(name, path)
    module = importlib.util.module_from_spec(spec)
    sys.modules[name] = module
    spec.loader.exec_module(module)
    return module


class TestAiStudioRename(unittest.TestCase):

    def setUp(self):
        self.mod = load_module("aistudio_rename_under_test", RENAME_PATH)
        self.dir = Path(tempfile.mkdtemp(prefix="test_aistudio_"))

    def tearDown(self):
        shutil.rmtree(self.dir, ignore_errors=True)

    def _write(self, name, content, mtime=None):
        p = self.dir / name
        p.write_bytes(content.encode("utf-8"))
        if mtime is not None:
            os.utime(p, (mtime, mtime))
        return p

    def _names(self):
        return sorted(p.name for p in self.dir.iterdir())

    def test_single_py_marker_renamed(self):
        """Un singolo .py con marker diventa FromC-demo.py con contenuto identico."""
        src = "# filename: FromC-demo.py\nprint('x')\n"
        self._write("ai_studio_code.py", src)
        res = self.mod.process(self.dir)
        self.assertEqual(self._names(), ["FromC-demo.py"])
        self.assertEqual((self.dir / "FromC-demo.py").read_bytes(), src.encode("utf-8"))
        self.assertEqual(len(res), 1)
        self.assertIsNone(res[0].error)
        self.assertEqual(res[0].target.name, "FromC-demo.py")

    def test_py_marker_after_shebang_line(self):
        """Il marker .py alla riga 2 (dopo lo shebang) e' accettato."""
        self._write("ai_studio_code.py", "#!/usr/bin/env python3\n# filename: FromC-sb.py\nx=1\n")
        self.mod.process(self.dir)
        self.assertEqual(self._names(), ["FromC-sb.py"])

    def test_py_marker_beyond_line_5_ignored(self):
        """Un marker .py oltre la quinta riga non vale: file intatto."""
        self._write("ai_studio_code.py", "a=1\nb=2\nc=3\nd=4\ne=5\n# filename: FromC-late.py\n")
        self.assertEqual(self.mod.process(self.dir), [])
        self.assertEqual(self._names(), ["ai_studio_code.py"])

    def test_duplicates_keep_latest_by_mtime(self):
        """Tra i duplicati vince il piu' recente per mtime (non per indice); zero residui."""
        self._write("ai_studio_code.py", "# filename: FromC-demo.py\n# v0\n", 100)
        self._write("ai_studio_code (1).py", "# filename: FromC-demo.py\n# v1\n", 300)
        self._write("ai_studio_code (2).py", "# filename: FromC-demo.py\n# v2\n", 200)
        res = self.mod.process(self.dir)
        self.assertEqual(self._names(), ["FromC-demo.py"])
        self.assertIn("# v1", (self.dir / "FromC-demo.py").read_text(encoding="utf-8"))
        self.assertEqual(len(res[0].removed), 2)

    def test_duplicates_equal_mtime_highest_index_wins(self):
        """A parita' di mtime vince l'indice (n) piu' alto; il file senza (n) vale 0."""
        for name, tag in (("ai_studio_code.py", "v0"), ("ai_studio_code (1).py", "v1"), ("ai_studio_code (2).py", "v2")):
            self._write(name, f"# filename: FromC-demo.py\n# {tag}\n", 500)
        self.mod.process(self.dir)
        self.assertEqual(self._names(), ["FromC-demo.py"])
        self.assertIn("# v2", (self.dir / "FromC-demo.py").read_text(encoding="utf-8"))

    def test_txt_and_md_front_matter_stripped(self):
        """.txt e .md con front matter diventano context-request-demo.md senza front matter."""
        body = "# files needed for 5.5.1\nTurboAI/a.py\n"
        for ext in ("txt", "md"):
            with self.subTest(ext=ext):
                self._write(f"ai_studio_code.{ext}", f"---\nfilename: context-request-demo.md\n---\n{body}")
                self.mod.process(self.dir)
                self.assertEqual(self._names(), ["context-request-demo.md"])
                data = (self.dir / "context-request-demo.md").read_bytes()
                self.assertEqual(data, body.encode("utf-8"))
                self.assertTrue(data.decode("utf-8").startswith("# files needed for"))
                (self.dir / "context-request-demo.md").unlink()

    def test_text_crlf_and_bom_normalized(self):
        """CRLF e BOM nel sorgente di testo vengono normalizzati a LF senza BOM."""
        raw = "\ufeff---\r\nfilename: context-request-crlf.md\r\n---\r\n# files needed for x\r\nb\r\n"
        self._write("ai_studio_code.md", raw)
        self.mod.process(self.dir)
        data = (self.dir / "context-request-crlf.md").read_bytes()
        self.assertEqual(data, b"# files needed for x\nb\n")

    def test_fallback_generated_by_channel_c(self):
        """Fallback .py: '# Generated by Channel C - description: D' vale FromC-D.py."""
        self._write("ai_studio_code.py", "# Generated by Channel C - description: demo-1.2_x\nprint()\n")
        self.mod.process(self.dir)
        self.assertEqual(self._names(), ["FromC-demo-1.2_x.py"])

    def test_fallback_with_invalid_chars_untouched(self):
        """Fallback con caratteri non ammessi nella description: file intatto."""
        self._write("ai_studio_code.py", "# Generated by Channel C - description: a b\nprint()\n")
        self.assertEqual(self.mod.process(self.dir), [])
        self.assertEqual(self._names(), ["ai_studio_code.py"])

    def test_no_marker_untouched(self):
        """Senza marker il file non viene toccato (anche i duplicati senza marker restano)."""
        self._write("ai_studio_code.py", "print(1)\n")
        self._write("ai_studio_code.txt", "hello\n")
        self._write("ai_studio_code (1).md", "# title\n")
        self.assertEqual(self.mod.process(self.dir), [])
        self.assertEqual(self._names(), ["ai_studio_code (1).md", "ai_studio_code.py", "ai_studio_code.txt"])

    def test_invalid_markers_untouched(self):
        """Marker fuori whitelist: file intatto e nessuna eliminazione."""
        cases = [
            ("py", "# filename: ../test.py\n"),
            ("py", "# filename: foo.exe\n"),
            ("py", "# filename: FromC-x.txt\n"),
            ("py", "# filename: context-request-x.md\n"),
            ("py", "# filename: FromC-a b.py\n"),
            ("py", "# filename: FromC-a..py\n"),
            ("py", "# filename: FromC-" + "a" * 120 + ".py\n"),
            ("md", "---\nfilename: FromC-x.py\n---\n# files needed for x\n"),
            ("txt", "---\nfilename: ../context-request-x.md\n---\n# files needed for x\n"),
            ("txt", "---\nfilename: context-request-x.txt\n---\n# files needed for x\n"),
            ("md", "---\nfilename: context-request-x.md\n# files needed for x\n"),
        ]
        for ext, content in cases:
            with self.subTest(ext=ext, content=content[:50]):
                self._write(f"ai_studio_code.{ext}", content)
                self.assertEqual(self.mod.process(self.dir), [])
                self.assertEqual(self._names(), [f"ai_studio_code.{ext}"])
                (self.dir / f"ai_studio_code.{ext}").unlink()

    def test_unmarked_duplicate_never_deleted(self):
        """Un duplicato senza marker accanto a uno marcato non viene eliminato."""
        self._write("ai_studio_code.py", "# filename: FromC-demo.py\n", 100)
        self._write("ai_studio_code (1).py", "print('altro')\n", 200)
        self.mod.process(self.dir)
        self.assertEqual(self._names(), ["FromC-demo.py", "ai_studio_code (1).py"])

    def test_two_targets_in_same_folder(self):
        """Due target diversi: due rinomine, ciascuna con i propri duplicati."""
        self._write("ai_studio_code.py", "# filename: FromC-aaa.py\n# a0\n", 100)
        self._write("ai_studio_code (1).py", "# filename: FromC-aaa.py\n# a1\n", 200)
        self._write("ai_studio_code (2).py", "# filename: FromC-bbb.py\n# b2\n", 100)
        self._write("ai_studio_code (3).py", "# filename: FromC-bbb.py\n# b3\n", 200)
        res = self.mod.process(self.dir)
        self.assertEqual(len(res), 2)
        self.assertEqual(self._names(), ["FromC-aaa.py", "FromC-bbb.py"])
        self.assertIn("# a1", (self.dir / "FromC-aaa.py").read_text(encoding="utf-8"))
        self.assertIn("# b3", (self.dir / "FromC-bbb.py").read_text(encoding="utf-8"))

    def test_existing_target_replaced(self):
        """Un target gia' presente in Downloads viene sostituito (py e md)."""
        self._write("FromC-demo.py", "# vecchio\n")
        self._write("ai_studio_code.py", "# filename: FromC-demo.py\n# nuovo\n")
        self._write("context-request-demo.md", "# files needed for vecchio\n")
        self._write("ai_studio_code.md", "---\nfilename: context-request-demo.md\n---\n# files needed for nuovo\n")
        res = self.mod.process(self.dir)
        self.assertTrue(all(r.error is None for r in res))
        self.assertIn("# nuovo", (self.dir / "FromC-demo.py").read_text(encoding="utf-8"))
        self.assertIn("nuovo", (self.dir / "context-request-demo.md").read_text(encoding="utf-8"))
        self.assertEqual(self._names(), ["FromC-demo.py", "context-request-demo.md"])

    def test_partial_downloads_ignored(self):
        """File parziali (.crdownload, .tmp, .part) non sono candidati e restano ignorati."""
        for name in ("ai_studio_code.py.crdownload", "ai_studio_code.py.tmp", "ai_studio_code.py.part", "ai_studio_code.crdownload"):
            self._write(name, "# filename: FromC-demo.py\n")
        self.assertEqual(self.mod.find_candidates(self.dir), [])
        self.assertEqual(self.mod.process(self.dir), [])
        self.assertEqual(len(self._names()), 4)

    def test_candidate_name_case_insensitive(self):
        """Il nome candidato e' riconosciuto senza distinzione di maiuscole."""
        self._write("AI_Studio_Code (3).PY", "# filename: FromC-up.py\n")
        self.mod.process(self.dir)
        self.assertEqual(self._names(), ["FromC-up.py"])

    def test_io_error_loses_no_file_py(self):
        """Errore di I/O simulato sul rename .py: risultato con errore, nessun file perso."""
        self._write("ai_studio_code.py", "# filename: FromC-demo.py\n# a\n", 100)
        self._write("ai_studio_code (1).py", "# filename: FromC-demo.py\n# b\n", 200)
        with mock.patch.object(self.mod.os, "replace", side_effect=PermissionError("bloccato")):
            res = self.mod.process(self.dir)
        self.assertEqual(len(res), 1)
        self.assertTrue(res[0].error)
        self.assertEqual(res[0].removed, [])
        self.assertEqual(self._names(), ["ai_studio_code (1).py", "ai_studio_code.py"])

    def test_io_error_loses_no_file_text(self):
        """Errore di I/O simulato sulla riscrittura .md: nessun file perso, nessun tmp residuo."""
        self._write("ai_studio_code.md", "---\nfilename: context-request-demo.md\n---\n# files needed for x\n")
        with mock.patch.object(self.mod.os, "replace", side_effect=PermissionError("bloccato")):
            res = self.mod.process(self.dir)
        self.assertTrue(res[0].error)
        self.assertEqual(self._names(), ["ai_studio_code.md"])

    def test_invalid_utf8_text_untouched_with_error(self):
        """Sorgente di testo non UTF-8 con marker valido: errore nel risultato, file intatto."""
        (self.dir / "ai_studio_code.md").write_bytes(b"---\nfilename: context-request-bad.md\n---\n# files needed for \xff\xfe\n")
        res = self.mod.process(self.dir)
        self.assertTrue(res[0].error)
        self.assertEqual(self._names(), ["ai_studio_code.md"])

    def test_dry_run_changes_nothing(self):
        """--dry-run riporta le azioni senza modificare la cartella."""
        self._write("ai_studio_code.py", "# filename: FromC-demo.py\n", 100)
        self._write("ai_studio_code (1).py", "# filename: FromC-demo.py\n", 200)
        res = self.mod.process(self.dir, dry_run=True)
        self.assertEqual(len(res), 1)
        self.assertEqual(len(res[0].removed), 1)
        self.assertEqual(self._names(), ["ai_studio_code (1).py", "ai_studio_code.py"])

    def test_is_valid_target_and_read_target(self):
        """is_valid_target e read_target applicano la whitelist per estensione sorgente."""
        v = self.mod.is_valid_target
        self.assertTrue(v("py", "FromC-a.b_c-1.py"))
        self.assertTrue(v(".md", "context-request-x.md"))
        self.assertTrue(v("txt", "context-request-x.md"))
        for ext, name in (("py", "FromC-.py"), ("py", "FromC-a\x01.py"), ("py", "FromC-a:b.py"),
                          ("py", "sub/FromC-a.py"), ("py", "sub\\FromC-a.py"), ("md", "FromC-a.py"),
                          ("zip", "FromC-a.py"), ("py", "")):
            self.assertFalse(v(ext, name), (ext, name))
        p = self._write("ai_studio_code.py", "# filename: FromC-ok.py\n")
        self.assertEqual(self.mod.read_target(p), "FromC-ok.py")
        p2 = self._write("ai_studio_code (1).py", "# filename: ../x.py\n")
        self.assertIsNone(self.mod.read_target(p2))

    def test_py_compile_sources(self):
        """py_compile PASS su aistudio-rename.py e from-llm-watcher.py."""
        for src in (RENAME_PATH, WATCHER_PATH):
            py_compile.compile(str(src), cfile=str(self.dir / (src.name + "c")), doraise=True)

    def test_sources_lf_no_bom(self):
        """I sorgenti nuovi/modificati sono LF e UTF-8 senza BOM."""
        for src in (RENAME_PATH, WATCHER_PATH, Path(__file__)):
            data = src.read_bytes()
            self.assertFalse(data.startswith(b"\xef\xbb\xbf"), src.name)
            self.assertNotIn(b"\r\n", data, src.name)


class TestWatcherIntegration(unittest.TestCase):
    """Integrazione con from-llm-watcher.py v1.6, con lancio del .cmd simulato (mock)."""

    def setUp(self):
        self.dir = Path(tempfile.mkdtemp(prefix="test_aistudio_watch_"))
        self._old_profile = os.environ.get("USERPROFILE")
        os.environ["USERPROFILE"] = str(self.dir)
        self.w = load_module("from_llm_watcher_under_test", WATCHER_PATH)
        self.w.DOWNLOADS = self.dir
        self.w.STABLE_SECONDS = 0.0
        self.launches = []
        self.w.launch_cmd = lambda cmd, src: self.launches.append((cmd, src))

    def tearDown(self):
        if self._old_profile is None:
            os.environ.pop("USERPROFILE", None)
        else:
            os.environ["USERPROFILE"] = self._old_profile
        shutil.rmtree(self.dir, ignore_errors=True)

    def _cycle(self, path, times=3):
        for _ in range(times):
            self.w.try_process(path)

    def test_module_loaded_and_candidates_watched(self):
        """Il modulo e' caricato; ai_studio_code* e' osservato, un nome qualunque no."""
        self.assertIsNotNone(self.w._aistudio)
        self.assertTrue(self.w.is_watched(self.dir / "ai_studio_code (1).py"))
        self.assertFalse(self.w.is_watched(self.dir / "altro.py"))
        self.assertTrue(self.w.is_watched(self.dir / "FromC-x.py"))

    def test_marked_py_renamed_and_flow_launched(self):
        """Dopo la stabilita' il file viene rinominato e il flusso parte subito sul target."""
        src = self.dir / "ai_studio_code.py"
        src.write_text("# filename: FromC-demo.py\nprint(1)\n", encoding="utf-8")
        self._cycle(src)
        self.assertFalse(src.exists())
        self.assertTrue((self.dir / "FromC-demo.py").exists())
        self.assertEqual([(c, s.name) for c, s in self.launches], [(self.w.PROCESS_CMD, "FromC-demo.py")])

    def test_marked_context_request_launched(self):
        """Un ai_studio_code.txt con front matter diventa context-request-*.md e parte il flusso."""
        src = self.dir / "ai_studio_code.txt"
        src.write_text("---\nfilename: context-request-demo.md\n---\n# files needed for x\n", encoding="utf-8")
        self._cycle(src)
        self.assertEqual([s.name for _, s in self.launches], ["context-request-demo.md"])

    def test_unmarked_untouched_and_not_launched(self):
        """Senza marker: file intatto, nessun lancio, nessuna rielaborazione ripetuta."""
        src = self.dir / "ai_studio_code.py"
        src.write_text("print(1)\n", encoding="utf-8")
        self._cycle(src)
        self.assertTrue(src.exists())
        self.assertEqual(self.launches, [])
        with mock.patch.object(self.w._aistudio, "process", side_effect=AssertionError("rielaborato")):
            self._cycle(src)

    def test_not_processed_before_stable(self):
        """Con STABLE_SECONDS alto il file non viene toccato al primo passaggio."""
        self.w.STABLE_SECONDS = 3600.0
        src = self.dir / "ai_studio_code.py"
        src.write_text("# filename: FromC-demo.py\n", encoding="utf-8")
        self._cycle(src)
        self.assertTrue(src.exists())
        self.assertEqual(self.launches, [])

    def test_watcher_missing_module_falls_back(self):
        """Se aistudio-rename.py manca il watcher prosegue come prima (modulo None)."""
        with mock.patch.object(self.w, "AISTUDIO_MODULE_PATH", self.dir / "inesistente.py"):
            self.assertIsNone(self.w.load_aistudio_rename())

    def test_on_moved_handler_defined(self):
        """Il gestore watchdog espone on_moved (su Windows la rinomina e' un evento di spostamento)."""
        self.assertIn("def on_moved(self, event):", WATCHER_PATH.read_text(encoding="utf-8"))


if __name__ == "__main__":
    runner = unittest.TextTestRunner(resultclass=CleanTestResult, verbosity=1)
    unittest.main(testRunner=runner)
