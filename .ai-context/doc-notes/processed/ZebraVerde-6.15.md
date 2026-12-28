# Doc Note — ZebraVerde-6.15

- **Task**: `6.15` — Documentazione ContextBundler: Specifiche Tecniche (`documenter:technical-specs`)
- **Artefatti prodotti/aggiornati**:
  - `Tools/ContextBundler/ContextBundler/Documentation/Specifiche/02-Specifiche-Tecniche.md`
  - `Tools/ContextBundler/ContextBundler/Documentation/Specifiche/02A-Stack-Build-Publish-Test.md`
  - `Tools/ContextBundler/ContextBundler/Documentation/Specifiche/02B-Debito-Tecnico-e-Porting.md`
  - `Tools/ContextBundler/ContextBundler/Documentation/00-Indice-Documentazione.md`
  - `Tools/ContextBundler/.ai-context/EXPERT_KB.md` (aggiornati i soli puntatori `Docs index` e `Docs gaps`)
- **Evidenze verificate**:
  - Configurazioni solution/build/publish/test (`ContextBundler.slnx`, `Directory.Build.props`, `ContextBundler.csproj`, `ContextBundler.Tests.csproj`, `appsettings.json`, `FolderProfile.pubxml`), `.gitattributes`, `.editorconfig` (sezioni `[*]`, `[*.cs]`, `[*.md]`/`[*.json]`/`[*.py]`), inventario EOL/BOM su disco e tutti i file `.cs` di `ContextBundler/` e `ContextBundler.Tests/`.
- **Non eseguito / Da verificare**:
  - Esecuzione live di `dotnet build`, `dotnet publish` (`PublishAot` + `FolderProfile.pubxml`), `dotnet run --project ContextBundler.Tests` (incluso esito di `Golden/testo-italiano.txt` con `CopyToOutputDirectory=Never`) e scansione advisory NuGet.
- **Segnalazioni per KB (non modificate in KB per contratto del ruolo)**:
  - `FileTypeClassifier.IsLikelyBinary` verificato: controlla la presenza di byte `0x00` nei primi `8000` byte.
  - Rilevato `CopyToOutputDirectory=Never` su `Golden/testo-italiano.txt` in `ContextBundler.Tests.csproj` e profilo `FolderProfile.pubxml` con `PublishSingleFile=true` + `PublishDir` assoluto locale.
