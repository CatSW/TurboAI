#!/usr/bin/env python3
# Copyright (c) 2026 Stefano Vesco (IK0VCK) - CatSW. All rights reserved.
# Licensed under the MIT License. See LICENSE file in the project root for full license information.
# Version 1.0
"""Unit test offline per .turbo-ai/artifacts/gateway_config.py e .turbo-ai/gateway-config.json."""
from __future__ import annotations

import json
import os
import sys
import tempfile
import unittest
from pathlib import Path
from unittest import mock

ROOT_DIR = Path(__file__).resolve().parents[3]
ARTIFACTS_DIR = ROOT_DIR / ".turbo-ai" / "artifacts"
if str(ARTIFACTS_DIR) not in sys.path:
    sys.path.insert(0, str(ARTIFACTS_DIR))

import gateway_config  # noqa: E402
import provider_api  # noqa: E402


def _valid_payload(**overrides: object) -> dict[str, object]:
    payload: dict[str, object] = {
        "provider": "gemini",
        "model": "gemini-helium",
        "thinking_level": "high",
        "api_key_env": "GEMINI_API_KEY",
        "max_auto_context_turns": 4,
        "max_consecutive_fix_attempts": 2,
        "http_timeout_s": 300,
        "retry_max": 3,
        "free_tier_privacy_ack": False,
    }
    payload.update(overrides)
    return payload


