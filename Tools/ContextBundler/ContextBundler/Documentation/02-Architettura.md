---
title: Architettura ContextBundler
copyright: © 2026 Stefano Vesco (IK0VCK) - CatSW. All rights reserved.
author: IK0VCK
type: architecture
product: Turbo-AI Tools
solution: ContextBundler
project: ContextBundler
version: 1.7
updated: 2026-12-29
---
# Architettura ContextBundler

Tutti i percorsi in questo documento sono relativi alla radice della solution (`Tools/ContextBundler/`).

## 1. Struttura della solution e dei progetti

La solution `ContextBundler.slnx` adotta il formato `.slnx` e comprende due progetti configurati su target runtime `net11.0` (`.NET 11`, STS) con `ImplicitUsings` e `Nullable` abilitati:

| Progetto / File | Tipo | Target runtime | Configurazione principale | Path |
|---|---|---|---|---|
| `ContextBundler` | Applicazione console (`Exe`) | `net11.0` | `PublishAot=True`, versione assembly/file `1.7.0.0`, `InternalsVisibleTo` verso `ContextBundler.Tests`, copia `appsettings.json` (`PreserveNewest`) | `ContextBundler/ContextBundler.csproj` |
| `ContextBundler.Tests` | Progetto di test eseguibile (`Exe`, `IsPackable=false`, `PlatformTarget=x64`) | `net11.0` | Runner `Microsoft.Testing.Platform` (`UseMicrosoftTestingPlatformRunner`, `TestingPlatformDotnetTestSupport`), fixture sotto `Golden\**\*` (`PreserveNewest`) | `ContextBundler.Tests/ContextBundler.Tests.csproj` |

La configurazione condivisa di build in `Directory.Build.props` centralizza tutti gli output sotto `artifacts/` accanto alla solution:

