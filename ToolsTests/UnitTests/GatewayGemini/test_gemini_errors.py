#!/usr/bin/env python3
# Copyright (c) 2026 Stefano Vesco (IK0VCK) - CatSW. All rights reserved.
# Licensed under the MIT License. See LICENSE file in the project root for full license information.
"""Test unitari offline per errori HTTP, retry e redazione del plugin Gemini."""
from __future__ import annotations

import email.message
import io
import json
import socket
import sys
import traceback
import unittest
import urllib.error
import urllib.request
from pathlib import Path
from typing import Any
from unittest import mock

REPO_ROOT = Path(__file__).resolve().parents[3]
ARTIFACTS_DIR = REPO_ROOT / ".turbo-ai" / "artifacts"
if str(ARTIFACTS_DIR) not in sys.path:
    sys.path.insert(0, str(ARTIFACTS_DIR))

from provider_api import (  # noqa: E402
    AuthError,
    FatalError,
    ProviderError,
    ProviderRequest,
    RateLimitError,
    TransientError,
)
from providers import gemini  # noqa: E402

_SENTINEL_KEY = "AIzaSy-unit-test-secret-key-88412"


def _make_config(**overrides: Any) -> dict[str, Any]:
    cfg: dict[str, Any] = {
        "provider": "gemini",
        "model": "gemini-helium",
        "free_tier_privacy_ack": True,
        "retry_max": 0,
    }
    cfg.update(overrides)
    return cfg


def _make_request() -> ProviderRequest:
    return ProviderRequest(
        model="gemini-helium",
        system_instruction="Sys",
        messages=[{"role": "user", "content": "Ciao"}],
        timeout_s=30,
    )


def _ok_response(text: str = "ok") -> bytes:
    return json.dumps(
        {
            "id": "inter-ok",
            "model": "gemini-helium",
            "status": "completed",
            "steps": [{"type": "model_output", "content": [{"type": "text", "text": text}]}],
        },
        ensure_ascii=False,
    ).encode("utf-8")


def _http_error(
    code: int,
    body: str = "",
    headers: dict[str, str] | None = None,
) -> urllib.error.HTTPError:
    msg = email.message.Message()
    if headers:
        for k, v in headers.items():
            msg[k] = v
    url = f"https://generativelanguage.googleapis.com/v1beta/interactions?key={_SENTINEL_KEY}"
    return urllib.error.HTTPError(
        url=url,
        code=code,
        msg=f"HTTP {code} {_SENTINEL_KEY}",
        hdrs=msg,
        fp=io.BytesIO(body.encode("utf-8")),
    )


def _scripted_transport(outcomes: list[bytes | Exception]):
    calls: list[int] = []
    iterator = iter(outcomes)

    def fake_transport(http_req: urllib.request.Request, timeout_s: int) -> bytes:
        calls.append(timeout_s)
        item = next(iterator)
        if isinstance(item, Exception):
            raise item
        return item

    return fake_transport, calls


