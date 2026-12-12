tid: 2.12
## Cosa cambia
Introdotto wrapper `.\tais` per i comandi di stato; i messaggi rivolti all'utente (plan-apply e skill plan-executor) stampano `.\tais ...` invece di `python artifacts/tai-state.py ...`.
## Per chi
Utente e sviluppatore
## File e comandi toccati
`.turbo-ai/tais.cmd` (nuovo), `.turbo-ai/artifacts/plan-apply.py` (v1.1), `.turbo-ai/skills/default/plan-executor.md` (v1.3.1)
## Decisioni e motivo
D5 TDM 1.4: convenzione unica di lancio da `.turbo-ai` con `.\tais`. I messaggi ACTION interni di tai-state/startup restano generici.
## Documenti da aggiornare
Nessuno immediato (changelog e TurboAI.md in task successivi se necessario)
