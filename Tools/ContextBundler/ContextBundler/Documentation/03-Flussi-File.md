---
title: Flussi File ContextBundler
copyright: © 2026 Stefano Vesco (IK0VCK) - CatSW. All rights reserved.
author: IK0VCK
type: file-flows
product: Turbo-AI Tools
solution: ContextBundler
project: ContextBundler
version: 1.6
updated: 2026-12-28
---
# Flussi File ContextBundler

Tutti i percorsi in questo documento sono relativi alla radice della solution (`Tools/ContextBundler/`).

## 1. Panoramica dei flussi I/O

`ContextBundler` opera esclusivamente su filesystem locale, variabili d'ambiente, stream standard (`stdout`/`stderr`) e output del processo esterno `git`. Non apre connessioni di rete né gestisce file temporanei di appoggio.

```mermaid
flowchart TD
    A["Avvio CLI senza argomenti posizionali"] -->|SmartAssFileResolver.TryResolve| B{"context-request*.md in cwd?"}
    B -->|Sì| C["Seleziona il più recente in cwd"]
    B -->|No| D{"context-request*.md in ~/Downloads?"}
    D -->|Sì| E["Elimina eventuale omonimo in cwd e sposta il file in cwd"]
    D -->|No| F["Errore su stderr, exit 1"]
    C --> G["Risolti: root='..', input, context-out-(desc).md"]
    E --> G
    A2["Avvio CLI esplicito: rootPath inputFile outputFile?"] --> H
    G --> H["Program.cs: File.ReadAllLines su inputFile"]
    H --> I["SessionDirectiveConfig.Load: legge o crea appsettings.json"]
    I --> J["FileBlockBuilder.Build: TryResolveInsideRoot + File.ReadAllBytes"]
    J --> K["IsLikelyBinary -> StripBom -> UTF-8 -> range/EOL -> SHA-256"]
    I --> L["BundleHeaderBuilder + GitInfoProvider.RunGit"]
    K --> M["BundleGenerator.Generate: assemblaggio + Base64 opzionale"]
    L --> M
    M -->|--stdout| N["Console.Out.Write + log su stderr"]
    M -->|file| O["File.WriteAllText UTF-8 senza BOM + log su stdout"]
```

## 2. Tracciabilità File / Classe / Metodo ↔ Operazione