class GeminiErrorMappingTests(unittest.TestCase):
    def test_invalid_retry_max_raises_fatal_error(self) -> None:
        for bad_value in (-1, True, False, "2", 1.5):
            with self.subTest(retry_max=bad_value):
                with self.assertRaises(FatalError):
                    gemini.create_provider(_make_config(retry_max=bad_value), _SENTINEL_KEY)

    def test_auth_errors_401_403_and_400_api_key_invalid(self) -> None:
        cases = [
            (401, f"Unauthorized key={_SENTINEL_KEY}"),
            (403, f"Forbidden x-goog-api-key: {_SENTINEL_KEY}"),
            (400, f'{{"error":{{"status":"INVALID_ARGUMENT","details":[{{"reason":"API_KEY_INVALID"}}],"k":"{_SENTINEL_KEY}"}}}}'),
            (400, "x" * 600 + " API_KEY_INVALID"),
        ]
        for code, body in cases:
            with self.subTest(code=code, body_len=len(body)):
                transport, calls = _scripted_transport([_http_error(code, body)])
                sleeps: list[float] = []
                provider = gemini.create_provider(
                    _make_config(retry_max=3), _SENTINEL_KEY, transport=transport, sleep=sleeps.append
                )
                with self.assertRaises(AuthError) as ctx:
                    provider.send(_make_request())
                self.assertEqual(len(calls), 1)
                self.assertEqual(sleeps, [])
                self.assertNotIn(_SENTINEL_KEY, str(ctx.exception))
                self.assertIn(str(code), str(ctx.exception))

    def test_429_maps_to_rate_limit_with_retry_after_parsing(self) -> None:
        cases = [
            ({"Retry-After": "7"}, 7),
            ({"retry-after": " 0 "}, 0),
            ({"Retry-After": "Wed, 21 Oct 2015 07:28:00 GMT"}, None),
            ({"Retry-After": "12.5"}, None),
            ({"Retry-After": "-3"}, None),
            ({"Retry-After": "²"}, None),
            (None, None),
        ]
        for headers, expected_retry_after in cases:
            with self.subTest(headers=headers):
                transport, calls = _scripted_transport(
                    [_http_error(429, f"quota exceeded {_SENTINEL_KEY}", headers=headers)]
                )
                provider = gemini.create_provider(
                    _make_config(retry_max=0), _SENTINEL_KEY, transport=transport
                )
                with self.assertRaises(RateLimitError) as ctx:
                    provider.send(_make_request())
                self.assertEqual(len(calls), 1)
                self.assertEqual(ctx.exception.retry_after_s, expected_retry_after)
                self.assertNotIn(_SENTINEL_KEY, str(ctx.exception))
                self.assertIn("[REDACTED]", str(ctx.exception))

    def test_transient_http_codes_408_and_5xx(self) -> None:
        for code in (408, 500, 502, 503, 504):
            with self.subTest(code=code):
                transport, calls = _scripted_transport(
                    [_http_error(code, f"server error {_SENTINEL_KEY}")]
                )
                provider = gemini.create_provider(
                    _make_config(retry_max=0), _SENTINEL_KEY, transport=transport
                )
                with self.assertRaises(TransientError) as ctx:
                    provider.send(_make_request())
                self.assertEqual(len(calls), 1)
                self.assertIn(str(code), str(ctx.exception))
                self.assertNotIn(_SENTINEL_KEY, str(ctx.exception))

    def test_network_exceptions_map_to_transient_error(self) -> None:
        cases = [
            TimeoutError(f"timed out {_SENTINEL_KEY}"),
            socket.timeout(f"socket timeout {_SENTINEL_KEY}"),
            urllib.error.URLError(f"dns fail {_SENTINEL_KEY}"),
            OSError(f"connection reset {_SENTINEL_KEY}"),
        ]
        for exc in cases:
            with self.subTest(exc_type=type(exc).__name__):
                transport, calls = _scripted_transport([exc])
                provider = gemini.create_provider(
                    _make_config(retry_max=0), _SENTINEL_KEY, transport=transport
                )
                with self.assertRaises(TransientError) as ctx:
                    provider.send(_make_request())
                self.assertEqual(len(calls), 1)
                self.assertNotIn(_SENTINEL_KEY, str(ctx.exception))
                self.assertIn("[REDACTED]", str(ctx.exception))

    def test_other_4xx_map_to_fatal_error_without_retry(self) -> None:
        for code in (400, 404, 405, 422):
            with self.subTest(code=code):
                transport, calls = _scripted_transport(
                    [_http_error(code, f"bad request {_SENTINEL_KEY}")]
                )
                sleeps: list[float] = []
                provider = gemini.create_provider(
                    _make_config(retry_max=3), _SENTINEL_KEY, transport=transport, sleep=sleeps.append
                )
                with self.assertRaises(FatalError) as ctx:
                    provider.send(_make_request())
                self.assertEqual(len(calls), 1)
                self.assertEqual(sleeps, [])
                self.assertIn(str(code), str(ctx.exception))
                self.assertNotIn(_SENTINEL_KEY, str(ctx.exception))


