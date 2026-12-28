---
title: Specifiche Tecniche ContextBundler
copyright: "© 2026 Stefano Vesco (IK0VCK) - CatSW. All rights reserved."
author: IK0VCK
type: technical-specs
product: Turbo-AI Tools
solution: ContextBundler
project: ContextBundler
version: 1.6
updated: 2026-12-28
---
# Specifiche Tecniche ContextBundler

Questo documento definisce le specifiche tecniche di `ContextBundler` estratte dai file di progetto, di build, di configurazione e dal codice sorgente e di test della solution `Tools/ContextBundler/`. Tutti i percorsi di codice e configurazione sono relativi alla radice della solution (`Tools/ContextBundler/`).

Il contratto funzionale invariante del prodotto resta definito in [01-Specifiche-Funzionali.md](./01-Specifiche-Funzionali.md) e relativi allegati ([01A-Contratto-Formato-Bundle-v3.md](./01A-Contratto-Formato-Bundle-v3.md), [01B-Diagnostiche-Warning-ExitCode.md](./01B-Diagnostiche-Warning-ExitCode.md), [01C-Matrice-Tracciabilita-Funzionale.md](./01C-Matrice-Tracciabilita-Funzionale.md)).

Allegati tecnici collegati (tutti in `Documentation/Specifiche/`):

- [02A-Stack-Build-Publish-Test.md](./02A-Stack-Build-Publish-Test.md) — Configurazione `.slnx`, `Directory.Build.props`, profili di build/publish (`net10.0`, `PublishAot`, `FolderProfile.pubxml`), suite di test (`xUnit v3` / `Microsoft.Testing.Platform`), inventario dipendenze e convenzioni CRLF/LF/UTF-8.
- [02B-Debito-Tecnico-e-Porting.md](./02B-Debito-Tecnico-e-Porting.md) — Classificazione dettagliata per il porting (vincoli invarianti vs aspetti modificabili), registro del debito tecnico, rischi implementativi e gap di copertura test.

---

## 1. Runtime e toolchain