- `BaseOutputPath`: `artifacts\bin\<ProjectName>\`
- `BaseIntermediateOutputPath`: `artifacts\obj\<ProjectName>\`
- `PublishDir`: `artifacts\publish\`
- `PackageOutputPath`: `artifacts\packages\`
- `AppendTargetFrameworkToOutputPath` e `AppendRuntimeIdentifierToOutputPath` impostati a `false` (output in `artifacts\bin\<ProjectName>\<Configuration>\`).
- Nessun `TargetFramework` è definito in `Directory.Build.props`: ciascun `.csproj` dichiara il proprio.

## 2. Moduli e responsabilità

L'applicativo `ContextBundler` separa l'ingresso CLI e l'I/O (`Program.cs`, `Cli/`) da modelli, costanti e servizi applicativi (`Models/`, `Constants/`, `Services/`):

| Area / Modulo | Classe / Tipo | Responsabilità | Path |
|---|---|---|---|
| Entry CLI e I/O | Top-level statements | Parsing opzioni `--stdout` e `--base64`, risoluzione precedenza Base64 (`--base64` > env > `false`), lettura/normalizzazione manifest (`#`, trim, rimozione bullet `-`/`*`, `Distinct`), invocazione `SessionDirectiveConfig` e `BundleGenerator`, scrittura output UTF-8 senza BOM, report diagnostici su console/`stderr`, exit code | `ContextBundler/Program.cs` |
| Risoluzione automatica richiesta | `SmartAssFileResolver` (`internal static`) | Modalità senza argomenti posizionali: seleziona il file `context-request*.md` più recente in `cwd` o lo sposta da `~/Downloads`, costruendo gli argomenti equivalenti (`..`, input, `context-out-<desc>.md`) | `ContextBundler/Cli/SmartAssFileResolver.cs` |
| Costanti e pattern | `BundleFormatConstants` (`internal static partial`) | Versione formato (`3`), soglia informativa dimensione (`300 * 1024` byte), `MarkdownEscaping` (`"none"`), `NewlineRepresentation` (`"preserved"`), mappa linguaggi `LangMap`, pattern `[GeneratedRegex]` per segreti, mojibake, sequenze di controllo e fence Markdown | `ContextBundler/Constants/BundleFormatConstants.cs` |
| Modelli: risultato | `BundleResult` (`internal sealed`) | Incapsula `BundleText`, conteggi (`IncludedCount`, `TotalEntries`, `TotalBytes`), `Warnings` e flag `ToBase64` | `ContextBundler/Models/BundleResult.cs` |
| Modelli: avvisi | `BundleWarnings` (`internal sealed`), `SecretHit` (`internal sealed record`) | Raccoglie esclusioni (`Missing`, `OutsideRoot`, `SkippedBinary`, `Rooted`) e diagnostiche (`Secret`, `Mojibake`, `LiteralControl`, `Json`, `MdFence`); calcola `ExcludedCount` ed `ExitCode` | `ContextBundler/Models/BundleWarnings.cs` |
| Modelli: file elaborato | `ProcessedFile` (`internal sealed`) | Esito di una singola entry: `Rel`, `FileBlockText`, `ContentBytesLength` e flag `HadBom` | `ContextBundler/Models/ProcessedFile.cs` |
| Modelli: intervallo righe | `FileRange` (`internal readonly record struct`) | Intervallo di righe 1-based inclusivo (`Start`, `End`) per estratti parziali | `ContextBundler/Models/FileRange.cs` |
| Orchestrazione bundle | `BundleGenerator` (`internal static`) | Itera sequenzialmente le entry tramite `FileBlockBuilder.Build`, accumula byte e blocchi in `StringBuilder`, costruisce l'header con `BundleHeaderBuilder.Build`, esegue il trim in-place del whitespace finale di `fileBlocks` per accodare l'eventuale `<session_directive>` e applica l'eventuale codifica Base64 | `ContextBundler/Services/BundleGenerator.cs` |
| Parsing entry | `EntryParser` (`internal static`) | Separa il percorso relativo da uno o più intervalli `:a-b[,c-d]` (evitando falsi positivi sulle lettere di unità Windows tramite indice `> 1`) | `ContextBundler/Services/EntryParser.cs` |
| Costruzione blocco file | `FileBlockBuilder` (`internal static`) | Verifica contenimento lessicale (`TryResolveInsideRoot`), esistenza ed esclusione binari; rimuove eventuale BOM UTF-8; estrae eventuali range (`SplitLines`) preservando i terminatori originali; esegue diagnostiche (con parse JSON singolo se privo di range); calcola byte UTF-8 e `SHA-256`; formatta il blocco del file | `ContextBundler/Services/FileBlockBuilder.cs` |
| Costruzione header | `BundleHeaderBuilder` (`internal static`) | Genera le righe dichiarative `# CONTEXT BUNDLE`, metadati formato/encoding/BOM/control sequence, blocchi `# ExcludedEntries` e `# SecretWarnings`, e avvia in parallelo `git log` e `git status` tramite `GitInfoProvider.RunGitAsync` accodandone i risultati in ordine fisso con `GitInfoProvider.AppendGitBlock` | `ContextBundler/Services/BundleHeaderBuilder.cs` |
| Integrazione Git | `GitInfoProvider` (`internal static`) | Avvia il processo esterno `git` in `rootPath` con `RunGitAsync`, drenando asincronamente `StandardError` e `StandardOutput` in parallelo; formatta i blocchi con `AppendGitBlock` omettendo il blocco in caso di errore | `ContextBundler/Services/GitInfoProvider.cs` |
| Classificazione file | `FileTypeClassifier` (`internal static`) | Rilevamento binario euristico (presenza di byte `0x00` nei primi `8000` byte), mapping estensione-linguaggio (`GetLanguage`) e predicati `.json` / `.md` | `ContextBundler/Services/FileTypeClassifier.cs` |
| Diagnostica encoding | `EncodingDiagnostics` (`internal static`) | Rimozione del BOM UTF-8 (`EF BB BF` con `StripBom`) e rilevamento euristico di mojibake (`HasMojibake`) | `ContextBundler/Services/EncodingDiagnostics.cs` |
| Scansione segreti | `SecretScanner` (`internal static`) | Applica i pattern di `BundleFormatConstants.SecretPatterns` registrando `SecretHit` con numero di riga sorgente (senza il valore trovato) | `ContextBundler/Services/SecretScanner.cs` |
| Validazione JSON | `JsonValidator` (`internal static`) | Verifica sintattica JSON as-is tramite `System.Text.Json.JsonDocument.Parse` senza normalizzazioni | `ContextBundler/Services/JsonValidator.cs` |
| Scansione control sequence | `LiteralControlSequenceScanner` (`internal static`) | Rileva `\r`, `\n`, `\t` letterali dentro code span Markdown senza alterare il contenuto | `ContextBundler/Services/LiteralControlSequenceScanner.cs` |
| Scansione fence Markdown | `MarkdownFenceScanner` (`internal static`) | Conta i marcatori di fence in file `.md` per segnalare conteggi dispari | `ContextBundler/Services/MarkdownFenceScanner.cs` |
| Configurazione direttiva | `SessionDirectiveConfig` (`internal static`) | Legge `appsettings.json` accanto all'eseguibile (creandolo con i default se assente) usando `JsonNode.Parse` per compatibilità `PublishAot` | `ContextBundler/Services/SessionDirectiveConfig.cs` |
| Costruzione direttiva | `SessionDirectiveBuilder` (`internal static`) | Genera il blocco `<session_directive>` in coda ai soli bundle originati da `context-request-start-session-*.md` | `ContextBundler/Services/SessionDirectiveBuilder.cs` |

