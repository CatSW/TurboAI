# Copyright (c) 2026 Stefano Vesco (IK0VCK) - CatSW. All rights reserved.
# Licensed under the MIT License. See LICENSE file in the project root for full license information.
"""Unit test per provider_api: dataclass, eccezioni, redazione segreti e retry."""
import ast
import sys
import unittest
from pathlib import Path

ARTIFACTS = Path(__file__).resolve().parents[3] / ".turbo-ai" / "artifacts"
if str(ARTIFACTS) not in sys.path:
    sys.path.insert(0, str(ARTIFACTS))

import provider_api


class ProviderTypesTests(unittest.TestCase):
    def test_request_defaults_and_provider_steps(self):
        steps = [{"type": "thought", "signature": "sig-abc"}]
        msgs = [
            {"role": "user", "content": "ciao"},
            {"role": "assistant", "content": "risposta", "provider_steps": steps},
        ]
        r1 = provider_api.ProviderRequest(
            model="gemini-helium",
            system_instruction="sys",
            messages=msgs,
            timeout_s=300,
        )
        r2 = provider_api.ProviderRequest(
            model="gemini-helium",
            system_instruction="sys",
            messages=[],
            timeout_s=60,
        )
        self.assertEqual(r1.metadata, {})
        self.assertIsNot(r1.metadata, r2.metadata)
        r1.metadata["turn"] = 1
        self.assertEqual(r2.metadata, {})
        self.assertEqual(r1.messages[1]["provider_steps"], steps)

    def test_response_defaults_and_provider_steps(self):
        r = provider_api.ProviderResponse(text="ok", model="gemini-helium")
        self.assertIsNone(r.finish_reason)
        self.assertIsNone(r.usage)
        self.assertIsNone(r.raw_id)
        self.assertIsNone(r.provider_steps)

        steps = [{"type": "thought", "signature": "sig-123"}]
        r2 = provider_api.ProviderResponse(
            text="ok",
            model="gemini-helium",
            finish_reason="STOP",
            usage={"input_tokens": 10, "output_tokens": 5, "total_tokens": 15},
            raw_id="id-1",
            provider_steps=steps,
        )
        self.assertEqual(r2.provider_steps, steps)
        self.assertEqual(r2.raw_id, "id-1")


class ExceptionHierarchyTests(unittest.TestCase):
    def test_subclasses_inherit_from_provider_error(self):
        self.assertTrue(issubclass(provider_api.ProviderError, Exception))
        for cls in (
            provider_api.AuthError,
            provider_api.RateLimitError,
            provider_api.TransientError,
            provider_api.FatalError,
        ):
            self.assertTrue(issubclass(cls, provider_api.ProviderError))

    def test_rate_limit_error_retry_after(self):
        e_default = provider_api.RateLimitError("limit")
        self.assertEqual(str(e_default), "limit")
        self.assertIsNone(e_default.retry_after_s)

        e_val = provider_api.RateLimitError("limit", retry_after_s=12)
        self.assertEqual(e_val.retry_after_s, 12)

        e_zero = provider_api.RateLimitError("limit", retry_after_s=0)
        self.assertEqual(e_zero.retry_after_s, 0)