| Aspetto | Specifica verificata | Sorgente |
|---|---|---|
| Linguaggio e SDK | C# con `ImplicitUsings` e `Nullable` abilitati, top-level statements, `[GeneratedRegex]` (`partial`), collection expressions | `ContextBundler/ContextBundler.csproj`, `ContextBundler/Program.cs`, `ContextBundler/Constants/BundleFormatConstants.cs` |
| Target Framework | `net10.0` (`.NET 10`) su entrambi i progetti; nessun `TargetFramework` condiviso in `Directory.Build.props` | `ContextBundler/ContextBundler.csproj`, `ContextBundler.Tests/ContextBundler.Tests.csproj`, `Directory.Build.props` |
| Formato solution | Solution XML compatta `.slnx` con due progetti (`ContextBundler`, `ContextBundler.Tests`) | `ContextBundler.slnx` |
| Modello di compilazione exe | `OutputType=Exe`, `PublishAot=True` (Native AOT), `AssemblyVersion` e `FileVersion` `1.6.0.0`, licenza MIT | `ContextBundler/ContextBundler.csproj` |
| Layout output di build | Output centralizzati sotto `artifacts\` (`artifacts\bin\<ProjectName>\<Configuration>\`, `obj`, `publish`, `packages`), senza sottocartelle TFM/RID | `Directory.Build.props` |
| Profilo di pubblicazione | `FolderProfile.pubxml`: `Configuration=Release`, `Platform=Any CPU`, `PublishProtocol=FileSystem`, `TargetFramework=net10.0`, `RuntimeIdentifier=win-x64`, `SelfContained=true`, `PublishSingleFile=true`, `PublishReadyToRun=false`, `PublishDir` assoluto locale | `ContextBundler/Properties/PublishProfiles/FolderProfile.pubxml` |
| Asset di runtime | `appsettings.json` copiato accanto all'eseguibile in build e publish (`CopyToOutputDirectory=PreserveNewest`, `CopyToPublishDirectory=PreserveNewest`) | `ContextBundler/ContextBundler.csproj`, `ContextBundler/appsettings.json` |
| Suite e runner di test | Progetto `Exe` (`IsPackable=false`, `PlatformTarget=x64`), `xUnit v3` (`4.0.4`), `Microsoft.Testing.Platform` (`UseMicrosoftTestingPlatformRunner=true`, `TestingPlatformDotnetTestSupport=true`), `InternalsVisibleTo` verso `ContextBundler.Tests` | `ContextBundler.Tests/ContextBundler.Tests.csproj`, `ContextBundler/ContextBundler.csproj` |
| Modello di esecuzione | Applicazione console sincrona single-process; nessuna concorrenza/asincronia applicativa né servizi persistenti | `ContextBundler/Program.cs`, `ContextBundler/Services/BundleGenerator.cs` |

I dettagli completi di progetti, profili, pacchetti NuGet e fixture di test sono documentati in [02A-Stack-Build-Publish-Test.md](./02A-Stack-Build-Publish-Test.md).

---

## 2. Librerie, formati, encoding e convenzioni CRLF/LF/UTF-8

### 2.1 Dipendenze e API di libreria

- **Eseguibile `ContextBundler`**: zero pacchetti NuGet di terze parti; utilizza esclusivamente la Base Class Library `.NET 10` (`System.Security.Cryptography.SHA256`, `System.Text.Json`, `System.Text.Json.Nodes`, `System.Text.RegularExpressions`, `System.Diagnostics.Process`, `System.Reflection.Assembly`).
- **Progetto `ContextBundler.Tests`**: dipendenza interna `<ProjectReference>` verso `ContextBundler` (con accesso diretto ai tipi `internal` tramite `InternalsVisibleTo`) e pacchetti NuGet `xunit.v3` (`4.0.4`), `xunit.runner.visualstudio` (`4.0.2`, `PrivateAssets="all"`) e `Microsoft.NET.Test.Sdk` (`18.13.0`).

### 2.2 Serializzazione, formati e compatibilità Native AOT

- **Configurazione `appsettings.json`**: letta tramite `System.Text.Json.Nodes.JsonNode.Parse` senza deserializzazione basata su reflection, scelta dichiarata nel sorgente per garantire compatibilità con `PublishAot` (`ContextBundler/Services/SessionDirectiveConfig.cs`).
- **Validazione JSON sorgenti**: eseguita tramite `System.Text.Json.JsonDocument.Parse` senza normalizzazioni né allocazioni di tipi POCO (`ContextBundler/Services/JsonValidator.cs`).
- **Pattern euristici**: sei espressioni regolari per segreti più tre per mojibake, sequenze di controllo letterali e fence Markdown generate a compile-time tramite `[GeneratedRegex]` (`ContextBundler/Constants/BundleFormatConstants.cs`); sola eccezione `SecretScanner.LineBreak`, istanziata a runtime come `new Regex(@"\r\n|\r|\n")` (`ContextBundler/Services/SecretScanner.cs`).
- **Formato output e Base64**: testo `BundleFormatVersion: 3` assemblato in memoria tramite `StringBuilder`; in modalità `--base64` o `TURBOAI_CONTEXTBUNDLER_OUTPUT_BASE64=true`, conversione dell'intero testo in UTF-8 e codifica tramite `Convert.ToBase64String` su singola riga senza line-break (`ContextBundler/Services/BundleGenerator.cs`).

### 2.3 Convenzioni CRLF / LF / UTF-8 (repository e runtime)

1. **Policy statica del repository** (`.gitattributes` e `.editorconfig` nella solution):
   - Default globale (`*`): `charset = utf-8`, `end_of_line = crlf`, `insert_final_newline = true`.
   - File `.cs`, `.props`, `.targets`, `.xml`, `.config`, `.ps1`, `.txt`, `.sln`, `.slnx`: `CRLF`.
   - File `.md`, `.json`, `.py`, `.yml`, `.yaml`: `LF`.
2. **Stato reale osservato sui file** (verifica su disco):
   - Documentazione `.md` e `ContextBundler/appsettings.json`: tutti in `UTF-8` senza BOM e `LF`.
   - Configurazioni XML/MSBuild: `ContextBundler.slnx`, `ContextBundler.csproj` e `ContextBundler.Tests.csproj` sono in `CRLF` senza BOM; `FolderProfile.pubxml` è in `CRLF` con `UTF-8 BOM`; `Directory.Build.props` presenta `UTF-8 BOM` e terminatori misti (`CRLF` e `CR`).
   - Sorgenti C#: convivono file in `LF` (tra cui `Program.cs`, `SmartAssFileResolver.cs`, `BundleGenerator.cs`, `GoldenFileBundleTests.cs`, `PathContainmentTests.cs`), file in `CRLF` (`BundleHeaderBuilder.cs`, `FileBlockBuilder.cs`, `BundleReportingTests.cs`) e un file con EOL misti (`BundleFormatConstants.cs`).
3. **Comportamento a runtime su encoding, BOM e terminatori**:
   - **Manifest in ingresso**: letto con `File.ReadAllLines` (UTF-8 con rilevamento BOM in `.NET 10`).
   - **File sorgenti inclusi**: letti in byte grezzi (`File.ReadAllBytes`); dopo il controllo binario (`0x00` nei primi `8000` byte), `EncodingDiagnostics.StripBom` elimina l'eventuale BOM UTF-8 (`0xEF 0xBB 0xBF`) e `Encoding.UTF8.GetString` decodifica il contenuto sostituendo eventuali sequenze UTF-8 invalide con il carattere sostitutivo standard.
   - **Preservazione terminatori nei blocchi**: `FileBlockBuilder.SplitLines` separa righe e terminatori (`\r\n`, `\r`, `\n` o stringa vuota a fine file) preservando gli EOL originali anche nelle estrazioni multi-range; come separatore prima/dopo il marcatore `>>>> [righe a-b omesse] <<<<` usa il terminatore dell'ultima riga del segmento precedente (o `Environment.NewLine` se assente).
   - **Struttura del bundle emesso**: intestazione (`BundleHeaderBuilder`) e delimitatori `<<<FILE ...>>>` / `<<<END FILE>>>` usano `Environment.NewLine` (`\r\n` su Windows, `\n` su Unix); l'eventuale blocco `<session_directive>` in coda usa hardcoded `\n` (`LF`), producendo un documento con terminatori potenzialmente misti quando generato su Windows.
   - **Scrittura file e console**: il bundle su file e l'auto-creazione di `appsettings.json` (anch'esso con `\n` cablati) usano esplicitamente `new System.Text.UTF8Encoding(false)` (UTF-8 senza BOM). Gli stream `Console.Out`/`Console.Error` e `ProcessStartInfo` per `git` non forzano un encoding esplicito e dipendono dall'encoding di console/runtime dell'OS ospite (`GitInfoProvider` applica solo `TrimEnd('\r')` sulle righe lette da `git`).

---

## 3. Vincoli di piattaforma e ambiente

| Area | Vincolo / Assunzione implementativa | Evidenza (`File / Classe / Metodo`) |
|---|---|---|
| Piattaforma target di publish e test | Profilo di pubblicazione mirato a `win-x64`; test di contenimento che dichiarano esplicitamente il presupposto Windows per lettere di unità e separatore `\` | `ContextBundler/Properties/PublishProfiles/FolderProfile.pubxml`, `ContextBundler.Tests/PathContainmentTests.cs` |
| Parsing drive Windows | Riconoscimento del separatore `:range` solo per `LastIndexOf(':') > 1`, evitando falsi positivi sui primi due caratteri di path tipo `C:\...` o `C:...` | `ContextBundler/Services/EntryParser.cs` / `EntryParser` / `Parse` |
| Risoluzione cartella `Downloads` | Costruita come `<UserProfile>/Downloads` tramite `Environment.SpecialFolder.UserProfile`; non interroga variabili XDG o percorsi personalizzati del registro Windows | `ContextBundler/Cli/SmartAssFileResolver.cs` / `SmartAssFileResolver` / `TryResolve` |
| Contenimento lessicale dei path | `Path.IsPathRooted`, `Path.GetFullPath`, `Path.GetRelativePath` e `Path.DirectorySeparatorChar`; controllo puramente lessicale senza risoluzione di junction, symlink o mount point interni a `rootPath` | `ContextBundler/Services/FileBlockBuilder.cs` / `FileBlockBuilder` / `TryResolveInsideRoot` |
| Processo esterno `git` | Invoca `git` dal `PATH` con `UseShellExecute = false`, `WorkingDirectory = rootPath`, stdout/stderr ridiretti (stderr non letto) e argomenti fissi; fallimenti o assenza di `git` vengono ignorati silenziosamente | `ContextBundler/Services/GitInfoProvider.cs` / `GitInfoProvider` / `RunGit` |
| Configurazione accanto al binario | `appsettings.json` risolto in `AppContext.BaseDirectory`, richiedendo diritti di scrittura solo quando il file manca e deve essere creato | `ContextBundler/Services/SessionDirectiveConfig.cs` / `SessionDirectiveConfig` / `Load` |
| Modello di sicurezza e permessi | Nessuna autenticazione, elevazione privilegi o connettività di rete; tutte le operazioni avvengono con i permessi dell'utente locale chiamante | `ContextBundler/Program.cs`, `ContextBundler/Services/FileBlockBuilder.cs` |

---

## 4. Scelte implementative e mappatura architetturale

| Componente / Meccanismo | Implementazione verificata | Sorgente (`File / Classe / Metodo`) |
|---|---|---|
| Parsing CLI e normalizzazione manifest | Top-level statements: filtraggio `--stdout` / `--base64`, precedenza `cli > env > default` su `TURBOAI_CONTEXTBUNDLER_OUTPUT_BASE64`, `File.ReadAllLines`, trim, scarto `#`, rimozione bullet `-`/`*`/spazi, `Distinct()` ordinale | `ContextBundler/Program.cs` |
| Risoluzione automatica senza argomenti | Cerca `context-request*.md` più recente per `LastWriteTimeUtc` in `cwd`; se assente lo cerca in `Downloads`, elimina l'eventuale omonimo in `cwd` e lo sposta con `File.Move`; imposta `rootPath = ".."` e `outputFile = context-out-<desc>.md` | `ContextBundler/Cli/SmartAssFileResolver.cs` / `SmartAssFileResolver` / `TryResolve` |
| Configurazione e fallback direttiva | `appsettings.json` caricato e creato a ogni esecuzione; `JsonNode.Parse` con fallback in memoria `(true, null)` su errori I/O o JSON; default testuale replicato in `appsettings.json`, `SessionDirectiveConfig` e `SessionDirectiveBuilder` | `ContextBundler/Services/SessionDirectiveConfig.cs` / `Load`, `Parse`; `ContextBundler/Services/SessionDirectiveBuilder.cs` / `Build` |
| Orchestrazione bundle | Ciclo sequenziale sulle entry, accumulo `StringBuilder` e byte totali, costruzione header, accodamento condizionale `<session_directive>`, eventuale codifica Base64 | `ContextBundler/Services/BundleGenerator.cs` / `BundleGenerator` / `Generate` |
| Filtro binario e decodifica | Lettura integrale del file con `File.ReadAllBytes`, scansione dei primi `8000` byte per `0x00`, rimozione BOM UTF-8, decodifica UTF-8 | `ContextBundler/Services/FileTypeClassifier.cs` / `IsLikelyBinary`, `ContextBundler/Services/EncodingDiagnostics.cs` / `StripBom` |
| Estrazione range e hash | Clamping a `[1, N]`, salto segmenti `from > to`, nessuna fusione o riordinamento, calcolo `SHA256.HashData` e lunghezza UTF-8 sul solo contenuto emesso | `ContextBundler/Services/FileBlockBuilder.cs` / `FileBlockBuilder` / `Build`, `SplitLines` |
| Diagnostiche e exit code | Raccolta esclusioni e avvisi non bloccanti in `BundleWarnings`; `ExitCode` vale `2` se `ExcludedCount > 0`, altrimenti `0` (`1` da `Program.cs` per errori CLI/input) | `ContextBundler/Models/BundleWarnings.cs`, `ContextBundler/Services/SecretScanner.cs`, `JsonValidator.cs`, `LiteralControlSequenceScanner.cs`, `MarkdownFenceScanner.cs` |
| Logging e output | Funzione locale `Log` su `Console.Error` se `--stdout` attivo, altrimenti `Console.Out`; scrittura file diretta con `File.WriteAllText` senza `try/catch` né creazione cartella parent | `ContextBundler/Program.cs` |