Nota implementativa verificata in `ContextBundler/Services/FileBlockBuilder.cs`: `FileTypeClassifier.GetLanguage(ext)` viene invocato ma il risultato è scartato (`_ = ...`) per mantenere parità con il codice originario senza usarlo nel blocco generato.

## 3. Dipendenze

### Dipendenze interne e pacchetti di terze parti

- **`ContextBundler`**: non dichiara alcun `PackageReference`; dipende esclusivamente dalle librerie standard `.NET 11` (`net11.0`, incluse `System.Security.Cryptography`, `System.Text.Json`, `System.Text.Json.Nodes`, `System.Text.RegularExpressions`, `System.Diagnostics`, `System.Reflection`).
- **`ContextBundler.Tests`**: dipende internamente da `ContextBundler` tramite `<ProjectReference Include="..\ContextBundler\ContextBundler.csproj" />` (supportato da `<InternalsVisibleTo Include="ContextBundler.Tests" />` in `ContextBundler.csproj`) e dai seguenti pacchetti NuGet (versioni da `ContextBundler.Tests/ContextBundler.Tests.csproj`):
  - `xunit.v3` (`4.0.4`)
  - `xunit.runner.visualstudio` (`4.0.2`, `PrivateAssets="all"`)
  - `Microsoft.NET.Test.Sdk` (`18.13.0`)

### Grafo delle dipendenze tra moduli

Non risultano cicli di dipendenza né violazioni di confine tra namespace o progetti. Le relazioni verificate seguono una direzione aciclica dall'ingresso verso servizi, modelli e costanti:

