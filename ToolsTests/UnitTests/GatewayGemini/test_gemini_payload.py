#!/usr/bin/env python3
# Copyright (c) 2026 Stefano Vesco (IK0VCK) - CatSW. All rights reserved.
# Licensed under the MIT License. See LICENSE file in the project root for full license information.
"""Test unitari offline per il plugin Gemini Interactions API (payload, round-trip, parsing)."""
from __future__ import annotations

import json
import sys
import unittest
import urllib.request
from pathlib import Path
from typing import Any

REPO_ROOT = Path(__file__).resolve().parents[3]
ARTIFACTS_DIR = REPO_ROOT / ".turbo-ai" / "artifacts"
if str(ARTIFACTS_DIR) not in sys.path:
    sys.path.insert(0, str(ARTIFACTS_DIR))

from provider_api import AuthError, FatalError, ProviderRequest  # noqa: E402
from providers import gemini  # noqa: E402

_SENTINEL_KEY = "unit-test-sentinel-token-99421"


def _make_config(**overrides: Any) -> dict[str, Any]:
    cfg: dict[str, Any] = {
        "provider": "gemini",
        "model": "gemini-helium",
        "free_tier_privacy_ack": True,
    }
    cfg.update(overrides)
    return cfg


def _make_transport(responses: list[bytes]):
    calls: list[tuple[urllib.request.Request, int]] = []
    iterator = iter(responses)

    def fake_transport(http_req: urllib.request.Request, timeout_s: int) -> bytes:
        calls.append((http_req, timeout_s))
        return next(iterator)

    return fake_transport, calls


def _header_map(http_req: urllib.request.Request) -> dict[str, str]:
    return {k.lower(): v for k, v in http_req.header_items()}


def _completed_payload(
    steps: list[dict[str, Any]],
    *,
    model: str = "gemini-helium",
    raw_id: str = "inter-001",
    usage: dict[str, Any] | None = None,
) -> bytes:
    body: dict[str, Any] = {
        "id": raw_id,
        "model": model,
        "status": "completed",
        "steps": steps,
    }
    if usage is not None:
        body["usage"] = usage
    return json.dumps(body, ensure_ascii=False).encode("utf-8")


class GeminiFactoryAndSecurityTests(unittest.TestCase):
    def test_requires_free_tier_privacy_ack_strict_true(self) -> None:
        for bad_value in (None, False, 1, "true", "yes"):
            with self.subTest(free_tier_privacy_ack=bad_value):
                cfg = _make_config()
                if bad_value is None:
                    cfg.pop("free_tier_privacy_ack")
                else:
                    cfg["free_tier_privacy_ack"] = bad_value
                with self.assertRaises(FatalError):
                    gemini.create_provider(cfg, _SENTINEL_KEY)

    def test_empty_api_key_raises_auth_error(self) -> None:
        for bad_key in ("", "   ", "\t\n"):
            with self.subTest(api_key=bad_key):
                with self.assertRaises(AuthError):
                    gemini.create_provider(_make_config(), bad_key)

    def test_invalid_thinking_level_type_raises_fatal_error(self) -> None:
        with self.assertRaises(FatalError):
            gemini.create_provider(_make_config(thinking_level=3), _SENTINEL_KEY)

    def test_invalid_config_type_raises_fatal_error(self) -> None:
        with self.assertRaises(FatalError):
            gemini.create_provider(["not-a-mapping"], _SENTINEL_KEY)  # type: ignore[arg-type]

    def test_key_not_in_url_body_or_repr(self) -> None:
        response_bytes = _completed_payload(
            [{"type": "model_output", "content": [{"type": "text", "text": "ok"}]}]
        )
        transport, calls = _make_transport([response_bytes])
        provider = gemini.create_provider(_make_config(), _SENTINEL_KEY, transport=transport)

        req = ProviderRequest(
            model="gemini-helium",
            system_instruction="Sys",
            messages=[{"role": "user", "content": "Ciao"}],
            timeout_s=45,
        )
        provider.send(req)

        self.assertEqual(len(calls), 1)
        http_req, timeout_s = calls[0]
        self.assertEqual(http_req.get_method(), "POST")
        self.assertEqual(
            http_req.full_url,
            "https://generativelanguage.googleapis.com/v1beta/interactions",
        )
        self.assertEqual(timeout_s, 45)

        headers = _header_map(http_req)
        self.assertEqual(headers.get("x-goog-api-key"), _SENTINEL_KEY)
        self.assertEqual(headers.get("content-type"), "application/json")

        raw_body = (http_req.data or b"").decode("utf-8")
        parsed_body = json.loads(raw_body)
        self.assertIs(parsed_body["store"], False)
        self.assertNotIn(_SENTINEL_KEY, http_req.full_url)
        self.assertNotIn(_SENTINEL_KEY, raw_body)
        self.assertNotIn(_SENTINEL_KEY, repr(provider))


