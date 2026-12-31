tid: 4.4
## Cosa cambia
- `gateway-bridge.py` (`v1.4`): gestione `KeyboardInterrupt` (exit `0` su `provider.send`/verifica sensibile/CLI, exit `1` con avviso di possibile modifica parziale su `ContextBundler`/script), cleanup staging dei soli file creati dalla run e avviso privacy `GEMINI_PRIVACY_WARNING` all'avvio con `provider == "gemini"`.
## Per chi
- Entrambi (utente e sviluppatore).
## File e comandi toccati
- `.turbo-ai/artifacts/gateway-bridge.py` (`v1.4`), `ToolsTests/UnitTests/GatewayBridge/test_gateway_bridge_fsm.py` (`34` test FSM).
## Decisioni e motivo
- Conservato `ToLlm.txt` (sempre redatto), lo ZIP non applicato in `--non-interactive` e ogni file preesistente in `--staging-dir` (tracciamento esplicito + `_snapshot_staging_files`/`_unique_staging_file`); terminazione albero processi e rimozione script in `.turbo-ai/temp/` riusano `kill_process_tree()` e `finally` (`T2.3`) di `process-from-llm.py` / `process-zip-and-scripts-from-llm.py`.
## Documenti da aggiornare
- Documentazione canale `G` e `Documentation/Changelog.md` (`4.5`/`4.6`): exit code `Ctrl+C`, regole cleanup staging e avviso privacy free tier.