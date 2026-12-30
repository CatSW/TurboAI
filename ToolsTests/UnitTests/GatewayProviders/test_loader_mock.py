#!/usr/bin/env python3
# Copyright (c) 2026 Stefano Vesco (IK0VCK) - CatSW. All rights reserved.
# Licensed under the MIT License. See LICENSE file in the project root for full license information.
# Version 1.0
"""Test unitari offline per provider_loader e providers/mock (canale G, TID 2.3)."""
from __future__ import annotations

import importlib.util
import json
import os
import subprocess
import sys
import tempfile
import traceback
import unittest
from pathlib import Path
from unittest import mock

_REPO_ROOT = Path(__file__).resolve().parents[3]
_ARTIFACTS_DIR = _REPO_ROOT / ".turbo-ai" / "artifacts"
if str(_ARTIFACTS_DIR) not in sys.path:
    sys.path.insert(0, str(_ARTIFACTS_DIR))

import gateway_config  # noqa: E402
import provider_loader  # noqa: E402
from provider_api import (  # noqa: E402
    AuthError,
    FatalError,
    ProviderRequest,
    ProviderResponse,
    RateLimitError,
    TransientError,
    call_with_retry,
)


def _make_request(label: str, model: str = "mock-model") -> ProviderRequest:
    return ProviderRequest(
        model=model,
        system_instruction="Sei un assistente di test.",
        messages=[{"role": "user", "content": label}],
        timeout_s=30,
        metadata={"step": label},
    )


def _load_mock_module_direct():
    mock_path = _ARTIFACTS_DIR / "providers" / "mock.py"
    spec = importlib.util.spec_from_file_location("tai_provider_mock_direct", mock_path)
    assert spec is not None and spec.loader is not None
    module = importlib.util.module_from_spec(spec)
    sys.modules["tai_provider_mock_direct"] = module
    spec.loader.exec_module(module)
    return module


def _make_sample_bundle_text() -> str:
    open_tag = "<<<" + 'FILE path="example.txt" bytes="4" sha256="' + ("a" * 64) + '">' + ">>"
    close_tag = "<<<" + "END FILE" + ">>>"
    return (
        "# CONTEXT BUNDLE\n"
        "# BundleFormatVersion: 3\n"
        f"{open_tag}\n"
        "ciao\n"
        f"{close_tag}\n"
    )


