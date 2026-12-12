tid: 4.2
## Cosa cambia
Salva `tid-recover` all'ingresso in `bug-hunter-killer` e ripristina `tid` + `guard_executor` su `restore` in `tai-state.py`.
## Per chi
both
## File e comandi toccati
.turbo-ai/artifacts/tai-state.py; .ai-context/doc-notes/4.2.md; .	ais
## Decisioni e motivo
Chiave extra `tid-recover` validata dopo `KEYS` senza sovrascrittura accidentale e con svuotamento su `restore`.
## Documenti da aggiornare
.ai-context/doc-notes/4.2.md; contesto per task 4.3 e task 4.7
