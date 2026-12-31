#!/usr/bin/env python3
# Copyright (c) 2026 Stefano Vesco (IK0VCK) - CatSW. All rights reserved.
# Unit test offline per la FSM MitM di .turbo-ai/artifacts/gateway-bridge.py (TID 3.4 / 4.3 / 4.4).
from __future__ import annotations

import copy
import hashlib
import importlib.util
import json
import shutil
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


def _git_clean_runner(cmd: list[str], *args: Any, **kwargs: Any) -> subprocess.CompletedProcess[bytes]:
    if cmd[:2] == ["git", "check-ignore"]:
        return subprocess.CompletedProcess(cmd, 1, b"", b"")
    raise AssertionError(f"subprocess.run inatteso: {cmd!r}")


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

        with mock.patch.object(bridge.subprocess, "run", side_effect=_git_clean_runner):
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

        with mock.patch.object(bridge.subprocess, "run", side_effect=_git_clean_runner):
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

        with mock.patch.object(bridge.subprocess, "run", side_effect=_git_clean_runner):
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


    # --- Gate MitM context-request sensibili (TID 4.3) ------------------------

    def test_sensitive_cr_denylist_patterns_trigger_gate_abort_and_approve(self) -> None:
        patterns = [
            ".env",
            ".env.local",
            "config/secrets.json",
            "secrets.json:1-10",
            "appsettings.json",
            "appsettings.Development.json",
            "certs/app.pfx",
            "certs/server.pem",
            "keys/priv.key",
        ]
        for rel_path in patterns:
            with self.subTest(path=rel_path):
                out: list[str] = []
                cr = _make_cr("context-request-sens.md", "sens", [rel_path])
                provider = MockProvider([cr])
                req_called = False

                def fail_req(*args: Any, **kwargs: Any) -> Any:
                    nonlocal req_called
                    req_called = True
                    raise AssertionError("request_runner non doveva essere chiamato")

                with mock.patch.object(bridge.subprocess, "run", side_effect=_git_clean_runner):
                    res = bridge.run_bridge(
                        _base_config(),
                        "Bundle iniziale",
                        provider=provider,
                        input_fn=_InputScript(["i"]),
                        output_fn=out.append,
                        request_runner=fail_req,
                        solution_root=self.repo,
                        staging_dir=self.staging,
                    )

                self.assertTrue(res.ok)
                self.assertEqual(res.exit_code, bridge.EXIT_OK)
                self.assertEqual(res.final_state, bridge.BridgeState.SENSITIVE_CONTEXT_GATE)
                self.assertEqual(res.stop_reason, "user_abort")
                self.assertFalse(req_called)
                self.assertEqual(len(provider.requests), 1)
                self.assertIn(rel_path, "\n".join(out))

        cr = _make_cr("context-request-env-ok.md", "env-ok", [".env.local"])
        provider = MockProvider([cr, "Analisi ok."])
        req_count = 0

        def ok_req(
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
            output_path.write_text("# CONTEXT BUNDLE\n# BundleFormatVersion: 3\n", encoding="utf-8", newline="\n")
            return SimpleNamespace(
                ok=True,
                returncode=0,
                request_path=request_path,
                bundle_path=output_path,
                output_lines=[],
                error=None,
            )

        with mock.patch.object(bridge.subprocess, "run", side_effect=_git_clean_runner):
            res = bridge.run_bridge(
                _base_config(),
                "Bundle iniziale",
                provider=provider,
                input_fn=_InputScript(["a", "i"]),
                output_fn=self.outputs.append,
                request_runner=ok_req,
                solution_root=self.repo,
                staging_dir=self.staging,
            )
        self.assertTrue(res.ok)
        self.assertEqual(req_count, 1)
        self.assertIn(bridge.BridgeState.SENSITIVE_CONTEXT_GATE, res.state_history)
        self.assertEqual(len(provider.requests), 2)

    def test_sensitive_cr_dot_git_path_triggers_gate(self) -> None:
        for rel_path in (".git/config", "sub/.git/HEAD"):
            with self.subTest(path=rel_path):
                cr = _make_cr("context-request-dotgit.md", "dotgit", [rel_path])
                provider = MockProvider([cr])
                req_called = False

                def fail_req(*args: Any, **kwargs: Any) -> Any:
                    nonlocal req_called
                    req_called = True
                    raise AssertionError("request_runner non doveva essere chiamato")

                with mock.patch.object(bridge.subprocess, "run", side_effect=_git_clean_runner):
                    res = bridge.run_bridge(
                        _base_config(),
                        "Bundle iniziale",
                        provider=provider,
                        input_fn=_InputScript(["i"]),
                        output_fn=self.outputs.append,
                        request_runner=fail_req,
                        solution_root=self.repo,
                        staging_dir=self.staging,
                    )

                self.assertTrue(res.ok)
                self.assertEqual(res.exit_code, bridge.EXIT_OK)
                self.assertEqual(res.final_state, bridge.BridgeState.SENSITIVE_CONTEXT_GATE)
                self.assertFalse(req_called)

        with mock.patch.object(bridge.subprocess, "run", side_effect=_git_clean_runner):
            self.assertEqual(
                bridge.find_sensitive_request_paths([".github/workflows/ci.yml", ".gitignore"], self.repo),
                [],
            )

    def test_sensitive_cr_git_check_ignore_and_innocuous_repo(self) -> None:
        if shutil.which("git") is None:
            self.skipTest("git non disponibile nell'ambiente di test")

        git_repo = self.root / "real_git_repo"
        git_repo.mkdir()
        subprocess.run(["git", "init", "-q"], cwd=git_repo, check=True, stdin=subprocess.DEVNULL)
        (git_repo / ".gitignore").write_text("local_notes.txt\n", encoding="utf-8", newline="\n")
        (git_repo / "README.md").write_text("readme ok\n", encoding="utf-8", newline="\n")
        (git_repo / "local_notes.txt").write_text("note private\n", encoding="utf-8", newline="\n")

        cr_ign = _make_cr("context-request-ignored.md", "ignored", ["local_notes.txt"])
        provider_ign = MockProvider([cr_ign])
        req_called = False

        def fail_req(*args: Any, **kwargs: Any) -> Any:
            nonlocal req_called
            req_called = True
            raise AssertionError("request_runner non doveva essere chiamato")

        res_ign = bridge.run_bridge(
            _base_config(),
            "Bundle iniziale",
            provider=provider_ign,
            input_fn=_InputScript(["i"]),
            output_fn=self.outputs.append,
            request_runner=fail_req,
            solution_root=git_repo,
            staging_dir=self.staging,
        )
        self.assertTrue(res_ign.ok)
        self.assertEqual(res_ign.exit_code, bridge.EXIT_OK)
        self.assertEqual(res_ign.final_state, bridge.BridgeState.SENSITIVE_CONTEXT_GATE)
        self.assertFalse(req_called)
        self.assertIn("git check-ignore", self._joined_output())

        cr_ok = _make_cr("context-request-clean.md", "clean", ["README.md"])
        provider_ok = MockProvider([cr_ok, "Completato."])

        def boom_input(prompt: str) -> str:
            raise AssertionError(f"input_fn non doveva essere chiamato: {prompt!r}")

        def ok_req(
            request_path: Path,
            *,
            solution_root: Path | None = None,
            output_path: Path | None = None,
            log_file: Path | None = None,
            write_tolllm_log: bool = True,
        ) -> Any:
            assert output_path is not None
            output_path.write_text(
                "# CONTEXT BUNDLE\n# BundleFormatVersion: 3\n"
                '<<<FILE path="README.md">>>\nreadme ok\n<<<END FILE>>>\n',
                encoding="utf-8",
                newline="\n",
            )
            return SimpleNamespace(
                ok=True,
                returncode=0,
                request_path=request_path,
                bundle_path=output_path,
                output_lines=[],
                error=None,
            )

        res_ok = bridge.run_bridge(
            _base_config(),
            "Bundle iniziale",
            provider=provider_ok,
            input_fn=boom_input,
            output_fn=self.outputs.append,
            request_runner=ok_req,
            solution_root=git_repo,
            staging_dir=self.staging,
            non_interactive=True,
        )
        self.assertTrue(res_ok.ok)
        self.assertEqual(res_ok.exit_code, bridge.EXIT_OK)
        self.assertEqual(res_ok.auto_context_turns, 1)
        self.assertNotIn(bridge.BridgeState.SENSITIVE_CONTEXT_GATE, res_ok.state_history)
        self.assertEqual(len(provider_ok.requests), 2)

    def test_sensitive_cr_git_missing_and_error_fail_closed(self) -> None:
        scenarios = [
            ("git_missing", FileNotFoundError("git not found")),
            ("git_rc_128", subprocess.CompletedProcess(["git"], 128, b"", b"fatal: not a git repo")),
            ("git_timeout", subprocess.TimeoutExpired(["git"], 10)),
            ("git_rc_0_empty", subprocess.CompletedProcess(["git"], 0, b"", b"")),
        ]
        for label, effect in scenarios:
            with self.subTest(scenario=label):
                out: list[str] = []
                cr = _make_cr("context-request-failclosed.md", "fc", ["README.md"])
                provider = MockProvider([cr])
                req_called = False

                def fail_req(*args: Any, **kwargs: Any) -> Any:
                    nonlocal req_called
                    req_called = True
                    raise AssertionError("request_runner non doveva essere chiamato")

                patch_kwargs: dict[str, Any] = (
                    {"side_effect": effect} if isinstance(effect, BaseException) else {"return_value": effect}
                )
                with mock.patch.object(bridge.subprocess, "run", **patch_kwargs):
                    res = bridge.run_bridge(
                        _base_config(),
                        "Bundle iniziale",
                        provider=provider,
                        input_fn=_InputScript(["i"]),
                        output_fn=out.append,
                        request_runner=fail_req,
                        solution_root=self.repo,
                        staging_dir=self.staging,
                    )

                self.assertTrue(res.ok)
                self.assertEqual(res.exit_code, bridge.EXIT_OK)
                self.assertEqual(res.final_state, bridge.BridgeState.SENSITIVE_CONTEXT_GATE)
                self.assertFalse(req_called)
                self.assertIn("fail-closed", "\n".join(out))

    def test_post_bundler_secret_warnings_gate_hides_values(self) -> None:
        fake_key = "SUPER_FAKE_POST_BUNDLER_KEY_998877"
        fake_bearer = "SUPER_FAKE_POST_BUNDLER_BEARER_554433"
        bundle_with_warnings = (
            "# CONTEXT BUNDLE\n"
            "# BundleFormatVersion: 3\n"
            "# ContextBundler V1.7.0.0 by IK0VCK @ CatSW\n"
            "# SecretWarnings: 2\n"
            "#   src/app.py | api key | riga 1\n"
            "#   src/app.py | bearer token | riga 2\n"
            '<<<FILE path="src/app.py">>>\n'
            f'api_key = "{fake_key}"\n'
            f"Authorization: Bearer {fake_bearer}\n"
            "<<<END FILE>>>\n"
        )

        def make_bundle_runner(content: str) -> Any:
            def _runner(
                request_path: Path,
                *,
                solution_root: Path | None = None,
                output_path: Path | None = None,
                log_file: Path | None = None,
                write_tolllm_log: bool = True,
            ) -> Any:
                assert output_path is not None
                output_path.write_text(content, encoding="utf-8", newline="\n")
                return SimpleNamespace(
                    ok=True,
                    returncode=0,
                    request_path=request_path,
                    bundle_path=output_path,
                    output_lines=[],
                    error=None,
                )

            return _runner

        cr = _make_cr("context-request-postwarn.md", "postwarn", ["src/app.py"])
        provider_abort = MockProvider([cr])
        out_abort: list[str] = []
        with mock.patch.object(bridge.subprocess, "run", side_effect=_git_clean_runner):
            res_abort = bridge.run_bridge(
                _base_config(),
                "Bundle iniziale",
                provider=provider_abort,
                input_fn=_InputScript(["invalid", "i"]),
                output_fn=out_abort.append,
                request_runner=make_bundle_runner(bundle_with_warnings),
                solution_root=self.repo,
                staging_dir=self.staging,
            )

        self.assertTrue(res_abort.ok)
        self.assertEqual(res_abort.exit_code, bridge.EXIT_OK)
        self.assertEqual(res_abort.final_state, bridge.BridgeState.SENSITIVE_CONTEXT_GATE)
        self.assertEqual(res_abort.stop_reason, "user_abort")
        self.assertEqual(len(provider_abort.requests), 1)
        joined_abort = "\n".join(out_abort)
        log_text = (self.staging / "ToLlm.txt").read_text(encoding="utf-8")
        self.assertIn("src/app.py | api key | riga 1", joined_abort)
        self.assertIn("src/app.py | bearer token | riga 2", joined_abort)
        self.assertIn("Scelta non valida", joined_abort)
        self.assertNotIn(fake_key, joined_abort)
        self.assertNotIn(fake_bearer, joined_abort)
        self.assertNotIn(fake_key, log_text)
        self.assertNotIn(fake_bearer, log_text)

        provider_ok = MockProvider([cr, "Ricevuto."])
        with mock.patch.object(bridge.subprocess, "run", side_effect=_git_clean_runner):
            res_ok = bridge.run_bridge(
                _base_config(),
                "Bundle iniziale",
                provider=provider_ok,
                input_fn=_InputScript(["a", "i"]),
                output_fn=self.outputs.append,
                request_runner=make_bundle_runner(bundle_with_warnings),
                solution_root=self.repo,
                staging_dir=self.staging,
            )
        self.assertTrue(res_ok.ok)
        self.assertIn(bridge.BridgeState.SENSITIVE_CONTEXT_GATE, res_ok.state_history)
        self.assertEqual(len(provider_ok.requests), 2)

        body_only = (
            "# CONTEXT BUNDLE\n# BundleFormatVersion: 3\n"
            "# SecretWarnings: 0\n"
            '<<<FILE path="docs/note.md">>>\n'
            "# SecretWarnings: 9\n"
            "#   fake.txt | api key | riga 1\n"
            "<<<END FILE>>>\n"
        )
        provider_body = MockProvider([cr, "Nessun falso positivo."])
        with mock.patch.object(bridge.subprocess, "run", side_effect=_git_clean_runner):
            res_body = bridge.run_bridge(
                _base_config(),
                "Bundle iniziale",
                provider=provider_body,
                input_fn=lambda p: (_ for _ in ()).throw(AssertionError(f"input inatteso: {p}")),
                output_fn=self.outputs.append,
                request_runner=make_bundle_runner(body_only),
                solution_root=self.repo,
                staging_dir=self.staging,
                non_interactive=True,
            )
        self.assertTrue(res_body.ok)
        self.assertNotIn(bridge.BridgeState.SENSITIVE_CONTEXT_GATE, res_body.state_history)
        self.assertEqual(len(provider_body.requests), 2)

    def test_sensitive_gate_non_interactive_exits_cleanly(self) -> None:
        def boom_input(prompt: str) -> str:
            raise AssertionError(f"input_fn non doveva essere chiamato: {prompt!r}")

        cr_pre = _make_cr("context-request-ni-pre.md", "ni-pre", [".env"])
        provider_pre = MockProvider([cr_pre])
        with mock.patch.object(bridge.subprocess, "run", side_effect=_git_clean_runner):
            res_pre = bridge.run_bridge(
                _base_config(),
                "Bundle iniziale",
                provider=provider_pre,
                input_fn=boom_input,
                output_fn=self.outputs.append,
                request_runner=lambda *a, **k: (_ for _ in ()).throw(AssertionError("request_runner")),
                solution_root=self.repo,
                staging_dir=self.staging,
                non_interactive=True,
            )
        self.assertTrue(res_pre.ok)
        self.assertEqual(res_pre.exit_code, bridge.EXIT_OK)
        self.assertEqual(res_pre.final_state, bridge.BridgeState.SENSITIVE_CONTEXT_GATE)
        self.assertEqual(res_pre.stop_reason, "sensitive_context_request_non_interactive")
        self.assertEqual(len(provider_pre.requests), 1)

        cr_post = _make_cr("context-request-ni-post.md", "ni-post", ["src/app.py"])
        provider_post = MockProvider([cr_post])
        fake_secret = "NI_POST_BUNDLER_SECRET_DO_NOT_SHOW"

        def warn_runner(
            request_path: Path,
            *,
            solution_root: Path | None = None,
            output_path: Path | None = None,
            log_file: Path | None = None,
            write_tolllm_log: bool = True,
        ) -> Any:
            assert output_path is not None
            output_path.write_text(
                "# CONTEXT BUNDLE\n# BundleFormatVersion: 3\n"
                "# SecretWarnings: 1\n"
                "#   src/app.py | api key | riga 1\n"
                f'<<<FILE path="src/app.py">>>\nkey = "{fake_secret}"\n<<<END FILE>>>\n',
                encoding="utf-8",
                newline="\n",
            )
            return SimpleNamespace(
                ok=True,
                returncode=0,
                request_path=request_path,
                bundle_path=output_path,
                output_lines=[],
                error=None,
            )

        out_post: list[str] = []
        with mock.patch.object(bridge.subprocess, "run", side_effect=_git_clean_runner):
            res_post = bridge.run_bridge(
                _base_config(),
                "Bundle iniziale",
                provider=provider_post,
                input_fn=boom_input,
                output_fn=out_post.append,
                request_runner=warn_runner,
                solution_root=self.repo,
                staging_dir=self.staging,
                non_interactive=True,
            )
        self.assertTrue(res_post.ok)
        self.assertEqual(res_post.exit_code, bridge.EXIT_OK)
        self.assertEqual(res_post.final_state, bridge.BridgeState.SENSITIVE_CONTEXT_GATE)
        self.assertEqual(res_post.stop_reason, "secret_warnings_non_interactive")
        self.assertEqual(len(provider_post.requests), 1)
        self.assertNotIn(fake_secret, "\n".join(out_post))

    def test_parse_bundle_header_warnings_real_v17_format(self) -> None:
        header = (
            "# CONTEXT BUNDLE\n"
            "# BundleFormatVersion: 3\n"
            "# ContextBundler V1.7.0.0 by IK0VCK @ CatSW\n"
            "# ExcludedEntries: 2\n"
            "#   missing_file.txt | mancante\n"
            "#   ../outside.txt | fuori root\n"
            "# SecretWarnings: 2\n"
            "#   secret_sample.txt | api key | riga 1\n"
            "#   secret_sample.txt | bearer token | riga 2 | SHOULD_BE_DROPPED\n"
            "# git status --short\n"
            "#   should_not_be_parsed\n"
            '<<<FILE path="clean.txt">>>\n'
            "hello\n"
            "<<<END FILE>>>\n"
        )
        parsed = bridge.parse_bundle_header_warnings(header)
        self.assertTrue(parsed.has_secret_warnings)
        self.assertTrue(parsed.has_excluded_entries)
        self.assertEqual(parsed.secret_warning_count, 2)
        self.assertEqual(
            parsed.secret_warnings,
            [
                "secret_sample.txt | api key | riga 1",
                "secret_sample.txt | bearer token | riga 2",
            ],
        )
        self.assertEqual(parsed.excluded_entry_count, 2)
        self.assertEqual(
            parsed.excluded_entries,
            [
                "missing_file.txt | mancante",
                "../outside.txt | fuori root",
            ],
        )



    # --- Ctrl+C, pulizia staging e avviso privacy (TID 4.4) -------------------

    def test_keyboard_interrupt_during_provider_send_exits_zero(self) -> None:
        secret = "SUPER_SECRET_INT_PROVIDER_123"

        class InterruptProvider:
            def send(self, request: ProviderRequest) -> ProviderResponse:
                raise KeyboardInterrupt()

        res = bridge.run_bridge(
            _base_config(provider="gemini", api_key_env="GEMINI_API_KEY"),
            f"Prompt con {secret}",
            provider=InterruptProvider(),
            output_fn=self.outputs.append,
            solution_root=self.repo,
            staging_dir=self.staging,
            environ={"GEMINI_API_KEY": secret},
        )
        self.assertTrue(res.ok)
        self.assertEqual(res.exit_code, bridge.EXIT_OK)
        self.assertEqual(res.stop_reason, "user_interrupt")
        log_path = self.staging / "ToLlm.txt"
        self.assertTrue(log_path.is_file())
        log_text = log_path.read_text(encoding="utf-8")
        self.assertIn("Ctrl+C", log_text)
        self.assertIn(bridge.GEMINI_PRIVACY_WARNING, log_text)
        self.assertNotIn(secret, log_text)
        self.assertNotIn(secret, self._joined_output())

    def test_keyboard_interrupt_during_context_bundler_exits_one_and_cleans_staging(self) -> None:
        secret = "SUPER_SECRET_INT_BUNDLER_456"
        keep_file = self.staging / "preexisting.txt"
        keep_file.write_text("KEEP-ME\n", encoding="utf-8", newline="\n")
        cr = _make_cr("context-request-ctrlc.md", "ctrlc", ["README.md"])
        provider = MockProvider([cr])

        def interrupting_req_runner(
            request_path: Path,
            *,
            solution_root: Path | None = None,
            output_path: Path | None = None,
            log_file: Path | None = None,
            write_tolllm_log: bool = True,
        ) -> Any:
            assert output_path is not None
            output_path.write_text("PARTIAL BUNDLE", encoding="utf-8", newline="\n")
            if log_file is not None:
                with log_file.open("a", encoding="utf-8", newline="\n") as handle:
                    handle.write(f"partial output key={secret}\n")
            raise KeyboardInterrupt()

        with mock.patch.object(bridge.subprocess, "run", side_effect=_git_clean_runner):
            res = bridge.run_bridge(
                _base_config(),
                "Bundle iniziale",
                provider=provider,
                output_fn=self.outputs.append,
                request_runner=interrupting_req_runner,
                solution_root=self.repo,
                staging_dir=self.staging,
                environ={"TEST_GW_API_KEY": secret},
            )

        self.assertFalse(res.ok)
        self.assertEqual(res.exit_code, bridge.EXIT_ERROR)
        self.assertEqual(res.stop_reason, "user_interrupt")
        joined = self._joined_output().lower()
        self.assertIn("in parte", joined)
        self.assertIn("repository", joined)

        remaining = {p.name for p in self.staging.iterdir()}
        self.assertEqual(remaining, {"preexisting.txt", "ToLlm.txt"})
        self.assertEqual(keep_file.read_text(encoding="utf-8"), "KEEP-ME\n")
        log_text = (self.staging / "ToLlm.txt").read_text(encoding="utf-8")
        self.assertNotIn(secret, log_text)
        self.assertNotIn(secret, self._joined_output())

    def test_keyboard_interrupt_during_zip_script_exits_one_and_cleans_staging(self) -> None:
        secret = "SUPER_SECRET_INT_SCRIPT_789"
        keep_file = self.staging / "preexisting.zip"
        keep_file.write_bytes(b"USER-ZIP")
        v3 = _make_v3_bundle(
            {
                "src/app.py": "x = 1\n",
                ".turbo-ai/temp/FromLlm-ctrlc.py": "print('hi')\n",
            }
        )
        provider = MockProvider([v3])

        def interrupting_zip_runner(
            zip_path: Path,
            *,
            solution_root: Path | None = None,
            log_file: Path | None = None,
            write_tolllm_log: bool = True,
        ) -> Any:
            if log_file is not None:
                with log_file.open("a", encoding="utf-8", newline="\n") as handle:
                    handle.write(f"script output key={secret}\n")
            raise KeyboardInterrupt()

        res = bridge.run_bridge(
            _base_config(),
            "Bundle iniziale",
            provider=provider,
            input_fn=_InputScript(["a"]),
            output_fn=self.outputs.append,
            zip_runner=interrupting_zip_runner,
            solution_root=self.repo,
            staging_dir=self.staging,
            environ={"TEST_GW_API_KEY": secret},
        )

        self.assertFalse(res.ok)
        self.assertEqual(res.exit_code, bridge.EXIT_ERROR)
        self.assertEqual(res.stop_reason, "user_interrupt")
        joined = self._joined_output().lower()
        self.assertIn("repository", joined)
        self.assertIn("in parte", joined)

        remaining = {p.name for p in self.staging.iterdir()}
        self.assertEqual(remaining, {"preexisting.zip", "ToLlm.txt"})
        self.assertEqual(keep_file.read_bytes(), b"USER-ZIP")
        log_text = (self.staging / "ToLlm.txt").read_text(encoding="utf-8")
        self.assertNotIn(secret, log_text)
        self.assertNotIn(secret, self._joined_output())

    def test_process_helpers_kill_tree_and_remove_temp_script_on_ctrlc(self) -> None:
        pfl_mod = bridge._load_local_module("tai_test_pfl_ctrlc", "process-from-llm.py")
        zip_mod = bridge._load_local_module(
            "tai_test_zip_ctrlc",
            "process-zip-and-scripts-from-llm.py",
        )

        class FakeProc:
            pid = 424242

            def __init__(self) -> None:
                self.stdout = self
                self.waited = False

            def __iter__(self) -> Any:
                raise KeyboardInterrupt()

            def wait(self, timeout: float | None = None) -> int:
                self.waited = True
                return -9

            def poll(self) -> int:
                return -9

            def close(self) -> None:
                pass

        fake_proc = FakeProc()
        with (
            mock.patch.object(pfl_mod.subprocess, "Popen", return_value=fake_proc),
            mock.patch.object(pfl_mod, "kill_process_tree") as kill_mock,
        ):
            with self.assertRaises(KeyboardInterrupt):
                pfl_mod._run_bundler_subprocess(
                    ["fake-bundler"],
                    self.repo,
                    {},
                    lambda _line: None,
                    stdin_devnull=True,
                )
        kill_mock.assert_called_once()
        self.assertTrue(fake_proc.waited)

        import zipfile

        temp_zip = self.root / "FromLlm-ctrlc.zip"
        with zipfile.ZipFile(temp_zip, "w") as zf:
            zf.writestr(".turbo-ai/temp/FromLlm-ctrlc.py", "print('x')\n")
        extracted_script = self.repo / ".turbo-ai" / "temp" / "FromLlm-ctrlc.py"
        with mock.patch.object(zip_mod, "invoke_llm_script", side_effect=KeyboardInterrupt()):
            with self.assertRaises(KeyboardInterrupt):
                zip_mod.process_zip_file(
                    temp_zip,
                    solution_root=self.repo,
                    history_dir=self.root / "history",
                    write_tolllm_log=False,
                    timeout_s=30,
                    stdin_devnull=True,
                )
        self.assertFalse(extracted_script.exists())

    def test_staging_cleanup_removes_only_run_files_and_keeps_preexisting(self) -> None:
        old_note = self.staging / "note.txt"
        old_note.write_text("USER-NOTE\n", encoding="utf-8", newline="\n")
        old_bundle = self.staging / "context-bundle-turn-1.md"
        old_bundle.write_text("OLD-BUNDLE\n", encoding="utf-8", newline="\n")
        old_cr = self.staging / "context-request-demo.md"
        old_cr.write_text("OLD-CR\n", encoding="utf-8", newline="\n")
        old_zip = self.staging / "FromLlm-old.zip"
        old_zip.write_bytes(b"OLD-ZIP")

        cr = _make_cr("context-request-demo.md", "demo", ["README.md"])
        v3_reject = _make_v3_bundle({"docs/a.txt": "v1\n"})
        v3_abort = _make_v3_bundle({"docs/a.txt": "v2\n"})
        provider = MockProvider([cr, v3_reject, v3_abort])

        def ok_req(
            request_path: Path,
            *,
            solution_root: Path | None = None,
            output_path: Path | None = None,
            log_file: Path | None = None,
            write_tolllm_log: bool = True,
        ) -> Any:
            assert output_path is not None
            output_path.write_text("RUN-BUNDLE\n", encoding="utf-8", newline="\n")
            return SimpleNamespace(
                ok=True,
                returncode=0,
                request_path=request_path,
                bundle_path=output_path,
                output_lines=[],
                error=None,
            )

        with mock.patch.object(bridge.subprocess, "run", side_effect=_git_clean_runner):
            res = bridge.run_bridge(
                _base_config(),
                "Bundle iniziale",
                provider=provider,
                input_fn=_InputScript(["r", "rifai", "i"]),
                output_fn=self.outputs.append,
                request_runner=ok_req,
                solution_root=self.repo,
                staging_dir=self.staging,
            )

        self.assertTrue(res.ok)
        self.assertEqual(res.exit_code, bridge.EXIT_OK)
        self.assertEqual(res.stop_reason, "user_abort")
        remaining = {p.name for p in self.staging.iterdir()}
        self.assertEqual(
            remaining,
            {"note.txt", "context-bundle-turn-1.md", "context-request-demo.md", "FromLlm-old.zip", "ToLlm.txt"},
        )
        self.assertEqual(old_note.read_text(encoding="utf-8"), "USER-NOTE\n")
        self.assertEqual(old_bundle.read_text(encoding="utf-8"), "OLD-BUNDLE\n")
        self.assertEqual(old_cr.read_text(encoding="utf-8"), "OLD-CR\n")
        self.assertEqual(old_zip.read_bytes(), b"OLD-ZIP")

    def test_staging_cleanup_non_interactive_keeps_unapplied_zip_and_log(self) -> None:
        keep_file = self.staging / "keep.txt"
        keep_file.write_text("KEEP\n", encoding="utf-8", newline="\n")

        cr = _make_cr("context-request-ni.md", "ni", ["README.md"])
        v3 = _make_v3_bundle({"docs/a.txt": "payload\n"})
        provider = MockProvider([cr, v3])

        def ok_req(
            request_path: Path,
            *,
            solution_root: Path | None = None,
            output_path: Path | None = None,
            log_file: Path | None = None,
            write_tolllm_log: bool = True,
        ) -> Any:
            assert output_path is not None
            output_path.write_text("RUN-BUNDLE\n", encoding="utf-8", newline="\n")
            return SimpleNamespace(
                ok=True,
                returncode=0,
                request_path=request_path,
                bundle_path=output_path,
                output_lines=[],
                error=None,
            )

        with mock.patch.object(bridge.subprocess, "run", side_effect=_git_clean_runner):
            res = bridge.run_bridge(
                _base_config(),
                "Bundle iniziale",
                provider=provider,
                output_fn=self.outputs.append,
                request_runner=ok_req,
                solution_root=self.repo,
                staging_dir=self.staging,
                non_interactive=True,
            )

        self.assertTrue(res.ok)
        self.assertEqual(res.stop_reason, "zip_mitm_non_interactive")
        assert res.last_classification is not None
        assert res.last_classification.staged_zip_path is not None
        kept_zip_name = Path(res.last_classification.staged_zip_path).name
        remaining = {p.name for p in self.staging.iterdir()}
        self.assertEqual(remaining, {"keep.txt", "ToLlm.txt", kept_zip_name})
        self.assertTrue(Path(res.last_classification.staged_zip_path).is_file())

    def test_gemini_privacy_warning_and_no_key_in_transcript(self) -> None:
        api_key = "GEMINI_FAKE_PRIVACY_TEST_KEY_2026"
        out_gemini: list[str] = []
        res_g = bridge.run_bridge(
            _base_config(provider="gemini", api_key_env="GEMINI_API_KEY"),
            f"Richiesta con chiave {api_key}",
            provider=MockProvider([f"Risposta echo {api_key}"]),
            output_fn=out_gemini.append,
            solution_root=self.repo,
            staging_dir=self.staging,
            non_interactive=True,
            environ={"GEMINI_API_KEY": api_key},
        )
        self.assertTrue(res_g.ok)
        joined_g = "\n".join(out_gemini)
        log_g = (self.staging / "ToLlm.txt").read_text(encoding="utf-8")
        self.assertIn(bridge.GEMINI_PRIVACY_WARNING, joined_g)
        self.assertIn(bridge.GEMINI_PRIVACY_WARNING, log_g)
        self.assertIn("free tier", log_g.lower())
        self.assertIn("prompt", log_g.lower())
        self.assertIn("codice", log_g.lower())
        self.assertIn("risposte", log_g.lower())
        self.assertNotIn(api_key, joined_g)
        self.assertNotIn(api_key, log_g)
        self.assertNotIn(api_key, json.dumps(res_g.messages))

        mock_staging = self.root / "staging_mock"
        mock_staging.mkdir()
        out_mock: list[str] = []
        res_m = bridge.run_bridge(
            _base_config(provider="mock"),
            "Richiesta mock",
            provider=MockProvider(["Risposta ok"]),
            output_fn=out_mock.append,
            solution_root=self.repo,
            staging_dir=mock_staging,
            non_interactive=True,
        )
        self.assertTrue(res_m.ok)
        self.assertNotIn(bridge.GEMINI_PRIVACY_WARNING, "\n".join(out_mock))

    def test_cli_keyboard_interrupt_returns_zero(self) -> None:
        cfg_path = self.root / "gateway-config.json"
        cfg_path.write_text(
            json.dumps(
                {
                    "provider": "mock",
                    "model": "mock-model",
                    "api_key_env": "TEST_GW_API_KEY",
                    "max_auto_context_turns": 2,
                    "max_consecutive_fix_attempts": 1,
                    "http_timeout_s": 30,
                    "retry_max": 1,
                    "free_tier_privacy_ack": True,
                }
            ),
            encoding="utf-8",
            newline="\n",
        )
        with mock.patch.object(bridge, "run_bridge", side_effect=KeyboardInterrupt()):
            rc = bridge.main(
                ["--config", str(cfg_path), "--prompt", "ciao"],
                provider=MockProvider(["ok"]),
                output_fn=self.outputs.append,
            )
        self.assertEqual(rc, bridge.EXIT_OK)

if __name__ == "__main__":
    unittest.main()