class TestMockProvider(unittest.TestCase):
    def tearDown(self) -> None:
        sys.modules.pop("tai_provider_mock", None)
        sys.modules.pop("tai_provider_mock_direct", None)

    def test_script_covers_text_context_request_zip_question_and_four_exceptions(self) -> None:
        text_resp = "Risposta di testo semplice."
        context_req_resp = "# files needed for 2.3\n.turbo-ai/artifacts/provider_api.py\n"
        zip_delivery_resp = _make_sample_bundle_text()
        question_resp = "Preferisci mantenere il timeout HTTP a 300s?"

        auth_err = AuthError("chiave invalida")
        rate_err = RateLimitError("quota temporanea", retry_after_s=7)
        transient_err = TransientError("timeout di rete")
        fatal_err = FatalError("richiesta malformata")

        script = [
            text_resp,
            context_req_resp,
            zip_delivery_resp,
            question_resp,
            auth_err,
            rate_err,
            transient_err,
            fatal_err,
        ]
        plugin = provider_loader.load_provider(
            {"provider": "mock", "model": "mock-model", "mock_script": script},
            environ={},
        )
        self.assertIn("tai_provider_mock", sys.modules)

        expected_texts = [text_resp, context_req_resp, zip_delivery_resp, question_resp]
        for idx, expected_text in enumerate(expected_texts):
            req = _make_request(f"msg-{idx}", model=f"mock-{idx}")
            resp = plugin.send(req)
            self.assertEqual(
                resp,
                ProviderResponse(
                    text=expected_text,
                    model=f"mock-{idx}",
                    finish_reason="completed",
                ),
            )

        for idx, (exc_cls, exc_instance) in enumerate(
            [
                (AuthError, auth_err),
                (RateLimitError, rate_err),
                (TransientError, transient_err),
                (FatalError, fatal_err),
            ]
        ):
            req = _make_request(f"err-{idx}")
            with self.assertRaises(exc_cls) as ctx:
                plugin.send(req)
            self.assertIs(ctx.exception, exc_instance)
            if isinstance(ctx.exception, RateLimitError):
                self.assertEqual(ctx.exception.retry_after_s, 7)

        exhausted_req = _make_request("exhausted")
        with self.assertRaisesRegex(FatalError, "esaurito"):
            plugin.send(exhausted_req)

        self.assertEqual(len(plugin.requests), 9)
        self.assertEqual(
            [r.metadata["step"] for r in plugin.requests],
            ["msg-0", "msg-1", "msg-2", "msg-3", "err-0", "err-1", "err-2", "err-3", "exhausted"],
        )

    def test_mock_does_not_call_get_api_key_even_if_env_present(self) -> None:
        with mock.patch.object(
            gateway_config,
            "get_api_key",
            side_effect=AssertionError("get_api_key non deve essere chiamato per mock"),
        ):
            plugin = provider_loader.load_provider(
                {
                    "provider": "mock",
                    "model": "mock-model",
                    "api_key_env": "MOCK_KEY",
                    "mock_script": ["ok"],
                },
                environ={"MOCK_KEY": "unused-value"},
            )
        resp = plugin.send(_make_request("hello"))
        self.assertEqual(resp.text, "ok")

    def test_missing_script_raises_fatal(self) -> None:
        with self.assertRaises(FatalError):
            provider_loader.load_provider({"provider": "mock", "model": "mock-model"})

        mock_mod = _load_mock_module_direct()
        with self.assertRaises(FatalError):
            mock_mod.create_provider({"provider": "mock"}, "")

    def test_empty_script_raises_fatal_on_send(self) -> None:
        plugin = provider_loader.load_provider(
            {"provider": "mock", "model": "mock-model", "mock_script": []}
        )
        with self.assertRaisesRegex(FatalError, "esaurito"):
            plugin.send(_make_request("first"))
        self.assertEqual(len(plugin.requests), 1)

    def test_invalid_script_types_and_entries_raise_fatal(self) -> None:
        mock_mod = _load_mock_module_direct()
        for bad_script in ("not-a-sequence", b"bytes", {"a": "b"}, 42, None):
            with self.subTest(bad_script=bad_script):
                with self.assertRaises(FatalError):
                    mock_mod.create_provider({"mock_script": bad_script}, "")

        plugin = mock_mod.create_provider({"mock_script": ["ok", 123]}, "")
        self.assertEqual(plugin.send(_make_request("one")).text, "ok")
        with self.assertRaises(FatalError):
            plugin.send(_make_request("two"))

    def test_external_script_list_mutation_does_not_affect_provider(self) -> None:
        script = ["primo", "secondo"]
        plugin = provider_loader.load_provider(
            {"provider": "mock", "model": "mock-model", "mock_script": script}
        )
        script.clear()
        self.assertEqual(plugin.send(_make_request("1")).text, "primo")
        self.assertEqual(plugin.send(_make_request("2")).text, "secondo")

    def test_mock_script_rejected_in_gateway_config_json(self) -> None:
        cfg = {
            "provider": "mock",
            "model": "mock-model",
            "api_key_env": "GEMINI_API_KEY",
            "max_auto_context_turns": 2,
            "max_consecutive_fix_attempts": 1,
            "retry_max": 1,
            "http_timeout_s": 30,
            "free_tier_privacy_ack": False,
            "mock_script": ["non-ammessa"],
        }
        with tempfile.TemporaryDirectory() as tmp:
            cfg_path = Path(tmp) / "gateway-config.json"
            cfg_path.write_text(json.dumps(cfg), encoding="utf-8")
            with self.assertRaisesRegex(FatalError, "mock_script"):
                gateway_config.load_gateway_config(cfg_path)

    def test_mock_integrates_with_call_with_retry(self) -> None:
        plugin = provider_loader.load_provider(
            {
                "provider": "mock",
                "model": "mock-model",
                "mock_script": [
                    TransientError("500"),
                    RateLimitError("429", retry_after_s=3),
                    "riuscito",
                ],
            }
        )
        sleeps: list[float] = []
        resp = call_with_retry(
            lambda: plugin.send(_make_request("retry-call")),
            retry_max=2,
            sleep=sleeps.append,
        )
        self.assertEqual(resp.text, "riuscito")
        self.assertEqual(sleeps, [1, 3])
        self.assertEqual(len(plugin.requests), 3)