---

## 5. Classificazione per il porting: Vincoli Invarianti vs Aspetti Modificabili

In un porting verso un altro linguaggio, runtime o piattaforma occorre mantenere separato il contratto invariante (definito in [01-Specifiche-Funzionali.md](./01-Specifiche-Funzionali.md)) dalle scelte tecniche sostituibili dell'implementazione `.NET 10`:

| Categoria | Elementi classificati | Riferimento |
|---|---|---|
| **Vincoli invarianti (non modificabili senza rompere il contratto)** | Sintassi CLI (`<rootPath> <inputFile> [outputFile] [--stdout] [--base64]`), modalità automatica (`context-request*.md` -> `context-out-<desc>.md`), precedenza Base64 e nome `TURBOAI_CONTEXTBUNDLER_OUTPUT_BASE64`, schema `appsettings.json` e prefisso `context-request-start-session-`, formato `BundleFormatVersion: 3` (ordine righe header, delimitatori `<<<FILE ...>>>`/`<<<END FILE>>>`, attributi `bytes`, `sha256`, `lines`, `json_parse_before`, `json_parse_after`, marcatore `>>>> [righe a-b omesse] <<<<`, blocco `<session_directive>`), preservazione EOL originali, output UTF-8 senza BOM, validazione lessicale preventiva prima dell'I/O sul file, semantica esclusioni, non-esposizione dei segreti e codici di uscita `0` / `1` / `2`. | `01-Specifiche-Funzionali.md`, `01A`, `01B` |
| **Aspetti tecnici modificabili durante un porting** | Linguaggio C# e runtime `.NET 10` (`net10.0`), compilazione `PublishAot`, formato `.slnx` / `Directory.Build.props` / `FolderProfile.pubxml`, framework di test `xUnit v3` / `Microsoft.Testing.Platform` e `InternalsVisibleTo`, API specifiche (`JsonNode`, `JsonDocument`, `[GeneratedRegex]`, `StringBuilder`, `SHA256.HashData`), architettura interna dei moduli `Cli/` / `Services/` / `Models/` / `Constants/`, strategia di lettura in streaming al posto di `File.ReadAllBytes` sull'intero file, uso di `Environment.NewLine` vs terminatore fisso per header e delimitatori (se compatibile con i consumatori), sostituzione della chiamata scartata `FileTypeClassifier.GetLanguage`, ottimizzazione di `BundleWarnings.Secret` (es. set/deduplica O(1)) e strategia di risoluzione nativa della cartella `Downloads`. | `02B-Debito-Tecnico-e-Porting.md` |

