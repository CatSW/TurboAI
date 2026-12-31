#!/usr/bin/env python3
# Copyright (c) 2026 Stefano Vesco (IK0VCK) - CatSW. All rights reserved.
# Licensed under the MIT License. See LICENSE file in the project root for full license information.
"""Suite di integrazione end-to-end offline per gateway-bridge.py e gateway-bridge.cmd."""
from __future__ import annotations

import hashlib
import importlib.util
import os
import re
import sys
import tempfile
import unittest
import zipfile
from pathlib import Path
from types import ModuleType
from typing import Any
from unittest import mock

REPO_ROOT = Path(__file__).resolve().parents[3]
UTILITY_ROOT = REPO_ROOT / ".turbo-ai"
ARTIFACTS_DIR = UTILITY_ROOT / "artifacts"
BRIDGE_PATH = ARTIFACTS_DIR / "gateway-bridge.py"
MOCK_PROVIDER_PATH = ARTIFACTS_DIR / "providers" / "mock.py"
WRAPPER_CMD_PATH = UTILITY_ROOT / "gateway-bridge.cmd"


def _load_module(alias: str, path: Path) -> ModuleType:
    if str(ARTIFACTS_DIR) not in sys.path:
        sys.path.insert(0, str(ARTIFACTS_DIR))
    spec = importlib.util.spec_from_file_location(alias, path)
    if spec is None or spec.loader is None:
        raise RuntimeError(f"Impossibile creare spec importlib per {path}")
    module = importlib.util.module_from_spec(spec)
    sys.modules[alias] = module
    try:
        spec.loader.exec_module(module)
    except Exception:
        sys.modules.pop(alias, None)
        raise
    return module


gateway_bridge = _load_module("tai_e2e_gateway_bridge", BRIDGE_PATH)
mock_provider_mod = _load_module("tai_e2e_mock_provider", MOCK_PROVIDER_PATH)


def _make_config(
    *,
    max_auto_context_turns: int = 2,
    max_consecutive_fix_attempts: int = 2,
) -> dict[str, Any]:
    return {
        "provider": "mock",
        "model": "mock-e2e-model",
        "api_key_env": "TAI_E2E_FAKE_KEY",
        "max_auto_context_turns": max_auto_context_turns,
        "max_consecutive_fix_attempts": max_consecutive_fix_attempts,
        "http_timeout_s": 30,
        "retry_max": 0,
        "free_tier_privacy_ack": False,
    }


def _make_v3_bundle(entries: dict[str, str]) -> str:
    lines = [
        "# CONTEXT BUNDLE",
        "# BundleFormatVersion: 3",
        "# Generated: 2026-12-31 00:00:00",
    ]
    for rel_path, content in entries.items():
        raw = content.encode("utf-8")
        sha = hashlib.sha256(raw).hexdigest()
        lines.append(f'<<<FILE path="{rel_path}" bytes="{len(raw)}" sha256="{sha}">>>')
        lines.append(content)
        lines.append("<<<END FILE>>>")
    return "\n".join(lines) + "\n"


def _make_v3_bundle_no_hash(entries: dict[str, str]) -> str:
    lines = [
        "# CONTEXT BUNDLE",
        "# BundleFormatVersion: 3",
        "# Generated: 2026-12-31 00:00:00",
    ]
    for rel_path, content in entries.items():
        lines.append(f'<<<FILE path="{rel_path}">>>')
        lines.append(content)
        lines.append("<<<END FILE>>>")
    return "\n".join(lines) + "\n"


def _create_dummy_zip(zip_path: Path, entries: dict[str, bytes]) -> None:
    zip_path.parent.mkdir(parents=True, exist_ok=True)
    with zipfile.ZipFile(zip_path, "w", compression=zipfile.ZIP_DEFLATED) as zf:
        for name, data in entries.items():
            zf.writestr(name, data)


