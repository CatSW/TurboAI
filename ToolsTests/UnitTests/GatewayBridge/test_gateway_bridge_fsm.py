#!/usr/bin/env python3
# Copyright (c) 2026 Stefano Vesco (IK0VCK) - CatSW. All rights reserved.
# Unit test offline per la FSM MitM di .turbo-ai/artifacts/gateway-bridge.py (TID 3.4).
from __future__ import annotations

import copy
import hashlib
import importlib.util
import json
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path
from types import ModuleType, SimpleNamespace
from typing import Any
from unittest import mock

REPO_ROOT = Path(__file__).resolve().parents[3]
ARTIFACTS_DIR = REPO_ROOT / ".turbo-ai" / "artifacts"
BRIDGE_PATH = ARTIFACTS_DIR / "gateway-bridge.py"

if str(ARTIFACTS_DIR) not in sys.path:
    sys.path.insert(0, str(ARTIFACTS_DIR))

from provider_api import (  # noqa: E402
    ProviderRequest,
    ProviderResponse,
    RateLimitError,
    TransientError,
)
from providers.mock import MockProvider  # noqa: E402


def _load_bridge_module() -> ModuleType:
    module_name = "tai_gateway_bridge_under_test"
    spec = importlib.util.spec_from_file_location(module_name, BRIDGE_PATH)
    assert spec is not None and spec.loader is not None
    module = importlib.util.module_from_spec(spec)
    sys.modules[module_name] = module
    spec.loader.exec_module(module)
    return module


bridge = _load_bridge_module()


def _base_config(**overrides: Any) -> dict[str, Any]:
    cfg: dict[str, Any] = {
        "provider": "mock",
        "model": "mock-model",
        "api_key_env": "TEST_GW_API_KEY",
        "max_auto_context_turns": 2,
        "max_consecutive_fix_attempts": 2,
        "http_timeout_s": 30,
        "retry_max": 1,
        "free_tier_privacy_ack": True,
    }
    cfg.update(overrides)
    return cfg


def _make_v3_bundle(files: dict[str, str], extra_prose: str = "") -> str:
    lines = ["# CONTEXT BUNDLE", "# BundleFormatVersion: 3"]
    for rel_path, content in files.items():
        raw = content.encode("utf-8")
        sha = hashlib.sha256(raw).hexdigest()
        lines.append(f'<<<FILE path="{rel_path}" bytes="{len(raw)}" sha256="{sha}">>>')
        lines.append(content)
        lines.append("<<<END FILE>>>")
    body = "\n".join(lines)
    if extra_prose:
        return f"{extra_prose}\n\n{body}\n"
    return f"{body}\n"


def _make_cr(name: str, desc: str, paths: list[str]) -> str:
    body = "\n".join(
        [
            "```markdown",
            "---",
            f"filename: {name}",
            "---",
            f"# files needed for {desc}",
            *paths,
            "```",
        ]
    )
    return body


class _StepRecordingProvider:
    def __init__(self, responses: list[ProviderResponse]) -> None:
        self._responses = list(responses)
        self._idx = 0
        self.requests: list[ProviderRequest] = []

    def send(self, request: ProviderRequest) -> ProviderResponse:
        self.requests.append(copy.deepcopy(request))
        if self._idx >= len(self._responses):
            raise AssertionError("Risposte esaurite nello stub provider.")
        resp = self._responses[self._idx]
        self._idx += 1
        return resp


class _InputScript:
    def __init__(self, answers: list[str | BaseException]) -> None:
        self._answers = list(answers)
        self.prompts: list[str] = []

    def __call__(self, prompt: str) -> str:
        self.prompts.append(prompt)
        if not self._answers:
            raise AssertionError(f"Input inatteso richiesto con prompt: {prompt!r}")
        item = self._answers.pop(0)
        if isinstance(item, BaseException):
            raise item
        return item


