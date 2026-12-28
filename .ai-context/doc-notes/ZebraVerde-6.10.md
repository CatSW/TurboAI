tid: 6.10
## Cosa cambia
- Aggiunti i plug-in documenter `functional-specs` e `technical-specs` e riconosciuta `Documentation/Specifiche/` in `documenter.md`
## Per chi
- developer
## File e comandi toccati
- `.turbo-ai/aux-skills/documenters/functional-specs.md`, `.turbo-ai/aux-skills/documenters/technical-specs.md`, `.turbo-ai/skills/default/documenter.md`, `ToolsTests/UnitTests/StartupSkills/test_startup_skills.py`
## Decisioni e motivo
- Plug-in separati (uno per task) per distinguere specifiche funzionali invarianti e specifiche tecniche modificabili in caso di porting
## Documenti da aggiornare
- `.turbo-ai/docs/TurboAI.md` (quando previsto dal piano per allineamento TDM dei ruoli/plug-in)