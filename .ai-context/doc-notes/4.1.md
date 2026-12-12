tid: 4.1
## Cosa cambia
Aggiunge la skill operativa `.turbo-ai/skills/default/bug-hunter-killer.md` senza override ridondanti di canale.
## Per chi
both
## File e comandi toccati
.turbo-ai/skills/default/bug-hunter-killer.md; .turbo-ai/artifacts/resolve-skills.py; .ai-context/doc-notes/4.1.md
## Decisioni e motivo
Fallback su `skills/default/bug-hunter-killer.md` per i canali B, C, AB senza duplicare il testo base.
## Documenti da aggiornare
.ai-context/doc-notes/4.1.md; confini skill/canali e contesto per task 4.2 e 4.7
