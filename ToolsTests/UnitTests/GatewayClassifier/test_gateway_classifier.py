#!/usr/bin/env python3
# Copyright (c) 2026 Stefano Vesco (IK0VCK) - CatSW. All rights reserved.
from __future__ import annotations

import hashlib
import importlib.util
import sys
import tempfile
import unittest
import zipfile
from pathlib import Path
from unittest import mock

REPO_ROOT = Path(__file__).resolve().parents[3]
CLASSIFIER_PATH = REPO_ROOT / ".turbo-ai" / "artifacts" / "gateway_classifier.py"


def _load_classifier():
    alias = "tai_gateway_classifier_under_test"
    if alias in sys.modules:
        return sys.modules[alias]
    spec = importlib.util.spec_from_file_location(alias, CLASSIFIER_PATH)
    assert spec is not None and spec.loader is not None
    module = importlib.util.module_from_spec(spec)
    sys.modules[alias] = module
    spec.loader.exec_module(module)
    return module


gc = _load_classifier()


def _make_v3_entry(path: str, content: str, *, exp_bytes: int | None = None, exp_sha: str | None = None) -> str:
    data = content.encode("utf-8")
    b = len(data) if exp_bytes is None else exp_bytes
    s = hashlib.sha256(data).hexdigest() if exp_sha is None else exp_sha
    return f'<<<FILE path="{path}" bytes="{b}" sha256="{s}">>>\n{content}\n<<<END FILE>>>'


def _make_v3_bundle(entries: list[str], *, version: str = "3") -> str:
    header = f"# CONTEXT BUNDLE\n# BundleFormatVersion: {version}\n# ContextBundler V1.7.0.0\n"
    return header + "\n".join(entries) + "\n"


def _create_zip(zip_path: Path, files: dict[str, bytes]) -> None:
    zip_path.parent.mkdir(parents=True, exist_ok=True)
    with zipfile.ZipFile(zip_path, "w", compression=zipfile.ZIP_DEFLATED) as zf:
        for name, data in files.items():
            zf.writestr(name, data)


def _create_zip_with_symlink(zip_path: Path, link_name: str, target: str) -> None:
    zip_path.parent.mkdir(parents=True, exist_ok=True)
    with zipfile.ZipFile(zip_path, "w", compression=zipfile.ZIP_DEFLATED) as zf:
        info = zipfile.ZipInfo(link_name)
        info.create_system = 3  # Unix
        info.external_attr = (0o120777 << 16)
        zf.writestr(info, target)


