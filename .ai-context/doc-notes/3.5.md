tid: 3.5
## Cosa cambia
Tracciamento deterministico `[TAI-OUTCOME]` dell'esito delle operazioni critiche in `tai-state.py` e `startup-llm-session.py` verso `ToLlm.txt`.
## Per chi
both
## File e comandi toccati
.turbo-ai/artifacts/tai-state.py; .turbo-ai/artifacts/startup-llm-session.py; .ai-context/doc-notes/3.5.md.
## Decisioni e motivo
Formattazione uniforme di stato, exit code, diagnostiche `Sxx`/`Nxx` e dettagli per rendere verificabile l'esito nel flusso e watcher `ToLlm`.
## Documenti da aggiornare
Documentation/Changelog.md e TDM (allineamento documentazione M3).
