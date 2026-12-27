tid: 3.6
## Cosa cambia
Aggiunto il comando `.turbo-ai/aux-skills.cmd` con menu dinamico sui soli file `.md` diretti in `.turbo-ai/aux-skills/` che copia la micro-skill scelta in `Downloads` e invita ad allegarla in chat.
## Per chi
user
## File e comandi toccati
.turbo-ai/aux-skills.cmd; .ai-context/doc-notes/3.6.md.
## Decisioni e motivo
Escluse le sottocartelle (come `documenters/`) come da decisione TDM 1.4 e ambito del task 3.6; gestiti casi vuoti, annullamento e input non valido con codifica UTF-8 (`chcp 65001` e `PYTHONUTF8=1`).
## Documenti da aggiornare
Documentation/Changelog.md e TDM (allineamento documentazione M3).
