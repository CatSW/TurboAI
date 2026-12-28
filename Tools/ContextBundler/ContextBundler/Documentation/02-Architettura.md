---
title: Architettura ContextBundler
copyright: © 2026 Stefano Vesco (IK0VCK) - CatSW. All rights reserved.
author: IK0VCK
type: architecture
product: Turbo-AI Tools
solution: ContextBundler
project: ContextBundler
version: 1.6
updated: 2026-12-28
---
# Architettura ContextBundler

Tutti i percorsi in questo documento sono relativi alla radice della solution (`Tools/ContextBundler/`).

## 1. Struttura della solution e dei progetti

La solution `ContextBundler.slnx` adotta il formato `.slnx` e comprende due progetti configurati su target runtime `net10.0` (`.NET 10`) con `ImplicitUsings` e `Nullable` abilitati:

| Progetto / File | Tipo | Target runtime | Configurazione principale | Path |
|---|---|---|---|---|
| `ContextBundler` | Applicazione console (`Exe`) | `net10.0` | `PublishAot=True`, versione assembly/file `1.6.0.0`, `InternalsVisibleTo` verso `ContextBundler.Tests`, copia `appsettings.json` | `ContextBundler/ContextBundler.csproj` |
| `ContextBundler.Tests` | Progetto di test eseguibile (`Exe`, `IsPackable=false`, `PlatformTarget=x64`) | `net10.0` | Runner `Microsoft.Testing.Platform` (`UseMicrosoftTestingPlatformRunner`, `TestingPlatformDotnetTestSupport`), fixture sotto `Golden\**\*` | `ContextBundler.Tests/ContextBundler.Tests.csproj` |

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
| Entry CLI e I/O | Top-level statements | Parsing opzioni `--stdout` e `--base64`, risoluzione precedenza Base64 (CLI > env > default), lettura/normalizzazione file di richiesta, invocazione `SessionDirectiveConfig` e `BundleGenerator`, scrittura output, report diagnostici su console/`stderr`, exit code | `ContextBundler/Program.cs` |
| Risoluzione automatica richiesta | `SmartAssFileResolver` (`internal`) | Modalità senza argomenti posizionali: seleziona il file `context-request*.md` più recente in `cwd` o lo sposta da `~/Downloads`, costruendo gli argomenti equivalenti (`..`, input, `context-out-<desc>.md`) | `ContextBundler/Cli/SmartAssFileResolver.cs` |
| Costanti e pattern | `BundleFormatConstants` (`internal static partial`) | Versione formato (`3`), soglia informativa dimensione (`300 * 1024` byte), `MarkdownEscaping` (`"none"`), `NewlineRepresentation` (`"preserved"`), mappa linguaggi `LangMap`, pattern `[GeneratedRegex]` per segreti, mojibake, sequenze di controllo e fence Markdown | `ContextBundler/Constants/BundleFormatConstants.cs` |
| Modelli: risultato | `BundleResult` (`internal sealed`) | Incapsula `BundleText`, conteggi (`IncludedCount`, `TotalEntries`, `TotalBytes`), `Warnings` e flag `ToBase64` | `ContextBundler/Models/BundleResult.cs` |
| Modelli: avvisi | `BundleWarnings`, `SecretHit` (`internal sealed`) | Raccoglie esclusioni (`Missing`, `OutsideRoot`, `SkippedBinary`, `Rooted`) e diagnostiche (`Secret`, `Mojibake`, `LiteralControl`, `Json`, `MdFence`); calcola `ExcludedCount` ed `ExitCode` | `ContextBundler/Models/BundleWarnings.cs` |
| Modelli: file elaborato | `ProcessedFile` (`internal sealed`) | Esito di una singola entry: percorso relativo, blocco testuale pronto, lunghezza byte del contenuto e flag `HadBom` | `ContextBundler/Models/ProcessedFile.cs` |
| Modelli: intervallo righe | `FileRange` (`internal readonly record struct`) | Intervallo di righe 1-based inclusivo (`Start`, `End`) per estratti parziali | `ContextBundler/Models/FileRange.cs` |
| Orchestrazione bundle | `BundleGenerator` (`internal`) | Itera le entry tramite `FileBlockBuilder`, accumula byte e blocchi, costruisce l'header con `BundleHeaderBuilder`, accoda l'eventuale `<session_directive>` e applica l'eventuale codifica Base64 | `ContextBundler/Services/BundleGenerator.cs` |
| Parsing entry | `EntryParser` (`internal`) | Separa il percorso relativo da uno o più intervalli `:a-b[,c-d]` (evitando falsi positivi sulle lettere di unità Windows tramite indice `> 1`) | `ContextBundler/Services/EntryParser.cs` |
| Costruzione blocco file | `FileBlockBuilder` (`internal`) | Verifica contenimento in `rootPath`, esistenza ed esclusione binari; rimuove eventuale BOM UTF-8; estrae eventuali range preservando i terminatori originali; esegue diagnostiche; calcola byte UTF-8 e `SHA-256`; formatta il blocco del file | `ContextBundler/Services/FileBlockBuilder.cs` |
| Costruzione header | `BundleHeaderBuilder` (`internal`) | Genera le righe dichiarative `# CONTEXT BUNDLE`, metadati formato/encoding/BOM/control sequence, blocchi `# ExcludedEntries` e `# SecretWarnings`, e informazioni Git tramite `GitInfoProvider` | `ContextBundler/Services/BundleHeaderBuilder.cs` |
| Integrazione Git | `GitInfoProvider` (`internal`) | Esegue il processo esterno `git` in `rootPath` per `log -1 --oneline` e `status --short`, omettendo il blocco in caso di errore | `ContextBundler/Services/GitInfoProvider.cs` |
| Classificazione file | `FileTypeClassifier` (`internal`) | Rilevamento binario euristico (presenza di byte `0x00` nei primi 8000 byte), mapping estensione-linguaggio e predicati `.json` / `.md` | `ContextBundler/Services/FileTypeClassifier.cs` |
| Diagnostica encoding | `EncodingDiagnostics` (`internal`) | Rimozione del BOM UTF-8 (`EF BB BF`) e rilevamento euristico di mojibake | `ContextBundler/Services/EncodingDiagnostics.cs` |
| Scansione segreti | `SecretScanner` (`internal`) | Applica i pattern di `BundleFormatConstants.SecretPatterns` registrando `SecretHit` con numero di riga sorgente (senza il valore trovato) | `ContextBundler/Services/SecretScanner.cs` |
| Validazione JSON | `JsonValidator` (`internal`) | Verifica sintattica JSON as-is tramite `System.Text.Json.JsonDocument.Parse` senza normalizzazioni | `ContextBundler/Services/JsonValidator.cs` |
| Scansione control sequence | `LiteralControlSequenceScanner` (`internal`) | Rileva `\r`, `\n`, `\t` letterali dentro code span Markdown senza alterare il contenuto | `ContextBundler/Services/LiteralControlSequenceScanner.cs` |
| Scansione fence Markdown | `MarkdownFenceScanner` (`internal`) | Conta i marcatori di fence in file `.md` per segnalare conteggi dispari | `ContextBundler/Services/MarkdownFenceScanner.cs` |
| Configurazione direttiva | `SessionDirectiveConfig` (`internal`) | Legge `appsettings.json` accanto all'eseguibile (creandolo con i default se assente) usando `JsonNode` per compatibilità `PublishAot` | `ContextBundler/Services/SessionDirectiveConfig.cs` |
| Costruzione direttiva | `SessionDirectiveBuilder` (`internal`) | Genera il blocco `<session_directive>` in coda ai soli bundle originati da `context-request-start-session-*.md` | `ContextBundler/Services/SessionDirectiveBuilder.cs` |