```mermaid
flowchart TD
    Tests[ContextBundler.Tests] -->|ProjectReference + InternalsVisibleTo| ContextBundler[ContextBundler]
    Program[Program.cs] --> SmartAssFileResolver
    Program --> SessionDirectiveConfig
    Program --> BundleGenerator
    Program --> BundleFormatConstants
    Program --> Models
    BundleGenerator --> FileBlockBuilder
    BundleGenerator --> BundleHeaderBuilder
    BundleGenerator --> SessionDirectiveBuilder
    BundleGenerator --> Models
    FileBlockBuilder --> EntryParser
    FileBlockBuilder --> FileTypeClassifier
    FileBlockBuilder --> EncodingDiagnostics
    FileBlockBuilder --> SecretScanner
    FileBlockBuilder --> LiteralControlSequenceScanner
    FileBlockBuilder --> JsonValidator
    FileBlockBuilder --> MarkdownFenceScanner
    FileBlockBuilder --> Models
    BundleHeaderBuilder --> GitInfoProvider
    BundleHeaderBuilder --> BundleFormatConstants
    BundleHeaderBuilder --> Models
    EntryParser --> Models
    SecretScanner --> BundleFormatConstants
    SecretScanner --> Models
    EncodingDiagnostics --> BundleFormatConstants
    LiteralControlSequenceScanner --> BundleFormatConstants
    MarkdownFenceScanner --> BundleFormatConstants
    FileTypeClassifier --> BundleFormatConstants
```

## 4. Confini (Boundaries)

- **Confine di visibilità C# (`public` / `internal`)**: nessuna classe di dominio o servizio in `Cli/`, `Constants/`, `Models/` o `Services/` espone un'API `public` esterna; tutti i tipi applicativi sono `internal`. L'unico accesso diretto dall'esterno dell'assembly è concesso a `ContextBundler.Tests` tramite `InternalsVisibleTo`, così da testare i servizi senza lanciare l'eseguibile come sottoprocesso.
- **Contratto pubblico esterno**: l'interfaccia pubblica di `ContextBundler` è costituita esclusivamente da:
  - **CLI**: `<rootPath> <inputFile.md> [outputFile.md] [--stdout] [--base64]` (o nessun argomento posizionale in modalità automatica) e codici di uscita `0` (successo, inclusi avvisi non bloccanti), `1` (errore argomenti o input non trovato) e `2` (bundle scritto ma con almeno una entry esclusa).
  - **Variabile d'ambiente**: `TURBOAI_CONTEXTBUNDLER_OUTPUT_BASE64` (`true`/`false`), letta con precedenza inferiore al flag `--base64` e superiore al default `false` (valori non validi ricadono silenziosamente sul default).
  - **Configurazione locale**: `appsettings.json` in `AppContext.BaseDirectory` (sezione `SessionDirective` con `Enabled` e `DirectiveLines`).
  - **Formato testuale di uscita**: bundle `BundleFormatVersion: 3` con header `# CONTEXT BUNDLE` (incluso `# TurboAiWorkingRoot`), blocchi `<<<FILE ...>>>` con chiusura `<<<END FILE>>>`, eventuale blocco `<session_directive>` in coda o intera codifica Base64 UTF-8.
- **Confini di filesystem e sistemi esterni**:
  - **Filesystem locale**: lettura del file di richiesta e dei sorgenti sotto `rootPath`; lettura/creazione di `appsettings.json` accanto all'eseguibile; nella sola modalità senza argomenti posizionali, eventuale spostamento di `context-request*.md` da `~/Downloads` alla directory corrente (eliminando l'eventuale file omonimo in `cwd`); scrittura del bundle su `outputFile`, `<rootPath>/context_bundle.md` oppure `context-out-<desc>.md`.
  - **Processo esterno `git`**: `GitInfoProvider.RunGitAsync` avvia `git` tramite `Process.Start` con `WorkingDirectory = rootPath`, `RedirectStandardOutput = true`, `RedirectStandardError = true` e `UseShellExecute = false`, in sola lettura per `log -1 --oneline` e `status --short`. Le due invocazioni sono avviate in parallelo da `BundleHeaderBuilder.Build` e i rispettivi stream `stderr` e `stdout` vengono drenati asincronamente in parallelo prima di `WaitForExitAsync`; in caso di errore o assenza di `git`, i blocchi vengono omessi senza fallire.
  - **Confini di rete**: nessuno. L'applicativo non apre socket né effettua richieste HTTP.