class GeminiPayloadAndRoundTripTests(unittest.TestCase):
    def test_omits_empty_system_instruction_and_unconfigured_thinking_level(self) -> None:
        response_bytes = _completed_payload(
            [{"type": "model_output", "content": [{"type": "text", "text": "risposta"}]}]
        )
        transport, calls = _make_transport([response_bytes])
        provider = gemini.create_provider(_make_config(), _SENTINEL_KEY, transport=transport)

        provider.send(
            ProviderRequest(
                model="gemini-helium",
                system_instruction="",
                messages=[{"role": "user", "content": "Ping"}],
                timeout_s=120,
            )
        )

        body = json.loads((calls[0][0].data or b"").decode("utf-8"))
        self.assertEqual(body["model"], "gemini-helium")
        self.assertIs(body["store"], False)
        self.assertNotIn("system_instruction", body)
        self.assertNotIn("generation_config", body)
        self.assertEqual(
            body["input"],
            [{"type": "user_input", "content": [{"type": "text", "text": "Ping"}]}],
        )

    def test_includes_system_instruction_and_thinking_level(self) -> None:
        response_bytes = _completed_payload(
            [{"type": "model_output", "content": [{"type": "text", "text": "fatto"}]}]
        )
        transport, calls = _make_transport([response_bytes])
        provider = gemini.create_provider(
            _make_config(thinking_level="high"), _SENTINEL_KEY, transport=transport
        )

        provider.send(
            ProviderRequest(
                model="gemini-helium",
                system_instruction="Sii conciso.",
                messages=[{"role": "user", "content": "Spiega"}],
                timeout_s=300,
            )
        )

        body = json.loads((calls[0][0].data or b"").decode("utf-8"))
        self.assertEqual(body["system_instruction"], "Sii conciso.")
        self.assertEqual(body["generation_config"], {"thinking_level": "high"})
        self.assertIs(body["store"], False)

    def test_assistant_without_provider_steps_maps_to_model_output(self) -> None:
        response_bytes = _completed_payload(
            [{"type": "model_output", "content": [{"type": "text", "text": "turno 2"}]}]
        )
        transport, calls = _make_transport([response_bytes])
        provider = gemini.create_provider(_make_config(), _SENTINEL_KEY, transport=transport)

        provider.send(
            ProviderRequest(
                model="gemini-helium",
                system_instruction="",
                messages=[
                    {"role": "user", "content": "Uno"},
                    {"role": "assistant", "content": "Due"},
                    {"role": "user", "content": "Tre"},
                ],
                timeout_s=60,
            )
        )

        body = json.loads((calls[0][0].data or b"").decode("utf-8"))
        self.assertEqual(
            body["input"],
            [
                {"type": "user_input", "content": [{"type": "text", "text": "Uno"}]},
                {"type": "model_output", "content": [{"type": "text", "text": "Due"}]},
                {"type": "user_input", "content": [{"type": "text", "text": "Tre"}]},
            ],
        )

    def test_two_turn_provider_steps_round_trip_preserves_opaque_steps(self) -> None:
        turn1_steps = [
            {
                "type": "thought",
                "summary": [{"type": "text", "text": "ragionamento"}],
                "signature": "sig-opaque-abc123",
                "vendor_extra": {"nested": [1, 2, 3]},
            },
            {
                "type": "model_output",
                "content": [
                    {"type": "text", "text": "Prima parte. "},
                    {"type": "text", "text": "Seconda parte."},
                ],
                "metadata": {"slot": 7},
            },
        ]
        turn2_steps = [
            {
                "type": "model_output",
                "content": [{"type": "text", "text": "Risposta finale"}],
            }
        ]
        transport, calls = _make_transport(
            [
                _completed_payload(turn1_steps, raw_id="id-turn-1"),
                _completed_payload(turn2_steps, raw_id="id-turn-2"),
            ]
        )
        provider = gemini.create_provider(_make_config(), _SENTINEL_KEY, transport=transport)

        resp1 = provider.send(
            ProviderRequest(
                model="gemini-helium",
                system_instruction="Sys",
                messages=[{"role": "user", "content": "Domanda 1"}],
                timeout_s=90,
            )
        )
        self.assertEqual(resp1.text, "Prima parte. Seconda parte.")
        self.assertEqual(resp1.provider_steps, turn1_steps)
        self.assertEqual(resp1.raw_id, "id-turn-1")

        # Verifica isolamento difensivo da mutazioni locali del chiamante.
        steps_for_turn2 = resp1.provider_steps
        assert steps_for_turn2 is not None
        resp2 = provider.send(
            ProviderRequest(
                model="gemini-helium",
                system_instruction="Sys",
                messages=[
                    {"role": "user", "content": "Domanda 1"},
                    {
                        "role": "assistant",
                        "content": resp1.text,
                        "provider_steps": steps_for_turn2,
                    },
                    {"role": "user", "content": "Domanda 2"},
                ],
                timeout_s=90,
            )
        )
        # Mutare la lista dopo send non deve alterare quanto salvato in turn1_steps.
        steps_for_turn2[0]["signature"] = "mutated"

        body2 = json.loads((calls[1][0].data or b"").decode("utf-8"))
        self.assertEqual(
            body2["input"],
            [
                {"type": "user_input", "content": [{"type": "text", "text": "Domanda 1"}]},
                turn1_steps[0],
                turn1_steps[1],
                {"type": "user_input", "content": [{"type": "text", "text": "Domanda 2"}]},
            ],
        )
        self.assertEqual(resp2.text, "Risposta finale")
        self.assertEqual(resp2.raw_id, "id-turn-2")
        self.assertEqual(resp2.provider_steps, turn2_steps)

    def test_last_message_must_be_user(self) -> None:
        transport, calls = _make_transport([])
        provider = gemini.create_provider(_make_config(), _SENTINEL_KEY, transport=transport)

        with self.assertRaises(FatalError):
            provider.send(
                ProviderRequest(
                    model="gemini-helium",
                    system_instruction="",
                    messages=[
                        {"role": "user", "content": "Ciao"},
                        {"role": "assistant", "content": "Salve"},
                    ],
                    timeout_s=30,
                )
            )
        self.assertEqual(calls, [])

    def test_empty_messages_or_invalid_role_raises_fatal_error(self) -> None:
        transport, _ = _make_transport([])
        provider = gemini.create_provider(_make_config(), _SENTINEL_KEY, transport=transport)

        with self.assertRaises(FatalError):
            provider.send(
                ProviderRequest(
                    model="gemini-helium",
                    system_instruction="",
                    messages=[],
                    timeout_s=30,
                )
            )

        with self.assertRaises(FatalError):
            provider.send(
                ProviderRequest(
                    model="gemini-helium",
                    system_instruction="",
                    messages=[{"role": "system", "content": "non ammesso"}],
                    timeout_s=30,
                )
            )