Nota implementativa verificata in `ContextBundler/Services/FileBlockBuilder.cs`: `FileTypeClassifier.GetLanguage(ext)` viene invocato ma il risultato è scartato (`_ = ...`) per mantenere parità con la struttura originaria senza usarlo nel blocco generato.

## 3. Dipendenze

### Dipendenze interne e pacchetti di terze parti

- **`ContextBundler`**: non dichiara alcun `PackageReference`; dipende esclusivamente dalle librerie standard .NET (`net10.0`, incluse `System.Security.Cryptography`, `System.Text.Json`, `System.Text.RegularExpressions`, `System.Diagnostics`).
- **`ContextBundler.Tests`**: dipende internamente da `ContextBundler` tramite `<ProjectReference Include="..\ContextBundler\ContextBundler.csproj" />` (supportato da `<InternalsVisibleTo Include="ContextBundler.Tests" />` in `ContextBundler.csproj`) e dai seguenti pacchetti NuGet (versioni da `ContextBundler.Tests/ContextBundler.Tests.csproj`):
  - `xunit.v3` (`4.0.4`)
  - `xunit.runner.visualstudio` (`4.0.2`, `PrivateAssets="all"`)
  - `Microsoft.NET.Test.Sdk` (`18.13.0`)

### Grafo delle dipendenze tra moduli