- **Confine di validazione dei percorsi**: `FileBlockBuilder.Build` invoca `TryResolveInsideRoot` prima di qualsiasi accesso su disco (`File.Exists` / `File.ReadAllBytes`), classificando le entry respinte in `BundleWarnings.OutsideRoot` (e `Rooted` se `Path.IsPathRooted(rel)` è vero). Il controllo in `TryResolveInsideRoot` usa `Path.GetFullPath` e `Path.GetRelativePath` su base puramente lessicale: eventuali junction, symlink o mount point interni a `rootPath` non vengono risolti verso il bersaglio reale.

## 5. Entry point

| Tipo | File / Classe / Metodo | Modalità di attivazione |
|---|---|---|
| Eseguibile CLI (esplicito) | `ContextBundler/Program.cs` / `<Program>$` (top-level) / `<Main>$` | Invocazione con `<rootPath> <inputFile.md> [outputFile.md] [--stdout] [--base64]` |
| Eseguibile CLI (automatico) | `ContextBundler/Cli/SmartAssFileResolver.cs` / `SmartAssFileResolver` / `TryResolve` | Invocazione di `Program.cs` senza argomenti posizionali |
| Entry point di orchestrazione interno | `ContextBundler/Services/BundleGenerator.cs` / `BundleGenerator` / `Generate` | Chiamato da `Program.cs` o direttamente dal progetto di test tramite `InternalsVisibleTo` |
| Runner di test | `ContextBundler.Tests/ContextBundler.Tests.csproj` / *Da verificare* | Eseguibile `Exe` su `Microsoft.Testing.Platform` (sorgenti `.cs` di test non ispezionati) |

## 6. Flussi principali

### Flusso 1: Avvio CLI, acquisizione input e scrittura output

- **Trigger**: avvio dell'eseguibile `ContextBundler`.

| Ordine | File / Classe / Metodo | Operazione eseguita |
|---|---|---|
| 1 | `ContextBundler/Program.cs` / top-level statements | Separa `--stdout` e `--base64` dagli argomenti posizionali e determina la modalità Base64 (`--base64` > `TURBOAI_CONTEXTBUNDLER_OUTPUT_BASE64` > `false`). |
| 2 | `ContextBundler/Cli/SmartAssFileResolver.cs` / `SmartAssFileResolver` / `TryResolve` | Se gli argomenti posizionali sono `0`, individua il `context-request*.md` più recente in `cwd` o lo sposta da `~/Downloads`, restituendo `["..", candidate, "context-out-<desc>.md"]`; in assenza di candidati restituisce `null` e `Program.cs` esce con codice `1`. |
| 3 | `ContextBundler/Program.cs` / top-level statements | Verifica almeno 2 argomenti posizionali, normalizza `rootPath` con `Path.GetFullPath`, calcola `outputFile` (default `<rootPath>/context_bundle.md`), verifica l'esistenza di `inputFile` (altrimenti exit `1`) e normalizza le entry (trim, rimozione righe vuote e `#`, rimozione bullet `-`/`*`, `Distinct`). |
| 4 | `ContextBundler/Services/SessionDirectiveConfig.cs` / `SessionDirectiveConfig` / `Load` | Legge (o crea con i default) `appsettings.json` in `AppContext.BaseDirectory`, restituendo `(Enabled, DirectiveLines)`. |
| 5 | `ContextBundler/Services/BundleGenerator.cs` / `BundleGenerator` / `Generate` | Esegue il flusso di generazione del bundle (Flusso 2) e restituisce `BundleResult`. |
| 6 | `ContextBundler/Program.cs` / top-level statements | Scrive `BundleText` su `Console.Out` (`--stdout`) o su `outputFile` in UTF-8 senza BOM; stampa statistiche, soglia dimensione e liste di `BundleWarnings` su `stdout` (o `stderr` con `--stdout`); ritorna `BundleWarnings.ExitCode` (`0` o `2`). |

