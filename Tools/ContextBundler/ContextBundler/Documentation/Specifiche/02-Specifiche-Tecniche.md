---
title: Specifiche Tecniche ContextBundler
copyright: "© 2026 Stefano Vesco (IK0VCK) - CatSW. All rights reserved."
author: IK0VCK
type: technical-specs
product: Turbo-AI Tools
solution: ContextBundler
project: ContextBundler
version: 1.7
updated: 2026-12-29
---
# Specifiche Tecniche ContextBundler

Questo documento definisce le specifiche tecniche di `ContextBundler` estratte dai file di progetto, di build, di configurazione, dai report di benchmark e dal codice sorgente e di test della solution `Tools/ContextBundler/`. Tutti i percorsi di codice e configurazione sono relativi alla radice della solution (`Tools/ContextBundler/`).

Il contratto funzionale invariante del prodotto resta definito in [01-Specifiche-Funzionali.md](./01-Specifiche-Funzionali.md) e relativi allegati ([01A-Contratto-Formato-Bundle-v3.md](./01A-Contratto-Formato-Bundle-v3.md), [01B-Diagnostiche-Warning-ExitCode.md](./01B-Diagnostiche-Warning-ExitCode.md), [01C-Matrice-Tracciabilita-Funzionale.md](./01C-Matrice-Tracciabilita-Funzionale.md)).

Allegati tecnici collegati (tutti in `Documentation/Specifiche/`):

- [02A-Stack-Build-Publish-Test.md](./02A-Stack-Build-Publish-Test.md) — Configurazione `.slnx`, `Directory.Build.props`, profili di build/publish (`net11.0`, `PublishAot`, `FolderProfile.pubxml`), suite di test (`xUnit v3` / `Microsoft.Testing.Platform`), convenzioni CRLF/LF/UTF-8, suite di benchmark (`Benchmarks/bench_contextbundler.py`), tabelle comparative (`net10.0` vs `net11.0` e post-ottimizzazioni) e verdetto sull'upgrade.
- [02B-Debito-Tecnico-e-Porting.md](./02B-Debito-Tecnico-e-Porting.md) — Classificazione dettagliata per il porting (vincoli invarianti vs aspetti modificabili), registro del debito tecnico (voci aperte, parziali e chiuse), rischi implementativi e gap di copertura test.

---

## 1. Runtime e toolchain

