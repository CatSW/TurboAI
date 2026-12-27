tid: 4.5
## Cosa cambia
Le skill di piano (plan-common 1.3.0, plan-executor 1.4.0, plan-definer 1.2.2, plan-updater 1.3.0) e bug-hunter-killer 1.1.0 documentano sospensione e rientro con `bug-hunter-killer` (`tid-recover`), usano `.\tais` nei comandi per l'utente e riportano per esteso numerazione, `M.0`, `Doc impact` e doc-notes (TDM 1.4 D1-D4).
## Per chi
developer
## File e comandi toccati
.turbo-ai/skills/default/plan-common.md, plan-executor.md, plan-definer.md, plan-updater.md, bug-hunter-killer.md; .ai-context/doc-notes/4.5.md; `.\tais enter-role bug-hunter-killer`, `.\tais restore`, `.\tais set`
## Decisioni e motivo
plan-executor non include plan-common (costo in token a ogni sessione): per i task dell'handoff lo si chiede con context-request. `tid-recover` si modifica solo con i comandi stampati da `plan-apply.py`, mai a mano.
## Documenti da aggiornare
TurboAI.md: schema di stato senza `tid-recover`, `bug-hunter-killer` ancora "stub v0.1.0", TAB al posto di `\t` nei comandi `.\tais` e in `artifacts\tai-state.py`.