class TestGatewayBridgeE2E(unittest.TestCase):
    """Test end-to-end offline con gateway-bridge + gateway_classifier + process_zip_file reale."""

    def test_e2e_v3_approve_executes_real_zip_archives_and_cleans_script(self) -> None:
        with tempfile.TemporaryDirectory(prefix="tai-e2e-ok-") as tmp_raw:
            tmp_root = Path(tmp_raw).resolve()
            solution_root = tmp_root / "repo"
            staging_dir = tmp_root / "staging"
            solution_root.mkdir(parents=True)
            staging_dir.mkdir(parents=True)

            sample_file = solution_root / "src" / "sample.txt"
            sample_file.parent.mkdir(parents=True)
            sample_file.write_text("old line\nkeep line\n", encoding="utf-8", newline="\n")

            script_rel = ".turbo-ai/temp/FromLlm-e2e-ok.py"
            script_body = (
                "from pathlib import Path\n"
                "marker = Path.cwd() / 'e2e_marker.txt'\n"
                "marker.write_text('script-eseguito-ok\\n', encoding='utf-8', newline='\\n')\n"
                "print('E2E OK: verificato èàù')\n"
            )
            v3_text = _make_v3_bundle(
                {
                    "src/sample.txt": "new line\nkeep line\n",
                    script_rel: script_body,
                }
            )
            provider = mock_provider_mod.MockProvider([v3_text])
            outputs: list[str] = []
            prompts: list[str] = []

            def fake_input(prompt: str) -> str:
                prompts.append(prompt)
                return "A"

            result = gateway_bridge.run_bridge(
                _make_config(),
                "Applica patch E2E",
                provider=provider,
                input_fn=fake_input,
                output_fn=outputs.append,
                solution_root=solution_root,
                staging_dir=staging_dir,
            )

            self.assertTrue(result.ok, msg=f"result.error={result.error}")
            self.assertEqual(result.exit_code, gateway_bridge.EXIT_OK)
            self.assertEqual(result.final_state, gateway_bridge.BridgeState.APPLY_APPROVED_ZIP)
            self.assertEqual(result.stop_reason, "zip_applied_ok")
            self.assertEqual(result.turns, 1)
            self.assertEqual(result.applied_zip_count, 1)
            self.assertEqual(result.consecutive_fix_attempts, 0)
            self.assertEqual(result.staging_dir, staging_dir.resolve())
            self.assertIn(gateway_bridge.BridgeState.ZIP_DELIVERY_MITM, result.state_history)
            self.assertEqual(len(prompts), 1)
            self.assertEqual(len(provider.requests), 1)

            joined_out = "\n".join(outputs)
            self.assertIn("-old line", joined_out)
            self.assertIn("+new line", joined_out)
            self.assertIn("E2E OK: verificato èàù", joined_out)
            self.assertIn("SCRIPT OPERATIVO COMPLETO (NON TRONCATO)", joined_out)

            # File modificato dallo ZIP e file creato dallo script reale
            self.assertEqual(sample_file.read_text(encoding="utf-8"), "new line\nkeep line\n")
            marker_file = solution_root / "e2e_marker.txt"
            self.assertTrue(marker_file.is_file())
            self.assertEqual(marker_file.read_text(encoding="utf-8"), "script-eseguito-ok\n")

            # T2.3: script estratto rimosso in finally
            self.assertFalse((solution_root / script_rel).exists())

            # T1.1: ZIP archiviato in history dentro solution_root
            history_dir = solution_root / ".turbo-ai" / "history"
            archived_zips = sorted(history_dir.glob("FromLlm-turn-1-*.zip"))
            self.assertEqual(len(archived_zips), 1)
            with zipfile.ZipFile(archived_zips[0]) as zf:
                names = set(zf.namelist())
            self.assertIn("src/sample.txt", names)
            self.assertIn(script_rel, names)

            # Log di staging isolato con output reale dello script e post-azioni
            staging_log = staging_dir / "ToLlm.txt"
            self.assertTrue(staging_log.is_file())
            log_text = staging_log.read_text(encoding="utf-8")
            self.assertIn("E2E OK: verificato èàù", log_text)
            self.assertIn("ZIP archiviato in history (T1.1)", log_text)
            self.assertIn("Script estratto eliminato (T2.3)", log_text)

    def test_e2e_fix_after_fail_real_script_redacts_secret_and_requires_second_mitm(self) -> None:
        with tempfile.TemporaryDirectory(prefix="tai-e2e-fix-") as tmp_raw:
            tmp_root = Path(tmp_raw).resolve()
            solution_root = tmp_root / "repo"
            staging_dir = tmp_root / "staging"
            solution_root.mkdir(parents=True)
            staging_dir.mkdir(parents=True)

            secret_value = "TAI_DUMMY_SECRET_TOKEN_987654"
            leaked_secret = "TAI_DUMMY_LEAKED_STDERR_654321"
            script1_rel = ".turbo-ai/temp/FromLlm-e2e-fail.py"
            script1_body = (
                "import os\n"
                "import sys\n"
                "print('FIX_STDOUT_DIAG: verifica fallita')\n"
                "print('FIX_API_KEY_PRESENT=' + str('TAI_E2E_FAKE_KEY' in os.environ))\n"
                "tok = os.environ.get('TAI_E2E_STDERR_LEAK', '')\n"
                "print(f'FIX_STDERR_DIAG: dettaglio errore secret={tok}', file=sys.stderr)\n"
                "sys.exit(1)\n"
            )
            script2_rel = ".turbo-ai/temp/FromLlm-e2e-pass.py"
            script2_body = (
                "from pathlib import Path\n"
                "Path('patched_ok.txt').write_text('ok-after-fix\\n', encoding='utf-8', newline='\\n')\n"
                "print('FIX_PASS: tentativo 2 ok')\n"
            )

            v3_turn1 = _make_v3_bundle(
                {
                    "src/attempt1.txt": "attempt 1\n",
                    script1_rel: script1_body,
                }
            )
            v3_turn2 = _make_v3_bundle(
                {
                    "src/attempt2.txt": "attempt 2\n",
                    script2_rel: script2_body,
                }
            )
            provider = mock_provider_mod.MockProvider([v3_turn1, v3_turn2])
            outputs: list[str] = []
            prompts: list[str] = []

            def fake_input(prompt: str) -> str:
                prompts.append(prompt)
                return "A"

            with mock.patch.dict(
                os.environ,
                {"TAI_E2E_FAKE_KEY": secret_value, "TAI_E2E_STDERR_LEAK": leaked_secret},
                clear=False,
            ):
                result = gateway_bridge.run_bridge(
                    _make_config(max_consecutive_fix_attempts=2),
                    "Avvia flusso fix-after-fail",
                    provider=provider,
                    input_fn=fake_input,
                    output_fn=outputs.append,
                    solution_root=solution_root,
                    staging_dir=staging_dir,
                    environ={"TAI_E2E_FAKE_KEY": secret_value},
                    secrets=(leaked_secret,),
                )

            self.assertTrue(result.ok, msg=f"result.error={result.error}")
            self.assertEqual(result.exit_code, gateway_bridge.EXIT_OK)
            self.assertEqual(result.final_state, gateway_bridge.BridgeState.APPLY_APPROVED_ZIP)
            self.assertEqual(result.stop_reason, "zip_applied_ok")
            self.assertEqual(result.turns, 2)
            self.assertEqual(result.consecutive_fix_attempts, 1)
            self.assertEqual(result.applied_zip_count, 1)

            # Doppio stop MitM obbligatorio: mai bypassato nel loop fix-after-fail
            self.assertEqual(
                result.state_history.count(gateway_bridge.BridgeState.ZIP_DELIVERY_MITM),
                2,
            )
            self.assertEqual(
                result.state_history.count(gateway_bridge.BridgeState.APPLY_APPROVED_ZIP),
                2,
            )
            self.assertIn(gateway_bridge.BridgeState.SEND_TO_LLM_AUTO, result.state_history)
            self.assertEqual(len(prompts), 2)
            self.assertEqual(len(provider.requests), 2)

            # Verifica re-invio dell'output stdout/stderr di staging redatto al MockProvider
            followup_msg = provider.requests[1].messages[-1]
            self.assertEqual(followup_msg["role"], "user")
            followup_text = followup_msg["content"]
            self.assertIn("[AUTO FIX-AFTER-FAIL]", followup_text)
            self.assertIn("exit code 1", followup_text)
            self.assertIn("FIX_STDOUT_DIAG: verifica fallita", followup_text)
            self.assertIn("FIX_API_KEY_PRESENT=False", followup_text)
            self.assertIn("FIX_STDERR_DIAG: dettaglio errore secret=[REDACTED]", followup_text)
            self.assertNotIn(secret_value, followup_text)
            self.assertNotIn(leaked_secret, followup_text)

            # Verifica redazione anche in output console e ToLlm.txt di staging
            staging_log = staging_dir / "ToLlm.txt"
            log_text = staging_log.read_text(encoding="utf-8")
            self.assertIn("FIX_STDOUT_DIAG: verifica fallita", log_text)
            self.assertIn("FIX_API_KEY_PRESENT=False", log_text)
            self.assertIn("FIX_STDERR_DIAG: dettaglio errore secret=[REDACTED]", log_text)
            self.assertIn("FIX_PASS: tentativo 2 ok", log_text)
            self.assertNotIn(secret_value, log_text)
            self.assertNotIn(leaked_secret, log_text)
            joined_console = "\n".join(outputs)
            self.assertNotIn(secret_value, joined_console)
            self.assertNotIn(leaked_secret, joined_console)

            # Verifica file prodotti dal secondo ZIP e pulizia di entrambi gli script (T2.3)
            self.assertTrue((solution_root / "src" / "attempt2.txt").is_file())
            self.assertEqual(
                (solution_root / "patched_ok.txt").read_text(encoding="utf-8"),
                "ok-after-fix\n",
            )
            self.assertFalse((solution_root / script1_rel).exists())
            self.assertFalse((solution_root / script2_rel).exists())

            # Entrambi gli ZIP archiviati in history/
            history_dir = solution_root / ".turbo-ai" / "history"
            archived_zips = sorted(history_dir.glob("FromLlm-turn-*.zip"))
            self.assertEqual(len(archived_zips), 2)

            # Entrambi gli script mostrati integralmente prima di approvare
            joined_out = "\n".join(outputs)
            self.assertIn(script1_rel, joined_out)
            self.assertIn(script2_rel, joined_out)

    def test_downloads_sentinels_are_never_read_modified_or_truncated(self) -> None:
        with tempfile.TemporaryDirectory(prefix="tai-e2e-dl-") as tmp_raw:
            tmp_root = Path(tmp_raw).resolve()
            fake_home = tmp_root / "home"
            fake_downloads = fake_home / "Downloads"
            solution_root = tmp_root / "repo"
            staging_dir = tmp_root / "staging"
            for d in (fake_downloads, solution_root, staging_dir):
                d.mkdir(parents=True)

            sentinel_tolllm = fake_downloads / "ToLlm.txt"
            sentinel_tolllm_bytes = b"SENTINELLA_TOLLM_NON_TOCCARE\nriga-2\n"
            sentinel_tolllm.write_bytes(sentinel_tolllm_bytes)

            other_zip = fake_downloads / "FromLlm-other.zip"
            _create_dummy_zip(
                other_zip,
                {
                    "SHOULD_NOT_EXIST.txt": b"estraneo",
                    ".turbo-ai/temp/FromLlm-other.py": b"raise RuntimeError('mai eseguire')\n",
                },
            )
            other_zip_bytes = other_zip.read_bytes()

            other_cr = fake_downloads / "context-request-other.md"
            other_cr_bytes = b"# files needed for unrelated\nsrc/non-esistente.txt\n"
            other_cr.write_bytes(other_cr_bytes)

            # Forza mtime piu' recente sui file estranei in Downloads
            future_ts = sentinel_tolllm.stat().st_mtime + 120.0
            for p in (other_zip, other_cr):
                os.utime(p, (future_ts, future_ts))

            before_stats = {
                sentinel_tolllm: (sentinel_tolllm_bytes, sentinel_tolllm.stat().st_mtime_ns),
                other_zip: (other_zip_bytes, other_zip.stat().st_mtime_ns),
                other_cr: (other_cr_bytes, other_cr.stat().st_mtime_ns),
            }

            v3_text = _make_v3_bundle(
                {
                    "isolated_ok.txt": "da staging\n",
                    ".turbo-ai/temp/FromLlm-isolated.py": "print('ISOLATED_OK')\n",
                }
            )
            provider = mock_provider_mod.MockProvider([v3_text])
            zip_mod = gateway_bridge._load_local_module(
                "tai_gw_bridge_process_zip",
                "process-zip-and-scripts-from-llm.py",
            )

            env_patch = {"HOME": str(fake_home), "USERPROFILE": str(fake_home)}
            with (
                mock.patch.dict(os.environ, env_patch, clear=False),
                mock.patch.object(gateway_bridge, "_get_downloads_dir", return_value=fake_downloads),
                mock.patch.object(zip_mod, "DOWNLOADS_PATH", fake_downloads),
                mock.patch.object(zip_mod, "TO_LLM_PATH", sentinel_tolllm),
            ):
                result = gateway_bridge.run_bridge(
                    _make_config(),
                    "Test isolamento Downloads",
                    provider=provider,
                    input_fn=lambda _prompt: "A",
                    output_fn=lambda _msg: None,
                    solution_root=solution_root,
                    staging_dir=staging_dir,
                )

                # staging_dir dentro Downloads deve essere rifiutato (config error)
                bad_cfg_path = tmp_root / "mock-config.json"
                bad_cfg_path.write_text(
                    '{"provider":"mock","model":"mock-e2e","api_key_env":"TAI_E2E_FAKE_KEY",'
                    '"max_auto_context_turns":1,"max_consecutive_fix_attempts":1,'
                    '"http_timeout_s":10,"retry_max":0,"free_tier_privacy_ack":false}\n',
                    encoding="utf-8",
                )
                rc_bad = gateway_bridge.main(
                    [
                        "--config",
                        str(bad_cfg_path),
                        "--prompt",
                        "ping",
                        "--staging-dir",
                        str(fake_downloads / "nested"),
                    ],
                    provider=mock_provider_mod.MockProvider(["ok"]),
                    output_fn=lambda _msg: None,
                    solution_root=solution_root,
                )

            self.assertTrue(result.ok, msg=f"result.error={result.error}")
            self.assertEqual(result.exit_code, gateway_bridge.EXIT_OK)
            self.assertEqual(rc_bad, gateway_bridge.EXIT_CONFIG_ERROR)

            # Applicato solo il payload di staging, mai FromLlm-other.zip
            self.assertTrue((solution_root / "isolated_ok.txt").is_file())
            self.assertFalse((solution_root / "SHOULD_NOT_EXIST.txt").exists())

            # Il log di staging contiene ISOLATED_OK
            staging_log = (staging_dir / "ToLlm.txt").read_text(encoding="utf-8")
            self.assertIn("ISOLATED_OK", staging_log)

            # Tutte le sentinelle in fake Downloads sono rimaste identiche per byte e mtime_ns
            for path, (exp_bytes, exp_mtime_ns) in before_stats.items():
                self.assertTrue(path.is_file(), msg=f"Sentinella scomparsa: {path}")
                self.assertEqual(path.read_bytes(), exp_bytes, msg=f"Sentinella alterata: {path}")
                self.assertEqual(
                    path.stat().st_mtime_ns,
                    exp_mtime_ns,
                    msg=f"Sentinella toccata (mtime cambiato): {path}",
                )

    def test_gateway_bridge_cmd_format_and_conventions(self) -> None:
        self.assertTrue(
            WRAPPER_CMD_PATH.is_file(),
            msg=f"Wrapper mancante: {WRAPPER_CMD_PATH}",
        )
        raw = WRAPPER_CMD_PATH.read_bytes()
        self.assertTrue(raw, msg="gateway-bridge.cmd e' vuoto.")
        self.assertFalse(raw.startswith(b"\xef\xbb\xbf"), msg="Non deve avere UTF-8 BOM.")

        # Verifica CRLF rigoroso: nessun LF o CR isolato
        self.assertIn(b"\r\n", raw, msg="gateway-bridge.cmd deve usare terminatori CRLF.")
        without_crlf = raw.replace(b"\r\n", b"")
        self.assertNotIn(b"\n", without_crlf, msg="Rilevato bare LF in gateway-bridge.cmd.")
        self.assertNotIn(b"\r", without_crlf, msg="Rilevato bare CR in gateway-bridge.cmd.")

        text = raw.decode("utf-8", errors="strict")
        lines = [line.strip() for line in text.splitlines() if line.strip()]

        required_exact = [
            "@echo off",
            "chcp 65001 >nul",
            'set "PYTHONUTF8=1"',
            'set "PYTHONIOENCODING=utf-8"',
            'python "%~dp0artifacts\\gateway-bridge.py" %*',
            "exit /b %ERRORLEVEL%",
        ]
        for expected in required_exact:
            self.assertIn(
                expected,
                lines,
                msg=f"Direttiva obbligatoria mancante in gateway-bridge.cmd: {expected!r}",
            )

        # Verifica assenza di path assolute o username/Downloads hardcoded
        self.assertIsNone(
            re.search(r"[A-Za-z]:\\", text),
            msg="Trovata path assoluta Windows hardcoded in gateway-bridge.cmd.",
        )
        for forbidden in ("/Users/", "/home/", "Downloads"):
            self.assertNotIn(
                forbidden.lower(),
                text.lower(),
                msg=f"Riferimento hardcoded non consentito ({forbidden!r}) in gateway-bridge.cmd.",
            )


    def test_e2e_v3_no_hash_preserves_csharp_auth_and_redacts_literal_secret(self) -> None:
        with tempfile.TemporaryDirectory(prefix="tai-e2e-nohash-") as tmp_raw:
            tmp_root = Path(tmp_raw).resolve()
            solution_root = tmp_root / "repo"
            staging_dir = tmp_root / "staging"
            solution_root.mkdir(parents=True)
            staging_dir.mkdir(parents=True)

            secret_value = "TAI_LITERAL_API_KEY_41_TEST"
            cs_body = (
                "using System.Net.Http.Headers;\n"
                "public static class AuthSetup {\n"
                "    // Nota: invia un Bearer token standard.\n"
                "    public static void Apply(System.Net.Http.HttpClient client, string token) {\n"
                '        client.DefaultRequestHeaders.Authorization = new AuthenticationHeaderValue("Bearer", token);\n'
                f'        var debugKey = "{secret_value}";\n'
                "    }\n"
                "}"
            )
            initial_bundle = (
                "Contesto C# iniziale:\n"
                'client.DefaultRequestHeaders.Authorization = new AuthenticationHeaderValue("Bearer", token);\n'
                "La chiamata usa un Bearer token nella richiesta.\n"
                f"Segreto da oscurare: {secret_value}\n"
            )
            v3_text = _make_v3_bundle_no_hash({"src/AuthSetup.cs": cs_body})
            provider = mock_provider_mod.MockProvider([v3_text])
            outputs: list[str] = []

            result = gateway_bridge.run_bridge(
                _make_config(),
                initial_bundle,
                provider=provider,
                input_fn=lambda _prompt: "A",
                output_fn=outputs.append,
                solution_root=solution_root,
                staging_dir=staging_dir,
                environ={"TAI_E2E_FAKE_KEY": secret_value},
            )

            self.assertTrue(result.ok, msg=f"result.error={result.error}")
            self.assertEqual(result.exit_code, gateway_bridge.EXIT_OK)
            self.assertEqual(result.final_state, gateway_bridge.BridgeState.APPLY_APPROVED_ZIP)
            self.assertEqual(result.stop_reason, "zip_applied_ok")
            self.assertIn(gateway_bridge.BridgeState.ZIP_DELIVERY_MITM, result.state_history)

            # Bundle iniziale inviato: sorgente C# e prosa integri, segreto letterale redatto
            sent_initial = provider.requests[0].messages[0]["content"]
            self.assertIn(
                'client.DefaultRequestHeaders.Authorization = new AuthenticationHeaderValue("Bearer", token);',
                sent_initial,
            )
            self.assertIn("Bearer token nella richiesta", sent_initial)
            self.assertIn("[REDACTED]", sent_initial)
            self.assertNotIn(secret_value, sent_initial)

            # File applicato byte per byte (con solo segreto letterale redatto)
            expected_applied = cs_body.replace(secret_value, "[REDACTED]")
            applied_path = solution_root / "src" / "AuthSetup.cs"
            self.assertTrue(applied_path.is_file())
            self.assertEqual(applied_path.read_bytes(), expected_applied.encode("utf-8"))

            # Anteprima MitM: mostra esattamente cio' che viene applicato (no pattern redaction)
            joined_out = "\n".join(outputs)
            self.assertIn(
                'client.DefaultRequestHeaders.Authorization = new AuthenticationHeaderValue("Bearer", token);',
                joined_out,
            )
            self.assertIn("Bearer token standard", joined_out)
            self.assertNotIn(secret_value, joined_out)
            self.assertIn('var debugKey = "[REDACTED]";', joined_out)

            # Log persistito: mantiene la redazione a pattern e non contiene il segreto letterale
            log_text = (staging_dir / "ToLlm.txt").read_text(encoding="utf-8")
            self.assertNotIn(secret_value, log_text)
            self.assertIn("Authorization = [REDACTED]", log_text)
            self.assertIn("Bearer [REDACTED]", log_text)

    def test_e2e_v3_without_end_file_is_ambiguous_fail_safe(self) -> None:
        cases = [
            (
                "single_unclosed",
                "# CONTEXT BUNDLE\n# BundleFormatVersion: 3\n"
                '<<<FILE path="src/unclosed.txt">>>\ncontenuto senza chiusura\n',
            ),
            (
                "two_files_first_unclosed",
                "# CONTEXT BUNDLE\n# BundleFormatVersion: 3\n"
                '<<<FILE path="src/first.txt">>>\nprima riga\n'
                '<<<FILE path="src/second.txt">>>\nseconda riga\n<<<END FILE>>>\n',
            ),
        ]
        for label, bad_v3 in cases:
            with self.subTest(case=label):
                with tempfile.TemporaryDirectory(prefix="tai-e2e-amb-") as tmp_raw:
                    tmp_root = Path(tmp_raw).resolve()
                    solution_root = tmp_root / "repo"
                    staging_dir = tmp_root / "staging"
                    solution_root.mkdir(parents=True)
                    staging_dir.mkdir(parents=True)

                    provider = mock_provider_mod.MockProvider([bad_v3])
                    result = gateway_bridge.run_bridge(
                        _make_config(),
                        "Test V3 senza END FILE",
                        provider=provider,
                        input_fn=lambda _prompt: "A",
                        output_fn=lambda _msg: None,
                        solution_root=solution_root,
                        staging_dir=staging_dir,
                    )

                    self.assertFalse(result.ok)
                    self.assertEqual(result.exit_code, gateway_bridge.EXIT_AMBIGUOUS)
                    self.assertEqual(result.final_state, gateway_bridge.BridgeState.AMBIGUOUS_FAIL_SAFE)
                    self.assertEqual(result.applied_zip_count, 0)
                    self.assertFalse((solution_root / "src").exists())


if __name__ == "__main__":
    unittest.main()