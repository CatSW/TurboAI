tid: 3.1
## Cosa cambia
Aggiunta la skill di ruolo `prepare-expert-system` per preparare basi di conoscenza/mappe dense per LLM con lettura mirata on-demand di docs e sorgenti; verificato il supporto nello stato e nella materializzazione di sessione.
## Per chi
both
## File e comandi toccati
.turbo-ai/skills/default/prepare-expert-system.md; .ai-context/doc-notes/3.1.md; tai-state.py / startup-llm-session.py (verificati).
## Decisioni e motivo
Lettura on-demand su richiesta utente e `role-recover` di default su `expert-system` per ridurre il consumo di contesto; `advance` resta a `plan-executor` e governance invariata.
## Documenti da aggiornare
Documentation/Changelog.md e TDM (allineamento documentazione M3).
