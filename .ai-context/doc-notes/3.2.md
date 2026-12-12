tid: 3.2
## Cosa cambia
Aggiunta la skill di ruolo `expert-system` per reverse-engineering mirato sul codice reale e allineamento della mappa architetturale a chiusura piano/milestone o on-demand; verificato il supporto nello stato e nella materializzazione di sessione.
## Per chi
both
## File e comandi toccati
.turbo-ai/skills/default/expert-system.md; .ai-context/doc-notes/3.2.md; tai-state.py / startup-llm-session.py (verificati).
## Decisioni e motivo
`expert-system` resta un ruolo senza task (`NO_TASK_ROLES`), con `role-recover` gestito da `enter-role`/`restore`; `SOLUTION_GOVERNANCE.md` invariato e `advance` riservato a `plan-executor`.
## Documenti da aggiornare
Documentation/Changelog.md e TDM (allineamento documentazione M3).