Non risultano cicli di dipendenza né violazioni di confine tra namespace o progetti. Le relazioni verificate seguono una direzione aciclica dall'ingresso verso servizi, modelli e costanti:

```mermaid
flowchart TD
    Tests[ContextBundler.Tests] -->|ProjectReference + InternalsVisibleTo| Program[Program.cs]
    Tests -->|invoca direttamente| BundleGenerator
    Program --> SmartAssFileResolver
    Program --> SessionDirectiveConfig
    Program --> BundleGenerator
    Program --> BundleFormatConstants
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
  - **Formato testuale di uscita**: bundle `BundleFormatVersion: 3` con header `# CONTEXT BUNDLE` (incluso `# TurboAiWorkingRoot`), blocchi `<<<FILE ...>>>` con chiusura di fine file, eventuale blocco `<session_directive>` in coda o intera codifica Base64 UTF-8.
- **Confini di filesystem e sistemi esterni**:
  - **Filesystem locale**: lettura del file di richiesta e dei sorgenti sotto `rootPath`; lettura/creazione di `appsettings.json` accanto all'eseguibile; nella sola modalità senza argomenti posizionali, eventuale spostamento di `context-request*.md` da `~/Downloads` alla directory corrente; scrittura del bundle su `outputFile`, `<rootPath>/context_bundle.md` oppure `context-out-<desc>.md`.
  - **Processo esterno `git`**: `GitInfoProvider.RunGit` avvia `git` tramite `Process.Start` con `WorkingDirectory = rootPath`, stdout e stderr ridiretti (`UseShellExecute = false`), in sola lettura per `log -1 --oneline` e `status --short`. In caso di errore o assenza di `git`, i blocchi vengono omessi senza fallire.
  - **Confini di rete**: nessuno. L'applicativo non apre socket né effettua richieste HTTP.
- **Confine di validazione dei percorsi**: `FileBlockBuilder.Build` invoca `TryResolveInsideRoot` prima di qualsiasi accesso su disco (`File.Exists` / `File.ReadAllBytes`), classificando le entry respinte in `BundleWarnings.OutsideRoot` (e `Rooted` se il percorso è radicato). Il dettaglio implementativo di `TryResolveInsideRoot` non è stato ispezionato in questa analisi (vedi §7; valutazione di sicurezza: `Da verificare`).

## 5. Entry point

