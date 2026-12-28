tid: 6.5
## Cosa cambia
Aggiunte in C/turbo-core.md, documenter.md, prepare-expert-system.md, expert-system.md e bug-hunter-killer.md le regole per usare rg -n prima di context-request con range path:start-end[,start2-end2].
## Per chi
both
## File e comandi toccati
.turbo-ai/skills/C/turbo-core.md; .turbo-ai/skills/default/{documenter,prepare-expert-system,expert-system,bug-hunter-killer}.md
## Decisioni e motivo
Sintassi range confermata in EntryParser.cs e 00-Indice-Documentazione.md; patch applicata via script idempotente per evitare escaping JSON nel bundle.
## Documenti da aggiornare
Documentation/Changelog.md; .turbo-ai/docs/TurboAI.md