class GeminiResponseParsingTests(unittest.TestCase):
    def test_parses_multiple_model_output_steps_and_full_usage(self) -> None:
        steps = [
            {"type": "thought", "content": [{"type": "text", "text": "NON INCLUDERE"}]},
            {
                "type": "model_output",
                "content": [
                    {"type": "text", "text": "Ciao "},
                    {"type": "image", "data": "ignored"},
                    {"type": "text", "text": "mondo"},
                ],
            },
            {
                "type": "model_output",
                "content": [{"type": "text", "text": "!"}],
            },
        ]
        response_bytes = _completed_payload(
            steps,
            model="gemini-helium-001",
            raw_id="resp-xyz",
            usage={
                "total_input_tokens": 11,
                "total_output_tokens": 22,
                "total_tokens": 33,
                "extra_field": 999,
            },
        )
        transport, _ = _make_transport([response_bytes])
        provider = gemini.create_provider(_make_config(), _SENTINEL_KEY, transport=transport)

        resp = provider.send(
            ProviderRequest(
                model="gemini-helium",
                system_instruction="",
                messages=[{"role": "user", "content": "Saluta"}],
                timeout_s=60,
            )
        )

        self.assertEqual(resp.text, "Ciao mondo!")
        self.assertEqual(resp.model, "gemini-helium-001")
        self.assertEqual(resp.finish_reason, "completed")
        self.assertEqual(resp.raw_id, "resp-xyz")
        self.assertEqual(
            resp.usage,
            {"input_tokens": 11, "output_tokens": 22, "total_tokens": 33},
        )
        self.assertEqual(resp.provider_steps, steps)

    def test_partial_and_absent_usage(self) -> None:
        partial_bytes = _completed_payload(
            [{"type": "model_output", "content": [{"type": "text", "text": "a"}]}],
            usage={"total_input_tokens": 5, "total_tokens": True},
        )
        absent_bytes = _completed_payload(
            [{"type": "model_output", "content": [{"type": "text", "text": "b"}]}],
            usage=None,
        )
        transport, _ = _make_transport([partial_bytes, absent_bytes])
        provider = gemini.create_provider(_make_config(), _SENTINEL_KEY, transport=transport)
        req = ProviderRequest(
            model="gemini-helium",
            system_instruction="",
            messages=[{"role": "user", "content": "x"}],
            timeout_s=30,
        )

        resp_partial = provider.send(req)
        self.assertEqual(resp_partial.usage, {"input_tokens": 5})

        resp_absent = provider.send(req)
        self.assertIsNone(resp_absent.usage)

    def test_non_completed_status_raises_redacted_fatal_error_with_status(self) -> None:
        bad_status = f"failed-{_SENTINEL_KEY}"
        raw = json.dumps({"status": bad_status, "steps": []}).encode("utf-8")
        transport, _ = _make_transport([raw])
        provider = gemini.create_provider(_make_config(), _SENTINEL_KEY, transport=transport)

        with self.assertRaises(FatalError) as ctx:
            provider.send(
                ProviderRequest(
                    model="gemini-helium",
                    system_instruction="",
                    messages=[{"role": "user", "content": "test"}],
                    timeout_s=30,
                )
            )
        msg = str(ctx.exception)
        self.assertIn("failed-", msg)
        self.assertIn("[REDACTED]", msg)
        self.assertNotIn(_SENTINEL_KEY, msg)

    def test_invalid_json_raises_redacted_fatal_error(self) -> None:
        raw = f"{{invalid {_SENTINEL_KEY}".encode("utf-8")
        transport, _ = _make_transport([raw])
        provider = gemini.create_provider(_make_config(), _SENTINEL_KEY, transport=transport)

        with self.assertRaises(FatalError) as ctx:
            provider.send(
                ProviderRequest(
                    model="gemini-helium",
                    system_instruction="",
                    messages=[{"role": "user", "content": "test"}],
                    timeout_s=30,
                )
            )
        self.assertNotIn(_SENTINEL_KEY, str(ctx.exception))

    def test_empty_model_output_text_raises_fatal_error_with_status(self) -> None:
        cases = [
            [{"type": "thought", "content": [{"type": "text", "text": "solo thought"}]}],
            [{"type": "model_output", "content": [{"type": "text", "text": ""}]}],
            [],
        ]
        transport, _ = _make_transport([_completed_payload(steps) for steps in cases])
        provider = gemini.create_provider(_make_config(), _SENTINEL_KEY, transport=transport)
        req = ProviderRequest(
            model="gemini-helium",
            system_instruction="",
            messages=[{"role": "user", "content": "test"}],
            timeout_s=30,
        )

        for steps in cases:
            with self.subTest(steps=steps):
                with self.assertRaises(FatalError) as ctx:
                    provider.send(req)
                self.assertIn("completed", str(ctx.exception))


if __name__ == "__main__":
    unittest.main()