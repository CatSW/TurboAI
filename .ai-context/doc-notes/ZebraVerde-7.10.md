tid: 7.10
## Cosa cambia
- `plan-apply.py` (v1.6) aggiunge `--archive-previous` per `--init`: archivia piano uscente, eventuale `.ai-context/<old-alias>/` ed eventuali `propagated/<old-plan-alias>-*.md` in `.ai-context/PianiCompletati/`, con failure atomica su missing/conflitti e `git add` completo.
- `plan-definer.md` (v1.5.0) imposta `.ai-context/Piano-Multi-Task.md` come path predefinito e `--archive-previous` nel template `--init`.
## Per chi
Sviluppatori e operatori TurboAI (ruolo `plan-definer`).
## File e comandi toccati
- `.turbo-ai/artifacts/plan-apply.py`, `.turbo-ai/skills/default/plan-definer.md`, `ToolsTests/UnitTests/PlanRoles/test_plan_roles.py`, `.turbo-ai/docs/TurboAI.md`.
- Comando: `plan-apply.py --init --archive-previous`.
## Decisioni e motivo
Mantenere `.ai-context/Piano-Multi-Task.md` stabile fuori da `<alias>/` evitando spostamenti manuali a fine piano e preservando i file `propagated` del piano uscente.
## Documenti da aggiornare
- `.turbo-ai/docs/TurboAI.md` (allineato in 7.10).
