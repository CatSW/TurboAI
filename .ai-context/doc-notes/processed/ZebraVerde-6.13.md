# Doc Note — ZebraVerde-6.13

- **Task**: `6.13 - Documentazione ContextBundler: Sicurezza` (`documenter:security`)
- **Documenti prodotti / aggiornati**:
  - `Tools/ContextBundler/ContextBundler/Documentation/04-Sicurezza.md` (nuovo): tracciabilità `File / Classe / Metodo ↔ Controllo / Rischio` sulle 5 aree richieste (`Validazione input`, `Path traversal`, `Segreti e credenziali`, `Permessi, autenticazione e autorizzazione`, `Dipendenze`), inclusi contenimento lessicale in `rootPath`, segnalazioni `# ExcludedEntries` / `# SecretWarnings` senza valori segreti, limite noto su junction/symlink, esecuzione `git` e superficie dipendenze.
  - `Tools/ContextBundler/ContextBundler/Documentation/00-Indice-Documentazione.md`: aggiunto collegamento e sintesi per `./04-Sicurezza.md`.
  - `Tools/ContextBundler/.ai-context/EXPERT_KB.md`: aggiornati puntatori documentazione (`04-Sicurezza.md`) e rimosso `security` dai gap documentali.
- **Rischi osservati segnalati (nessuna modifica al codice C#)**:
  - Contenimento solo lessicale (`TryResolveInsideRoot` non risolve junction/symlink interni a `rootPath`).
  - `SecretScanner` solo euristico/informativo (nessun blocco né redazione; falsi negativi possibili; output `git` non scansionato).
  - `MarkdownEscaping = "none"`: possibili injection di delimitatori `<<<FILE ...>>>` / `<<<END FILE>>>` e attributi/header interpolati senza escaping.
  - `GitInfoProvider.RunGit`: invocazione non qualificata `"git"` da `PATH`, `StandardError` rediretto ma non letto, nessun timeout.
  - `FileTypeClassifier.IsLikelyBinary`: euristica limitata a `0x00` nei primi `8000` byte.
  - `Program.cs` / `SmartAssFileResolver`: sovrascrittura e spostamento file senza `try/catch` o contenimento su `inputFile`/`outputFile`; fallback `Enabled = true` su errore lettura `appsettings.json`.
  - Dipendenze di test (`xunit.v3` `4.0.4`, `xunit.runner.visualstudio` `4.0.2`, `Microsoft.NET.Test.Sdk` `18.13.0`): nessun scanner di vulnerabilità eseguito (`Da verificare`).
