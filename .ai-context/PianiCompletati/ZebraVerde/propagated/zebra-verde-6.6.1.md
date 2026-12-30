tid: 6.6.1
## TO 6.6.2
- Chiamanti: nessuno script .py/.cmd/.ps1 in .turbo-ai e ToolsTests (esclusi history e temp) invoca ContextBundler; nessuno ne legge l'exit code. Uso manuale. Nessuna context-request su disco con path esterni.
- Entry rifiutate: List<string> BundleWarnings.OutsideRoot (rawEntry), riempita da FileBlockBuilder.Build tramite TryResolveInsideRoot; Build ritorna null; report in Program.cs; exit code invariato (0).
- Publish: dotnet publish Tools/ContextBundler/ContextBundler/ContextBundler.csproj -p:PublishProfile=FolderProfile (output Tools/ContextBundler/artifacts/publish/win-x64/).