| Tipo | File / Classe / Metodo | Modalità di attivazione |
|---|---|---|
| Eseguibile CLI (esplicito) | `ContextBundler/Program.cs` / `<Program>$` (top-level) / `<Main>$` | Invocazione con `<rootPath> <inputFile.md> [outputFile.md] [--stdout] [--base64]` |
| Eseguibile CLI (automatico) | `ContextBundler/Cli/SmartAssFileResolver.cs` / `SmartAssFileResolver` / `TryResolve` | Invocazione di `Program.cs` senza argomenti posizionali |
| Entry point di orchestrazione interno | `ContextBundler/Services/BundleGenerator.cs` / `BundleGenerator` / `Generate` | Chiamato da `Program.cs` o direttamente dal progetto di test tramite `InternalsVisibleTo` |
| Runner di test | `ContextBundler.Tests/ContextBundler.Tests.csproj` / *Da verificare* | Eseguibile `Exe` su `Microsoft.Testing.Platform` (sorgenti di test non ispezionati) |

## 6. Flussi principali

### Flusso 1: Avvio CLI, acquisizione input e scrittura output

- **Trigger**: avvio dell'eseguibile `ContextBundler`.

| Ordine | File / Classe / Metodo | Operazione eseguita |
|---|---|---|
| 1 | `ContextBundler/Program.cs` / top-level statements | Separa `--stdout` e `--base64` dagli argomenti posizionali e determina la modalità Base64 (`--base64` > `TURBOAI_CONTEXTBUNDLER_OUTPUT_BASE64` > `false`). |
| 2 | `ContextBundler/Cli/SmartAssFileResolver.cs` / `SmartAssFileResolver` / `TryResolve` | Se gli argomenti posizionali sono 0, individua il `context-request*.md` più recente in `cwd` o lo sposta da `~/Downloads`, restituendo `["..", candidate, "context-out-<desc>.md"]`; in assenza di candidati restituisce `null` e `Program.cs` esce con codice `1`. |
| 3 | `ContextBundler/Program.cs` / top-level statements | Verifica almeno 2 argomenti posizionali, normalizza `rootPath` con `Path.GetFullPath`, calcola `outputFile` (default `<rootPath>/context_bundle.md`), verifica l'esistenza di `inputFile` (altrimenti exit `1`) e normalizza le entry (rimozione righe vuote, `#`, bullet `-`/`*`, `Distinct`). |
| 4 | `ContextBundler/Services/SessionDirectiveConfig.cs` / `SessionDirectiveConfig` / `Load` | Legge (o crea con i default) `appsettings.json` in `AppContext.BaseDirectory`, restituendo `(Enabled, DirectiveLines)`. |
| 5 | `ContextBundler/Services/BundleGenerator.cs` / `BundleGenerator` / `Generate` | Esegue la pipeline di generazione del bundle (Flusso 2) e restituisce `BundleResult`. |
| 6 | `ContextBundler/Program.cs` / top-level statements | Scrive `BundleText` su `Console.Out` (`--stdout`) o su `outputFile` in UTF-8 senza BOM; stampa statistiche, soglia dimensione e liste di `BundleWarnings` su `stdout` (o `stderr` con `--stdout`); ritorna `BundleWarnings.ExitCode` (`0` o `2`). |

### Flusso 2: Pipeline di generazione del bundle

- **Trigger**: chiamata a `BundleGenerator.Generate(rootPath, sourceListName, entries, log, ...)`.

