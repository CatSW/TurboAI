#!/usr/bin/env python3
"""Unit tests for process-zip-and-scripts-from-llm.py API, security & CLI (TID 3.1)."""
from __future__ import annotations

import importlib.util
import io
import os
import stat
import subprocess
import sys
import tempfile
import time
import unittest
import zipfile
from contextlib import redirect_stdout
from pathlib import Path
from unittest import mock

REPO_ROOT = Path(__file__).resolve().parents[3]
MODULE_PATH = REPO_ROOT / ".turbo-ai" / "artifacts" / "process-zip-and-scripts-from-llm.py"


def load_module(module_name: str = "tai_process_zip_test"):
    spec = importlib.util.spec_from_file_location(module_name, MODULE_PATH)
    assert spec is not None and spec.loader is not None
    module = importlib.util.module_from_spec(spec)
    sys.modules[module_name] = module
    spec.loader.exec_module(module)
    return module


def make_zip(
    zip_path: Path,
    entries: list[tuple[str, bytes, tuple[int, int, int, int, int, int] | None, int | None]],
) -> Path:
    """Crea uno ZIP con (filename, data, date_time, external_attr)."""
    zip_path.parent.mkdir(parents=True, exist_ok=True)
    with zipfile.ZipFile(zip_path, "w", compression=zipfile.ZIP_DEFLATED) as zf:
        for name, data, dt, ext_attr in entries:
            info = zipfile.ZipInfo(filename=name)
            if dt is not None:
                info.date_time = dt
            if ext_attr is not None:
                info.external_attr = ext_attr
            else:
                info.external_attr = (stat.S_IFREG | 0o644) << 16
            zf.writestr(info, data)
    return zip_path


