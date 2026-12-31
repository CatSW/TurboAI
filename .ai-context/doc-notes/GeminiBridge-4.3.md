tid: 4.3
## Cosa cambia
Introdotto gate MitM `SENSITIVE_CONTEXT_GATE` (`[A]pprova / [I]nterrompi`) in `gateway-bridge.py` (`v1.3`) prima di `ContextBundler.exe` (denylist `.env`, `.env.*`, `secrets.json`, `appsettings*.json`, `*.pfx`, `*.pem`, `*.key`, `.git/`, `git check-ignore` fail-closed) e dopo `ContextBundler.exe` su `# SecretWarnings` (solo path e avvisi redatti, mai valori). Con `--non-interactive`: uscita pulita `exit 0` senza invio.
## Per chi
Sia utenti sia sviluppatori del canale `G`.
## File e comandi toccati
`.turbo-ai/artifacts/gateway-bridge.py` (`v1.3`), `.ai-context/spec/channel-g-contract.md` (§2, §3, §7), `ToolsTests/UnitTests/GatewayBridge/test_gateway_bridge_fsm.py`.
## Decisioni e motivo
Discovery reale su `ContextBundler.exe` V1.7.0.0: exit `0` con `# SecretWarnings`, exit `2` con `# ExcludedEntries` (bundle comunque scritto); file sensibili e git-ignored non sono esclusi dal bundler, quindi il gate pre-bundler e fail-closed su errori/assenza `git` e' indispensabile.
## Documenti da aggiornare
Manuale utente canale `G` e riferimento sicurezza/privacy sul gate MitM e su `--non-interactive`.