class GeminiRetryAndRedactionTests(unittest.TestCase):
    def test_retry_429_then_success_uses_retry_after(self) -> None:
        transport, calls = _scripted_transport(
            [
                _http_error(429, "rate limited", headers={"Retry-After": "4"}),
                _ok_response("riuscito"),
            ]
        )
        sleeps: list[float] = []
        provider = gemini.create_provider(
            _make_config(retry_max=2), _SENTINEL_KEY, transport=transport, sleep=sleeps.append
        )

        resp = provider.send(_make_request())
        self.assertEqual(resp.text, "riuscito")
        self.assertEqual(len(calls), 2)
        self.assertEqual(sleeps, [4])

    def test_retry_exhausted_raises_last_error(self) -> None:
        transport, calls = _scripted_transport(
            [
                _http_error(429, "limit 1"),
                _http_error(503, "down 2"),
                _http_error(429, f"limit 3 {_SENTINEL_KEY}", headers={"Retry-After": "5"}),
            ]
        )
        sleeps: list[float] = []
        provider = gemini.create_provider(
            _make_config(retry_max=2), _SENTINEL_KEY, transport=transport, sleep=sleeps.append
        )

        with self.assertRaises(RateLimitError) as ctx:
            provider.send(_make_request())
        self.assertEqual(len(calls), 3)
        self.assertEqual(sleeps, [1, 2])
        self.assertEqual(ctx.exception.retry_after_s, 5)
        self.assertNotIn(_SENTINEL_KEY, str(ctx.exception))

    def test_patch_time_sleep_works_when_sleep_not_injected(self) -> None:
        transport, calls = _scripted_transport(
            [
                _http_error(500, "boom"),
                _ok_response("dopo retry"),
            ]
        )
        provider = gemini.create_provider(
            _make_config(retry_max=1), _SENTINEL_KEY, transport=transport
        )
        with mock.patch("time.sleep") as sleep_mock:
            resp = provider.send(_make_request())
        self.assertEqual(resp.text, "dopo retry")
        self.assertEqual(len(calls), 2)
        sleep_mock.assert_called_once_with(1)

    def test_error_body_truncated_to_500_chars_and_redacted_at_boundary(self) -> None:
        long_body = "a" * 800
        transport, _ = _scripted_transport([_http_error(500, long_body)])
        provider = gemini.create_provider(
            _make_config(retry_max=0), _SENTINEL_KEY, transport=transport
        )
        with self.assertRaises(TransientError) as ctx:
            provider.send(_make_request())
        prefix = "Errore HTTP 500: "
        msg = str(ctx.exception)
        self.assertTrue(msg.startswith(prefix))
        self.assertEqual(len(msg) - len(prefix), 500)

        # Chiave che inizia prima del carattere 500 e termina oltre: nessun frammento residuo.
        boundary_body = "b" * 490 + _SENTINEL_KEY + "c" * 100
        transport2, _ = _scripted_transport([_http_error(502, boundary_body)])
        provider2 = gemini.create_provider(
            _make_config(retry_max=0), _SENTINEL_KEY, transport=transport2
        )
        with self.assertRaises(TransientError) as ctx2:
            provider2.send(_make_request())
        msg2 = str(ctx2.exception)
        self.assertNotIn(_SENTINEL_KEY, msg2)
        self.assertNotIn(_SENTINEL_KEY[:10], msg2)
        self.assertIn("[REDACTED]", msg2)
        self.assertEqual(len(msg2) - len("Errore HTTP 502: "), 500)

    def test_secret_absent_from_formatted_traceback_and_chained_context_suppressed(self) -> None:
        cases = [
            _http_error(401, f"bad key={_SENTINEL_KEY} Authorization: Bearer {_SENTINEL_KEY}"),
            _http_error(429, f"rate limit {_SENTINEL_KEY}"),
            _http_error(503, f"unavailable {_SENTINEL_KEY}"),
            urllib.error.URLError(f"net {_SENTINEL_KEY}"),
            OSError(f"os {_SENTINEL_KEY}"),
        ]
        for exc in cases:
            with self.subTest(exc=type(exc).__name__):
                transport, _ = _scripted_transport([exc])
                provider = gemini.create_provider(
                    _make_config(retry_max=0), _SENTINEL_KEY, transport=transport
                )
                tb = ""
                with self.assertRaises(ProviderError):
                    try:
                        provider.send(_make_request())
                    except ProviderError:
                        tb = traceback.format_exc()
                        raise
                self.assertNotIn(_SENTINEL_KEY, tb)
                self.assertNotIn("During handling of the above exception", tb)
                self.assertNotIn("The above exception was the direct cause", tb)


if __name__ == "__main__":
    unittest.main()
