tid: 4.1
## Cosa cambia
- Delivery V3 del canale G: i blocchi file usano `<<<FILE path="...">>>` ... `<<<END FILE>>>` senza `bytes=`/`sha256=` lato modello; il classificatore continua a verificarli se presenti.
- Separata la redazione letterale (`redact_secrets`) da quella a pattern (`redact_patterns`, con `redact` retrocompatibile) in `provider_api.py` v1.1.
- `gateway-bridge.py` v1.1 applica la sola redazione letterale su contenuti e anteprima MitM, mantenendo i pattern su log, errori ed esiti.
## Per chi
Sviluppatori e operatori del canale G.
## File e comandi toccati
- `.turbo-ai/skills/G/turbo-core.md` (`1.1.0`), `.ai-context/spec/channel-g-contract.md` (§3).
- `.turbo-ai/artifacts/provider_api.py` (`1.1`), `.turbo-ai/artifacts/gateway-bridge.py` (`1.1`).
- `ToolsTests/UnitTests/GatewayApi/test_provider_api.py`, `GatewayBridge/test_gateway_bridge_e2e.py`, `GatewayBridge/test_gateway_bridge_fsm.py`.
## Decisioni e motivo
- Rimosso obbligo `bytes=`/`sha256=` lato LLM (non affidabili senza esecuzione di codice) e disaccoppiata redazione contenuti/log per evitare corruzioni tipo `Authorization = [REDACTED]` o `Bearer [REDACTED]` nel codice applicato.
## Documenti da aggiornare
- `Documentation/Changelog.md`, documentazione operativa/expert KB canale G (in task di chiusura milestone).