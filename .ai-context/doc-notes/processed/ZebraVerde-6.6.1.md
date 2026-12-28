tid: 6.6.1
## Cosa cambia
ContextBundler 1.6.0 rifiuta le entry con path radicati o fuori da rootPath (avviso in console, file non aperto).
## Per chi
both
## File e comandi toccati
FileBlockBuilder.cs, BundleWarnings.cs, BundleGenerator.cs, Program.cs, PathContainmentTests.cs
## Decisioni e motivo
Nessun opt-in per file esterni: nessun chiamante li usa. Junction e symlink non risolti (limite accettato).
## Documenti da aggiornare
Documentation/01-Guida-CLI.md di ContextBundler (regole sui path, avviso).