| File / Classe / Metodo | Operazione | File o pattern trattato | Encoding / BOM | Gestione errori |
|---|---|---|---|---|
| `ContextBundler/Cli/SmartAssFileResolver.cs` / `SmartAssFileResolver` / `TryResolve` | `Lettura` | Metadati directory e `LastWriteTimeUtc` dei file `context-request*.md` nella directory corrente (`cwd`) | Non applicabile (solo metadati filesystem) | Nessuna gestione esplicita su `GetFiles` o `GetLastWriteTimeUtc`; se non trova candidati passa alla cartella `Downloads` |
| `ContextBundler/Cli/SmartAssFileResolver.cs` / `SmartAssFileResolver` / `TryResolve` | `Lettura` | Metadati directory e `LastWriteTimeUtc` dei file `context-request*.md` in `UserProfile/Downloads` | Non applicabile (solo metadati filesystem) | Verifica `Directory.Exists` su `Downloads`; in assenza di candidati in entrambe le directory scrive su `logError` (`Console.Error`) e ritorna `null` (exit `1` in `Program.cs`) |
| `ContextBundler/Cli/SmartAssFileResolver.cs` / `SmartAssFileResolver` / `TryResolve` | `Cancellazione` | File omonimo preesistente `<cwd>/<nome-file-request>` prima dello spostamento da `Downloads` | Non applicabile | Controllo preventivo `File.Exists` prima di `File.Delete`; nessuna gestione di lock, permessi o rollback |
| `ContextBundler/Cli/SmartAssFileResolver.cs` / `SmartAssFileResolver` / `TryResolve` | `Spostamento` | File `context-request*.md` più recente da `UserProfile/Downloads` verso `<cwd>/<nome-file-request>` | Non applicabile (spostamento su filesystem; contenuto inalterato) | Nessuna (`try/catch`, retry o atomicità cross-volume assenti); imposta `rootPath = ".."` e `outputFile = <cwd>/context-out-<desc>.md` |
| `ContextBundler/Program.cs` / top-level statements | `Lettura` | File manifest di input (`<inputFile.md>`) tramite `File.ReadAllLines` | Nessun encoding impostato: usa il default .NET (`net10.0`, UTF-8 con rilevamento BOM) | Controllo preventivo `File.Exists(inputFile)` con messaggio su `Console.Error` ed exit code `1`; nessun `try/catch` su errori I/O successivi |
| `ContextBundler/Program.cs` / top-level statements | `Trasformazione` | Righe lette dal file manifest | Elaborazione stringhe in memoria (trim, scarto righe vuote e `#`, rimozione bullet `-`/`*`, `Distinct`) | Nessuna (eventuali path non validi vengono demandati alle fasi successive di parsing e risoluzione) |
| `ContextBundler/Services/SessionDirectiveConfig.cs` / `SessionDirectiveConfig` / `Load` | `Scrittura` | `<AppContext.BaseDirectory>/appsettings.json` tramite `File.WriteAllText` se il file non esiste | `UTF-8` esplicito senza BOM (`new UTF8Encoding(false)`), terminatori `\n` (LF) | `try/catch`: in caso di errore di scrittura logga il messaggio e ritorna `(true, null)` attivando il fallback in memoria senza bloccare l'esecuzione |
| `ContextBundler/Services/SessionDirectiveConfig.cs` / `SessionDirectiveConfig` / `Parse` | `Lettura` | `<AppContext.BaseDirectory>/appsettings.json` tramite `File.ReadAllText` e `JsonNode.Parse` | Nessun encoding impostato: usa il default .NET (`net10.0`, UTF-8 con rilevamento BOM) | `try/catch`: se file illeggibile o JSON invalido logga e ritorna `(true, null)`; se `DirectiveLines` è assente o vuoto mantiene `Enabled` letto e usa `null` (fallback cablato) |
| `ContextBundler/Services/EntryParser.cs` / `EntryParser` / `Parse` | `Trasformazione` | Singola entry testuale (`path` o `path:a-b[,c-d]`) | Non applicabile (parsing stringhe in memoria) | Cerca l'ultimo `:` con indice `> 1` (evita drive Windows tipo `C:\`); se il suffisso non contiene solo segmenti `int-int` validi tratta l'intera entry come path |
| `ContextBundler/Services/FileBlockBuilder.cs` / `FileBlockBuilder` / `Build` (`TryResolveInsideRoot`) | `Lettura` | Controllo lessicale percorso relativo ed esistenza file sorgente (`File.Exists`) sotto `rootPath` | Non applicabile | Rifiuta path radicati o esterni a `rootPath` prima di aprire il file (`OutsideRoot` / `Rooted`); se assente registra in `Missing`; controllo solo lessicale (non risolve junction o symlink) |
| `ContextBundler/Services/FileBlockBuilder.cs` / `FileBlockBuilder` / `Build` | `Lettura` | Contenuto grezzo del file sorgente validato sotto `rootPath` tramite `File.ReadAllBytes` | Lettura binaria grezza (`byte[]`); nessuna conversione né normalizzazione dei fine riga | Nessun `try/catch` su lock, permessi o lettura parziale dopo i controlli preliminari di percorso ed esistenza |
| `ContextBundler/Services/FileTypeClassifier.cs` / `FileTypeClassifier` / `IsLikelyBinary` | `Trasformazione` | Primi `8000` byte del file letto (o l'intero buffer se inferiore) | Ispezione byte grezzi (`0x00`) | Se trova almeno un byte `0x00` classifica il file come binario e lo esclude (`SkippedBinary`) |
| `ContextBundler/Services/EncodingDiagnostics.cs` / `EncodingDiagnostics` / `StripBom` (+ `FileBlockBuilder.Build`) | `Trasformazione` | Buffer byte del file testuale ammesso | Rileva ed elimina il BOM UTF-8 (`EF BB BF`, `HadBom = true`), poi decodifica con `Encoding.UTF8.GetString` | Sequenze UTF-8 non valide gestite dal comportamento standard di `Encoding.UTF8` (carattere sostitutivo); `HasMojibake` è solo diagnostico e non modifica il testo |
| `ContextBundler/Services/FileBlockBuilder.cs` / `FileBlockBuilder` / `SplitLines` e `Build` | `Trasformazione` | Testo decodificato del file (intero o estratti a range) e calcolo `SHA-256` | Preserva i terminatori originali (`\r\n`, `\r`, `\n`); tra segmenti usa il terminatore dell'ultima riga precedente (o `Environment.NewLine`) e `>>>> [righe a-b omesse] <<<<`; delimitatori con `Environment.NewLine` | Clamp dei range a `[1, N]` con avviso su `log`; segmenti fuori file o invertiti (`from > to`) saltati (se tutti saltati produce contenuto vuoto); nessuna alterazione sul testo |
| `ContextBundler/Services/GitInfoProvider.cs` / `GitInfoProvider` / `RunGit` e `AppendGitBlock` | `Lettura` | Stream `StandardOutput` del processo esterno `git` in `rootPath` (`log -1 --oneline` e `status --short`) | Nessun `StandardOutputEncoding` esplicito: usa il default del runtime/OS ospite; rimuove `\r` finale per riga | `try/catch` completo e verifica `ExitCode == 0`: se `git` manca o fallisce ritorna `null` e omette i blocchi senza errore (`StandardError` rediretto ma non letto) |
| `ContextBundler/Services/BundleHeaderBuilder.cs` / `BundleHeaderBuilder` / `Build` | `Trasformazione` | Intestazione `# CONTEXT BUNDLE` (metadati, `SourceBOM`, `LiteralControlSequences`, `# ExcludedEntries`, `# SecretWarnings`, blocchi Git) | Stringa in memoria costruita con `StringBuilder.AppendLine` (`Environment.NewLine`) | Omette i blocchi `# ExcludedEntries`, `# SecretWarnings` e Git se non applicabili o falliti |
| `ContextBundler/Services/SessionDirectiveBuilder.cs` / `SessionDirectiveBuilder` / `Build` | `Trasformazione` | Eventuale blocco `<session_directive>` per manifest con prefisso `context-request-start-session-` | Stringa in memoria con terminatori `\n` (LF) | Se disabilitato o prefisso assente ritorna stringa vuota; usa il fallback cablato se `DirectiveLines` è `null` o vuoto |
| `ContextBundler/Services/BundleGenerator.cs` / `BundleGenerator` / `Generate` | `Trasformazione` | Concatenazione finale del bundle ed eventuale codifica Base64 | Unisce header, blocchi file e direttiva (`\n\n` + direttiva + `\n`); se `toBase64` è `true` converte in `UTF-8` e codifica con `Convert.ToBase64String` | Nessuna |
| `ContextBundler/Program.cs` / top-level statements | `Scrittura` | File di output (`<outputFile>`, `<rootPath>/context_bundle.md` o `<cwd>/context-out-<desc>.md`) via `File.WriteAllText` | `UTF-8` esplicito senza BOM (`new UTF8Encoding(false)`); EOL misti come assemblati oppure stringa Base64 ASCII su riga singola | Nessuna (`try/catch`, scrittura atomica con file temporaneo o creazione di directory parent assenti non implementate; sovrascrive file esistenti) |
| `ContextBundler/Program.cs` / top-level statements | `Scrittura` | Stream `Console.Out` (`stdout`) quando `--stdout` è attivo | Nessun encoding imposto: usa `Console.OutputEncoding` del runtime/terminale ospite | Nessuna; i messaggi di stato e avviso vengono deviati su `Console.Error` (`stderr`) per non alterare l'output su `stdout` |
| `ContextBundler/Program.cs` / top-level statements | `Scrittura` | Stream `Console.Out` (modalità file) o `Console.Error` (modalità `--stdout` ed errori d'uso/input) per riepilogo e avvisi | Nessun encoding imposto: usa `Console.OutputEncoding` / `Console.Error` del runtime/terminale ospite | Nessuna; termina con exit code `0` (ok), `1` (argomenti invalidi o input assente) oppure `2` (bundle generato con almeno una entry esclusa) |

## 3. Descrizione dei flussi end-to-end

### Flusso A — Acquisizione argomenti, ricerca manifest e configurazione

1. **Modalità CLI esplicita vs automatica**:
   - All'avvio `ContextBundler/Program.cs` separa i flag `--stdout` e `--base64` dagli argomenti posizionali.
   - Se gli argomenti posizionali sono zero, invoca `SmartAssFileResolver.TryResolve`, che cerca il file `context-request*.md` con `LastWriteTimeUtc` più recente nella directory corrente (`cwd`).
   - Se assente in `cwd`, verifica `UserProfile/Downloads`: trovando almeno un `context-request*.md`, elimina l'eventuale file omonimo già presente in `cwd` (`File.Delete`) e sposta il file scelto da `Downloads` a `cwd` (`File.Move`). Quindi ricava `<desc>` rimuovendo il prefisso `context-request-` (case-insensitive) e restituisce `["..", <file-spostato>, "<cwd>/context-out-<desc>.md"]`.
   - In modalità esplicita con due soli argomenti posizionali (`<rootPath> <inputFile.md>`), il percorso di uscita predefinito è `<rootPath>/context_bundle.md`; `rootPath` viene normalizzato con `Path.GetFullPath`.
2. **Precedenza Base64**:
   - Viene determinata nell'ordine: flag `--base64` (`cli`) > variabile d'ambiente `TURBOAI_CONTEXTBUNDLER_OUTPUT_BASE64` (`true`/`false` dopo `Trim()`, `env`) > `false` (`default`). Valori non booleani nella variabile d'ambiente ricadono silenziosamente sul default `false`.
3. **Lettura manifest e normalizzazione**:
   - Verificata l'esistenza di `inputFile` (`File.Exists`, altrimenti errore su `stderr` ed exit `1`), `Program.cs` legge tutte le righe con `File.ReadAllLines(inputFile)`, esegue il trim, scarta righe vuote e commenti (`#`), rimuove eventuali bullet iniziali (`-`, `*`, spazi) e applica `Distinct()`.
4. **Configurazione `appsettings.json`**:
   - `SessionDirectiveConfig.Load` cerca `appsettings.json` in `AppContext.BaseDirectory`. Se manca, tenta di crearlo con il JSON di default in UTF-8 senza BOM (`\n`); in caso di errore di scrittura ripiega in memoria su `(Enabled = true, Lines = null)`.
   - `SessionDirectiveConfig.Parse` legge il file con `File.ReadAllText` e lo interpreta tramite `JsonNode.Parse`. Eventuali errori di lettura o sintassi ricadono sul fallback `(true, null)`.

### Flusso B — Risoluzione sorgenti, trasformazione e diagnostiche

1. **Parsing dei range (`EntryParser.Parse`)**:
   - Ogni entry viene separata dal suffisso `:a-b[,c-d]` cercandone l'ultimo carattere `:` a indice `> 1` per non interferire con i prefissi di unità Windows. Se un segmento non rispetta `int-int`, l'intera stringa resta trattata come percorso letterale.
2. **Contenimento e lettura binaria (`FileBlockBuilder.Build`)**:
   - Prima di qualsiasi accesso al disco, `TryResolveInsideRoot` verifica che il percorso relativo non sia radicato (`Path.IsPathRooted`) e che `Path.GetRelativePath(root, candidate)` non esca da `rootPath` (`..`). Le entry respinte vengono registrate in `BundleWarnings.OutsideRoot` (e `Rooted`) senza aprire file.
   - Se il file esiste (`File.Exists`), l'intero contenuto viene letto in memoria con `File.ReadAllBytes(fullPath)`.
   - `FileTypeClassifier.IsLikelyBinary` ispeziona fino ai primi `8000` byte: la presenza di almeno un byte `0x00` esclude il file come binario (`BundleWarnings.SkippedBinary`).
3. **BOM, decodifica e slicing con preservazione EOL**:
   - `EncodingDiagnostics.StripBom` rileva ed elimina l'eventuale BOM UTF-8 (`0xEF 0xBB 0xBF`), segnalando il file per l'elenco `# SourceBOM` dell'header. I byte restanti sono decodificati esplicitamente come UTF-8 (`Encoding.UTF8.GetString`).
   - In presenza di range, `SplitLines` suddivide il testo conservando per ciascuna riga il terminatore originale (`\r\n`, `\r` o `\n`, stringa vuota solo per l'ultima riga senza terminatore finale). I range vengono allineati a `[1, N]`; segmenti invertiti o fuori dai limiti vengono saltati; tra segmenti non contigui viene inserito il terminatore dell'ultima riga del segmento precedente (o `Environment.NewLine` se assente) seguito dal marcatore `>>>> [righe a-b omesse] <<<<`.
4. **Diagnostiche, hash e assemblaggio**:
   - Sul contenuto emesso vengono eseguite diagnostiche di sola lettura (ricerca segreti, mojibake, sequenze di controllo letterali in code span, validazione `.json` prima/dopo, conteggio fence `.md`), quindi vengono calcolati lunghezza in byte UTF-8 e `SHA-256` in esadecimale minuscolo.
   - `BundleHeaderBuilder.Build` compone l'header e interroga `GitInfoProvider.AppendGitBlock` (`git log -1 --oneline` e `git status --short` con `WorkingDirectory = rootPath`).
   - Se `Enabled` è `true` e il nome del file manifest inizia con `context-request-start-session-` (case-insensitive), `SessionDirectiveBuilder.Build` produce il blocco `<session_directive>` accodato dopo i blocchi file.

### Flusso C — Scrittura output, Base64 e flussi di diagnostica

1. **Codifica opzionale**: se `toBase64` è `true`, `BundleGenerator.Generate` converte l'intera stringa del bundle in byte UTF-8 (`Encoding.UTF8.GetBytes`) e produce una stringa Base64 priva di interruzioni di riga (`Convert.ToBase64String`).
2. **Scrittura destinazione**:
   - Con `--stdout`: `Program.cs` scrive `BundleText` direttamente su `Console.Out` e dirotta tutti i messaggi di stato/avviso su `Console.Error` (`stderr`).
   - Senza `--stdout`: `Program.cs` scrive `outputFile` con `File.WriteAllText(..., new UTF8Encoding(false))` (UTF-8 senza BOM) e stampa statistiche, eventuale avviso di superamento di `BundleFormatConstants.SizeWarningBytes` (`300 * 1024` byte) ed elenchi `BundleWarnings` su `Console.Out` (`stdout`).
3. **Codici di uscita**: `0` se tutte le entry sono state incluse (anche in presenza di avvisi su segreti, mojibake, control sequence, JSON, fence o dimensione); `1` per argomenti insufficienti, nessun manifest trovato o file di input mancante; `2` quando il bundle è stato prodotto ma almeno una entry è stata esclusa (`OutsideRoot`, `Missing` o `SkippedBinary`).

## 4. Riepilogo su Encoding, BOM e terminatori di riga

| Oggetto | Comportamento verificato |
|---|---|
| Manifest di input (`File.ReadAllLines`) | Default .NET (`net10.0`, UTF-8 con rilevamento BOM); non altera i percorsi letti salvo trim e rimozione bullet `-`/`*` |
| `appsettings.json` | Creato in UTF-8 senza BOM con EOL `\n` (LF); letto con default .NET (`File.ReadAllText`, UTF-8 con rilevamento BOM) |
| File sorgenti inclusi | Letti come byte grezzi; rimozione del solo BOM UTF-8 (`EF BB BF`); decodificati sempre in UTF-8; terminatori originali (`\r\n`, `\r`, `\n`) preservati in ogni blocco e nei range |
| Stream `git` | `StandardOutputEncoding` non impostato (usa default runtime/OS); `\r` finale di riga rimosso con `TrimEnd('\r')` |
| Bundle scritto su file | Scritto sempre in UTF-8 esplicito senza BOM; struttura mista (`Environment.NewLine` per header e delimitatori `<<<FILE>>>`/`<<<END FILE>>>`, EOL originali dentro i blocchi, `\n` per eventuale `<session_directive>`); in modalità `--base64` stringa Base64 ASCII su riga singola |
| Stream `stdout` / `stderr` | Nessun encoding forzato nel codice: dipende da `Console.OutputEncoding` del terminale o processo chiamante |

## 5. Ambito non ispezionato

Per completezza si dichiara che non sono stati ispezionati nella presente verifica:

- I modelli dati sotto `ContextBundler/Models/` (`BundleResult.cs`, `BundleWarnings.cs`, `ProcessedFile.cs`, `FileRange.cs`).
- Gli scanner in memoria sotto `ContextBundler/Services/` (`SecretScanner.cs`, `JsonValidator.cs`, `LiteralControlSequenceScanner.cs`, `MarkdownFenceScanner.cs`).
- Il progetto di test `ContextBundler.Tests/` e le relative fixture.
