# Doc-note ZebraVerde-6.12

- **Task**: `6.12 - Documentazione ContextBundler: Flussi File` (`documenter:file-flows`)
- **Artefatti documentali prodotti/aggiornati**:
  - `Tools/ContextBundler/ContextBundler/Documentation/03-Flussi-File.md`: mappatura end-to-end dei flussi I/O su file, directory e stream con tabella di tracciabilità `File / Classe / Metodo ↔ Operazione`, gestione encoding/BOM/EOL e gestione errori verificata sui sorgenti reali.
  - `Tools/ContextBundler/ContextBundler/Documentation/00-Indice-Documentazione.md`: aggiunto il collegamento e la sintesi per `./03-Flussi-File.md`.
  - `Tools/ContextBundler/.ai-context/EXPERT_KB.md`: aggiornati esclusivamente i puntatori documentali (`Docs index` e `Docs gaps`) rimuovendo il gap sui flussi file.
- **Note tecniche emerse dall'ispezione**:
  - `FileTypeClassifier.IsLikelyBinary` ispeziona i primi `min(length, 8000)` byte alla ricerca di byte `0x00` (chiarisce l'open point annotato in `EXPERT_KB.md`).
  - `Program.cs` usa `File.ReadAllLines` (default .NET UTF-8 con BOM detection) in ingresso e `File.WriteAllText(..., new UTF8Encoding(false))` in uscita; `--stdout` usa `Console.Out` senza override di `Console.OutputEncoding`; `GitInfoProvider.RunGit` legge `StandardOutput` senza `StandardOutputEncoding` esplicito.
  - `SmartAssFileResolver.TryResolve` può eliminare l'eventuale file omonimo in `cwd` e spostare `context-request*.md` da `~/Downloads` a `cwd` senza `try/catch` né atomicità cross-volume.
- **Ambito non ispezionato**: `ContextBundler/Models/`, scanner in memoria (`SecretScanner.cs`, `JsonValidator.cs`, `LiteralControlSequenceScanner.cs`, `MarkdownFenceScanner.cs`) e `ContextBundler.Tests/`.