class TestProviderLoader(unittest.TestCase):
    def _make_temp_providers_dir(self) -> Path:
        tmp = tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        return Path(tmp.name)

    def _register_cleanup_module(self, provider_name: str) -> str:
        mod_name = f"tai_provider_{provider_name}"
        self.addCleanup(lambda: sys.modules.pop(mod_name, None))
        return mod_name

    def test_rejects_invalid_provider_names(self) -> None:
        bad_configs = [
            {},
            {"provider": ""},
            {"provider": "../evil"},
            {"provider": "Mock"},
            {"provider": "foo/bar"},
            {"provider": "foo\\bar"},
            {"provider": "foo.py"},
            {"provider": "foo\n"},
            {"provider": "foo bar"},
            {"provider": 123},
            {"provider": None},
        ]
        for cfg in bad_configs:
            with self.subTest(cfg=cfg):
                with self.assertRaises(FatalError):
                    provider_loader.load_provider(cfg, environ={})

    def test_missing_module_raises_fatal(self) -> None:
        pdir = self._make_temp_providers_dir()
        with self.assertRaisesRegex(FatalError, "assente"):
            provider_loader.load_provider(
                {"provider": "non_existent", "api_key_env": "TEST_KEY"},
                environ={},
                providers_dir=pdir,
            )

    def test_missing_or_non_callable_factory_raises_fatal_and_cleans_sys_modules(self) -> None:
        pdir = self._make_temp_providers_dir()

        for name, code in [
            ("nofactory", "VALUE = 1\n"),
            ("badfactory", "create_provider = 42\n"),
        ]:
            with self.subTest(name=name):
                mod_name = self._register_cleanup_module(name)
                (pdir / f"{name}.py").write_text(code, encoding="utf-8")
                with self.assertRaisesRegex(FatalError, "create_provider"):
                    provider_loader.load_provider(
                        {"provider": name, "api_key_env": "TEST_KEY"},
                        environ={"TEST_KEY": "secret-val"},
                        providers_dir=pdir,
                    )
                self.assertNotIn(mod_name, sys.modules)

    def test_import_error_is_redacted_and_cleans_sys_modules(self) -> None:
        pdir = self._make_temp_providers_dir()
        mod_name = self._register_cleanup_module("broken_import")
        secret = "SUPER_SECRET_API_KEY_98765"
        bearer = "BEARER_TOK_ABCDE"
        qkey = "QUERY_KEY_XYZ"
        (pdir / "broken_import.py").write_text(
            f'raise RuntimeError("boom {secret} Bearer {bearer} https://example.test/api?key={qkey}")\n',
            encoding="utf-8",
        )
        with self.assertRaises(FatalError) as ctx:
            provider_loader.load_provider(
                {"provider": "broken_import", "api_key_env": "TEST_KEY"},
                environ={"TEST_KEY": secret},
                providers_dir=pdir,
            )
        msg = str(ctx.exception)
        tb = "".join(traceback.format_exception(type(ctx.exception), ctx.exception, ctx.exception.__traceback__))
        self.assertIn("[REDACTED]", msg)
        for leaked in (secret, bearer, qkey):
            self.assertNotIn(leaked, msg)
            self.assertNotIn(leaked, tb)
        self.assertIsNone(ctx.exception.__cause__)
        self.assertNotIn(mod_name, sys.modules)

    def test_registers_module_before_exec_and_passes_api_key(self) -> None:
        pdir = self._make_temp_providers_dir()
        mod_name = self._register_cleanup_module("echo_ok")
        (pdir / "echo_ok.py").write_text(
            """from __future__ import annotations
import sys
from dataclasses import dataclass
from provider_api import ProviderResponse

assert "tai_provider_echo_ok" in sys.modules

@dataclass
class _EchoPlugin:
    api_key: str
    def send(self, request):
        return ProviderResponse(text=f"seen:{bool(self.api_key)}", model=request.model)

def create_provider(config, api_key):
    return _EchoPlugin(api_key=api_key)
""",
            encoding="utf-8",
        )
        plugin = provider_loader.load_provider(
            {"provider": "echo_ok", "api_key_env": "TEST_ECHO_KEY"},
            environ={"TEST_ECHO_KEY": "fake-token-for-test"},
            providers_dir=pdir,
        )
        self.assertIn(mod_name, sys.modules)
        self.assertEqual(plugin.api_key, "fake-token-for-test")
        self.assertEqual(plugin.send(_make_request("ping")).text, "seen:True")

    def test_mock_in_custom_providers_dir_receives_empty_api_key(self) -> None:
        pdir = self._make_temp_providers_dir()
        self._register_cleanup_module("mock")
        (pdir / "mock.py").write_text(
            """class _Stub:
    def __init__(self, key):
        self.key = key
    def send(self, request):
        return request

def create_provider(config, api_key):
    return _Stub(api_key)
""",
            encoding="utf-8",
        )
        plugin = provider_loader.load_provider(
            {"provider": "mock", "api_key_env": "MOCK_KEY"},
            environ={"MOCK_KEY": "never-forwarded"},
            providers_dir=pdir,
        )
        self.assertEqual(plugin.key, "")

    def test_non_mock_missing_api_key_raises_auth_error(self) -> None:
        pdir = self._make_temp_providers_dir()
        self._register_cleanup_module("needskey")
        (pdir / "needskey.py").write_text(
            "def create_provider(config, api_key):\n"
            "    raise AssertionError('non deve essere chiamato')\n",
            encoding="utf-8",
        )
        with self.assertRaisesRegex(AuthError, "TEST_GW_KEY"):
            provider_loader.load_provider(
                {"provider": "needskey", "api_key_env": "TEST_GW_KEY"},
                environ={},
                providers_dir=pdir,
            )

    def test_factory_errors_are_redacted_and_preserve_provider_error_types(self) -> None:
        pdir = self._make_temp_providers_dir()
        secret = "FACTORY_SECRET_424242"

        cases = [
            ("fac_runtime", f'raise RuntimeError("init {secret}")', FatalError, None),
            ("fac_auth", f'raise AuthError("auth {secret}")', AuthError, None),
            ("fac_rate", f'raise RateLimitError("rate {secret}", retry_after_s=12)', RateLimitError, 12),
        ]
        for name, raise_stmt, expected_exc, expected_retry in cases:
            with self.subTest(name=name):
                self._register_cleanup_module(name)
                (pdir / f"{name}.py").write_text(
                    "from provider_api import AuthError, RateLimitError\n"
                    "def create_provider(config, api_key):\n"
                    f"    {raise_stmt}\n",
                    encoding="utf-8",
                )
                with self.assertRaises(expected_exc) as ctx:
                    provider_loader.load_provider(
                        {"provider": name, "api_key_env": "TEST_KEY"},
                        environ={"TEST_KEY": secret},
                        providers_dir=pdir,
                    )
                self.assertIn("[REDACTED]", str(ctx.exception))
                self.assertNotIn(secret, str(ctx.exception))
                self.assertIsNone(ctx.exception.__cause__)
                if expected_retry is not None:
                    self.assertEqual(ctx.exception.retry_after_s, expected_retry)

    def test_plugin_without_send_raises_fatal(self) -> None:
        pdir = self._make_temp_providers_dir()
        self._register_cleanup_module("nosend")
        (pdir / "nosend.py").write_text(
            "def create_provider(config, api_key):\n"
            "    return object()\n",
            encoding="utf-8",
        )
        with self.assertRaisesRegex(FatalError, "send"):
            provider_loader.load_provider(
                {"provider": "nosend", "api_key_env": "TEST_KEY"},
                environ={"TEST_KEY": "k"},
                providers_dir=pdir,
            )

    def test_no_circular_imports_in_fresh_interpreters(self) -> None:
        env = os.environ.copy()
        env["PYTHONUTF8"] = "1"
        env["PYTHONIOENCODING"] = "utf-8"

        snippets = [
            "import sys; sys.path.insert(0, %r); import provider_api, gateway_config, provider_loader; p = provider_loader.load_provider({'provider': 'mock', 'model': 'm', 'mock_script': ['ok']}); assert p.send(provider_api.ProviderRequest('m', '', [{'role': 'user', 'content': 'hi'}], 5)).text == 'ok'" % str(_ARTIFACTS_DIR),
            "import sys, importlib.util; from pathlib import Path; art = Path(%r); sys.path.insert(0, str(art)); spec = importlib.util.spec_from_file_location('tai_m', art / 'providers' / 'mock.py'); m = importlib.util.module_from_spec(spec); sys.modules['tai_m'] = m; spec.loader.exec_module(m); import provider_loader; assert callable(provider_loader.load_provider)" % str(_ARTIFACTS_DIR),
        ]
        for snippet in snippets:
            with self.subTest(snippet=snippet[:60]):
                proc = subprocess.run(
                    [sys.executable, "-c", snippet],
                    env=env,
                    capture_output=True,
                    text=True,
                    encoding="utf-8",
                    check=False,
                )
                self.assertEqual(proc.returncode, 0, msg=f"stderr={proc.stderr}\nstdout={proc.stdout}")


if __name__ == "__main__":
    unittest.main()