| Ordine | File / Classe / Metodo | Operazione eseguita |
|---|---|---|
| 1 | `ContextBundler/Services/BundleGenerator.cs` / `BundleGenerator` / `Generate` | Inizializza `BundleWarnings`, contatore byte e accumulatore blocchi, quindi itera tutte le entry. |
| 2 | `ContextBundler/Services/EntryParser.cs` / `EntryParser` / `Parse` | Per ciascuna entry separa il percorso relativo dagli eventuali intervalli `FileRange` (`:a-b[,c-d]`). |
| 3 | `ContextBundler/Services/FileBlockBuilder.cs` / `FileBlockBuilder` / `Build` | Verifica il contenimento in `rootPath` (via `TryResolveInsideRoot`), l'esistenza su disco e l'assenza di contenuto binario tramite `FileTypeClassifier.IsLikelyBinary`; in caso contrario registra in `BundleWarnings` e salta la entry. |
| 4 | `ContextBundler/Services/EncodingDiagnostics.cs` / `EncodingDiagnostics` / `StripBom` | Rimuove l'eventuale BOM UTF-8 (`EF BB BF`) e decodifica i byte come UTF-8. |
| 5 | `ContextBundler/Services/FileBlockBuilder.cs` / `FileBlockBuilder` / `Build` + `SecretScanner.Scan` | Se sono presenti range, estrae i segmenti clamped preservando i terminatori originali con marcatore `>>>> [righe a-b omesse] <<<<` tra intervalli discontinui e scansiona i segreti per segmento; altrimenti usa l'intero file e scansiona dalla riga `1`. |
| 6 | `ContextBundler/Services/FileBlockBuilder.cs` / `FileBlockBuilder` / `Build` | Esegue le diagnostiche (`EncodingDiagnostics.HasMojibake`, `LiteralControlSequenceScanner.HasLiteralControlSequences`, `JsonValidator.TryParse` per `.json`, `MarkdownFenceScanner.CountFenceMarkers` per `.md`), calcola byte UTF-8 e `SHA-256` sul contenuto emesso e costruisce `ProcessedFile`. |
| 7 | `ContextBundler/Services/BundleHeaderBuilder.cs` / `BundleHeaderBuilder` / `Build` | Genera l'header `# CONTEXT BUNDLE`, le righe su BOM e control sequence, gli eventuali `# ExcludedEntries` e `# SecretWarnings` (`AppendWarnings`), e i blocchi Git tramite `GitInfoProvider.AppendGitBlock`. |
| 8 | `ContextBundler/Services/SessionDirectiveBuilder.cs` / `SessionDirectiveBuilder` / `Build` | Se `enabled` è `true` e `sourceListName` inizia con `context-request-start-session-`, costruisce il blocco `<session_directive>` accodandolo dopo gli eventuali blocchi file. |
| 9 | `ContextBundler/Services/BundleGenerator.cs` / `BundleGenerator` / `Generate` | Calcola `IncludedCount`, converte opzionalmente l'intero bundle in Base64 UTF-8 se `toBase64` è `true`, e restituisce `BundleResult`. |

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
    loop per ogni entry
        G->>FB: Build(rootPath, rawEntry, warnings, log)
        FB->>EP: Parse(rawEntry)
        FB->>SC: IsLikelyBinary / StripBom / SecretScanner / Mojibake / Control / Json / MdFence
        FB-->>G: ProcessedFile (o null se escluso)
    end
    G->>HB: Build(rootPath, sourceListName, bomFiles, warnings)
    HB->>GIT: AppendGitBlock("log -1 --oneline" / "status --short")
    G->>SD: Build(sourceListName, enabled, lines)
    G-->>P: BundleResult
```

## 7. Ambito non ispezionato

Per attenersi al solo perimetro verificato sui sorgenti letti, si dichiara che non sono stati ispezionati:

- I file sorgente `.cs` e le fixture sotto `ContextBundler.Tests/` (`GoldenFileBundleTests`, `PathContainmentTests`, `BundleReportingTests`, `Golden/`); per `ContextBundler.Tests` sono stati verificati solo `ContextBundler.slnx` e `ContextBundler.Tests/ContextBundler.Tests.csproj`.
- La porzione finale di `ContextBundler/Services/FileBlockBuilder.cs` oltre il corpo principale di `Build` (contenente l'implementazione privata di `TryResolveInsideRoot` e `SplitLines`).
- La porzione finale di `ContextBundler/Constants/BundleFormatConstants.cs` contenente i metodi privati `[GeneratedRegex]` per `GetConnectionStringRegex`, `GetApiKeyRegex`, `GetBearerTokenRegex`, `GetPrivateKeyBlockRegex` e `GetAwsKeyRegex`.