class TestGatewayBridgeFsm(unittest.TestCase):
    def setUp(self) -> None:
        self._tmp = tempfile.TemporaryDirectory(prefix="tai_test_gw_bridge_")
        self.root = Path(self._tmp.name)
        self.repo = self.root / "repo"
        self.staging = self.root / "staging"
        self.repo.mkdir()
        self.staging.mkdir()
        self.outputs: list[str] = []

    def tearDown(self) -> None:
        self._tmp.cleanup()

    def _joined_output(self) -> str:
        return "\n".join(self.outputs)

    # --- CONTEXT_REQUEST_AUTO -------------------------------------------------

    def test_context_request_auto_cycle_and_isolated_log(self) -> None:
        cr_resp = _make_cr("context-request-demo.md", "demo", ["README.md"])
        final_resp = "Analisi completata senza ulteriori richieste."
        provider = MockProvider([cr_resp, final_resp])
        req_calls: list[dict[str, Any]] = []

        def fake_request_runner(
            request_path: Path,
            *,
            solution_root: Path | None = None,
            output_path: Path | None = None,
            log_file: Path | None = None,
            write_tolllm_log: bool = True,
        ) -> Any:
            req_calls.append(
                {
                    "request_path": request_path,
                    "solution_root": solution_root,
                    "output_path": output_path,
                    "log_file": log_file,
                    "write_tolllm_log": write_tolllm_log,
                }
            )
            assert output_path is not None
            output_path.write_text("BUNDLE-PAYLOAD-OK\n", encoding="utf-8", newline="\n")
            return SimpleNamespace(
                ok=True,
                returncode=0,
                request_path=request_path,
                bundle_path=output_path,
                output_lines=["bundle ok"],
                error=None,
            )

        res = bridge.run_bridge(
            _base_config(max_auto_context_turns=2),
            "Bundle iniziale",
            provider=provider,
            input_fn=_InputScript(["i"]),
            output_fn=self.outputs.append,
            request_runner=fake_request_runner,
            solution_root=self.repo,
            staging_dir=self.staging,
        )

        self.assertTrue(res.ok)
        self.assertEqual(res.exit_code, bridge.EXIT_OK)
        self.assertEqual(res.auto_context_turns, 1)
        self.assertEqual(len(req_calls), 1)
        call = req_calls[0]
        self.assertEqual(call["request_path"].parent.resolve(), self.staging.resolve())
        self.assertEqual(call["log_file"].resolve(), (self.staging / "ToLlm.txt").resolve())
        self.assertTrue(call["write_tolllm_log"])
        self.assertEqual(len(provider.requests), 2)
        self.assertIn("BUNDLE-PAYLOAD-OK", provider.requests[1].messages[-1]["content"])
        self.assertIn(bridge.BridgeState.CONTEXT_REQUEST_AUTO, res.state_history)
        self.assertIn(bridge.BridgeState.SEND_TO_LLM_AUTO, res.state_history)

    def test_context_request_stops_at_max_auto_context_turns(self) -> None:
        cr1 = _make_cr("context-request-t1.md", "t1", ["a.txt"])
        cr2 = _make_cr("context-request-t2.md", "t2", ["b.txt"])
        cr3 = _make_cr("context-request-t3.md", "t3", ["c.txt"])
        provider = MockProvider([cr1, cr2, cr3])
        req_count = 0

        def fake_request_runner(
            request_path: Path,
            *,
            solution_root: Path | None = None,
            output_path: Path | None = None,
            log_file: Path | None = None,
            write_tolllm_log: bool = True,
        ) -> Any:
            nonlocal req_count
            req_count += 1
            assert output_path is not None
            output_path.write_text(f"bundle-{req_count}\n", encoding="utf-8", newline="\n")
            return SimpleNamespace(
                ok=True,
                returncode=0,
                request_path=request_path,
                bundle_path=output_path,
                output_lines=[],
                error=None,
            )

        res = bridge.run_bridge(
            _base_config(max_auto_context_turns=2),
            "Bundle iniziale",
            provider=provider,
            output_fn=self.outputs.append,
            request_runner=fake_request_runner,
            solution_root=self.repo,
            staging_dir=self.staging,
            non_interactive=True,
        )

        self.assertTrue(res.ok)
        self.assertEqual(res.exit_code, bridge.EXIT_LIMIT)
        self.assertEqual(res.stop_reason, "max_auto_context_turns_reached")
        self.assertEqual(req_count, 2)
        self.assertEqual(res.auto_context_turns, 2)
        self.assertEqual(len(provider.requests), 3)

    def test_context_request_missing_bundle_path_stops_explicitly(self) -> None:
        cr = _make_cr("context-request-miss.md", "miss", ["README.md"])
        provider = MockProvider([cr])

        def fake_request_runner(
            request_path: Path,
            *,
            solution_root: Path | None = None,
            output_path: Path | None = None,
            log_file: Path | None = None,
            write_tolllm_log: bool = True,
        ) -> Any:
            return SimpleNamespace(
                ok=True,
                returncode=0,
                request_path=request_path,
                bundle_path=None,
                output_lines=["stdout senza path bundle"],
                error=None,
            )

        res = bridge.run_bridge(
            _base_config(max_auto_context_turns=2),
            "Bundle iniziale",
            provider=provider,
            output_fn=self.outputs.append,
            request_runner=fake_request_runner,
            solution_root=self.repo,
            staging_dir=self.staging,
        )

        self.assertFalse(res.ok)
        self.assertEqual(res.exit_code, bridge.EXIT_ERROR)
        self.assertEqual(res.stop_reason, "context_bundle_missing")

    # --- USER_QUESTION_STOP ---------------------------------------------------

    def test_user_question_precedence_over_context_request_and_reply(self) -> None:
        q_resp = "Prima di procedere, quale opzione preferisci?\n\n" + _make_cr(
            "context-request-ignored.md", "ignored", ["README.md"]
        )
        follow_resp = "Ricevuta scelta, tutto chiaro."
        provider = MockProvider([q_resp, follow_resp])
        req_called = False

        def fail_request_runner(*args: Any, **kwargs: Any) -> Any:
            nonlocal req_called
            req_called = True
            raise AssertionError("request_runner non doveva essere invocato")

        res = bridge.run_bridge(
            _base_config(),
            "Bundle iniziale",
            provider=provider,
            input_fn=_InputScript(["Opzione A", "i"]),
            output_fn=self.outputs.append,
            request_runner=fail_request_runner,
            solution_root=self.repo,
            staging_dir=self.staging,
        )

        self.assertTrue(res.ok)
        self.assertEqual(res.exit_code, bridge.EXIT_OK)
        self.assertFalse(req_called)
        self.assertEqual(res.stop_reason, "user_abort")
        self.assertEqual(provider.requests[1].messages[-1]["content"], "Opzione A")

    def test_user_question_eof_stops_cleanly(self) -> None:
        provider = MockProvider(["Confermi la modifica?"])
        res = bridge.run_bridge(
            _base_config(),
            "Bundle iniziale",
            provider=provider,
            input_fn=_InputScript([EOFError()]),
            output_fn=self.outputs.append,
            solution_root=self.repo,
            staging_dir=self.staging,
        )
        self.assertTrue(res.ok)
        self.assertEqual(res.exit_code, bridge.EXIT_OK)
        self.assertEqual(res.stop_reason, "user_eof")

    # --- ZIP_DELIVERY_MITM ----------------------------------------------------

    def test_zip_approve_success_inspection_and_no_git_or_tai_state(self) -> None:
        existing_file = self.repo / "src" / "app.py"
        existing_file.parent.mkdir(parents=True)
        existing_file.write_text("value = 1\n", encoding="utf-8", newline="\n")

        long_script_lines = [f"x_{i} = {i}" for i in range(1, 120)]
        long_script_lines.append('FINAL_SCRIPT_MARKER = "VISIBLE-FULL-SCRIPT"')
        long_script = "\n".join(long_script_lines) + "\n"

        v3 = _make_v3_bundle(
            {
                "src/app.py": "value = 2\n",
                "src/new_mod.py": "def ok():\n    return True\n",
                ".turbo-ai/temp/FromLlm-demo.py": long_script,
            }
        )
        provider = MockProvider([v3])
        zip_calls: list[dict[str, Any]] = []

        def fake_zip_runner(
            zip_path: Path,
            *,
            solution_root: Path | None = None,
            log_file: Path | None = None,
            write_tolllm_log: bool = True,
        ) -> Any:
            zip_calls.append(
                {
                    "zip_path": zip_path,
                    "solution_root": solution_root,
                    "log_file": log_file,
                    "write_tolllm_log": write_tolllm_log,
                }
            )
            return SimpleNamespace(ok=True, returncode=0, output_lines=["ok"], error=None)

        with (
            mock.patch.object(subprocess, "run", side_effect=AssertionError("subprocess.run vietato")),
            mock.patch.object(subprocess, "Popen", side_effect=AssertionError("subprocess.Popen vietato")),
        ):
            res = bridge.run_bridge(
                _base_config(),
                "Bundle iniziale",
                provider=provider,
                input_fn=_InputScript(["invalid", "a"]),
                output_fn=self.outputs.append,
                zip_runner=fake_zip_runner,
                solution_root=self.repo,
                staging_dir=self.staging,
            )

        self.assertTrue(res.ok)
        self.assertEqual(res.exit_code, bridge.EXIT_OK)
        self.assertEqual(res.stop_reason, "zip_applied_ok")
        self.assertEqual(res.applied_zip_count, 1)
        self.assertEqual(len(zip_calls), 1)
        self.assertEqual(zip_calls[0]["log_file"].resolve(), (self.staging / "ToLlm.txt").resolve())
        self.assertTrue(zip_calls[0]["write_tolllm_log"])
        self.assertTrue(zip_calls[0]["zip_path"].resolve().is_relative_to(self.staging.resolve()))

        out = self._joined_output()
        self.assertIn("[SOVRASCRIVE]", out)
        self.assertIn("[NUOVO]", out)
        self.assertIn("-value = 1", out)
        self.assertIn("+value = 2", out)
        self.assertIn('FINAL_SCRIPT_MARKER = "VISIBLE-FULL-SCRIPT"', out)
        self.assertIn("Scelta non valida", out)

    def test_zip_reject_with_note_triggers_second_mitm_stop(self) -> None:
        v3_first = _make_v3_bundle({"docs/a.txt": "prima bozza\n"})
        v3_second = _make_v3_bundle({"docs/a.txt": "seconda bozza\n"})
        provider = MockProvider([v3_first, v3_second])
        zip_calls = 0

        def fake_zip_runner(
            zip_path: Path,
            *,
            solution_root: Path | None = None,
            log_file: Path | None = None,
            write_tolllm_log: bool = True,
        ) -> Any:
            nonlocal zip_calls
            zip_calls += 1
            return SimpleNamespace(ok=True, returncode=0, output_lines=["applied"], error=None)

        inputs = _InputScript(["r", "Aggiungi test di regressione", "a"])
        res = bridge.run_bridge(
            _base_config(),
            "Bundle iniziale",
            provider=provider,
            input_fn=inputs,
            output_fn=self.outputs.append,
            zip_runner=fake_zip_runner,
            solution_root=self.repo,
            staging_dir=self.staging,
        )

        self.assertTrue(res.ok)
        self.assertEqual(zip_calls, 1)
        self.assertEqual(res.state_history.count(bridge.BridgeState.ZIP_DELIVERY_MITM), 2)
        self.assertIn(
            "Aggiungi test di regressione",
            provider.requests[1].messages[-1]["content"],
        )

    def test_zip_interrupt_and_eof_never_call_zip_runner(self) -> None:
        v3 = _make_v3_bundle({"docs/a.txt": "payload\n"})
        for answer in ("i", EOFError()):
            with self.subTest(answer=repr(answer)):
                provider = MockProvider([v3])
                called = False

                def fail_zip_runner(*args: Any, **kwargs: Any) -> Any:
                    nonlocal called
                    called = True
                    raise AssertionError("zip_runner non doveva essere chiamato")

                res = bridge.run_bridge(
                    _base_config(),
                    "Bundle iniziale",
                    provider=provider,
                    input_fn=_InputScript([answer]),
                    output_fn=self.outputs.append,
                    zip_runner=fail_zip_runner,
                    solution_root=self.repo,
                    staging_dir=self.staging,
                )
                self.assertTrue(res.ok)
                self.assertEqual(res.exit_code, bridge.EXIT_OK)
                self.assertFalse(called)

    # --- fix-after-fail -------------------------------------------------------

    def test_fix_after_fail_always_requires_new_mitm_stop(self) -> None:
        secret = "SUPER_SECRET_API_KEY_99999"
        v3_1 = _make_v3_bundle({"src/a.py": "v1\n"})
        v3_2 = _make_v3_bundle({"src/a.py": "v2\n"})
        provider = MockProvider([v3_1, v3_2])
        call_idx = 0

        def fake_zip_runner(
            zip_path: Path,
            *,
            solution_root: Path | None = None,
            log_file: Path | None = None,
            write_tolllm_log: bool = True,
        ) -> Any:
            nonlocal call_idx
            call_idx += 1
            if call_idx == 1:
                assert log_file is not None
                with log_file.open("a", encoding="utf-8", newline="\n") as handle:
                    handle.write(f"FAIL key={secret} Bearer tok-abc123\n")
                return SimpleNamespace(
                    ok=False,
                    returncode=1,
                    output_lines=[f"FAIL key={secret}"],
                    error=f"exit 1 ({secret})",
                )
            return SimpleNamespace(ok=True, returncode=0, output_lines=["OK"], error=None)

        res = bridge.run_bridge(
            _base_config(max_consecutive_fix_attempts=2),
            "Bundle iniziale",
            provider=provider,
            input_fn=_InputScript(["a", "a"]),
            output_fn=self.outputs.append,
            zip_runner=fake_zip_runner,
            solution_root=self.repo,
            staging_dir=self.staging,
            environ={"TEST_GW_API_KEY": secret},
        )

        self.assertTrue(res.ok)
        self.assertEqual(call_idx, 2)
        self.assertEqual(res.consecutive_fix_attempts, 1)
        self.assertEqual(res.state_history.count(bridge.BridgeState.ZIP_DELIVERY_MITM), 2)

        sent_feedback = provider.requests[1].messages[-1]["content"]
        self.assertNotIn(secret, sent_feedback)
        self.assertNotIn("tok-abc123", sent_feedback)
        self.assertIn("[REDACTED]", sent_feedback)

        log_text = (self.staging / "ToLlm.txt").read_text(encoding="utf-8")
        self.assertNotIn(secret, log_text)
        self.assertNotIn("tok-abc123", log_text)
        self.assertNotIn(secret, self._joined_output())

    def test_fix_after_fail_stops_when_exceeding_cap(self) -> None:
        v3_1 = _make_v3_bundle({"src/a.py": "v1\n"})
        v3_2 = _make_v3_bundle({"src/a.py": "v2\n"})
        provider = MockProvider([v3_1, v3_2])
        call_idx = 0

        def always_fail_zip_runner(
            zip_path: Path,
            *,
            solution_root: Path | None = None,
            log_file: Path | None = None,
            write_tolllm_log: bool = True,
        ) -> Any:
            nonlocal call_idx
            call_idx += 1
            return SimpleNamespace(
                ok=False,
                returncode=2,
                output_lines=[f"fail-{call_idx}"],
                error="boom",
            )

        res = bridge.run_bridge(
            _base_config(max_consecutive_fix_attempts=1),
            "Bundle iniziale",
            provider=provider,
            input_fn=_InputScript(["a", "a"]),
            output_fn=self.outputs.append,
            zip_runner=always_fail_zip_runner,
            solution_root=self.repo,
            staging_dir=self.staging,
        )

        self.assertFalse(res.ok)
        self.assertEqual(res.exit_code, bridge.EXIT_LIMIT)
        self.assertEqual(res.stop_reason, "max_consecutive_fix_attempts_reached")
        self.assertEqual(call_idx, 2)
        self.assertEqual(res.consecutive_fix_attempts, 2)
        self.assertEqual(len(provider.requests), 2)

    # --- AMBIGUOUS_FAIL_SAFE & TEXT_ONLY_STOP ---------------------------------

    def test_ambiguous_fail_safe_stops_without_runners(self) -> None:
        cases = [
            "# CONTEXT BUNDLE\n# BundleFormatVersion: 3\n<<<FILE path=\"a.py\" bytes=\"3\" sha256=\"abc\">>>\nhi",
            _make_v3_bundle({"a.py": "x = 1\n"}, extra_prose="Confermi che posso sovrascrivere?"),
        ]
        for payload in cases:
            with self.subTest(payload=payload[:40]):
                provider = MockProvider([payload])
                res = bridge.run_bridge(
                    _base_config(),
                    "Bundle iniziale",
                    provider=provider,
                    output_fn=self.outputs.append,
                    request_runner=lambda *a, **k: (_ for _ in ()).throw(AssertionError("request_runner")),
                    zip_runner=lambda *a, **k: (_ for _ in ()).throw(AssertionError("zip_runner")),
                    solution_root=self.repo,
                    staging_dir=self.staging,
                    non_interactive=True,
                )
                self.assertFalse(res.ok)
                self.assertEqual(res.exit_code, bridge.EXIT_AMBIGUOUS)
                self.assertEqual(res.final_state, bridge.BridgeState.AMBIGUOUS_FAIL_SAFE)

    def test_text_only_stop_reply_and_abort(self) -> None:
        provider = MockProvider(["Riepilogo completato.", "Grazie, annotato."])
        res = bridge.run_bridge(
            _base_config(),
            "Bundle iniziale",
            provider=provider,
            input_fn=_InputScript(["Procedi pure con la nota.", "i"]),
            output_fn=self.outputs.append,
            solution_root=self.repo,
            staging_dir=self.staging,
        )
        self.assertTrue(res.ok)
        self.assertEqual(res.exit_code, bridge.EXIT_OK)
        self.assertEqual(res.stop_reason, "user_abort")
        self.assertEqual(provider.requests[1].messages[-1]["content"], "Procedi pure con la nota.")

    # --- provider_steps round-trip --------------------------------------------

    def test_provider_steps_preserved_unchanged_across_turns(self) -> None:
        steps_1 = [{"type": "thought", "signature": "OPAQUE_SIG_TURN_1"}]
        steps_2 = [{"type": "thought", "signature": "OPAQUE_SIG_TURN_2"}]
        provider = _StepRecordingProvider(
            [
                ProviderResponse(
                    text="Quale formato preferisci?",
                    model="mock-model",
                    finish_reason="completed",
                    provider_steps=steps_1,
                ),
                ProviderResponse(
                    text="Confermi l'output?",
                    model="mock-model",
                    finish_reason="completed",
                    provider_steps=steps_2,
                ),
                ProviderResponse(
                    text="Perfetto, chiudo qui.",
                    model="mock-model",
                    finish_reason="completed",
                ),
            ]
        )

        res = bridge.run_bridge(
            _base_config(),
            "Start",
            provider=provider,
            input_fn=_InputScript(["JSON", "Si", "i"]),
            output_fn=self.outputs.append,
            solution_root=self.repo,
            staging_dir=self.staging,
        )

        self.assertTrue(res.ok)
        self.assertEqual(len(provider.requests), 3)
        self.assertEqual(provider.requests[1].messages[1]["provider_steps"], steps_1)
        self.assertEqual(provider.requests[2].messages[1]["provider_steps"], steps_1)
        self.assertEqual(provider.requests[2].messages[3]["provider_steps"], steps_2)
        self.assertNotIn("provider_steps", provider.requests[0].messages[0])

        out = self._joined_output()
        self.assertNotIn("OPAQUE_SIG_TURN_1", out)
        self.assertNotIn("OPAQUE_SIG_TURN_2", out)

    # --- redaction & no double retry ------------------------------------------

    def test_secret_redaction_in_console_log_and_messages(self) -> None:
        api_secret = "AIzaSyFAKE_BRIDGE_SECRET_123456"
        text = (
            f"Leak api={api_secret} "
            "x-goog-api-key: HDR_SECRET_VAL "
            "https://example.invalid/v1?key=QUERY_SECRET_VAL"
        )
        provider = MockProvider([text])
        res = bridge.run_bridge(
            _base_config(),
            f"Initial with {api_secret}",
            provider=provider,
            output_fn=self.outputs.append,
            solution_root=self.repo,
            staging_dir=self.staging,
            non_interactive=True,
            environ={"TEST_GW_API_KEY": api_secret},
        )
        self.assertTrue(res.ok)
        log_text = (self.staging / "ToLlm.txt").read_text(encoding="utf-8")
        console_text = self._joined_output()
        messages_json = json.dumps(res.messages)
        sent_initial = provider.requests[0].messages[0]["content"]

        # Segreto letterale sempre redatto ovunque (console, log, messages, bundle iniziale)
        self.assertNotIn(api_secret, console_text)
        self.assertNotIn(api_secret, log_text)
        self.assertNotIn(api_secret, messages_json)
        self.assertNotIn(api_secret, sent_initial)

        # Log persistito mantiene la redazione a pattern; contenuti/vista risposta usano sola redazione letterale (TID 4.1)
        for pattern_val in ("HDR_SECRET_VAL", "QUERY_SECRET_VAL"):
            self.assertNotIn(pattern_val, log_text)
            self.assertIn(pattern_val, messages_json)
            self.assertIn(pattern_val, console_text)

    def test_no_double_retry_around_provider_send(self) -> None:
        secret = "KEY_NO_RETRY_777"
        for exc in (
            TransientError(f"rete instabile {secret}"),
            RateLimitError(f"quota 429 {secret}", retry_after_s=1),
        ):
            with self.subTest(exc=type(exc).__name__):
                out: list[str] = []
                provider = MockProvider([exc])
                res = bridge.run_bridge(
                    _base_config(retry_max=3),
                    "Bundle iniziale",
                    provider=provider,
                    output_fn=out.append,
                    solution_root=self.repo,
                    staging_dir=self.staging,
                    environ={"TEST_GW_API_KEY": secret},
                )
                self.assertFalse(res.ok)
                self.assertEqual(res.exit_code, bridge.EXIT_ERROR)
                self.assertEqual(len(provider.requests), 1)
                self.assertNotIn(secret, "\n".join(out))
                self.assertIn("[REDACTED]", "\n".join(out))

    # --- non-interactive & CLI ------------------------------------------------

    def test_non_interactive_stops_without_input_fn(self) -> None:
        def boom_input(prompt: str) -> str:
            raise AssertionError(f"input_fn non doveva essere chiamato: {prompt!r}")

        for payload in (
            "Confermi l'operazione?",
            _make_v3_bundle({"x.txt": "hi\n"}),
            "Solo testo finale.",
        ):
            with self.subTest(payload=payload[:20]):
                provider = MockProvider([payload])
                res = bridge.run_bridge(
                    _base_config(),
                    "Bundle iniziale",
                    provider=provider,
                    input_fn=boom_input,
                    output_fn=self.outputs.append,
                    zip_runner=lambda *a, **k: (_ for _ in ()).throw(AssertionError("zip_runner")),
                    solution_root=self.repo,
                    staging_dir=self.staging,
                    non_interactive=True,
                )
                self.assertTrue(res.ok)
                self.assertEqual(res.exit_code, bridge.EXIT_OK)

    def test_cli_gemini_free_tier_privacy_ack_false_fail_fast(self) -> None:
        cfg_path = self.root / "gateway-config.json"
        cfg_path.write_text(
            json.dumps(
                {
                    "provider": "gemini",
                    "model": "gemini-helium",
                    "api_key_env": "GEMINI_API_KEY",
                    "max_auto_context_turns": 2,
                    "max_consecutive_fix_attempts": 1,
                    "http_timeout_s": 30,
                    "retry_max": 1,
                    "free_tier_privacy_ack": False,
                }
            ),
            encoding="utf-8",
            newline="\n",
        )
        secret = "FAKE_GEMINI_SECRET_ACK_TEST"
        out: list[str] = []
        rc = bridge.main(
            ["--config", str(cfg_path), "--prompt", "ciao", "--non-interactive"],
            output_fn=out.append,
            environ={"GEMINI_API_KEY": secret},
        )
        self.assertEqual(rc, bridge.EXIT_CONFIG_ERROR)
        joined = "\n".join(out)
        self.assertIn("free_tier_privacy_ack", joined)
        self.assertNotIn(secret, joined)

    def test_cli_mutually_exclusive_bundle_prompt_and_system_file(self) -> None:
        cfg_path = self.root / "gateway-config.json"
        cfg_path.write_text(
            json.dumps(
                {
                    "provider": "gemini",
                    "model": "gemini-helium",
                    "api_key_env": "GEMINI_API_KEY",
                    "max_auto_context_turns": 2,
                    "max_consecutive_fix_attempts": 1,
                    "http_timeout_s": 30,
                    "retry_max": 1,
                    "free_tier_privacy_ack": False,
                }
            ),
            encoding="utf-8",
            newline="\n",
        )
        bundle_path = self.root / "bundle.md"
        bundle_path.write_text("contenuto bundle", encoding="utf-8", newline="\n")
        sys_path = self.root / "system.md"
        sys_path.write_text("SYS-INSTR-TEST", encoding="utf-8", newline="\n")

        rc_both = bridge.main(
            ["--config", str(cfg_path), "--bundle", str(bundle_path), "--prompt", "ciao"],
            output_fn=lambda _m: None,
        )
        self.assertEqual(rc_both, 2)

        provider = MockProvider(["Nessuna azione richiesta."])
        rc_ok = bridge.main(
            [
                "--config",
                str(cfg_path),
                "--bundle",
                str(bundle_path),
                "--system-file",
                str(sys_path),
                "--staging-dir",
                str(self.staging),
                "--non-interactive",
            ],
            provider=provider,
            output_fn=self.outputs.append,
            solution_root=self.repo,
        )
        self.assertEqual(rc_ok, bridge.EXIT_OK)
        self.assertEqual(provider.requests[0].system_instruction, "SYS-INSTR-TEST")
        self.assertEqual(provider.requests[0].messages[0]["content"], "contenuto bundle")

    def test_staging_dir_inside_downloads_rejected(self) -> None:
        fake_downloads = self.root / "FakeDownloads"
        with mock.patch.object(bridge, "_get_downloads_dir", return_value=fake_downloads.resolve()):
            with self.assertRaises(bridge.FatalError):
                bridge.run_bridge(
                    _base_config(),
                    "Bundle iniziale",
                    provider=MockProvider(["ok"]),
                    staging_dir=fake_downloads / "nested",
                    solution_root=self.repo,
                    output_fn=self.outputs.append,
                )


if __name__ == "__main__":
    unittest.main()
