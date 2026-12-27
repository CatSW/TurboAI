tid: 6.6
## Cosa cambia
prepare-expert-system 1.3.0: regola di ingaggio documenter; nuova EXPERT_KB di ContextBundler.
## Per chi
developer
## File e comandi toccati
.turbo-ai/skills/default/prepare-expert-system.md; Tools/ContextBundler/.ai-context/EXPERT_KB.md
## Decisioni e motivo
documenter si propone solo se il documento ripaga il costo in token; altrimenti lettura mirata del codice.
## Documenti da aggiornare
ContextBundler: architettura, flussi file, sicurezza, specifica formato; Guida CLI ferma alla 1.2.
TDM: regola di ingaggio documenter in prepare-expert-system.
