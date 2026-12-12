tid: 3.7
## Cosa cambia
Aggiunto il ruolo base `documenter`, il supporto parametrico `documenter:<plug-in>`, la discovery dinamica dei plug-in in `.turbo-ai/aux-skills/documenters/` e il plug-in iniziale `database.md`.
## Per chi
both
## File e comandi toccati
.turbo-ai/skills/default/documenter.md; .turbo-ai/aux-skills/documenters/database.md; .turbo-ai/artifacts/tai-state.py; .turbo-ai/artifacts/startup-llm-session.py; .turbo-ai/skills/default/plan-definer.md; .turbo-ai/skills/default/plan-updater.md.
## Decisioni e motivo
Mantenuta esplicita la lista dei ruoli base, abilitato `advance` per `documenter` (senza cambio ruolo implicito), generato l'indice plug-in quando `documenter` e' senza plug-in e vincolato i task documentali a un solo plug-in con relative doc-notes.
## Documenti da aggiornare
Documentation/Changelog.md e TurboAI.md (task 3.8).