class GatewayConfigTests(unittest.TestCase):
    def _write_json(self, tmpdir: str, payload: object, encoding: str = "utf-8") -> Path:
        cfg_path = Path(tmpdir) / "gateway-config.json"
        cfg_path.write_text(json.dumps(payload), encoding=encoding)
        return cfg_path

    def _write_raw(self, tmpdir: str, text: str, encoding: str = "utf-8") -> Path:
        cfg_path = Path(tmpdir) / "gateway-config.json"
        cfg_path.write_text(text, encoding=encoding)
        return cfg_path

    def test_versioned_config_loads_and_has_expected_non_secret_fields(self) -> None:
        cfg = gateway_config.load_gateway_config()
        self.assertEqual(
            cfg,
            {
                "provider": "gemini",
                "model": "gemini-helium",
                "thinking_level": "high",
                "api_key_env": "GEMINI_API_KEY",
                "max_auto_context_turns": 4,
                "max_consecutive_fix_attempts": 2,
                "http_timeout_s": 300,
                "retry_max": 3,
                "free_tier_privacy_ack": False,
                "script_timeout_s": 600,
            },
        )
        for forbidden in ("api_key", "token", "secret", "password", "authorization"):
            self.assertNotIn(forbidden, cfg)

    def test_error_classes_inherit_from_provider_error(self) -> None:
        self.assertTrue(issubclass(provider_api.AuthError, provider_api.ProviderError))
        self.assertTrue(issubclass(provider_api.FatalError, provider_api.ProviderError))

    def test_load_utf8_bom_and_optional_thinking_level_omitted(self) -> None:
        payload = _valid_payload()
        del payload["thinking_level"]
        with tempfile.TemporaryDirectory() as tmpdir:
            cfg_path = self._write_json(tmpdir, payload, encoding="utf-8-sig")
            cfg = gateway_config.load_gateway_config(cfg_path)
        self.assertNotIn("thinking_level", cfg)
        self.assertEqual(cfg["provider"], "gemini")

    def test_load_accepts_zero_for_non_negative_ints_and_one_for_timeout(self) -> None:
        payload = _valid_payload(
            max_auto_context_turns=0,
            max_consecutive_fix_attempts=0,
            retry_max=0,
            http_timeout_s=1,
            free_tier_privacy_ack=True,
            provider="mock_prov-1",
            api_key_env="_ALT_KEY_2",
            thinking_level="low",
        )
        with tempfile.TemporaryDirectory() as tmpdir:
            cfg_path = self._write_json(tmpdir, payload)
            cfg = gateway_config.load_gateway_config(cfg_path)
        self.assertEqual(cfg["max_auto_context_turns"], 0)
        self.assertEqual(cfg["max_consecutive_fix_attempts"], 0)
        self.assertEqual(cfg["retry_max"], 0)
        self.assertEqual(cfg["http_timeout_s"], 1)
        self.assertTrue(cfg["free_tier_privacy_ack"])

    def test_missing_file_directory_invalid_json_and_non_object_raise_fatal(self) -> None:
        sentinel = "DO_NOT_LEAK_JSON_999"
        with tempfile.TemporaryDirectory() as tmpdir:
            with self.assertRaises(provider_api.FatalError):
                gateway_config.load_gateway_config(Path(tmpdir) / "missing.json")

            with self.assertRaises(provider_api.FatalError):
                gateway_config.load_gateway_config(Path(tmpdir))

            bad_json = self._write_raw(tmpdir, "{broken: " + sentinel)
            with self.assertRaises(provider_api.FatalError) as ctx_json:
                gateway_config.load_gateway_config(bad_json)
            self.assertNotIn(sentinel, str(ctx_json.exception))

            bad_utf8 = Path(tmpdir) / "bad-utf8.json"
            bad_utf8.write_bytes(b"\xff\xfe\x00")
            with self.assertRaises(provider_api.FatalError):
                gateway_config.load_gateway_config(bad_utf8)

            for raw in (f'["{sentinel}"]', f'"{sentinel}"', "123", "null", "true"):
                p = self._write_raw(tmpdir, raw)
                with self.assertRaises(provider_api.FatalError) as ctx:
                    gateway_config.load_gateway_config(p)
                self.assertNotIn(sentinel, str(ctx.exception))

            dup = self._write_raw(
                tmpdir,
                json.dumps(_valid_payload()).replace(
                    '"provider": "gemini",',
                    f'"provider": "gemini", "provider": "{sentinel}",',
                ),
            )
            with self.assertRaises(provider_api.FatalError) as ctx_dup:
                gateway_config.load_gateway_config(dup)
            self.assertNotIn(sentinel, str(ctx_dup.exception))

            nan_path = self._write_raw(
                tmpdir,
                json.dumps(_valid_payload()).replace('"http_timeout_s": 300', '"http_timeout_s": NaN'),
            )
            with self.assertRaises(provider_api.FatalError):
                gateway_config.load_gateway_config(nan_path)

    def test_invalid_path_type_raises_fatal(self) -> None:
        with self.assertRaises(provider_api.FatalError):
            gateway_config.load_gateway_config(123)  # type: ignore[arg-type]

    def test_missing_required_keys_raise_fatal(self) -> None:
        required = (
            "provider",
            "model",
            "api_key_env",
            "max_auto_context_turns",
            "max_consecutive_fix_attempts",
            "retry_max",
            "http_timeout_s",
            "free_tier_privacy_ack",
        )
        with tempfile.TemporaryDirectory() as tmpdir:
            for key in required:
                payload = _valid_payload()
                del payload[key]
                cfg_path = self._write_json(tmpdir, payload)
                with self.subTest(missing=key):
                    with self.assertRaises(provider_api.FatalError):
                        gateway_config.load_gateway_config(cfg_path)

    def test_unknown_and_secret_keys_raise_fatal_without_leaking_values(self) -> None:
        secret_value = "TOP_SECRET_VALUE_ABC123"
        forbidden_keys = ("api_key", "token", "secret", "password", "authorization", "API_KEY", "extra")
        with tempfile.TemporaryDirectory() as tmpdir:
            for key in forbidden_keys:
                payload = _valid_payload(**{key: secret_value})
                cfg_path = self._write_json(tmpdir, payload)
                with self.subTest(key=key):
                    with self.assertRaises(provider_api.FatalError) as ctx:
                        gateway_config.load_gateway_config(cfg_path)
                    self.assertNotIn(secret_value, str(ctx.exception))

    def test_invalid_string_fields_raise_fatal_without_leaking_values(self) -> None:
        cases = [
            ("provider", ""),
            ("provider", "Gemini"),
            ("provider", "gem ini"),
            ("provider", "gem.ini"),
            ("provider", "gemini\n"),
            ("provider", 42),
            ("model", ""),
            ("model", "   "),
            ("model", 42),
            ("api_key_env", "AIzaSyPastedSecretKey9876"),
            ("api_key_env", "gemini_api_key"),
            ("api_key_env", "1KEY"),
            ("api_key_env", "MY-KEY"),
            ("api_key_env", "GEMINI_API_KEY\n"),
            ("api_key_env", 42),
            ("thinking_level", ""),
            ("thinking_level", "HIGH"),
            ("thinking_level", "high-1"),
            ("thinking_level", "high\n"),
            ("thinking_level", None),
            ("thinking_level", 1),
        ]
        with tempfile.TemporaryDirectory() as tmpdir:
            for field, bad_value in cases:
                payload = _valid_payload(**{field: bad_value})
                cfg_path = self._write_json(tmpdir, payload)
                with self.subTest(field=field, bad_value=bad_value):
                    with self.assertRaises(provider_api.FatalError) as ctx:
                        gateway_config.load_gateway_config(cfg_path)
                    if isinstance(bad_value, str) and bad_value.strip():
                        self.assertNotIn(bad_value, str(ctx.exception))
                        self.assertNotIn(bad_value.strip(), str(ctx.exception))

    def test_invalid_numeric_and_bool_fields_reject_bool_as_int(self) -> None:
        non_neg_fields = ("max_auto_context_turns", "max_consecutive_fix_attempts", "retry_max")
        with tempfile.TemporaryDirectory() as tmpdir:
            for field in non_neg_fields:
                for bad_value in (-1, True, False, 1.5, "4", None):
                    cfg_path = self._write_json(tmpdir, _valid_payload(**{field: bad_value}))
                    with self.subTest(field=field, bad_value=bad_value):
                        with self.assertRaises(provider_api.FatalError) as ctx:
                            gateway_config.load_gateway_config(cfg_path)
                        if isinstance(bad_value, str):
                            self.assertNotIn(bad_value, str(ctx.exception))

            for bad_timeout in (0, -5, True, False, 3.0, "300", None):
                cfg_path = self._write_json(tmpdir, _valid_payload(http_timeout_s=bad_timeout))
                with self.subTest(field="http_timeout_s", bad_value=bad_timeout):
                    with self.assertRaises(provider_api.FatalError) as ctx:
                        gateway_config.load_gateway_config(cfg_path)
                    if isinstance(bad_timeout, str):
                        self.assertNotIn(bad_timeout, str(ctx.exception))

            for bad_bool in (0, 1, "true", "false", None, "SECRET_BOOL"):
                cfg_path = self._write_json(tmpdir, _valid_payload(free_tier_privacy_ack=bad_bool))
                with self.subTest(field="free_tier_privacy_ack", bad_value=bad_bool):
                    with self.assertRaises(provider_api.FatalError) as ctx:
                        gateway_config.load_gateway_config(cfg_path)
                    if isinstance(bad_bool, str):
                        self.assertNotIn(bad_bool, str(ctx.exception))

    def test_get_api_key_reads_explicit_and_os_environ(self) -> None:
        cfg = _valid_payload()
        self.assertEqual(
            gateway_config.get_api_key(cfg, {"GEMINI_API_KEY": "dummy-test-key"}),
            "dummy-test-key",
        )
        with mock.patch.dict(os.environ, {"GEMINI_API_KEY": "dummy-env-key"}, clear=False):
            self.assertEqual(gateway_config.get_api_key(cfg), "dummy-env-key")

    def test_get_api_key_missing_or_empty_raises_auth_error_with_only_var_name(self) -> None:
        cfg = _valid_payload(api_key_env="TEST_API_KEY")
        for env in ({}, {"TEST_API_KEY": ""}, {"TEST_API_KEY": "   \n\t  "}):
            with self.subTest(env=env):
                with self.assertRaises(provider_api.AuthError) as ctx:
                    gateway_config.get_api_key(cfg, env)
                msg = str(ctx.exception)
                self.assertIn("TEST_API_KEY", msg)

    def test_get_api_key_invalid_config_raises_fatal_without_leaking_value(self) -> None:
        pasted = "AIzaSySecretPastedDirectly"
        with self.assertRaises(provider_api.FatalError) as ctx:
            gateway_config.get_api_key({"api_key_env": pasted}, {pasted: "val"})
        self.assertNotIn(pasted, str(ctx.exception))

        with self.assertRaises(provider_api.FatalError):
            gateway_config.get_api_key({}, {})

        with self.assertRaises(provider_api.FatalError):
            gateway_config.get_api_key("not-a-dict", {})  # type: ignore[arg-type]

        with self.assertRaises(provider_api.FatalError):
            gateway_config.get_api_key(_valid_payload(), "not-a-dict")  # type: ignore[arg-type]

    def test_script_timeout_s_default_and_explicit_valid_values(self) -> None:
        self.assertEqual(gateway_config.DEFAULT_SCRIPT_TIMEOUT_S, 600)
        with tempfile.TemporaryDirectory() as tmpdir:
            cfg_default = gateway_config.load_gateway_config(
                self._write_json(tmpdir, _valid_payload())
            )
            self.assertEqual(cfg_default["script_timeout_s"], 600)

            for valid in (1, 30, 600, 1800):
                cfg_explicit = gateway_config.load_gateway_config(
                    self._write_json(tmpdir, _valid_payload(script_timeout_s=valid))
                )
                with self.subTest(script_timeout_s=valid):
                    self.assertEqual(cfg_explicit["script_timeout_s"], valid)

    def test_script_timeout_s_invalid_values_rejected_without_leaking(self) -> None:
        with tempfile.TemporaryDirectory() as tmpdir:
            for bad_value in (0, -1, -600, True, False, 1.5, "600", "SECRET_TIMEOUT", None):
                cfg_path = self._write_json(tmpdir, _valid_payload(script_timeout_s=bad_value))
                with self.subTest(script_timeout_s=bad_value):
                    with self.assertRaises(provider_api.FatalError) as ctx:
                        gateway_config.load_gateway_config(cfg_path)
                    if isinstance(bad_value, str):
                        self.assertNotIn(bad_value, str(ctx.exception))


if __name__ == "__main__":
    unittest.main()