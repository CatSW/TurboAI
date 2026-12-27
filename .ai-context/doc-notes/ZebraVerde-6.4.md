tid: 6.4
## Cosa cambia
Aggiunto --message / -m in plan-apply.py v1.5 con sanitizzazione ed escape per git commit -m in PROSSIMO PASSO; allineati i template di plan-updater.md e plan-definer.md.
## Per chi
both
## File e comandi toccati
.turbo-ai/artifacts/plan-apply.py, .turbo-ai/skills/default/plan-updater.md, .turbo-ai/skills/default/plan-definer.md, ToolsTests/UnitTests/PlanRoles/test_plan_roles.py.
## Decisioni e motivo
Fallback su <descrizione> se omesso o vuoto per retrocompatibilita; escape di backslash e virgolette per comando pronto.
## Documenti da aggiornare
Documentation/Changelog.md (se richiesto in chiusura milestone).