class RedactTests(unittest.TestCase):
    def test_explicit_secrets_and_empty_ignored(self):
        out = provider_api.redact(
            "fail key=abcdef and abc and a+b*c?",
            secrets=["", None, "abc", "abcdef", "a+b*c?"],
        )
        self.assertEqual(out, "fail key=[REDACTED] and [REDACTED] and [REDACTED]")

    def test_x_goog_api_key_variants(self):
        cases = [
            ("x-goog-api-key: AIzaSy12345", "x-goog-api-key: [REDACTED]"),
            ("X-Goog-Api-Key: AIzaSy12345", "X-Goog-Api-Key: [REDACTED]"),
            ("x-goog-api-key=AIzaSy12345", "x-goog-api-key=[REDACTED]"),
            ('{"x-goog-api-key": "AIzaSy12345"}', '{"x-goog-api-key": "[REDACTED]"}'),
            ("{'x-goog-api-key': 'AIzaSy12345', 'a': 'b'}", "{'x-goog-api-key': '[REDACTED]', 'a': 'b'}"),
        ]
        for raw, expected in cases:
            with self.subTest(raw=raw):
                out = provider_api.redact(raw)
                self.assertEqual(out, expected)
                self.assertEqual(provider_api.redact(out), out)

    def test_partial_secret_in_header_fully_redacted(self):
        cases = [
            ("x-goog-api-key: MY_KEY_SUFFIX", "x-goog-api-key: [REDACTED]"),
            ("Authorization: Bearer MY_KEY_SUFFIX", "Authorization: [REDACTED]"),
            ("Bearer MY_KEY_SUFFIX", "Bearer [REDACTED]"),
            ("https://example.com/api?key=MY_KEY_SUFFIX&alt=json", "https://example.com/api?key=[REDACTED]&alt=json"),
        ]
        for raw, expected in cases:
            with self.subTest(raw=raw):
                out = provider_api.redact(raw, secrets=["MY_KEY"])
                self.assertEqual(out, expected)
                self.assertNotIn("SUFFIX", out)
                self.assertEqual(provider_api.redact(out), out)

    def test_authorization_and_bearer_variants(self):
        cases = [
            ("Authorization: Bearer eyJhbGciOi.abc.def", "Authorization: [REDACTED]"),
            ("authorization: Basic dXNlcjpwYXNz", "authorization: [REDACTED]"),
            ("Authorization: rawtoken123", "Authorization: [REDACTED]"),
            ('{"Authorization": "Bearer secret-jwt"}', '{"Authorization": "[REDACTED]"}'),
            ("{'authorization': 'raw-secret', 'ok': '1'}", "{'authorization': '[REDACTED]', 'ok': '1'}"),
            ("header had (Bearer standalone-tok123)", "header had (Bearer [REDACTED])"),
            ("Authorization: Bearer tok123 status=401", "Authorization: [REDACTED] status=401"),
            ('Authorization: "Bearer tok123"', 'Authorization: "[REDACTED]"'),
        ]
        for raw, expected in cases:
            with self.subTest(raw=raw):
                out = provider_api.redact(raw)
                self.assertEqual(out, expected)
                self.assertEqual(provider_api.redact(out), out)

    def test_query_key_variants(self):
        cases = [
            (
                "https://generativelanguage.googleapis.com/v1beta/interactions?key=AIza999",
                "https://generativelanguage.googleapis.com/v1beta/interactions?key=[REDACTED]",
            ),
            (
                "https://example.com/api?alt=json&key=AIza999&foo=bar#frag",
                "https://example.com/api?alt=json&key=[REDACTED]&foo=bar#frag",
            ),
            (
                "https://example.com/api?key=AIza999&alt=sse",
                "https://example.com/api?key=[REDACTED]&alt=sse",
            ),
            (
                "(https://example.com/api?key=AIza999)",
                "(https://example.com/api?key=[REDACTED])",
            ),
            (
                "https://example.com/api?key=&alt=sse",
                "https://example.com/api?key=&alt=sse",
            ),
        ]
        for raw, expected in cases:
            with self.subTest(raw=raw):
                out = provider_api.redact(raw)
                self.assertEqual(out, expected)
                self.assertEqual(provider_api.redact(out), out)

    def test_clean_text_unchanged(self):
        text = "HTTP 500 Internal Server Error; monkey=banana; key=not-query"
        self.assertEqual(provider_api.redact(text), text)



class RedactSeparationTests(unittest.TestCase):
    def test_redact_secrets_preserves_csharp_auth_and_bearer_prose(self):
        secret = "TAI_TEST_API_KEY_12345"
        text = (
            'client.DefaultRequestHeaders.Authorization = new AuthenticationHeaderValue("Bearer", token);\n'
            f"Nota: Bearer token standard; chiave={secret}; "
            "x-goog-api-key: demo; ?key=queryval&alt=json"
        )
        out = provider_api.redact_secrets(text, secrets=["", None, secret])
        self.assertIn(
            'client.DefaultRequestHeaders.Authorization = new AuthenticationHeaderValue("Bearer", token);',
            out,
        )
        self.assertIn("Bearer token standard", out)
        self.assertIn("x-goog-api-key: demo", out)
        self.assertIn("?key=queryval&alt=json", out)
        self.assertIn("chiave=[REDACTED]", out)
        self.assertNotIn(secret, out)

    def test_redact_secrets_longest_match_and_literal_metachars(self):
        out = provider_api.redact_secrets(
            "fail key=abcdef and abc and a+b*c?",
            secrets=["", None, "abc", "abcdef", "a+b*c?"],
        )
        self.assertEqual(out, "fail key=[REDACTED] and [REDACTED] and [REDACTED]")

    def test_redact_patterns_and_redact_alias_match(self):
        secret = "TAI_SECRET_XYZ"
        cases = [
            f'Authorization = new AuthenticationHeaderValue("Bearer", token); key={secret}',
            f"Bearer token-abc; x-goog-api-key: demo; https://example.com/?key=q123&s={secret}",
        ]
        for raw in cases:
            with self.subTest(raw=raw):
                pat_out = provider_api.redact_patterns(raw, secrets=[secret])
                alias_out = provider_api.redact(raw, secrets=[secret])
                self.assertEqual(pat_out, alias_out)
                self.assertNotIn(secret, pat_out)
                self.assertEqual(provider_api.redact_patterns(pat_out, secrets=[secret]), pat_out)
        self.assertIn("Authorization = [REDACTED]", provider_api.redact_patterns(cases[0], secrets=[secret]))
        self.assertIn("Bearer [REDACTED]", provider_api.redact_patterns(cases[1], secrets=[secret]))
        self.assertIn("x-goog-api-key: [REDACTED]", provider_api.redact_patterns(cases[1], secrets=[secret]))
        self.assertIn("?key=[REDACTED]", provider_api.redact_patterns(cases[1], secrets=[secret]))