class GatewayClassifierTests(unittest.TestCase):
    def setUp(self) -> None:
        self._tmp = tempfile.TemporaryDirectory(prefix="tai_gc_test_")
        self.root = Path(self._tmp.name)
        self.staging = self.root / "staging"
        self.solution = self.root / "solution"
        self.solution.mkdir(parents=True, exist_ok=True)

    def tearDown(self) -> None:
        self._tmp.cleanup()

    # --- 5 esiti esclusivi ---------------------------------------------------

    def test_text_only_stop(self) -> None:
        res = gc.classify_response(
            "Analisi completata. Nessuna modifica necessaria e tutti i controlli sono verdi.",
            staging_dir=self.staging,
            solution_root=self.solution,
        )
        self.assertEqual(res.kind, gc.ResponseKind.TEXT_ONLY_STOP)
        self.assertIsNone(res.staged_zip_path)
        self.assertIsNone(res.context_request_text)
        self.assertFalse(self.staging.exists())

    def test_user_question_stop_it_and_en(self) -> None:
        samples = [
            "Quale approccio preferisci?",
            "Prima di procedere, mi confermi la scelta dell'architettura.",
            "TAI-DIAGNOSTICS: stato incoerente rilevato.",
            "Please confirm whether we should keep the legacy flag.",
            "Which option do you prefer before proceeding.",
        ]
        for text in samples:
            with self.subTest(text=text):
                res = gc.classify_response(
                    text,
                    staging_dir=self.staging,
                    solution_root=self.solution,
                )
                self.assertEqual(res.kind, gc.ResponseKind.USER_QUESTION_STOP)

    def test_context_request_auto_with_ai_studio_frontmatter(self) -> None:
        text = (
            "Recupero i file mancanti.\n"
            "``````````markdown\n"
            "---\n"
            "filename: context-request-gw-3.3.md\n"
            "---\n"
            "# files needed for 3.3\n"
            "src/app.py\n"
            "docs/spec.md:10-40,60-80\n"
            "``````````\n"
        )
        res = gc.classify_response(
            text,
            staging_dir=self.staging,
            solution_root=self.solution,
        )
        self.assertEqual(res.kind, gc.ResponseKind.CONTEXT_REQUEST_AUTO)
        self.assertEqual(res.context_request_name, "context-request-gw-3.3.md")
        self.assertEqual(res.context_request_paths, ["src/app.py", "docs/spec.md:10-40,60-80"])
        self.assertTrue(res.context_request_text.startswith("# files needed for 3.3\n"))
        self.assertNotIn("filename:", res.context_request_text)
        self.assertNotIn("---", res.context_request_text)

    def test_context_request_auto_bare_without_frontmatter(self) -> None:
        text = "# files needed for check\n.turbo-ai/artifacts/unbundler.py\n"
        res = gc.classify_response(
            text,
            staging_dir=self.staging,
            solution_root=self.solution,
            description="check-req",
        )
        self.assertEqual(res.kind, gc.ResponseKind.CONTEXT_REQUEST_AUTO)
        self.assertEqual(res.context_request_name, "context-request-check-req.md")
        self.assertEqual(res.context_request_paths, [".turbo-ai/artifacts/unbundler.py"])

    def test_zip_delivery_mitm_from_v3_bundle_integrity_preview_and_cleanup(self) -> None:
        # Pre-existing file in solution_root to verify unified diff preview
        existing = self.solution / "src" / "hello.py"
        existing.parent.mkdir(parents=True, exist_ok=True)
        existing.write_text("print('old')\n", encoding="utf-8", newline="\n")

        new_src = "print('new')\n"
        script_body = "from pathlib import Path\nprint('ok from script')\n" + ("# pad\n" * 100)
        bundle = _make_v3_bundle(
            [
                _make_v3_entry("src/hello.py", new_src),
                _make_v3_entry(".turbo-ai/temp/FromLlm-demo.py", script_body),
            ]
        )

        # Ensure make_zip_from_tree of genera_zip is genuinely invoked
        genera_zip_mod = gc._get_genera_zip()
        process_zip_mod = gc._get_process_zip()
        fake_downloads = self.root / "fake_downloads"
        with (
            mock.patch.object(
                genera_zip_mod,
                "make_zip_from_tree",
                wraps=genera_zip_mod.make_zip_from_tree,
            ) as mock_make_zip,
            mock.patch.object(process_zip_mod, "DOWNLOADS_PATH", fake_downloads),
            mock.patch.object(process_zip_mod, "TO_LLM_PATH", fake_downloads / "ToLlm.txt"),
        ):
            res = gc.classify_response(
                bundle,
                staging_dir=self.staging,
                solution_root=self.solution,
                description="demo",
            )
            self.assertEqual(mock_make_zip.call_count, 1)

        self.assertEqual(res.kind, gc.ResponseKind.ZIP_DELIVERY_MITM)
        self.assertIsNotNone(res.staged_zip_path)
        self.assertTrue(res.staged_zip_path.is_file())
        self.assertTrue(res.staged_zip_path.resolve().is_relative_to(self.staging.resolve()))
        self.assertFalse(fake_downloads.exists())

        # Temporary extraction tree must have been cleaned up
        leftover_trees = list(self.staging.glob("_v3_tree_*"))
        self.assertEqual(leftover_trees, [])

        # Verify ZIP integrity & contents
        with zipfile.ZipFile(res.staged_zip_path) as zf:
            self.assertIsNone(zf.testzip())
            names = sorted(zf.namelist())
            self.assertEqual(names, [".turbo-ai/temp/FromLlm-demo.py", "src/hello.py"])
            self.assertEqual(zf.read("src/hello.py").decode("utf-8"), new_src)
            self.assertEqual(zf.read(".turbo-ai/temp/FromLlm-demo.py").decode("utf-8"), script_body)

        self.assertEqual(
            sorted(res.zip_members),
            [".turbo-ai/temp/FromLlm-demo.py", "src/hello.py"],
        )
        self.assertEqual(res.declared_script, ".turbo-ai/temp/FromLlm-demo.py")
        # Full (untruncated) script_preview
        self.assertEqual(res.script_preview, script_body)
        # Diff preview for existing file
        diff_preview = res.file_previews["src/hello.py"]
        self.assertIn("-print('old')", diff_preview)
        self.assertIn("+print('new')", diff_preview)

    def test_zip_delivery_mitm_from_fenced_v3_with_md_fences_inside_raw_v3(self) -> None:
        md_content = "# Title\n```python\nprint('why?')\n```\n"
        bundle = _make_v3_bundle([_make_v3_entry("docs/note.md", md_content)])
        res = gc.classify_response(
            bundle,
            staging_dir=self.staging,
            solution_root=self.solution,
            description="md-in-v3",
        )
        self.assertEqual(res.kind, gc.ResponseKind.ZIP_DELIVERY_MITM)
        self.assertEqual(res.zip_members, ["docs/note.md"])
        self.assertIn("[NUOVO FILE]", res.file_previews["docs/note.md"])

    def test_zip_delivery_mitm_from_artifact_zip_path(self) -> None:
        incoming = self.root / "incoming" / "FromLlm-ext.zip"
        _create_zip(
            incoming,
            {
                "a/b.txt": b"hello\n",
                ".turbo-ai/temp/FromLlm-ext.ps1": b"Write-Host 'ok'\n",
            },
        )
        res = gc.classify_response(
            "Consegna pronta.",
            staging_dir=self.staging,
            solution_root=self.solution,
            artifact_zip_path=incoming,
            description="ext",
        )
        self.assertEqual(res.kind, gc.ResponseKind.ZIP_DELIVERY_MITM)
        self.assertIsNotNone(res.staged_zip_path)
        self.assertTrue(res.staged_zip_path.resolve().is_relative_to(self.staging.resolve()))
        self.assertEqual(res.declared_script, ".turbo-ai/temp/FromLlm-ext.ps1")
        self.assertEqual(res.script_preview, "Write-Host 'ok'\n")

    # --- Precedenza ----------------------------------------------------------

    def test_precedence_context_request_plus_question_is_user_question_stop(self) -> None:
        text = (
            "Ho bisogno anche di questo file, ma prima confermi il target branch?\n"
            "```markdown\n"
            "---\n"
            "filename: context-request-extra.md\n"
            "---\n"
            "# files needed for 3.3\n"
            "src/a.py\n"
            "```\n"
        )
        res = gc.classify_response(text, staging_dir=self.staging, solution_root=self.solution)
        self.assertEqual(res.kind, gc.ResponseKind.USER_QUESTION_STOP)

    def test_precedence_v3_plus_context_request_is_ambiguous_fail_safe(self) -> None:
        bundle = _make_v3_bundle([_make_v3_entry("a.txt", "ok\n")])
        text = bundle + "\n# files needed for more\nb.txt\n"
        res = gc.classify_response(text, staging_dir=self.staging, solution_root=self.solution)
        self.assertEqual(res.kind, gc.ResponseKind.AMBIGUOUS_FAIL_SAFE)
        self.assertIsNone(res.staged_zip_path)

    def test_precedence_v3_plus_question_is_ambiguous_fail_safe(self) -> None:
        bundle = _make_v3_bundle([_make_v3_entry("a.txt", "ok\n")])
        text = "Confermi di voler sovrascrivere a.txt?\n" + bundle
        res = gc.classify_response(text, staging_dir=self.staging, solution_root=self.solution)
        self.assertEqual(res.kind, gc.ResponseKind.AMBIGUOUS_FAIL_SAFE)
        self.assertIsNone(res.staged_zip_path)

    def test_precedence_zip_artifact_plus_question_or_cr_or_v3_is_ambiguous(self) -> None:
        incoming = self.root / "FromLlm-mix.zip"
        _create_zip(incoming, {"a.txt": b"ok\n"})

        cases = [
            "Vuoi applicare questo ZIP?",
            "# files needed for extra\nsrc/b.py\n",
            _make_v3_bundle([_make_v3_entry("a.txt", "ok\n")]),
        ]
        for text in cases:
            with self.subTest(text=text[:40]):
                res = gc.classify_response(
                    text,
                    staging_dir=self.staging,
                    solution_root=self.solution,
                    artifact_zip_path=incoming,
                )
                self.assertEqual(res.kind, gc.ResponseKind.AMBIGUOUS_FAIL_SAFE)

    def test_precedence_multiple_context_requests_is_ambiguous_fail_safe(self) -> None:
        text = (
            "```markdown\n"
            "---\n"
            "filename: context-request-one.md\n"
            "---\n"
            "# files needed for one\n"
            "src/a.py\n"
            "```\n\n"
            "```markdown\n"
            "---\n"
            "filename: context-request-two.md\n"
            "---\n"
            "# files needed for two\n"
            "src/b.py\n"
            "```\n"
        )
        res = gc.classify_response(text, staging_dir=self.staging, solution_root=self.solution)
        self.assertEqual(res.kind, gc.ResponseKind.AMBIGUOUS_FAIL_SAFE)

    # --- Sicurezza strict V3 / ZIP / CR --------------------------------------

    def test_v3_unclosed_file_block_is_ambiguous_no_system_exit(self) -> None:
        text = (
            "# CONTEXT BUNDLE\n"
            "# BundleFormatVersion: 3\n"
            '<<<FILE path="a.txt" bytes="5" sha256="2cf24dba5fb0a30e26e83b2ac5b9e29e1b161e5c1fa7425e73043362938b9824">>>\n'
            "hello"
        )
        res = gc.classify_response(text, staging_dir=self.staging, solution_root=self.solution)
        self.assertEqual(res.kind, gc.ResponseKind.AMBIGUOUS_FAIL_SAFE)

    def test_v3_orphan_end_tag_is_ambiguous(self) -> None:
        text = "# CONTEXT BUNDLE\n# BundleFormatVersion: 3\n<<<END FILE>>>\n"
        res = gc.classify_response(text, staging_dir=self.staging, solution_root=self.solution)
        self.assertEqual(res.kind, gc.ResponseKind.AMBIGUOUS_FAIL_SAFE)

    def test_v3_wrong_bytes_and_wrong_sha256_are_ambiguous(self) -> None:
        bad_bytes = _make_v3_bundle([_make_v3_entry("a.txt", "hello", exp_bytes=99)])
        res1 = gc.classify_response(bad_bytes, staging_dir=self.staging, solution_root=self.solution)
        self.assertEqual(res1.kind, gc.ResponseKind.AMBIGUOUS_FAIL_SAFE)

        bad_sha = _make_v3_bundle([_make_v3_entry("a.txt", "hello", exp_sha="0" * 64)])
        res2 = gc.classify_response(bad_sha, staging_dir=self.staging, solution_root=self.solution)
        self.assertEqual(res2.kind, gc.ResponseKind.AMBIGUOUS_FAIL_SAFE)

    def test_v3_empty_file_bytes_zero_valid(self) -> None:
        bundle = _make_v3_bundle([_make_v3_entry("empty.txt", "")])
        res = gc.classify_response(bundle, staging_dir=self.staging, solution_root=self.solution)
        self.assertEqual(res.kind, gc.ResponseKind.ZIP_DELIVERY_MITM)
        with zipfile.ZipFile(res.staged_zip_path) as zf:
            self.assertEqual(zf.read("empty.txt"), b"")

    def test_v3_unsafe_paths_are_ambiguous_no_system_exit(self) -> None:
        unsafe_paths = [
            "../escape.txt",
            "sub/../../escape.txt",
            "/etc/passwd",
            "C:/Windows/win.ini",
            "C:relative.txt",
            "sub\\win.txt",
            "",
            "bad\x00name.txt",
            "./dot.txt",
        ]
        for bad_path in unsafe_paths:
            with self.subTest(bad_path=bad_path):
                bundle = _make_v3_bundle([_make_v3_entry(bad_path, "x")])
                res = gc.classify_response(
                    bundle,
                    staging_dir=self.staging,
                    solution_root=self.solution,
                )
                self.assertEqual(res.kind, gc.ResponseKind.AMBIGUOUS_FAIL_SAFE)

    def test_v3_duplicate_paths_are_ambiguous(self) -> None:
        bundle = _make_v3_bundle(
            [
                _make_v3_entry("src/a.py", "1\n"),
                _make_v3_entry("src/A.py", "2\n"),
            ]
        )
        res = gc.classify_response(bundle, staging_dir=self.staging, solution_root=self.solution)
        self.assertEqual(res.kind, gc.ResponseKind.AMBIGUOUS_FAIL_SAFE)

    def test_v3_two_scripts_in_temp_are_ambiguous(self) -> None:
        bundle = _make_v3_bundle(
            [
                _make_v3_entry(".turbo-ai/temp/FromLlm-one.py", "print(1)\n"),
                _make_v3_entry(".turbo-ai/temp/FromLlm-two.ps1", "Write-Host 2\n"),
            ]
        )
        res = gc.classify_response(bundle, staging_dir=self.staging, solution_root=self.solution)
        self.assertEqual(res.kind, gc.ResponseKind.AMBIGUOUS_FAIL_SAFE)
        self.assertIsNone(res.staged_zip_path)
        self.assertFalse(any(self.staging.glob("*.zip")) if self.staging.exists() else False)
        self.assertEqual(list(self.staging.glob("_v3_tree_*")) if self.staging.exists() else [], [])

    def test_v3_wrong_bundle_version_is_ambiguous(self) -> None:
        bundle = _make_v3_bundle([_make_v3_entry("a.txt", "ok")], version="2")
        res = gc.classify_response(bundle, staging_dir=self.staging, solution_root=self.solution)
        self.assertEqual(res.kind, gc.ResponseKind.AMBIGUOUS_FAIL_SAFE)

    def test_v3_empty_bundle_header_is_ambiguous(self) -> None:
        text = "# CONTEXT BUNDLE\n# BundleFormatVersion: 3\n"
        res = gc.classify_response(text, staging_dir=self.staging, solution_root=self.solution)
        self.assertEqual(res.kind, gc.ResponseKind.AMBIGUOUS_FAIL_SAFE)

    def test_zip_artifact_symlink_and_two_scripts_and_traversal_are_ambiguous(self) -> None:
        sym_zip = self.root / "FromLlm-sym.zip"
        _create_zip_with_symlink(sym_zip, "evil_link", "/etc/passwd")
        self.assertEqual(
            gc.classify_response(
                "ok",
                staging_dir=self.staging,
                solution_root=self.solution,
                artifact_zip_path=sym_zip,
            ).kind,
            gc.ResponseKind.AMBIGUOUS_FAIL_SAFE,
        )

        trav_zip = self.root / "FromLlm-trav.zip"
        _create_zip(trav_zip, {"../outside.txt": b"boom"})
        self.assertEqual(
            gc.classify_response(
                "ok",
                staging_dir=self.staging,
                solution_root=self.solution,
                artifact_zip_path=trav_zip,
            ).kind,
            gc.ResponseKind.AMBIGUOUS_FAIL_SAFE,
        )

        two_scripts = self.root / "FromLlm-two.zip"
        _create_zip(
            two_scripts,
            {
                ".turbo-ai/temp/FromLlm-a.py": b"print(1)\n",
                ".turbo-ai/temp/FromLlm-b.py": b"print(2)\n",
            },
        )
        self.assertEqual(
            gc.classify_response(
                "ok",
                staging_dir=self.staging,
                solution_root=self.solution,
                artifact_zip_path=two_scripts,
            ).kind,
            gc.ResponseKind.AMBIGUOUS_FAIL_SAFE,
        )

    def test_v3_symlink_escape_in_solution_root_is_ambiguous_no_system_exit(self) -> None:
        outside = self.root / "outside_dir"
        outside.mkdir()
        link = self.solution / "escape_link"
        try:
            link.symlink_to(outside, target_is_directory=True)
        except OSError:
            self.skipTest("Symlink non supportati dall'ambiente.")
        bundle = _make_v3_bundle([_make_v3_entry("escape_link/pwn.txt", "boom")])
        res = gc.classify_response(bundle, staging_dir=self.staging, solution_root=self.solution)
        self.assertEqual(res.kind, gc.ResponseKind.AMBIGUOUS_FAIL_SAFE)

    def test_context_request_malformed_cases_are_ambiguous(self) -> None:
        bad_requests = [
            "# files needed for bad\nsrc/*.py\n",
            "# files needed for bad\nsrc/file?.py\n",
            "# files needed for bad\n../secret.py\n",
            "# files needed for bad\n/etc/passwd\n",
            "# files needed for bad\nC:/temp/a.py\n",
            "# files needed for bad\nC:10-20\n",
            "# files needed for bad\nsrc\\a.py\n",
            "# files needed for bad\nsrc/a.py\nincludi anche il log\n",
            "# files needed for empty\n",
            "---\nfilename: ../evil.md\n---\n# files needed for x\nsrc/a.py\n",
            "---\nfilename: notes.txt\n---\n# files needed for x\nsrc/a.py\n",
            "```markdown\n---\nfilename: ../evil.md\n---\n# files needed for x\nsrc/a.py\n```\n",
        ]
        for req in bad_requests:
            with self.subTest(req=req):
                res = gc.classify_response(
                    req,
                    staging_dir=self.staging,
                    solution_root=self.solution,
                )
                self.assertEqual(res.kind, gc.ResponseKind.AMBIGUOUS_FAIL_SAFE)

    # --- Falsi positivi domande ----------------------------------------------

    def test_question_mark_in_url_code_fence_inline_code_and_v3_payload_not_question(self) -> None:
        prose_with_url_and_code = (
            "Riferimento API: https://example.com/?key=abc&v=1 e `a ? b : c`.\n"
            "```python\n"
            "# why? debug check\n"
            "url = 'https://foo.test/?x=1'\n"
            "```\n"
            "Operazione terminata senza errori.\n"
        )
        res1 = gc.classify_response(
            prose_with_url_and_code,
            staging_dir=self.staging,
            solution_root=self.solution,
        )
        self.assertEqual(res1.kind, gc.ResponseKind.TEXT_ONLY_STOP)

        # V3 payload containing question marks, IT confirmation words and URLs
        payload = (
            "Confermi? https://example.com/?key=x\n"
            "# files needed for nested\n"
            "fake/path.py\n"
        )
        bundle = _make_v3_bundle([_make_v3_entry("docs/sample.md", payload)])
        res2 = gc.classify_response(
            bundle,
            staging_dir=self.staging,
            solution_root=self.solution,
        )
        self.assertEqual(res2.kind, gc.ResponseKind.ZIP_DELIVERY_MITM)


if __name__ == "__main__":
    unittest.main()