La matrice completa elemento per elemento e le note operative di porting sono riportate in [02B-Debito-Tecnico-e-Porting.md](./02B-Debito-Tecnico-e-Porting.md).

---

## 6. Debito tecnico e rischi noti (sintesi)

Le verifiche su manifest, build, publish, encoding e codice evidenziano i seguenti elementi di debito tecnico (dettagliati in [02B-Debito-Tecnico-e-Porting.md](./02B-Debito-Tecnico-e-Porting.md)):

1. **Incongruenza di configurazione publish (`PublishAot` vs `PublishSingleFile` e path assoluto)**: `ContextBundler.csproj` abilita `PublishAot=True`, mentre `FolderProfile.pubxml` imposta `PublishSingleFile=true`, `PublishReadyToRun=false` e un `<PublishDir>` assoluto locale che sovrascrive `Directory.Build.props`.
2. **Fixture di test esclusa dalla copia (`Golden\testo-italiano.txt`)**: `ContextBundler.Tests.csproj` imposta `<CopyToOutputDirectory>Never</CopyToOutputDirectory>` su `Golden\testo-italiano.txt`, mentre `GoldenFileBundleTests.EncodingUtf8PreservaAccentateItaliane` lo richiede sotto `AppContext.BaseDirectory/Golden/`.
3. **Drift CRLF/LF/BOM nel repository**: diversi sorgenti `.cs` sono salvati in `LF` o EOL misti nonostante `.editorconfig` / `.gitattributes` prescrivano `CRLF`, e `Directory.Build.props` contiene `UTF-8 BOM` ed EOL misti (`CRLF`/`CR`).
4. **Terminatori misti nell'output su Windows**: l'header e i delimitatori usano `Environment.NewLine` (`\r\n` su Windows), i blocchi usano gli EOL sorgenti e `<session_directive>` usa hardcoded `\n`.
5. **Contenimento path solo lessicale**: junction, symlink e mount point interni a `rootPath` non vengono risolti (`TryResolveInsideRoot`).
6. **Scrittura output priva di gestione errori e atomicità**: `Program.cs` usa `File.WriteAllText` senza `try/catch`, creazione directory parent o file temporaneo.
7. **Dipendenza implicita da encoding di console e `git`**: né `Console.Out`/`Console.Error` né `GitInfoProvider` impostano esplicitamente `UTF-8`.
8. **Copertura test parziale**: nessun test automatizzato per `Program.cs` (CLI/env/manifest), `SmartAssFileResolver`, `GitInfoProvider`, `SessionDirectiveConfig`/`SessionDirectiveBuilder`, `HasMojibake` e 5 dei 6 pattern di `SecretPatterns`.
9. **Scrittura codice ridondante o non ottimizzata**: chiamata scartata `FileTypeClassifier.GetLanguage`, lettura intera in memoria prima del controllo binario (`8000` byte), lookup lineare `List<SecretHit>.Contains`, `SecretScanner.LineBreak` non compilata con `[GeneratedRegex]` e tripla duplicazione del testo predefinito di `<session_directive>`.