class TestProcessZipApi(unittest.TestCase):
    def setUp(self) -> None:
        self._tmp = tempfile.TemporaryDirectory()
        self.tmp = Path(self._tmp.name)
        self.solution_root = self.tmp / "solution"
        self.solution_root.mkdir(parents=True)
        self.history_dir = self.solution_root / ".turbo-ai" / "history"
        self.downloads_dir = self.tmp / "downloads"
        self.downloads_dir.mkdir(parents=True)
        self.tolllm_path = self.downloads_dir / "ToLlm.txt"
        self.mod = load_module(f"tai_process_zip_test_{id(self)}")

    def tearDown(self) -> None:
        self._tmp.cleanup()

    def _run_silenced(self, fn, *args, **kwargs):
        with redirect_stdout(io.StringIO()):
            return fn(*args, **kwargs)

    def test_import_has_no_tolllm_side_effect(self) -> None:
        fake_downloads = self.tmp / "isolated_downloads"
        fake_downloads.mkdir()
        sentinel = fake_downloads / "ToLlm.txt"
        with mock.patch.dict(os.environ, {"HOME": str(self.tmp)}):
            mod = load_module("tai_process_zip_import_check")
        self.assertTrue(callable(mod.process_zip_file))
        self.assertTrue(callable(mod.validate_zip_members))
        self.assertTrue(callable(mod.archive_zip_to_history))
        self.assertFalse(sentinel.exists())

    def test_valid_zip_without_script_extracts_touches_and_archives(self) -> None:
        src_zip = make_zip(
            self.downloads_dir / "FromLlm-basic.zip",
            [
                ("docs/", b"", (2020, 1, 1, 0, 0, 0), (stat.S_IFDIR | 0o755) << 16),
                ("docs/readme.txt", b"hello world\n", (2020, 1, 1, 0, 0, 0), None),
                ("src/app.py", b"print('ok')\n", (2020, 1, 2, 0, 0, 0), None),
            ],
        )
        before = time.time()
        with mock.patch.object(self.mod, "TO_LLM_PATH", self.tolllm_path):
            res = self._run_silenced(
                self.mod.process_zip_file,
                src_zip,
                solution_root=self.solution_root,
                history_dir=self.history_dir,
                write_tolllm_log=False,
            )

        self.assertTrue(res.ok)
        self.assertEqual(res.returncode, 0)
        self.assertIsNone(res.error)
        self.assertIsNone(res.declared_script)
        self.assertFalse(res.script_executed)
        self.assertFalse(res.script_removed)
        self.assertEqual(res.output_lines, [])
        self.assertEqual(res.touched_count, 2)
        self.assertEqual(sorted(res.extracted_files), ["docs/readme.txt", "src/app.py"])

        # Source ZIP moved to history
        self.assertFalse(src_zip.exists())
        self.assertIsNotNone(res.archived_zip)
        assert res.archived_zip is not None
        self.assertTrue(res.archived_zip.is_file())
        self.assertEqual(res.archived_zip.parent, self.history_dir)
        self.assertTrue(res.archived_zip.name.startswith("FromLlm-basic-"))
        self.assertTrue(res.archived_zip.name.endswith(".zip"))

        # Files extracted & mtime updated (T4.1)
        readme = self.solution_root / "docs" / "readme.txt"
        self.assertEqual(readme.read_text(encoding="utf-8"), "hello world\n")
        self.assertGreaterEqual(readme.stat().st_mtime, before - 2.0)

        # No log written
        self.assertFalse(self.tolllm_path.exists())

    def test_valid_zip_with_script_captures_output_and_removes_script(self) -> None:
        script_body = (
            "import sys\n"
            "from pathlib import Path\n"
            "print('STDOUT_MARKER')\n"
            "print('STDERR_MARKER', file=sys.stderr)\n"
            "print('CWD=' + Path.cwd().name)\n"
        ).encode("utf-8")
        src_zip = make_zip(
            self.downloads_dir / "FromLlm-script.zip",
            [
                ("payload.txt", b"data", (2021, 5, 1, 0, 0, 0), None),
                (".turbo-ai/temp/FromLlm-script.py", script_body, (2021, 5, 1, 0, 0, 0), None),
            ],
        )
        events: list[str] = []
        with mock.patch.object(self.mod, "TO_LLM_PATH", self.tolllm_path):
            res = self._run_silenced(
                self.mod.process_zip_file,
                src_zip,
                solution_root=self.solution_root,
                history_dir=self.history_dir,
                write_tolllm_log=False,
                on_log=events.append,
            )

        self.assertTrue(res.ok)
        self.assertEqual(res.returncode, 0)
        self.assertEqual(res.declared_script, ".turbo-ai/temp/FromLlm-script.py")
        self.assertTrue(res.script_executed)
        self.assertTrue(res.script_removed)
        self.assertIn("STDOUT_MARKER", res.output_lines)
        self.assertIn("STDERR_MARKER", res.output_lines)
        self.assertIn("CWD=solution", res.output_lines)
        self.assertTrue(any("STDOUT_MARKER" in line for line in events))
        self.assertFalse((self.solution_root / ".turbo-ai" / "temp" / "FromLlm-script.py").exists())
        self.assertFalse(self.tolllm_path.exists())

    def test_failing_script_still_removed_in_finally_and_captures_output(self) -> None:
        script_body = (
            "import sys\n"
            "print('BEFORE_FAIL')\n"
            "sys.exit(7)\n"
        ).encode("utf-8")
        src_zip = make_zip(
            self.downloads_dir / "FromLlm-fail.zip",
            [
                (".turbo-ai/temp/FromLlm-fail.py", script_body, None, None),
            ],
        )
        with mock.patch.object(self.mod, "TO_LLM_PATH", self.tolllm_path):
            res = self._run_silenced(
                self.mod.process_zip_file,
                src_zip,
                solution_root=self.solution_root,
                history_dir=self.history_dir,
                write_tolllm_log=False,
            )

        self.assertFalse(res.ok)
        self.assertEqual(res.returncode, 7)
        self.assertTrue(res.script_executed)
        self.assertTrue(res.script_removed)
        self.assertIn("BEFORE_FAIL", res.output_lines)
        self.assertIsNotNone(res.error)
        self.assertFalse((self.solution_root / ".turbo-ai" / "temp" / "FromLlm-fail.py").exists())

    def test_archive_history_outside_solution_root_safe_fallback(self) -> None:
        external_history = self.tmp / "external_history"
        src_zip = make_zip(
            self.downloads_dir / "FromLlm-ext.zip",
            [("file.txt", b"ok", None, None)],
        )
        events: list[str] = []
        res = self._run_silenced(
            self.mod.process_zip_file,
            src_zip,
            solution_root=self.solution_root,
            history_dir=external_history,
            write_tolllm_log=False,
            on_log=events.append,
        )
        self.assertTrue(res.ok)
        assert res.archived_zip is not None
        self.assertEqual(res.archived_zip.parent, external_history)
        self.assertTrue(any(str(external_history.resolve()) in line for line in events))

    def test_missing_and_corrupt_zip_fail_safely_without_archiving(self) -> None:
        missing = self.downloads_dir / "FromLlm-missing.zip"
        res_missing = self._run_silenced(
            self.mod.process_zip_file,
            missing,
            solution_root=self.solution_root,
            history_dir=self.history_dir,
            write_tolllm_log=False,
        )
        self.assertFalse(res_missing.ok)
        self.assertEqual(res_missing.returncode, 1)
        self.assertIsNone(res_missing.archived_zip)
        self.assertFalse(self.history_dir.exists())

        corrupt = self.downloads_dir / "FromLlm-corrupt.zip"
        corrupt.write_bytes(b"not a zip archive")
        res_corrupt = self._run_silenced(
            self.mod.process_zip_file,
            corrupt,
            solution_root=self.solution_root,
            history_dir=self.history_dir,
            write_tolllm_log=False,
        )
        self.assertFalse(res_corrupt.ok)
        self.assertEqual(res_corrupt.returncode, 1)
        self.assertIsNone(res_corrupt.archived_zip)
        self.assertTrue(corrupt.exists())

    def test_validate_zip_members_rejects_unsafe_paths(self) -> None:
        unsafe_names = [
            "../escape.txt",
            "a/../../escape.txt",
            r"a\..\..\b",
            r"..\escape.txt",
            "/etc/passwd",
            r"\windows\system32\cmd.exe",
            r"\\server\share\file.txt",
            "/",
            "\\",
            "C:/evil.txt",
            r"C:\evil.txt",
            "C:evil.txt",
            "bad\x00name.txt",
        ]
        for name in unsafe_names:
            with self.subTest(member=name):
                with self.assertRaises(ValueError):
                    self.mod.validate_zip_members([name], self.solution_root)

    def test_process_zip_rejects_traversal_backslash_absolute_symlink_and_multi_script_without_extraction(
        self,
    ) -> None:
        cases = [
            (
                "traversal",
                [("ok.txt", b"1", None, None), ("../evil.txt", b"2", None, None)],
            ),
            (
                "backslash_traversal",
                [("ok.txt", b"1", None, None), (r"a\..\..\b", b"2", None, None)],
            ),
            (
                "abs_unix",
                [("ok.txt", b"1", None, None), ("/tmp/evil.txt", b"2", None, None)],
            ),
            (
                "abs_windows",
                [("ok.txt", b"1", None, None), (r"C:\Windows\evil.txt", b"2", None, None)],
            ),
            (
                "symlink",
                [
                    ("ok.txt", b"1", None, None),
                    ("link.txt", b"/etc/passwd", None, (stat.S_IFLNK | 0o777) << 16),
                ],
            ),
            (
                "multi_script",
                [
                    ("ok.txt", b"1", None, None),
                    (".turbo-ai/temp/FromLlm-a.py", b"print(1)\n", None, None),
                    (".turbo-ai/temp/FromLlm-b.ps1", b"Write-Host 2\n", None, None),
                ],
            ),
        ]
        for label, entries in cases:
            with self.subTest(case=label):
                sol = self.tmp / f"sol_{label}"
                sol.mkdir()
                hist = sol / ".turbo-ai" / "history"
                zp = make_zip(self.downloads_dir / f"FromLlm-{label}.zip", entries)
                res = self._run_silenced(
                    self.mod.process_zip_file,
                    zp,
                    solution_root=sol,
                    history_dir=hist,
                    write_tolllm_log=False,
                )
                self.assertFalse(res.ok)
                self.assertEqual(res.returncode, 1)
                self.assertIsNotNone(res.archived_zip)
                self.assertIsNotNone(res.error)
                # Nessuna estrazione eseguita (neanche ok.txt)
                self.assertFalse((sol / "ok.txt").exists())

    def test_validate_zip_members_symlink_via_infos(self) -> None:
        info = zipfile.ZipInfo("evil_link")
        info.external_attr = (0o120777) << 16
        with self.assertRaises(ValueError):
            self.mod.validate_zip_members(["evil_link"], self.solution_root, infos=[info])

    def test_find_zip_declared_script_variants(self) -> None:
        self.assertIsNone(self.mod.find_zip_declared_script(["src/a.py", ".turbo-ai/temp/other.py"]))
        self.assertEqual(
            self.mod.find_zip_declared_script([r".turbo-ai\temp\FromLlm-win.py"]),
            ".turbo-ai/temp/FromLlm-win.py",
        )
        with self.assertRaises(ValueError):
            self.mod.find_zip_declared_script(
                [".turbo-ai/temp/FromLlm-1.py", ".turbo-ai/temp/FromLlm-2.py"]
            )

    def test_log_isolation_disabled_ignores_log_file_and_tolllm(self) -> None:
        custom_log = self.tmp / "custom.log"
        self.tolllm_path.write_text("KEEP_ME\n", encoding="utf-8")
        src_zip = make_zip(
            self.downloads_dir / "FromLlm-nolog.zip",
            [(".turbo-ai/temp/FromLlm-nolog.py", b"print('CAPTURED_LINE')\n", None, None)],
        )
        with mock.patch.object(self.mod, "TO_LLM_PATH", self.tolllm_path):
            res = self._run_silenced(
                self.mod.process_zip_file,
                src_zip,
                solution_root=self.solution_root,
                history_dir=self.history_dir,
                log_file=custom_log,
                write_tolllm_log=False,
            )

        self.assertTrue(res.ok)
        self.assertIn("CAPTURED_LINE", res.output_lines)
        self.assertFalse(custom_log.exists())
        self.assertEqual(self.tolllm_path.read_text(encoding="utf-8"), "KEEP_ME\n")

    def test_log_isolation_custom_log_file_leaves_tolllm_untouched(self) -> None:
        custom_log = self.tmp / "logs" / "bridge.log"
        self.tolllm_path.write_text("ORIGINAL_TOLLM\n", encoding="utf-8")
        src_zip = make_zip(
            self.downloads_dir / "FromLlm-customlog.zip",
            [(".turbo-ai/temp/FromLlm-customlog.py", b"print('CUSTOM_LOG_OUT')\n", None, None)],
        )
        with mock.patch.object(self.mod, "TO_LLM_PATH", self.tolllm_path):
            res = self._run_silenced(
                self.mod.process_zip_file,
                src_zip,
                solution_root=self.solution_root,
                history_dir=self.history_dir,
                log_file=custom_log,
                write_tolllm_log=True,
            )

        self.assertTrue(res.ok)
        self.assertTrue(custom_log.is_file())
        content = custom_log.read_text(encoding="utf-8")
        self.assertIn("CUSTOM_LOG_OUT", content)
        self.assertEqual(self.tolllm_path.read_text(encoding="utf-8"), "ORIGINAL_TOLLM\n")

    def test_default_history_dir_scoped_to_custom_solution_root(self) -> None:
        src_zip = make_zip(
            self.downloads_dir / "FromLlm-defhist.zip",
            [("hello.txt", b"world", None, None)],
        )
        global_hist = self.tmp / "should_not_be_used"
        with mock.patch.object(self.mod, "HISTORY_DIR", global_hist):
            res = self._run_silenced(
                self.mod.process_zip_file,
                src_zip,
                solution_root=self.solution_root,
                write_tolllm_log=False,
            )
        self.assertTrue(res.ok)
        assert res.archived_zip is not None
        self.assertEqual(res.archived_zip.parent, self.solution_root / ".turbo-ai" / "history")
        self.assertFalse(global_hist.exists())

    def test_cli_zip_no_tolllm_log_and_log_file_flags(self) -> None:
        zip_a = make_zip(
            self.downloads_dir / "FromLlm-clia.zip",
            [("a.txt", b"alpha", None, None), (".turbo-ai/temp/FromLlm-clia.py", b"print('CLI_A')\n", None, None)],
        )
        with (
            mock.patch.object(self.mod, "SOLUTION_ROOT", self.solution_root),
            mock.patch.object(self.mod, "HISTORY_DIR", self.history_dir),
            mock.patch.object(self.mod, "DOWNLOADS_PATH", self.downloads_dir),
            mock.patch.object(self.mod, "TO_LLM_PATH", self.tolllm_path),
            mock.patch.object(self.mod, "TEMP_DIR", self.solution_root / ".turbo-ai" / "temp"),
        ):
            rc = self._run_silenced(self.mod.main, ["--zip", str(zip_a), "--no-tolllm-log"])
        self.assertEqual(rc, 0)
        self.assertEqual((self.solution_root / "a.txt").read_text(encoding="utf-8"), "alpha")
        self.assertFalse(self.tolllm_path.exists())

        custom_log = self.tmp / "cli.log"
        zip_b = make_zip(
            self.downloads_dir / "FromLlm-clib.zip",
            [(".turbo-ai/temp/FromLlm-clib.py", b"print('CLI_B')\n", None, None)],
        )
        with (
            mock.patch.object(self.mod, "SOLUTION_ROOT", self.solution_root),
            mock.patch.object(self.mod, "HISTORY_DIR", self.history_dir),
            mock.patch.object(self.mod, "DOWNLOADS_PATH", self.downloads_dir),
            mock.patch.object(self.mod, "TO_LLM_PATH", self.tolllm_path),
            mock.patch.object(self.mod, "TEMP_DIR", self.solution_root / ".turbo-ai" / "temp"),
        ):
            rc = self._run_silenced(
                self.mod.main, ["--zip", str(zip_b), "--log-file", str(custom_log)]
            )
        self.assertEqual(rc, 0)
        self.assertFalse(self.tolllm_path.exists())
        self.assertIn("CLI_B", custom_log.read_text(encoding="utf-8"))

    def test_cli_default_flow_zip_standalone_and_empty_downloads(self) -> None:
        # 1. Empty Downloads -> exit 1 + ToLlm.txt populated
        with (
            mock.patch.object(self.mod, "SOLUTION_ROOT", self.solution_root),
            mock.patch.object(self.mod, "HISTORY_DIR", self.history_dir),
            mock.patch.object(self.mod, "DOWNLOADS_PATH", self.downloads_dir),
            mock.patch.object(self.mod, "TO_LLM_PATH", self.tolllm_path),
            mock.patch.object(self.mod, "TEMP_DIR", self.solution_root / ".turbo-ai" / "temp"),
        ):
            rc_empty = self._run_silenced(self.mod.main, [])
        self.assertEqual(rc_empty, 1)
        self.assertTrue(self.tolllm_path.is_file())
        self.assertIn("ERRORE", self.tolllm_path.read_text(encoding="utf-8"))

        # 2. Standalone script in Downloads (T2.4)
        standalone = self.downloads_dir / "FromLlm-stand.py"
        standalone.write_text("print('STANDALONE_OK')\n", encoding="utf-8")
        with (
            mock.patch.object(self.mod, "SOLUTION_ROOT", self.solution_root),
            mock.patch.object(self.mod, "HISTORY_DIR", self.history_dir),
            mock.patch.object(self.mod, "DOWNLOADS_PATH", self.downloads_dir),
            mock.patch.object(self.mod, "TO_LLM_PATH", self.tolllm_path),
            mock.patch.object(self.mod, "TEMP_DIR", self.solution_root / ".turbo-ai" / "temp"),
        ):
            rc_stand = self._run_silenced(self.mod.main, [])
        self.assertEqual(rc_stand, 0)
        self.assertFalse(standalone.exists())
        self.assertFalse((self.solution_root / ".turbo-ai" / "temp" / "FromLlm-stand.py").exists())
        self.assertIn("STANDALONE_OK", self.tolllm_path.read_text(encoding="utf-8"))

        # 3. Default ZIP in Downloads
        dl_zip = make_zip(
            self.downloads_dir / "FromLlm-default.zip",
            [("def.txt", b"beta", None, None), (".turbo-ai/temp/FromLlm-def.py", b"print('DEFAULT_ZIP_OK')\n", None, None)],
        )
        with (
            mock.patch.object(self.mod, "SOLUTION_ROOT", self.solution_root),
            mock.patch.object(self.mod, "HISTORY_DIR", self.history_dir),
            mock.patch.object(self.mod, "DOWNLOADS_PATH", self.downloads_dir),
            mock.patch.object(self.mod, "TO_LLM_PATH", self.tolllm_path),
            mock.patch.object(self.mod, "TEMP_DIR", self.solution_root / ".turbo-ai" / "temp"),
        ):
            rc_zip = self._run_silenced(self.mod.main, [])
        self.assertEqual(rc_zip, 0)
        self.assertFalse(dl_zip.exists())
        self.assertEqual((self.solution_root / "def.txt").read_text(encoding="utf-8"), "beta")
        self.assertIn("DEFAULT_ZIP_OK", self.tolllm_path.read_text(encoding="utf-8"))

    def test_cli_subprocess_zip_no_tolllm_log(self) -> None:
        fake_home = self.tmp / "fake_home"
        fake_dl = fake_home / "Downloads"
        fake_dl.mkdir(parents=True)
        env = os.environ.copy()
        env["PYTHONUTF8"] = "1"
        env["PYTHONIOENCODING"] = "utf-8"
        env["HOME"] = str(fake_home)
        env["USERPROFILE"] = str(fake_home)
        bad_zip = self.tmp / "does-not-exist.zip"
        proc = subprocess.run(
            [sys.executable, str(MODULE_PATH), "--zip", str(bad_zip), "--no-tolllm-log"],
            capture_output=True,
            text=True,
            encoding="utf-8",
            env=env,
        )
        self.assertEqual(proc.returncode, 1)
        self.assertIn("ERRORE", proc.stdout)
        if sys.platform != "win32":
            self.assertFalse((fake_dl / "ToLlm.txt").exists())

        custom_log = self.tmp / "sub_custom.log"
        proc2 = subprocess.run(
            [sys.executable, str(MODULE_PATH), "--zip", str(bad_zip), "--log-file", str(custom_log)],
            capture_output=True,
            text=True,
            encoding="utf-8",
            env=env,
        )
        self.assertEqual(proc2.returncode, 1)
        self.assertTrue(custom_log.is_file())
        self.assertIn("ERRORE", custom_log.read_text(encoding="utf-8"))
        if sys.platform != "win32":
            self.assertFalse((fake_dl / "ToLlm.txt").exists())

    @staticmethod
    def _is_pid_alive(pid: int) -> bool:
        if pid <= 0:
            return False
        if os.name == "nt":
            try:
                proc = subprocess.run(
                    ["tasklist", "/FI", f"PID eq {pid}", "/NH", "/FO", "CSV"],
                    stdin=subprocess.DEVNULL,
                    capture_output=True,
                    text=True,
                    encoding="utf-8",
                    errors="replace",
                    check=False,
                    timeout=5,
                )
                return f'"{pid}"' in proc.stdout
            except (OSError, subprocess.SubprocessError):
                return False
        proc_stat = Path(f"/proc/{pid}/stat")
        if proc_stat.is_file():
            try:
                fields = proc_stat.read_text(encoding="utf-8").split()
                if len(fields) >= 3 and fields[2] == "Z":
                    return False
            except OSError:
                return False
        try:
            os.kill(pid, 0)
            return True
        except ProcessLookupError:
            return False
        except PermissionError:
            return True

    def test_exclude_env_hides_api_key_from_child_script(self) -> None:
        script_body = (
            "import os\n"
            "print('HAS_KEY=' + str('GEMINI_API_KEY' in os.environ))\n"
            "print('HAS_OTHER=' + str('KEEP_ME_VAR' in os.environ))\n"
        ).encode("utf-8")
        src_zip = make_zip(
            self.downloads_dir / "FromLlm-env.zip",
            [(".turbo-ai/temp/FromLlm-env.py", script_body, None, None)],
        )
        with mock.patch.dict(
            os.environ,
            {"GEMINI_API_KEY": "DUMMY_SECRET_42", "KEEP_ME_VAR": "visible"},
            clear=False,
        ):
            res = self._run_silenced(
                self.mod.process_zip_file,
                src_zip,
                solution_root=self.solution_root,
                history_dir=self.history_dir,
                write_tolllm_log=False,
                exclude_env=("GEMINI_API_KEY",),
            )
            self.assertEqual(os.environ.get("GEMINI_API_KEY"), "DUMMY_SECRET_42")

        self.assertTrue(res.ok)
        self.assertIn("HAS_KEY=False", res.output_lines)
        self.assertIn("HAS_OTHER=True", res.output_lines)

    def test_utf8_child_env_case_insensitive_on_windows(self) -> None:
        with (
            mock.patch.object(self.mod.os, "name", "nt"),
            mock.patch.dict(os.environ, {"gemini_api_key": "DUMMY_WIN_KEY", "SAFE_VAR": "ok"}, clear=True),
        ):
            child_env = self.mod.utf8_child_env(exclude_env=("GEMINI_API_KEY",))
        self.assertNotIn("gemini_api_key", child_env)
        self.assertEqual(child_env.get("SAFE_VAR"), "ok")
        self.assertEqual(child_env.get("PYTHONUTF8"), "1")
        self.assertEqual(child_env.get("PYTHONIOENCODING"), "utf-8")

    def test_stdin_devnull_unblocks_input_call(self) -> None:
        script_body = (
            "try:\n"
            "    input()\n"
            "    print('UNEXPECTED_INPUT')\n"
            "except EOFError:\n"
            "    print('INPUT_EOF_HANDLED')\n"
        ).encode("utf-8")
        src_zip = make_zip(
            self.downloads_dir / "FromLlm-stdin.zip",
            [(".turbo-ai/temp/FromLlm-stdin.py", script_body, None, None)],
        )
        t0 = time.monotonic()
        res = self._run_silenced(
            self.mod.process_zip_file,
            src_zip,
            solution_root=self.solution_root,
            history_dir=self.history_dir,
            write_tolllm_log=False,
            stdin_devnull=True,
            timeout_s=10,
        )
        elapsed = time.monotonic() - t0
        self.assertTrue(res.ok)
        self.assertLess(elapsed, 5.0)
        self.assertIn("INPUT_EOF_HANDLED", res.output_lines)
        self.assertNotIn("UNEXPECTED_INPUT", res.output_lines)

    def test_timeout_kills_process_tree_and_returns_nonzero_with_message(self) -> None:
        pid_file = self.tmp / "grandchild.pid"
        script_body = (
            "import subprocess, sys, time\n"
            "from pathlib import Path\n"
            "gc = subprocess.Popen([sys.executable, '-c', 'import time; time.sleep(30)'])\n"
            f"Path({str(pid_file)!r}).write_text(str(gc.pid), encoding='utf-8')\n"
            "time.sleep(30)\n"
        ).encode("utf-8")
        src_zip = make_zip(
            self.downloads_dir / "FromLlm-timeout-tree.zip",
            [(".turbo-ai/temp/FromLlm-timeout-tree.py", script_body, None, None)],
        )
        t0 = time.monotonic()
        res = self._run_silenced(
            self.mod.process_zip_file,
            src_zip,
            solution_root=self.solution_root,
            history_dir=self.history_dir,
            write_tolllm_log=False,
            stdin_devnull=True,
            timeout_s=1.0,
        )
        elapsed = time.monotonic() - t0

        self.assertFalse(res.ok)
        self.assertEqual(res.returncode, self.mod.TIMEOUT_RETURNCODE)
        self.assertLess(elapsed, 10.0)
        self.assertTrue(any("TIMEOUT:" in line for line in res.output_lines))
        self.assertIsNotNone(res.error)
        self.assertTrue(res.script_removed)
        self.assertFalse((self.solution_root / ".turbo-ai" / "temp" / "FromLlm-timeout-tree.py").exists())
        self.assertTrue(pid_file.is_file(), "Il nipote non e' stato avviato prima del timeout")
        gc_pid = int(pid_file.read_text(encoding="utf-8").strip())
        deadline = time.monotonic() + 3.0
        while time.monotonic() < deadline and self._is_pid_alive(gc_pid):
            time.sleep(0.1)
        self.assertFalse(self._is_pid_alive(gc_pid), f"Il processo nipote PID {gc_pid} e' rimasto vivo")

    def test_timeout_silent_child_without_output(self) -> None:
        script_body = b"import time\ntime.sleep(30)\n"
        src_zip = make_zip(
            self.downloads_dir / "FromLlm-silent.zip",
            [(".turbo-ai/temp/FromLlm-silent.py", script_body, None, None)],
        )
        t0 = time.monotonic()
        res = self._run_silenced(
            self.mod.process_zip_file,
            src_zip,
            solution_root=self.solution_root,
            history_dir=self.history_dir,
            write_tolllm_log=False,
            timeout_s=0.6,
        )
        elapsed = time.monotonic() - t0
        self.assertFalse(res.ok)
        self.assertEqual(res.returncode, self.mod.TIMEOUT_RETURNCODE)
        self.assertLess(elapsed, 10.0)
        self.assertTrue(any("TIMEOUT:" in line for line in res.output_lines))

    def test_default_guardrail_parameters_keep_ab_b_c_behavior(self) -> None:
        script_body = (
            "import os\n"
            "print('DEFAULT_HAS_KEY=' + str('GEMINI_API_KEY' in os.environ))\n"
        ).encode("utf-8")
        src_zip = make_zip(
            self.downloads_dir / "FromLlm-defaults.zip",
            [(".turbo-ai/temp/FromLlm-defaults.py", script_body, None, None)],
        )
        captured_kwargs: dict[str, object] = {}
        real_popen = subprocess.Popen

        def spy_popen(*args, **kwargs):
            captured_kwargs.update(kwargs)
            return real_popen(*args, **kwargs)

        with (
            mock.patch.dict(os.environ, {"GEMINI_API_KEY": "DUMMY_VISIBLE"}, clear=False),
            mock.patch.object(self.mod.subprocess, "Popen", side_effect=spy_popen),
        ):
            res = self._run_silenced(
                self.mod.process_zip_file,
                src_zip,
                solution_root=self.solution_root,
                history_dir=self.history_dir,
                write_tolllm_log=False,
            )

        self.assertTrue(res.ok)
        self.assertIn("DEFAULT_HAS_KEY=True", res.output_lines)
        self.assertNotIn("stdin", captured_kwargs)
        self.assertNotIn("start_new_session", captured_kwargs)
        self.assertNotIn("creationflags", captured_kwargs)

    def test_invalid_timeout_and_exclude_env_raise(self) -> None:
        src_zip = make_zip(
            self.downloads_dir / "FromLlm-badarg.zip",
            [("a.txt", b"ok", None, None)],
        )
        for bad_timeout in (0, -1, True, False, "10", float("nan"), float("inf")):
            with self.subTest(timeout_s=bad_timeout):
                with self.assertRaises(ValueError):
                    self.mod.process_zip_file(
                        src_zip,
                        solution_root=self.solution_root,
                        history_dir=self.history_dir,
                        write_tolllm_log=False,
                        timeout_s=bad_timeout,  # type: ignore[arg-type]
                    )
        with self.assertRaises(TypeError):
            self.mod.process_zip_file(
                src_zip,
                solution_root=self.solution_root,
                history_dir=self.history_dir,
                write_tolllm_log=False,
                exclude_env="GEMINI_API_KEY",  # type: ignore[arg-type]
            )


if __name__ == "__main__":
    unittest.main()