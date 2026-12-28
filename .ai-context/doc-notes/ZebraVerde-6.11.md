# Doc-Note ZebraVerde-6.11 — Architettura ContextBundler

- Prodotto `Tools/ContextBundler/ContextBundler/Documentation/02-Architettura.md` (struttura solution `.slnx` / `.NET 10` / `PublishAot` / `Directory.Build.props`, moduli, dipendenze NuGet di `ContextBundler.Tests`, confini `internal` / CLI / `git`, entry point e flussi `Program.cs` + `BundleGenerator`).
- Aggiornato `Tools/ContextBundler/ContextBundler/Documentation/00-Indice-Documentazione.md` con collegamento a `./02-Architettura.md`.
- Aggiornati i soli puntatori/gap in `Tools/ContextBundler/.ai-context/EXPERT_KB.md` (aggiunto `02-Architettura.md`, rimosso `architecture` dai gap).
- Non ispezionati in questo task: sorgenti `.cs` di `ContextBundler.Tests/`, coda di `FileBlockBuilder.cs` (`TryResolveInsideRoot`, `SplitLines`) e regex finali di `BundleFormatConstants.cs` (dichiarato in §7).