---

## 7. Ambito non ispezionato

Per correttezza e tracciabilità dell'analisi, si dichiara che non sono stati ispezionati o eseguiti:

- Il contenuto testuale interno dei file fixture sotto `ContextBundler.Tests/Golden/` (`Sample.md`, `sample.json`, `broken.json`, `Sample.cs`, `script.ps1`, `testo-italiano.txt`, `con-bom.txt`, `control-sequence.md`, `unclosed-fence.md`, `Sample.xml`), dei quali sono stati verificati solo dimensioni, BOM/EOL su disco e asserzioni in `GoldenFileBundleTests.cs`.
- I file utente locali di Visual Studio (`ContextBundler/ContextBundler.csproj.user`, `ContextBundler.Tests/ContextBundler.Tests.csproj.user`, `ContextBundler/Properties/PublishProfiles/FolderProfile.pubxml.user`).
- Le regole di stile C# intermedie di `.editorconfig` (oltre la sezione generale `[*]`, l'intestazione `[*.cs]` e le regole `end_of_line` per `[*.md]`, `[*.json]`, `[*.py]`).
- L'esecuzione reale dei comandi `dotnet build`, `dotnet publish` (inclusa la verifica a compile/publish-time dell'interazione tra `PublishAot` e `FolderProfile.pubxml`) e `dotnet run --project ContextBundler.Tests` / `dotnet test`, nonché la verifica di advisory di sicurezza sui pacchetti NuGet di test (`Da verificare` tramite esecuzione dedicata).