### Flusso 2: Elaborazione sequenziale del bundle

- **Trigger**: chiamata a `BundleGenerator.Generate(rootPath, sourceListName, entries, log, ...)`.

| Ordine | File / Classe / Metodo | Operazione eseguita |
|---|---|---|
| 1 | `ContextBundler/Services/BundleGenerator.cs` / `BundleGenerator` / `Generate` | Inizializza `BundleWarnings`, lista `bomFiles`, contatore byte e `StringBuilder` `fileBlocks`, quindi itera sequenzialmente tutte le entry. |
| 2 | `ContextBundler/Services/EntryParser.cs` / `EntryParser` / `Parse` | Per ciascuna entry separa il percorso relativo dagli eventuali intervalli `FileRange` (`:a-b[,c-d]`). |
| 3 | `ContextBundler/Services/FileBlockBuilder.cs` / `FileBlockBuilder` / `Build` | Verifica il contenimento lessicale in `rootPath` (`TryResolveInsideRoot`), l'esistenza su disco e l'assenza di contenuto binario (`FileTypeClassifier.IsLikelyBinary`); in caso contrario registra in `BundleWarnings` e salta la entry. |
| 4 | `ContextBundler/Services/EncodingDiagnostics.cs` / `EncodingDiagnostics` / `StripBom` | Rimuove l'eventuale BOM UTF-8 (`EF BB BF`) e decodifica i byte come UTF-8. |
| 5 | `ContextBundler/Services/FileBlockBuilder.cs` / `FileBlockBuilder` / `Build` + `SecretScanner.Scan` | Se sono presenti range, estrae i segmenti clamped (`SplitLines`) preservando i terminatori originali con marcatore `>>>> [righe a-b omesse] <<<<` tra intervalli discontinui e scansiona i segreti per segmento; altrimenti usa l'intero file e scansiona dalla riga `1`. |
| 6 | `ContextBundler/Services/FileBlockBuilder.cs` / `FileBlockBuilder` / `Build` | Esegue le diagnostiche (`EncodingDiagnostics.HasMojibake`, `LiteralControlSequenceScanner.HasLiteralControlSequences`, `JsonValidator.TryParse` per `.json` con singolo parse se `ranges.Count == 0`, `MarkdownFenceScanner.CountFenceMarkers` per `.md`), calcola byte UTF-8 e `SHA-256` sul contenuto emesso e costruisce `ProcessedFile`. |
| 7 | `ContextBundler/Services/BundleHeaderBuilder.cs` / `BundleHeaderBuilder` / `Build` | Genera l'header `# CONTEXT BUNDLE`, `SourceBOM`, `LiteralControlSequences`, gli eventuali `# ExcludedEntries` e `# SecretWarnings` (`AppendWarnings`), avvia in parallelo `GitInfoProvider.RunGitAsync` per `log -1 --oneline` e `status --short` e ne accoda l'output in ordine fisso con `GitInfoProvider.AppendGitBlock`. |
| 8 | `ContextBundler/Services/SessionDirectiveBuilder.cs` / `SessionDirectiveBuilder` / `Build` | Se `enabled` è `true` e `sourceListName` inizia con `context-request-start-session-`, genera il blocco `<session_directive>`; in tal caso `BundleGenerator.Generate` rimuove in-place il whitespace finale di `fileBlocks` e accoda `\n\n` + direttiva + `\n`. |
| 9 | `ContextBundler/Services/BundleGenerator.cs` / `BundleGenerator` / `Generate` | Concatena `header + fileBlocks.ToString()`, calcola `IncludedCount`, converte opzionalmente l'intero bundle in Base64 UTF-8 se `toBase64` è `true`, e restituisce `BundleResult`. |

