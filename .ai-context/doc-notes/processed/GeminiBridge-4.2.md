tid: 4.2
## Cosa cambia
- Aggiunti guardrail opzionali (`exclude_env`, `timeout_s`, `stdin_devnull`) e helper `kill_process_tree()` ai sottoprocessi di script ZIP e `ContextBundler`, lasciando invariati i default per `AB`, `B`, `C`.
- Aggiunta chiave facoltativa `script_timeout_s` (int > 0, default `600`) in `gateway_config.py`; il bridge `G` esclude `api_key_env`, imposta `stdin=DEVNULL` e applica `script_timeout_s`.
## Per chi
- Utente e sviluppatore del canale `G`.
## File e comandi toccati
- `.turbo-ai/artifacts/process-zip-and-scripts-from-llm.py`, `.turbo-ai/artifacts/process-from-llm.py`, `.turbo-ai/artifacts/gateway_config.py`, `.turbo-ai/artifacts/gateway-bridge.py`
- `ToolsTests/UnitTests/GatewayPipeline/test_process_zip_api.py`, `ToolsTests/UnitTests/GatewayPipeline/test_process_from_llm_api.py`, `ToolsTests/UnitTests/GatewayConfig/test_gateway_config.py`, `ToolsTests/UnitTests/GatewayBridge/test_gateway_bridge_e2e.py`
## Decisioni e motivo
- Su timeout (exit code `124`, messaggio `TIMEOUT:` in `output_lines`) termina l'intero albero processi (`taskkill /T /F` su Windows, `os.killpg` su POSIX) via thread reader + coda con scadenza monotonica per non bloccarsi su figli silenziosi.
## Documenti da aggiornare
- `.ai-context/spec/channel-g-contract.md`, `Documentation/Changelog.md`.