| Aspetto | Specifica verificata | Sorgente |
|---|---|---|
| Linguaggio e SDK | C# (target `.NET 11`, C# 15; `LangVersion` non impostato esplicitamente) con `ImplicitUsings` e `Nullable` abilitati, top-level statements, `[GeneratedRegex]` (`partial`), collection expressions | `ContextBundler/ContextBundler.csproj`, `ContextBundler/Program.cs`, `ContextBundler/Constants/BundleFormatConstants.cs` |
| Target Framework | `net11.0` (`.NET 11`, STS) su entrambi i progetti; nessun `TargetFramework` condiviso in `Directory.Build.props` | `ContextBundler/ContextBundler.csproj`, `ContextBundler.Tests/ContextBundler.Tests.csproj`, `Directory.Build.props` |
| Formato solution | Solution XML compatta `.slnx` con due progetti (`ContextBundler`, `ContextBundler.Tests`) | `ContextBundler.slnx` |
| Modello di compilazione exe | `OutputType=Exe`, `PublishAot=True` (Native AOT), `AssemblyVersion` e `FileVersion` `1.7.0.0`, licenza MIT | `ContextBundler/ContextBundler.csproj` |
| Layout output di build | Output centralizzati sotto `artifacts\` (`artifacts\bin\<ProjectName>\<Configuration>\`, `obj`, `publish`, `packages`), senza sottocartelle TFM/RID | `Directory.Build.props` |
| Profilo di pubblicazione | `FolderProfile.pubxml` (file locale non tracciato in Git): `Configuration=Release`, `Platform=Any CPU`, `PublishProtocol=FileSystem`, `TargetFramework=net11.0`, `RuntimeIdentifier=win-x64`, `SelfContained=true`, `PublishSingleFile=true`, `PublishReadyToRun=false`, `PublishDir` assoluto locale | `ContextBundler/Properties/PublishProfiles/FolderProfile.pubxml` |
| Asset di runtime | `appsettings.json` copiato accanto all'eseguibile in build e publish (`CopyToOutputDirectory=PreserveNewest`, `CopyToPublishDirectory=PreserveNewest`) | `ContextBundler/ContextBundler.csproj` |
| Suite e runner di test | Progetto `Exe` (`IsPackable=false`, `PlatformTarget=x64`), `xUnit v3` (`4.0.4`), `Microsoft.Testing.Platform` (`UseMicrosoftTestingPlatformRunner=true`, `TestingPlatformDotnetTestSupport=true`), `InternalsVisibleTo` verso `ContextBundler.Tests`; 46 casi di test nei sorgenti (`dotnet run --project ContextBundler.Tests`) | `ContextBundler.Tests/ContextBundler.Tests.csproj`, `ContextBundler/ContextBundler.csproj`, `ContextBundler.Tests/*.cs` |
| Modello di esecuzione | Applicazione console single-process: elaborazione file sequenziale; unica concorrenza applicativa sulle due invocazioni esterne `git` (`log` e `status`) avviate in parallelo da `BundleHeaderBuilder.Build` tramite `GitInfoProvider.RunGitAsync` | `ContextBundler/Program.cs`, `ContextBundler/Services/BundleGenerator.cs`, `ContextBundler/Services/BundleHeaderBuilder.cs`, `ContextBundler/Services/GitInfoProvider.cs` |

I dettagli completi di progetti, profili, pacchetti NuGet, fixture di test e benchmark sono documentati in [02A-Stack-Build-Publish-Test.md](./02A-Stack-Build-Publish-Test.md).

---

## 2. Librerie, formati, encoding e convenzioni CRLF/LF/UTF-8

### 2.1 Dipendenze e API di libreria

- **Eseguibile `ContextBundler`**: zero pacchetti NuGet di terze parti; utilizza esclusivamente la Base Class Library `.NET 11` (`System.Security.Cryptography.SHA256`, `System.Text.Json`, `System.Text.Json.Nodes`, `System.Text.RegularExpressions`, `System.Diagnostics.Process`, `System.Reflection.Assembly`).
- **Progetto `ContextBundler.Tests`**: dipendenza interna `<ProjectReference>` verso `ContextBundler` (con accesso diretto ai tipi `internal` tramite `InternalsVisibleTo`) e pacchetti NuGet `xunit.v3` (`4.0.4`), `xunit.runner.visualstudio` (`4.0.2`, `PrivateAssets="all"`) e `Microsoft.NET.Test.Sdk` (`18.13.0`).

### 2.2 Serializzazione, formati e compatibilità Native AOT

- **Configurazione `appsettings.json`**: letta tramite `System.Text.Json.Nodes.JsonNode.Parse` senza deserializzazione basata su reflection, scelta dichiarata nel sorgente per garantire compatibilità con `PublishAot` (`ContextBundler/Services/SessionDirectiveConfig.cs`).
- **Validazione JSON sorgenti**: eseguita tramite `System.Text.Json.JsonDocument.Parse` senza normalizzazioni né allocazioni di tipi POCO (`ContextBundler/Services/JsonValidator.cs`). Per file `.json` inclusi senza range (`ranges.Count == 0`), `FileBlockBuilder.Build` esegue un solo parse riusando l'esito per `json_parse_before` e `json_parse_after`; con range valida sia il testo sorgente intero sia l'estratto risultante.
- **Pattern euristici**: sei espressioni regolari per segreti più tre per mojibake, sequenze di controllo letterali e fence Markdown generate a compile-time tramite `[GeneratedRegex]` (`ContextBundler/Constants/BundleFormatConstants.cs`); sola eccezione `SecretScanner.LineBreak`, istanziata a runtime come `new Regex(@"\r\n|\r|\n")` (`ContextBundler/Services/SecretScanner.cs`).
- **Formato output e Base64**: testo `BundleFormatVersion: 3` assemblato tramite `StringBuilder`; in presenza di `<session_directive>`, `BundleGenerator.Generate` esegue il trim del whitespace finale direttamente su `fileBlocks` e appende `\n\n` + blocco + `\n` (`ContextBundler/Services/BundleGenerator.cs`, `SessionDirectiveBuilder.cs`). In modalità `--base64` o `TURBOAI_CONTEXTBUNDLER_OUTPUT_BASE64=true`, l'intero bundle UTF-8 viene codificato tramite `Convert.ToBase64String` su singola riga senza line-break.

### 2.3 Convenzioni CRLF / LF / UTF-8 (repository e runtime)

1. **Policy statica del repository** (dichiarata in `.gitattributes` e `.editorconfig`, ispezionate in precedenza e non modificate nell'ambito di questa revisione):
   - Default globale (`*`): `charset = utf-8`, `end_of_line = crlf`, `insert_final_newline = true`.
   - File `.cs`, `.props`, `.targets`, `.xml`, `.config`, `.ps1`, `.txt`, `.sln`, `.slnx`: `CRLF`.
   - File `.md`, `.json`, `.py`, `.yml`, `.yaml`: `LF`.
2. **Stato reale osservato sui file ispezionati su disco**:
   - Configurazioni XML/MSBuild: `ContextBundler.csproj` e `ContextBundler.Tests.csproj` sono in `CRLF` senza BOM; `FolderProfile.pubxml` è in `CRLF` con `UTF-8 BOM`; `Directory.Build.props` presenta `UTF-8 BOM` e terminatori misti (`31 CRLF`, `1 CR`).
   - Sorgenti C#: `BundleHeaderBuilder.cs`, `FileBlockBuilder.cs` e `BundleReportingTests.cs` sono in `CRLF` senza BOM; `BundleFormatConstants.cs` presenta EOL misti (`42 CRLF`, `64 LF`) senza BOM; tutti gli altri `.cs` ispezionati (`Program.cs`, `SmartAssFileResolver.cs`, `BundleGenerator.cs`, `GitInfoProvider.cs`, `JsonValidator.cs`, `SessionDirectiveBuilder.cs`, `SessionDirectiveConfig.cs`, `SecretScanner.cs`, `FileTypeClassifier.cs`, `EncodingDiagnostics.cs`, `EntryParser.cs`, `BundleWarnings.cs`, `GoldenFileBundleTests.cs`, `PathContainmentTests.cs`) sono in `LF` senza BOM.
   - Documentazione e script Python ispezionati (`Documentation/00-Indice-Documentazione.md`, `Documentation/Specifiche/02*.md`, `Benchmarks/bench_contextbundler.py`): `LF` senza BOM.
3. **Comportamento a runtime su encoding, BOM e terminatori**:
   - **Manifest in ingresso**: letto con `File.ReadAllLines` (UTF-8 con rilevamento BOM in `.NET 11`).
   - **File sorgenti inclusi**: letti in byte grezzi (`File.ReadAllBytes`); dopo il controllo binario (`0x00` nei primi `8000` byte), `EncodingDiagnostics.StripBom` elimina l'eventuale BOM UTF-8 (`0xEF 0xBB 0xBF`) e `Encoding.UTF8.GetString` decodifica il contenuto sostituendo eventuali sequenze UTF-8 invalide con il carattere sostitutivo standard.
   - **Preservazione terminatori nei blocchi**: `FileBlockBuilder.SplitLines` separa righe e terminatori (`\r\n`, `\r`, `\n` o stringa vuota a fine file) preservando gli EOL originali anche nelle estrazioni multi-range; come separatore prima/dopo il marcatore `>>>> [righe a-b omesse] <<<<` usa il terminatore dell'ultima riga del segmento precedente (o `Environment.NewLine` se assente).
   - **Struttura del bundle emesso**: intestazione (`BundleHeaderBuilder`) e delimitatori `<<<FILE ...>>>` / `<<<END FILE>>>` usano `Environment.NewLine` (`\r\n` su Windows, `\n` su Unix); l'eventuale blocco `<session_directive>` in coda usa hardcoded `\n` (`LF`, sia nella separazione in `BundleGenerator.Generate` sia in `SessionDirectiveBuilder.Build`), producendo un documento con terminatori misti quando generato su Windows.
   - **Scrittura file e console**: il bundle su file e l'auto-creazione di `appsettings.json` (anch'esso con `\n` cablati) usano esplicitamente `new System.Text.UTF8Encoding(false)` (UTF-8 senza BOM). Gli stream `Console.Out`/`Console.Error` e `ProcessStartInfo` per `git` non forzano un encoding esplicito e dipendono dall'encoding di console/runtime dell'OS ospite (`GitInfoProvider` applica `TrimEnd('\r')` sulle righe lette da `git`).

---

## 3. Vincoli di piattaforma e ambiente

| Area | Vincolo / Assunzione implementativa | Evidenza (`File / Classe / Metodo`) |
|---|---|---|
| Piattaforma target di publish e test | Profilo di pubblicazione mirato a `win-x64`; test di contenimento che dichiarano esplicitamente il presupposto Windows per lettere di unità e separatore `\` | `ContextBundler/Properties/PublishProfiles/FolderProfile.pubxml`, `ContextBundler.Tests/PathContainmentTests.cs` |
| Parsing drive Windows | Riconoscimento del separatore `:range` solo per `LastIndexOf(':') > 1`, evitando falsi positivi sui primi due caratteri di path tipo `C:\...` o `C:...` | `ContextBundler/Services/EntryParser.cs` / `EntryParser` / `Parse` |
| Risoluzione cartella `Downloads` | Costruita come `<UserProfile>/Downloads` tramite `Environment.SpecialFolder.UserProfile`; non interroga variabili XDG o percorsi personalizzati del registro Windows | `ContextBundler/Cli/SmartAssFileResolver.cs` / `SmartAssFileResolver` / `TryResolve` |
| Contenimento lessicale dei path | `Path.IsPathRooted`, `Path.GetFullPath`, `Path.GetRelativePath` e `Path.DirectorySeparatorChar`; controllo puramente lessicale senza risoluzione di junction, symlink o mount point interni a `rootPath` | `ContextBundler/Services/FileBlockBuilder.cs` / `FileBlockBuilder` / `TryResolveInsideRoot` |
| Processo esterno `git` | Invoca `git` dal `PATH` con `UseShellExecute = false`, `WorkingDirectory = rootPath`, `RedirectStandardOutput = true`, `RedirectStandardError = true` e argomenti fissi (`log -1 --oneline`, `status --short`). I due comandi partono in parallelo (`BundleHeaderBuilder.Build`) e `RunGitAsync` drena asincronamente `stderr` e `stdout` in parallelo; fallimenti o assenza di `git` vengono ignorati silenziosamente | `ContextBundler/Services/GitInfoProvider.cs` / `GitInfoProvider` / `RunGitAsync`; `ContextBundler/Services/BundleHeaderBuilder.cs` / `BundleHeaderBuilder` / `Build` |
| Configurazione accanto al binario | `appsettings.json` risolto in `AppContext.BaseDirectory`, richiedendo diritti di scrittura solo quando il file manca e deve essere creato | `ContextBundler/Services/SessionDirectiveConfig.cs` / `SessionDirectiveConfig` / `Load` |
| Modello di sicurezza e permessi | Nessuna autenticazione, elevazione privilegi o connettività di rete; tutte le operazioni avvengono con i permessi dell'utente locale chiamante | `ContextBundler/Program.cs`, `ContextBundler/Services/FileBlockBuilder.cs` |

---

## 4. Scelte implementative e mappatura architetturale

| Componente / Meccanismo | Implementazione verificata | Sorgente (`File / Classe / Metodo`) |
|---|---|---|
| Parsing CLI e normalizzazione manifest | Top-level statements: filtraggio `--stdout` / `--base64`, precedenza `cli > env > default` su `TURBOAI_CONTEXTBUNDLER_OUTPUT_BASE64`, `File.ReadAllLines`, trim, scarto `#`, rimozione bullet `-`/`*`/spazi, `Distinct()` ordinale | `ContextBundler/Program.cs` |
| Risoluzione automatica senza argomenti | Cerca `context-request*.md` più recente per `LastWriteTimeUtc` in `cwd`; se assente lo cerca in `Downloads`, elimina l'eventuale omonimo in `cwd` e lo sposta con `File.Move`; imposta `rootPath = ".."` e `outputFile = context-out-<desc>.md` | `ContextBundler/Cli/SmartAssFileResolver.cs` / `SmartAssFileResolver` / `TryResolve` |
| Configurazione e fallback direttiva | `appsettings.json` caricato e creato se assente a ogni esecuzione; `JsonNode.Parse` con fallback in memoria `(true, null)` su errori I/O o JSON; default testuale replicato in `appsettings.json`, `SessionDirectiveConfig` e `SessionDirectiveBuilder` | `ContextBundler/Services/SessionDirectiveConfig.cs` / `Load`, `Parse`; `ContextBundler/Services/SessionDirectiveBuilder.cs` / `Build` |
| Orchestrazione bundle | Ciclo sequenziale sulle entry, accumulo `StringBuilder` e byte totali, costruzione header con `git log` / `git status` in parallelo (`BundleHeaderBuilder.Build`), trim in-place di `fileBlocks` e accodamento condizionale `<session_directive>`, eventuale codifica Base64 | `ContextBundler/Services/BundleGenerator.cs` / `BundleGenerator` / `Generate`; `ContextBundler/Services/BundleHeaderBuilder.cs` / `Build` |
| Filtro binario e decodifica | Lettura integrale del file con `File.ReadAllBytes`, scansione dei primi `8000` byte per `0x00`, rimozione BOM UTF-8, decodifica UTF-8 | `ContextBundler/Services/FileTypeClassifier.cs` / `IsLikelyBinary`, `ContextBundler/Services/EncodingDiagnostics.cs` / `StripBom` |
| Estrazione range, JSON e hash | Clamping a `[1, N]`, salto segmenti `from > to`, nessuna fusione o riordinamento, parse JSON singolo se senza range (doppio con range), calcolo `SHA256.HashData` e lunghezza UTF-8 sul solo contenuto emesso | `ContextBundler/Services/FileBlockBuilder.cs` / `FileBlockBuilder` / `Build`, `SplitLines` |
| Diagnostiche e exit code | Raccolta esclusioni e avvisi non bloccanti in `BundleWarnings`; `ExitCode` vale `2` se `ExcludedCount > 0`, altrimenti `0` (`1` da `Program.cs` per errori CLI/input) | `ContextBundler/Models/BundleWarnings.cs`, `ContextBundler/Services/SecretScanner.cs`, `JsonValidator.cs` |
| Logging e output | Funzione locale `Log` su `Console.Error` se `--stdout` attivo, altrimenti `Console.Out`; scrittura file diretta con `File.WriteAllText` senza `try/catch` né creazione cartella parent | `ContextBundler/Program.cs` |

---

## 5. Classificazione per il porting: Vincoli Invarianti vs Aspetti Modificabili

In un porting verso un altro linguaggio, runtime o piattaforma occorre mantenere separato il contratto invariante (definito in [01-Specifiche-Funzionali.md](./01-Specifiche-Funzionali.md)) dalle scelte tecniche sostituibili dell'implementazione `.NET 11`:

| Categoria | Elementi classificati | Riferimento |
|---|---|---|
| **Vincoli invarianti (non modificabili senza rompere il contratto)** | Sintassi CLI (`<rootPath> <inputFile> [outputFile] [--stdout] [--base64]`), modalità automatica (`context-request*.md` -> `context-out-<desc>.md`), precedenza Base64 e nome `TURBOAI_CONTEXTBUNDLER_OUTPUT_BASE64`, schema `appsettings.json` e prefisso `context-request-start-session-`, formato `BundleFormatVersion: 3` (ordine righe header, delimitatori `<<<FILE ...>>>`/`<<<END FILE>>>`, attributi `bytes`, `sha256`, `lines`, `json_parse_before`, `json_parse_after`, marcatore `>>>> [righe a-b omesse] <<<<`, blocco `<session_directive>` con singola riga vuota di separazione), preservazione EOL originali, output UTF-8 senza BOM, validazione lessicale preventiva prima dell'I/O sul file, semantica esclusioni, non-esposizione dei segreti e codici di uscita `0` / `1` / `2`. | `01-Specifiche-Funzionali.md`, `01A`, `01B` |
| **Aspetti tecnici modificabili durante un porting** | Linguaggio C# e runtime `.NET 11` (`net11.0`), compilazione `PublishAot`, formato `.slnx` / `Directory.Build.props` / `FolderProfile.pubxml`, framework di test `xUnit v3` / `Microsoft.Testing.Platform` e `InternalsVisibleTo`, API specifiche (`JsonNode`, `JsonDocument`, `[GeneratedRegex]`, `StringBuilder`, `SHA256.HashData`), architettura interna dei moduli `Cli/` / `Services/` / `Models/` / `Constants/`, esecuzione parallela vs sequenziale di `git log`/`status` (mantenendo il drenaggio di `stderr`), strategia di lettura in streaming al posto di `File.ReadAllBytes` sull'intero file, uso di `Environment.NewLine` vs terminatore fisso per header e delimitatori (se compatibile con i consumatori), eliminazione della chiamata scartata `FileTypeClassifier.GetLanguage`, ottimizzazione di `BundleWarnings.Secret` (es. set/deduplica O(1)) e strategia di risoluzione nativa della cartella `Downloads`. | `02B-Debito-Tecnico-e-Porting.md` |

La matrice completa elemento per elemento e le note operative di porting sono riportate in [02B-Debito-Tecnico-e-Porting.md](./02B-Debito-Tecnico-e-Porting.md).

---

## 6. Debito tecnico e rischi noti (sintesi)

Le verifiche su manifest, build, publish, test, encoding e codice evidenziano lo stato seguente (dettagli completi in [02B-Debito-Tecnico-e-Porting.md](./02B-Debito-Tecnico-e-Porting.md)):

- **Voci risolte rispetto alla versione 1.6**:
  - `DT-02` (**chiuso**): rimossa da `ContextBundler.Tests.csproj` l'esclusione `CopyToOutputDirectory="Never"` su `Golden\testo-italiano.txt`; tutte le fixture `Golden\**\*` vengono copiate in output e i test risultano `46/46` verdi.
  - `DT-14` (**chiuso**): risolto il possibile blocco di `GitInfoProvider` su `stderr` non drenato mediante lettura asincrona parallela di `StandardError` e `StandardOutput` in `GitInfoProvider.RunGitAsync`.
- **Voci parzialmente risolte o aggiornate**:
  - `DT-01`: compatibilità di build e publish su `net11.0` con `PublishAot=True` e `FolderProfile.pubxml` verificata senza warning; resta aperto nel profilo locale (non tracciato in Git) il `<PublishDir>` assoluto locale e l'impostazione ridondante `PublishSingleFile=true` / `PublishReadyToRun=false`.
  - `DT-12`: copertura test ampliata a `46` casi con 2 nuovi test in `BundleReportingTests.cs` (`SessionDirectiveSeparataDaUnaSolaRigaVuota` e `JsonConRangeValidatoAncheDopoIlTaglio`); restano scoperti `Program.cs`, `SmartAssFileResolver`, `GitInfoProvider`, `SessionDirectiveConfig`, parsing `EntryParser`, `HasMojibake` e 5 dei 6 pattern di `SecretPatterns`.
- **Debito tecnico aperto invariato**: drift CRLF/LF/BOM nel repository (`DT-03`), terminatori misti nell'output Windows con `<session_directive>` (`DT-04`), contenimento path solo lessicale verso junction/symlink (`DT-05`), scrittura output non atomica/senza `try/catch` (`DT-06`), mancata impostazione esplicita UTF-8 su console e `git` (`DT-07`), assunzioni OS Windows-centriche (`DT-08`), lettura integrale `File.ReadAllBytes` prima del check binario a `8000` byte (`DT-09`), duplicazione default `SessionDirective` e chiamata scartata `GetLanguage` (`DT-10`), `SecretScanner.LineBreak` non `[GeneratedRegex]` e lookup lineare `List<SecretHit>.Contains` (`DT-11`), nota sul formato manifest in `00-Indice-Documentazione.md` disallineata dal parser (`DT-13`).

---

## 7. Benchmark comparativo e verdetto sull'upgrade a `.NET 11`

I dati sperimentali (`Benchmarks/Baseline-net10.md`, `Benchmarks/Confronto-net11.md` e misure post-ottimizzazioni su `net11.0` AOT, dettagliati in [02A-Stack-Build-Publish-Test.md](./02A-Stack-Build-Publish-Test.md)) evidenziano:

- **Confronto diretto `net10.0` vs `net11.0` Native AOT** (`30` run per caso e passata, rumore massimo `2.7%`, exe `+0.7%` da `2825216` a `2845696` byte): sui carichi minimi (`floor`, `small`) `net11.0` è entro il rumore (`+0.3%` .. `+1.7%`); su `medium` e `medium-git` migliora dal `-6.4%` al `-8.2%`; su `large` e `large-b64` riduce il tempo mediano del `-29.3%` (`416.7 / 421.1` ms -> `296.0 / 296.0` ms) e `-29.9%` (`441.5 / 442.6` ms -> `309.5 / 310.0` ms), con output identici e picco memoria pressoché invariato (`+0.1` MiB).
- **Micro-ottimizzazioni applicate su `net11.0` Native AOT** (`GitInfoProvider.RunGitAsync` parallelo con drenaggio `stderr`, parse JSON singolo per `.json` senza range, trim in-place di `fileBlocks`): riducono ulteriormente la media delle mediane P1/P2 su tutti i 6 casi misurati (`floor` `71.2 -> 48.8` ms, `medium` `85.7 -> 63.9` ms, `medium-b64` `87.0 -> 65.2` ms, `medium-git` `93.8 -> 69.1` ms, `large` `291.6 -> 265.5` ms, `large-b64` `304.2 -> 278.0` ms), a fronte di un eseguibile AOT di `3108864` byte (`+9.2%` rispetto a `net11.0` pre-ottimizzazioni) e `+0.2` / `+0.3` MiB di picco memoria, con output identici (`bench --reference` e casi `session_directive`) e `46/46` test verdi.
- **Verdetto**: **si mantiene `net11.0` (Native AOT)**. Resta valido il vincolo di ciclo di vita: `.NET 11` è **STS** mentre `.NET 10` è **LTS**, quindi l'upgrade migliora le prestazioni ma non estende la finestra di supporto.

---

## 8. Ambito non ispezionato

Per correttezza e tracciabilità dell'analisi, si dichiara che non sono stati ispezionati o eseguiti direttamente in questa revisione:

- I file `ContextBundler.slnx`, `ContextBundler/appsettings.json`, `.gitattributes`, `.editorconfig`, `ContextBundler/Models/BundleResult.cs`, `ContextBundler/Models/FileRange.cs`, `ContextBundler/Models/ProcessedFile.cs`, `ContextBundler/Services/LiteralControlSequenceScanner.cs` e `ContextBundler/Services/MarkdownFenceScanner.cs`.
- Il contenuto testuale interno dei file fixture sotto `ContextBundler.Tests/Golden/`.
- I file utente locali di Visual Studio (`*.csproj.user`, `*.pubxml.user`).
- Le regole di stile C# intermedie di `.editorconfig` e il controllo di advisory di sicurezza sui pacchetti NuGet di test (`Da verificare` tramite esecuzione dedicata).
- L'esecuzione diretta di `dotnet build`, `dotnet publish`, `dotnet run --project ContextBundler.Tests` e `bench_contextbundler.py` in questa analisi statica (i risultati di build/publish, i `46/46` test e le metriche prestazionali sono acquisiti dai report di benchmark in `Benchmarks/` e dalle verifiche registrate sul repository).
