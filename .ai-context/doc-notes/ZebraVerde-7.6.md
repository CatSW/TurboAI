tid: 7.6
## Cosa cambia
ContextBundler esegue `git log` e `git status` in parallelo (circa -22/-26 ms per run), legge lo stderr di git, fa un solo parse dei `.json` interi e taglia in place prima della session directive. Output invariato.
## Per chi
both
## File e comandi toccati
Services: GitInfoProvider.cs, BundleHeaderBuilder.cs, FileBlockBuilder.cs, BundleGenerator.cs; BundleReportingTests.cs; Changelog.md del tool; EXPERT_KB.md. CLI invariata.
## Decisioni e motivo
NO-GO di 7.5 riferito alla pipeline a stadi: applicate solo le tre micro-ottimizzazioni ammesse. Exe AOT +263168 byte (+9,2%), accettato.
## Documenti da aggiornare
Flussi file invariati. Da verificare (non ispezionati): 02-Architettura.md e 02B-Debito-Tecnico-e-Porting.md, se descrivono l'esecuzione di git.
