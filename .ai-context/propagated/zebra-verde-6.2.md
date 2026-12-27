tid: 6.2
## TO 6.8, 6.18
- Convenzione doc-notes: `.ai-context/doc-notes/<Alias>-<tid>.md` (`<Alias>` = valore esatto di `Alias` sotto `## Active Plan` in `.ai-context/SOLUTION_GOVERNANCE.md`, es. `ZebraVerde-6.2.md`); un file per `(Alias, tid)`, mai append, max 15 righe (`tid: <tid>`, `## Cosa cambia`, `## Per chi`, `## File e comandi toccati`, `## Decisioni e motivo`, `## Documenti da aggiornare`); `##### Extra Startup Files` nei task di documentazione elenca i path esatti.
- Ciclo post-uso doc-notes: al termine del task di documentazione che le consuma, il ruolo `documenter` sposta i soli file `<Alias>-<tid>.md` letti come input in `.ai-context/doc-notes/processed/` includendo lo spostamento in Git (`git mv` / `git add`), senza spostare un'eventuale nota appena prodotta per il task corrente.
- Struttura fissa `Documentation/`: `00-Indice-Documentazione.md` (indice unico, divieto di duplicare indici paralleli) + `Changelog.md` + `n` documenti numerati `nn-<Argomento>.md`.
