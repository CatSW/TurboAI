#!/usr/bin/env python3
from __future__ import annotations

import importlib.util
import io
import os
import shutil
import sys
import tempfile
import unittest
import zipfile
from contextlib import redirect_stderr, redirect_stdout
from pathlib import Path
from unittest import mock

REPO_ROOT = Path(__file__).resolve().parents[3]
ARTIFACTS_DIR = REPO_ROOT / ".turbo-ai" / "artifacts"
PROCESS_FROM_LLM_PATH = ARTIFACTS_DIR / "process-from-llm.py"
PROCESS_ZIP_PATH = ARTIFACTS_DIR / "process-zip-and-scripts-from-llm.py"


def _load_process_from_llm():
    spec = importlib.util.spec_from_file_location("tai_test_process_from_llm", PROCESS_FROM_LLM_PATH)
    assert spec is not None and spec.loader is not None
    mod = importlib.util.module_from_spec(spec)
    sys.modules["tai_test_process_from_llm"] = mod
    spec.loader.exec_module(mod)
    return mod


class TestProcessFromLlmApi(unittest.TestCase):
    def setUp(self) -> None:
        self.mod = _load_process_from_llm()
        self.tmp = tempfile.TemporaryDirectory(prefix="tai_pfl_test_")
        self.root = Path(self.tmp.name).resolve()
        self.utility = self.root / ".turbo-ai"
        self.utility.mkdir(parents=True, exist_ok=True)
        self.downloads = self.root / "Downloads"
        self.downloads.mkdir(parents=True, exist_ok=True)
        self.fake_tolllm = self.downloads / "ToLlm.txt"

        self.old_tolllm = self.mod.TO_LLM_PATH
        self.old_downloads = self.mod.DOWNLOADS_PATH
        self.old_solution = self.mod.SOLUTION_ROOT
        self.old_utility = self.mod.UTILITY_ROOT
        self.old_history = self.mod.HISTORY_DIR

        self.mod.TO_LLM_PATH = self.fake_tolllm
        self.mod.DOWNLOADS_PATH = self.downloads
        self.mod.SOLUTION_ROOT = self.root
        self.mod.UTILITY_ROOT = self.utility
        self.mod.HISTORY_DIR = self.utility / "history"

    def tearDown(self) -> None:
        self.mod.TO_LLM_PATH = self.old_tolllm
        self.mod.DOWNLOADS_PATH = self.old_downloads
        self.mod.SOLUTION_ROOT = self.old_solution
        self.mod.UTILITY_ROOT = self.old_utility
        self.mod.HISTORY_DIR = self.old_history
        self.tmp.cleanup()

    def _write_governance(self, base64_value: str) -> None:
        gov = self.root / ".ai-context" / "SOLUTION_GOVERNANCE.md"
        gov.parent.mkdir(parents=True, exist_ok=True)
        gov.write_text(f"- `ContextBundler_output_base64: {base64_value}`\n", encoding="utf-8", newline="\n")

    def test_helpers_no_regression(self) -> None:
        self.assertEqual(self.mod.sanitize_name("FromC-fix-login.py"), "FromLlm-fix-login.py")
        self.assertEqual(self.mod.sanitize_name("Copy of FromLlm-demo.zip"), "FromLlm-demo.zip")
        self.assertEqual(self.mod.sanitize_name("FromLlm_script.ps1"), "FromLlm-script.ps1")
        self.assertEqual(self.mod.sanitize_name("prefix context-request-abc.md"), "context-request-abc.md")
        self.assertIsNone(self.mod.sanitize_name("random-notes.txt"))

        self.assertTrue(self.mod.is_context_request("context-request-abc.md"))
        self.assertFalse(self.mod.is_context_request("FromLlm-abc.zip"))

        self.assertTrue(self.mod.is_fromllm("FromLlm-abc.zip"))
        self.assertTrue(self.mod.is_fromllm("FromLlm-abc.py"))
        self.assertTrue(self.mod.is_fromllm("FromLlm-abc.ps1"))
        self.assertFalse(self.mod.is_fromllm("context-request-abc.md"))

        self.assertTrue(self.mod.is_fromc_original("FromC-abc.py"))
        self.assertTrue(self.mod.is_fromc_original("user FromC_abc.py"))
        self.assertFalse(self.mod.is_fromc_original("FromLlm-abc.py"))

    def test_process_context_request_captures_content_and_base64_governance(self) -> None:
        self._write_governance("true")
        req = self.root / "context-request-test.md"
        expected_content = "# files needed for test\nsrc/a.py\n"
        req.write_text(expected_content, encoding="utf-8", newline="\n")
        fake_exe = self.utility / "artifacts" / "ContextBundler.exe"
        captured: dict[str, object] = {}
        log_events: list[str] = []

        def fake_runner(cmd, cwd, env, on_line):
            captured["cmd"] = cmd
            captured["cwd"] = cwd
            captured["env"] = env
            req.unlink()
            on_line("line 1 from bundler")
            on_line("line 2 from bundler")
            return 0

        with mock.patch.dict(os.environ, {}, clear=False):
            os.environ.pop("TURBOAI_CONTEXTBUNDLER_OUTPUT_BASE64", None)
            with redirect_stdout(io.StringIO()):
                res = self.mod.process_context_request(
                    req,
                    solution_root=self.root,
                    utility_root=self.utility,
                    bundler_exe=fake_exe,
                    bundler_runner=fake_runner,
                    write_tolllm_log=False,
                    on_log=log_events.append,
                )

        self.assertTrue(res.ok)
        self.assertEqual(res.returncode, 0)
        self.assertEqual(res.request_content, expected_content)
        self.assertTrue(res.base64_mode)
        self.assertEqual(res.base64_source, "governance")
        self.assertEqual(res.output_lines, ["line 1 from bundler", "line 2 from bundler"])
        self.assertEqual(
            captured["cmd"],
            [str(fake_exe), str(self.root), str(req), "--base64"],
        )
        self.assertEqual(captured["cwd"], self.utility)
        self.assertEqual(captured["env"]["PYTHONUTF8"], "1")
        self.assertEqual(captured["env"]["PYTHONIOENCODING"], "utf-8")
        self.assertFalse(self.fake_tolllm.exists())
        self.assertTrue(any("line 1 from bundler" in e for e in log_events))
        self.assertIsNone(res.archived_request)
        self.assertIsNone(res.bundle_path)

    def test_process_context_request_env_overrides_governance_and_output_path(self) -> None:
        self._write_governance("true")
        req = self.root / "context-request-out.md"
        req.write_text("# files needed for out\n", encoding="utf-8", newline="\n")
        out_bundle = self.root / "staging" / "bundle.md"
        fake_exe = self.utility / "artifacts" / "ContextBundler.exe"
        custom_log = self.root / "logs" / "custom.log"

        def fake_runner(cmd, cwd, env, on_line):
            self.assertEqual(cmd, [str(fake_exe), str(self.root), str(req), str(out_bundle)])
            out_bundle.parent.mkdir(parents=True, exist_ok=True)
            out_bundle.write_text("# CONTEXT BUNDLE\n", encoding="utf-8", newline="\n")
            on_line(f"Bundle written: {out_bundle}")
            return 0

        with mock.patch.dict(os.environ, {"TURBOAI_CONTEXTBUNDLER_OUTPUT_BASE64": "false"}):
            with redirect_stdout(io.StringIO()):
                res = self.mod.process_context_request(
                    req,
                    solution_root=self.root,
                    utility_root=self.utility,
                    output_path=out_bundle,
                    log_file=custom_log,
                    write_tolllm_log=True,
                    bundler_exe=fake_exe,
                    bundler_runner=fake_runner,
                    archive_request=False,
                )

        self.assertTrue(res.ok)
        self.assertFalse(res.base64_mode)
        self.assertEqual(res.base64_source, "env")
        self.assertEqual(res.bundle_path, out_bundle.resolve())
        self.assertTrue(req.exists())
        self.assertTrue(custom_log.exists())
        self.assertIn("Bundle written:", custom_log.read_text(encoding="utf-8"))
        self.assertFalse(self.fake_tolllm.exists())

    def test_process_context_request_detects_bundle_path_from_output(self) -> None:
        req = self.root / "context-request-detect.md"
        req.write_text("# files needed for detect\n", encoding="utf-8", newline="\n")
        detected = self.utility / "out-bundle.md"
        detected.write_text("# CONTEXT BUNDLE\n", encoding="utf-8", newline="\n")

        def fake_runner(cmd, cwd, env, on_line):
            on_line(f"Output generato: {detected}")
            return 0

        with redirect_stdout(io.StringIO()):
            res = self.mod.process_context_request(
                req,
                solution_root=self.root,
                utility_root=self.utility,
                bundler_runner=fake_runner,
                write_tolllm_log=False,
            )

        self.assertTrue(res.ok)
        self.assertEqual(res.bundle_path, detected.resolve())

    def test_process_context_request_archive_true_isolates_history(self) -> None:
        req = self.root / "context-request-arch.md"
        req.write_text("# files needed for arch\n", encoding="utf-8", newline="\n")

        def fake_runner(cmd, cwd, env, on_line):
            return 0

        with redirect_stdout(io.StringIO()):
            res = self.mod.process_context_request(
                req,
                solution_root=self.root,
                utility_root=self.utility,
                bundler_runner=fake_runner,
                write_tolllm_log=False,
                archive_request=True,
            )

        self.assertTrue(res.ok)
        self.assertFalse(req.exists())
        self.assertIsNotNone(res.archived_request)
        assert res.archived_request is not None
        self.assertTrue(res.archived_request.is_file())
        self.assertEqual(res.archived_request.parent, self.utility / "history")

    def test_process_context_request_missing_file_and_runner_error(self) -> None:
        missing = self.root / "does-not-exist.md"
        with redirect_stdout(io.StringIO()):
            res_missing = self.mod.process_context_request(
                missing,
                solution_root=self.root,
                utility_root=self.utility,
                write_tolllm_log=False,
            )
        self.assertFalse(res_missing.ok)
        self.assertEqual(res_missing.returncode, 1)
        self.assertIsNotNone(res_missing.error)

        req = self.root / "context-request-err.md"
        req.write_text("# files needed for err\n", encoding="utf-8", newline="\n")

        def boom_runner(cmd, cwd, env, on_line):
            raise RuntimeError("boom")

        with redirect_stdout(io.StringIO()):
            res_err = self.mod.process_context_request(
                req,
                solution_root=self.root,
                utility_root=self.utility,
                bundler_runner=boom_runner,
                write_tolllm_log=False,
            )
        self.assertFalse(res_err.ok)
        self.assertEqual(res_err.returncode, 1)
        self.assertIn("boom", res_err.error or "")

        missing_exe = self.root / "missing-ContextBundler.exe"
        with redirect_stdout(io.StringIO()):
            res_no_exe = self.mod.process_context_request(
                req,
                solution_root=self.root,
                utility_root=self.utility,
                bundler_exe=missing_exe,
                bundler_runner=None,
                write_tolllm_log=False,
            )
        self.assertFalse(res_no_exe.ok)
        self.assertEqual(res_no_exe.returncode, 1)
        self.assertFalse(self.fake_tolllm.exists())

    def test_run_process_zip_explicit_uses_importlib_not_subprocess(self) -> None:
        stub_zip_script = self.root / "stub-process-zip.py"
        stub_zip_script.write_text(
            "from dataclasses import dataclass\n"
            "@dataclass\n"
            "class R:\n"
            "    returncode: int\n"
            "def process_zip_file(zip_path, *, solution_root=None, history_dir=None, log_file=None, write_tolllm_log=True, on_log=None):\n"
            "    if on_log:\n"
            "        on_log(f'stub:{zip_path}:{log_file}:{write_tolllm_log}')\n"
            "    return R(returncode=0)\n",
            encoding="utf-8",
            newline="\n",
        )
        zip_file = self.root / "staging" / "FromLlm-explicit.zip"
        zip_file.parent.mkdir(parents=True, exist_ok=True)
        zip_file.write_bytes(b"placeholder")
        distractor = self.downloads / "FromLlm-distractor.zip"
        distractor.write_bytes(b"distractor")

        events: list[str] = []
        with mock.patch.object(self.mod.subprocess, "run", side_effect=AssertionError("subprocess non atteso")):
            with redirect_stdout(io.StringIO()):
                rc = self.mod.run_process_zip_and_scripts(
                    zip_path=zip_file,
                    solution_root=self.root,
                    history_dir=self.utility / "history",
                    write_tolllm_log=False,
                    on_log=events.append,
                    process_zip_script=stub_zip_script,
                )

        self.assertEqual(rc, 0)
        self.assertTrue(distractor.exists())
        self.assertFalse(self.fake_tolllm.exists())
        self.assertTrue(any(f"stub:{zip_file}:None:False" == e for e in events))

    def test_run_process_zip_explicit_real_module_end_to_end(self) -> None:
        zip_file = self.root / "staging" / "FromLlm-real.zip"
        zip_file.parent.mkdir(parents=True, exist_ok=True)
        with zipfile.ZipFile(zip_file, "w") as zf:
            zf.writestr("notes/hello.txt", "ciao\n")
            zf.writestr(
                ".turbo-ai/temp/FromLlm-real.py",
                "print('hello-from-explicit-zip')\n",
            )
        distractor = self.downloads / "FromLlm-distractor.zip"
        distractor.write_bytes(b"distractor")
        custom_log = self.root / "logs" / "zip.log"

        with redirect_stdout(io.StringIO()):
            rc = self.mod.run_process_zip_and_scripts(
                zip_path=zip_file,
                solution_root=self.root,
                history_dir=self.utility / "history",
                log_file=custom_log,
                write_tolllm_log=True,
                process_zip_script=PROCESS_ZIP_PATH,
            )

        self.assertEqual(rc, 0)
        self.assertTrue((self.root / "notes" / "hello.txt").is_file())
        self.assertFalse((self.utility / "temp" / "FromLlm-real.py").exists())
        self.assertTrue(distractor.exists())
        self.assertFalse(self.fake_tolllm.exists())
        self.assertIn("hello-from-explicit-zip", custom_log.read_text(encoding="utf-8"))

    def test_run_process_zip_standalone_propagates_log_flags(self) -> None:
        custom_log = self.root / "standalone.log"
        fake_res = mock.Mock(returncode=0)
        with mock.patch.object(self.mod.subprocess, "run", return_value=fake_res) as m_run:
            with redirect_stdout(io.StringIO()):
                rc = self.mod.run_process_zip_and_scripts(
                    zip_path=None,
                    log_file=custom_log,
                    write_tolllm_log=False,
                )
        self.assertEqual(rc, 0)
        cmd = m_run.call_args.args[0]
        self.assertIn("--log-file", cmd)
        self.assertIn(str(custom_log), cmd)
        self.assertIn("--no-tolllm-log", cmd)

    def test_main_rejects_request_and_zip_together_exit_2(self) -> None:
        stderr_buf = io.StringIO()
        with redirect_stderr(stderr_buf):
            rc = self.mod.main(["--request", "a.md", "--zip", "b.zip"])
        self.assertEqual(rc, 2)
        self.assertIn("--request", stderr_buf.getvalue())
        self.assertIn("--zip", stderr_buf.getvalue())
        self.assertFalse(self.fake_tolllm.exists())

    def test_main_explicit_zip_bypasses_downloads_and_respects_no_tolllm_log(self) -> None:
        zip_file = self.root / "FromLlm-cli.zip"
        zip_file.write_bytes(b"zip")
        with mock.patch.object(self.mod, "run_process_zip_and_scripts", return_value=0) as m_del:
            with redirect_stdout(io.StringIO()):
                rc = self.mod.main(["--zip", str(zip_file), "--no-tolllm-log"])
        self.assertEqual(rc, 0)
        m_del.assert_called_once()
        self.assertEqual(m_del.call_args.kwargs["zip_path"], zip_file)
        self.assertFalse(m_del.call_args.kwargs["write_tolllm_log"])
        self.assertFalse(self.fake_tolllm.exists())

    def test_main_explicit_request_uses_custom_log_only(self) -> None:
        req_file = self.root / "context-request-cli.md"
        req_file.write_text("# files needed for cli\n", encoding="utf-8", newline="\n")
        custom_log = self.root / "req.log"
        fake_result = self.mod.ContextRequestResult(
            ok=True,
            returncode=0,
            request_path=req_file,
            request_content="# files needed for cli\n",
        )
        with mock.patch.object(self.mod, "process_context_request", return_value=fake_result) as m_proc:
            with redirect_stdout(io.StringIO()):
                rc = self.mod.main(["--request", str(req_file), "--log-file", str(custom_log)])
        self.assertEqual(rc, 0)
        m_proc.assert_called_once()
        self.assertEqual(m_proc.call_args.args[0], req_file)
        self.assertEqual(m_proc.call_args.kwargs["log_file"], custom_log)
        self.assertTrue(m_proc.call_args.kwargs["write_tolllm_log"])
        self.assertFalse(m_proc.call_args.kwargs["archive_request"])
        self.assertTrue(custom_log.exists())
        self.assertFalse(self.fake_tolllm.exists())

    def test_main_default_flow_passes_explicit_zip_from_downloads(self) -> None:
        dl_zip = self.downloads / "FromLlm-default.zip"
        dl_zip.write_bytes(b"zip")
        with mock.patch.object(self.mod, "run_process_zip_and_scripts", return_value=0) as m_del:
            with redirect_stdout(io.StringIO()):
                rc = self.mod.main([])
        self.assertEqual(rc, 0)
        m_del.assert_called_once()
        self.assertEqual(m_del.call_args.kwargs["zip_path"], dl_zip)
        self.assertTrue(self.fake_tolllm.exists())

    def test_main_default_flow_fromc_post_actions_on_success_and_skip_on_fail(self) -> None:
        fromc = self.downloads / "FromC-demo.py"
        fromc.write_text("print('hi')\n", encoding="utf-8", newline="\n")
        with (
            mock.patch.object(self.mod, "run_process_zip_and_scripts", return_value=0) as m_del,
            mock.patch.object(self.mod, "run_cmd_file", return_value=0) as m_cmd,
        ):
            with redirect_stdout(io.StringIO()):
                rc = self.mod.main([])
        self.assertEqual(rc, 0)
        self.assertIsNone(m_del.call_args.kwargs["zip_path"])
        self.assertEqual(m_cmd.call_count, 2)

        fromc2 = self.downloads / "FromC-fail.py"
        fromc2.write_text("raise SystemExit(1)\n", encoding="utf-8", newline="\n")
        with (
            mock.patch.object(self.mod, "run_process_zip_and_scripts", return_value=1),
            mock.patch.object(self.mod, "run_cmd_file", return_value=0) as m_cmd2,
        ):
            with redirect_stdout(io.StringIO()):
                rc2 = self.mod.main([])
        self.assertEqual(rc2, 1)
        m_cmd2.assert_not_called()

    def test_archive_to_history_fallback_and_collision(self) -> None:
        outside_history = Path(tempfile.mkdtemp(prefix="tai_outside_hist_"))
        try:
            f1 = self.root / "sample.md"
            f1.write_text("one", encoding="utf-8")
            with redirect_stdout(io.StringIO()):
                dest1 = self.mod.archive_to_history(
                    f1,
                    history_dir=outside_history,
                    solution_root=self.root,
                    write_tolllm_log=False,
                )
            self.assertTrue(dest1.is_file())
            self.assertEqual(dest1.parent, outside_history)

            f2 = self.root / "sample.md"
            f2.write_text("two", encoding="utf-8")
            with mock.patch.object(self.mod, "datetime") as m_dt:
                m_dt.now.return_value.strftime.return_value = dest1.name.split("-sample.md")[0]
                with redirect_stdout(io.StringIO()):
                    dest2 = self.mod.archive_to_history(
                        f2,
                        history_dir=outside_history,
                        solution_root=self.root,
                        write_tolllm_log=False,
                    )
            self.assertTrue(dest2.is_file())
            self.assertNotEqual(dest1, dest2)
        finally:
            shutil.rmtree(outside_history, ignore_errors=True)


if __name__ == "__main__":
    unittest.main()