```mermaid
sequenceDiagram
    participant P as Program.cs
    participant C as SessionDirectiveConfig
    participant G as BundleGenerator
    participant FB as FileBlockBuilder
    participant EP as EntryParser
    participant SC as Scanners / Diagnostics
    participant HB as BundleHeaderBuilder
    participant GIT as GitInfoProvider
    participant SD as SessionDirectiveBuilder

    P->>C: Load(log)
    P->>G: Generate(rootPath, sourceListName, entries, ...)
    loop sequenziale per ogni entry
        G->>FB: Build(rootPath, rawEntry, warnings, log)
        FB->>EP: Parse(rawEntry)
        FB->>SC: IsLikelyBinary / StripBom / SecretScanner / Mojibake / Control / Json / MdFence
        FB-->>G: ProcessedFile (o null se escluso)
    end
    G->>HB: Build(rootPath, sourceListName, bomFiles, warnings)
    par git log e git status in parallelo
        HB->>GIT: RunGitAsync(rootPath, "log -1 --oneline")
        HB->>GIT: RunGitAsync(rootPath, "status --short")
    end
    HB->>GIT: AppendGitBlock (ordine fisso: log, poi status)
    G->>SD: Build(sourceListName, enabled, lines)
    G-->>P: BundleResult
```

## 7. Modello di esecuzione: decisione no-go sulla pipeline a stadi

L'elaborazione delle entry resta intenzionalmente sequenziale in `BundleGenerator.Generate` / `FileBlockBuilder.Build`. L'ipotesi di introdurre una pipeline a stadi concorrente/asincrona (con pooling dei buffer e backpressure) è stata valutata sul profilo dei costi di `net11.0` Native AOT (`Benchmarks/Profilo-pipeline.md`) e scartata (**NO-GO**) per i seguenti motivi verificati:

- **Margine insufficiente sul carico rappresentativo**: sul dataset `medium` (`87,1` ms mediani prima delle micro-ottimizzazioni), il costo base `floor` (`71,8` ms, `82%`) lascia un tempo massimo recuperabile dall'elaborazione file pari a circa `15,3` ms (`17,6%`), al di sotto di entrambe le soglie fissate per giustificare la complessità di una pipeline (`>= 50` ms e `>= 20%`, pari a `17,4` ms). Anche sul caso `medium-git`, tutto il delta sopra `floor` (`23,9` ms, `25%`) resta sotto i `50` ms.
- **Costi non eliminabili da una pipeline**: il caso `floor` include l'avvio del processo e due invocazioni di `git`, che una pipeline tra lettori/parser/writer non elimina. Il solo caso in cui domina l'elaborazione dei file (`large`, `296,0` ms, di cui `224,2` ms per i file) è un dataset non realistico (~`15,6 MiB` nominali).
- **Scelta adottata**: al posto della pipeline a stadi sono state implementate le tre micro-ottimizzazioni compatibili con il flusso sequenziale e a parità di output (`GitInfoProvider.RunGitAsync` avviato in parallelo con drenaggio di `stderr`, parse JSON singolo per file `.json` senza range in `FileBlockBuilder.Build`, e trim in-place di `fileBlocks` prima di `<session_directive>` in `BundleGenerator.Generate`).

## 8. Ambito non ispezionato

Per attenersi al solo perimetro verificato sui sorgenti letti in questa analisi, si dichiara che non sono stati ispezionati:

- I file sorgente `.cs` e le fixture sotto `ContextBundler.Tests/` (`ContextBundler.Tests/Golden/`); per `ContextBundler.Tests` sono stati verificati solo `ContextBundler.slnx` e `ContextBundler.Tests/ContextBundler.Tests.csproj`.
- I file `ContextBundler/appsettings.json`, `ContextBundler/Properties/PublishProfiles/FolderProfile.pubxml`, `.gitattributes` ed `.editorconfig`.
- I report di benchmark completi `Benchmarks/Baseline-net10.md` e `Benchmarks/Confronto-net11.md` (i numeri citati nel §7 provengono direttamente dal file `Benchmarks/Profilo-pipeline.md` ispezionato).