class RetryTests(unittest.TestCase):
    def test_success_first_attempt_no_sleep(self):
        sleeps = []
        calls = 0

        def fn():
            nonlocal calls
            calls += 1
            return "ok"

        self.assertEqual(provider_api.call_with_retry(fn, retry_max=3, sleep=sleeps.append), "ok")
        self.assertEqual(calls, 1)
        self.assertEqual(sleeps, [])

    def test_transient_retry_backoff_then_success(self):
        sleeps = []
        attempts = [
            provider_api.TransientError("t1"),
            provider_api.TransientError("t2"),
            provider_api.TransientError("t3"),
            "done",
        ]

        def fn():
            item = attempts.pop(0)
            if isinstance(item, Exception):
                raise item
            return item

        result = provider_api.call_with_retry(fn, retry_max=3, sleep=sleeps.append)
        self.assertEqual(result, "done")
        self.assertEqual(sleeps, [1, 2, 4])

    def test_rate_limit_uses_retry_after_including_zero(self):
        sleeps = []
        attempts = [
            provider_api.RateLimitError("rl1", retry_after_s=7),
            provider_api.RateLimitError("rl2", retry_after_s=0),
            provider_api.RateLimitError("rl3"),
            "ok",
        ]

        def fn():
            item = attempts.pop(0)
            if isinstance(item, Exception):
                raise item
            return item

        result = provider_api.call_with_retry(fn, retry_max=3, sleep=sleeps.append)
        self.assertEqual(result, "ok")
        self.assertEqual(sleeps, [7, 0, 4])

    def test_backoff_capped_at_60(self):
        sleeps = []
        last = provider_api.TransientError("final")

        def fn():
            raise last

        with self.assertRaises(provider_api.TransientError) as ctx:
            provider_api.call_with_retry(fn, retry_max=8, sleep=sleeps.append)
        self.assertIs(ctx.exception, last)
        self.assertEqual(sleeps, [1, 2, 4, 8, 16, 32, 60, 60])

    def test_exhausted_retries_raises_last_exception(self):
        sleeps = []
        errors = [
            provider_api.TransientError("first"),
            provider_api.RateLimitError("second"),
            provider_api.TransientError("last"),
        ]
        idx = 0

        def fn():
            nonlocal idx
            err = errors[idx]
            idx += 1
            raise err

        with self.assertRaises(provider_api.TransientError) as ctx:
            provider_api.call_with_retry(fn, retry_max=2, sleep=sleeps.append)
        self.assertIs(ctx.exception, errors[-1])
        self.assertEqual(sleeps, [1, 2])

    def test_retry_max_zero_no_retry(self):
        sleeps = []
        calls = 0

        def fn():
            nonlocal calls
            calls += 1
            raise provider_api.TransientError("boom")

        with self.assertRaises(provider_api.TransientError):
            provider_api.call_with_retry(fn, retry_max=0, sleep=sleeps.append)
        self.assertEqual(calls, 1)
        self.assertEqual(sleeps, [])

    def test_negative_retry_max_raises_value_error(self):
        with self.assertRaises(ValueError):
            provider_api.call_with_retry(lambda: "ok", retry_max=-1)

    def test_non_retryable_errors_propagate_immediately(self):
        for exc in (
            provider_api.AuthError("bad key"),
            provider_api.FatalError("bad req"),
            provider_api.ProviderError("base"),
            RuntimeError("unexpected"),
        ):
            with self.subTest(exc=type(exc).__name__):
                sleeps = []
                calls = 0

                def fn(e=exc):
                    nonlocal calls
                    calls += 1
                    raise e

                with self.assertRaises(type(exc)):
                    provider_api.call_with_retry(fn, retry_max=5, sleep=sleeps.append)
                self.assertEqual(calls, 1)
                self.assertEqual(sleeps, [])


class ModuleIsolationTests(unittest.TestCase):
    def test_stdlib_only_imports(self):
        source = (ARTIFACTS / "provider_api.py").read_text(encoding="utf-8")
        tree = ast.parse(source)
        imported = set()
        for node in ast.walk(tree):
            if isinstance(node, ast.Import):
                for alias in node.names:
                    imported.add(alias.name.split(".")[0])
            elif isinstance(node, ast.ImportFrom) and node.module:
                imported.add(node.module.split(".")[0])
        self.assertTrue(
            imported.issubset(sys.stdlib_module_names),
            f"Non-stdlib imports: {imported - sys.stdlib_module_names}",
        )


if __name__ == "__main__":
    unittest.main()