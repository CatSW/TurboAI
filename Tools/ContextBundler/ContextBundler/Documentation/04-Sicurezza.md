---
title: Sicurezza ContextBundler
copyright: © 2026 Stefano Vesco (IK0VCK) - CatSW. All rights reserved.
author: IK0VCK
type: security
product: Turbo-AI Tools
solution: ContextBundler
project: ContextBundler
version: 1.6
updated: 2026-12-28
---
# Sicurezza ContextBundler

Tutti i percorsi in questo documento sono relativi alla radice della solution (`Tools/ContextBundler/`).

> **Nota di ambito**: questo documento descrive i controlli di sicurezza presenti nel codice sorgente e i rischi osservati durante l'analisi statica dei file ispezionati. Non costituisce un audit formale di sicurezza né una certificazione di conformità.

## 1. Tabella di tracciabilità controlli e rischi

| File / Classe / Metodo | Controllo / Rischio | Tipo | Area | Evidenza / Nota |
|---|---|---|---|---|
| `ContextBundler/Program.cs` / top-level statements | Validazione argomenti CLI, variabile d'ambiente `TURBOAI_CONTEXTBUNDLER_OUTPUT_BASE64` e normalizzazione manifest | `Controllo` | `Validazione input` | Richiede almeno due argomenti posizionali (o avvia la risoluzione automatica). Per la variabile d'ambiente accetta solo booleani validi tramite `bool.TryParse`, ricadendo su `false` su valori non validi. Filtra righe vuote, commenti `#`, bullet iniziali (`-`, `*`, spazi) e duplicati (`Distinct`). |
| `ContextBundler/Program.cs` / top-level statements | Accesso a `inputFile` e scrittura di `outputFile` privi di contenimento e gestione I/O | `Rischio` | `Validazione input` | Controlla `File.Exists(inputFile)` ma non applica vincoli di contenimento su `inputFile` o `outputFile` rispetto a `rootPath`. `File.WriteAllText` sovrascrive un eventuale `outputFile` esistente senza scrittura atomica né blocco `try/catch` sugli errori I/O. |
| `ContextBundler/Services/EntryParser.cs` / `EntryParser` / `Parse` | Parsing sicuro degli intervalli di riga rispetto ai path Windows | `Controllo` | `Validazione input` | Cerca l'ultimo `:` con indice maggiore di `1` per non scambiare lettere di unità Windows (`C:\...`) per intervalli; qualsiasi segmento non numerico o malformato fa ricadere l'intera entry come path letterale (poi respinto da contenimento o esistenza). |
| `ContextBundler/Services/JsonValidator.cs` / `JsonValidator` / `TryParse` | Verifica sintattica JSON senza deserializzazione di tipi arbitrari | `Controllo` | `Validazione input` | Analizza i soli file `.json` (prima e dopo l'estrazione a range) con `System.Text.Json.JsonDocument.Parse` senza istanziare tipi CLR arbitrari; normalizza `\r` e `\n` nel messaggio di `JsonException` per evitare rotture di riga nei log. |
| `ContextBundler/Services/SessionDirectiveConfig.cs` / `SessionDirectiveConfig` / `Load`, `Parse` | Lettura e creazione di `appsettings.json` tramite `JsonNode.Parse` | `Controllo` | `Validazione input` | Legge `appsettings.json` in `AppContext.BaseDirectory` con `JsonNode.Parse` (nessuna deserializzazione polimorfica); se assente lo crea in UTF-8 senza BOM con valori predefiniti e in caso di JSON malformato o errore di I/O ripiega su valori in memoria senza interrompere l'esecuzione. |
| `ContextBundler/Services/SessionDirectiveConfig.cs` / `SessionDirectiveConfig` / `Parse` (+ `SessionDirectiveBuilder.Build`) | Accodamento verbatim di `DirectiveLines` e fallback `Enabled = true` su errore | `Rischio` | `Validazione input` | Se il file di richiesta inizia con `context-request-start-session-`, le stringhe in `DirectiveLines` vengono inserite senza sanitizzazione; un errore di lettura o parsing su un `appsettings.json` impostato con `Enabled = false` attiva il fallback `Enabled = true`. |
| `ContextBundler/Services/LiteralControlSequenceScanner.cs` / `LiteralControlSequenceScanner` / `HasLiteralControlSequences` (+ `BundleFormatConstants.LiteralControlPattern`) | Segnalazione di sequenze di controllo letterali in code span Markdown | `Controllo` | `Validazione input` | Rileva `\r`, `\n` e `\t` letterali dentro code span su singola riga tramite `[GeneratedRegex]` e segnala i file nell'header `# LiteralControlSequences` e su console/`stderr`, senza alterare il testo sorgente. |
| `ContextBundler/Services/MarkdownFenceScanner.cs` / `MarkdownFenceScanner` / `CountFenceMarkers` (+ `BundleFormatConstants.MdFencePattern`) | Segnalazione di fence Markdown potenzialmente non chiusi | `Controllo` | `Validazione input` | Conta i marcatori di fence a inizio riga nei file `.md` e segnala su console/`stderr` i conteggi dispari (avviso informativo, nessuna modifica al contenuto). |
| `ContextBundler/Services/FileBlockBuilder.cs` / `FileBlockBuilder` / `Build` | Integrità dei blocchi inclusi tramite byte length UTF-8 e `SHA-256` | `Controllo` | `Validazione input` | Calcola lunghezza in byte UTF-8 e digest `SHA-256` esadecimale sul contenuto effettivo inserito nel blocco di file (`bytes` e `sha256`), consentendo la verifica d'integrità a valle. |
| `ContextBundler/Services/FileBlockBuilder.cs` / `FileBlockBuilder` / `Build` (+ `BundleFormatConstants.MarkdownEscaping`, `BundleHeaderBuilder.Build`) | Assenza di escaping su contenuto e attributi (`MarkdownEscaping = "none"`) | `Rischio` | `Validazione input` | Il contenuto sorgente viene emesso senza escaping: un file che contiene i delimitatori di blocco su una riga può alterare il confine logico dei blocchi nel bundle; anche `pathAttr`, messaggi di errore JSON e nomi file nell'header vengono interpolati senza escaping di virgolette o `#`. |
| `ContextBundler/Services/EncodingDiagnostics.cs` / `EncodingDiagnostics` / `StripBom`, `HasMojibake` (+ `FileBlockBuilder.Build`) | Rimozione BOM UTF-8, decodifica UTF-8 esplicita e diagnostica mojibake | `Controllo` | `Validazione input` | Elimina l'eventuale BOM UTF-8 (`0xEF 0xBB 0xBF`) prima di `Encoding.UTF8.GetString` dichiarando i file interessati in `# SourceBOM`; `HasMojibake` segnala euristicamente su console/`stderr` possibili decodifiche corrotte. Sequenze UTF-8 non valide sono sostituite dal carattere di rimpiazzo standard senza bloccare il bundle. |
| `ContextBundler/Services/FileTypeClassifier.cs` / `FileTypeClassifier` / `IsLikelyBinary` | Filtraggio euristico dei file binari | `Controllo` | `Validazione input` | Controlla la presenza del byte `0x00` nei primi `8000` byte e scarta i file rilevati (`SkippedBinary`, riga `#   <entry> | binario` in `# ExcludedEntries`, exit code `2`). |
| `ContextBundler/Services/FileTypeClassifier.cs` / `FileTypeClassifier` / `IsLikelyBinary` | Limite dell'euristica binaria ai primi `8000` byte con byte `0x00` | `Rischio` | `Validazione input` | File binari privi di byte `0x00` nei primi `8000` byte possono superare il filtro ed essere decodificati come UTF-8 con caratteri sostitutivi; viceversa file testuali UTF-16/UTF-32 vengono scartati come binari. |
| `ContextBundler/Services/GitInfoProvider.cs` / `GitInfoProvider` / `RunGit`, `AppendGitBlock` | Esecuzione di `git` con argomenti fissi e senza shell | `Controllo` | `Validazione input` | Invoca `git` tramite `ProcessStartInfo` con `UseShellExecute = false`, `WorkingDirectory = rootPath` e argomenti fissi cablati (`"log -1 --oneline"` e `"status --short"`), impedendo command injection da input CLI o manifest. |
| `ContextBundler/Services/GitInfoProvider.cs` / `GitInfoProvider` / `RunGit` | Invocazione non qualificata via `PATH`, `StandardError` non drenato e assenza di timeout | `Rischio` | `Validazione input` | Il nome eseguibile `"git"` dipende dalla risoluzione del `PATH` di sistema; `StandardError` è rediretto ma non letto mentre `StandardOutput.ReadToEnd()` e `WaitForExit()` operano in modo sincrono senza timeout (rischio di blocco su buffer stderr saturo o processo bloccato). |
| `ContextBundler/Services/FileBlockBuilder.cs` / `FileBlockBuilder` / `TryResolveInsideRoot` e `Build` (+ `BundleWarnings`, `BundleHeaderBuilder.AppendWarnings`) | Contenimento dei path in `rootPath` prima di ogni accesso al disco | `Controllo` | `Path traversal` | Prima di `File.Exists` o `File.ReadAllBytes`, respinge path radicati (`Path.IsPathRooted`) e risolve `Path.GetFullPath(Path.Combine(root, rel))` verificando con `Path.GetRelativePath` l'assenza di risalite (`..`). Registra le entry respinte in `OutsideRoot`/`Rooted`, le riporta nell'header `# ExcludedEntries` (`assoluto` o `fuori root`) e produce exit code `2`. |
| `ContextBundler/Services/FileBlockBuilder.cs` / `FileBlockBuilder` / `TryResolveInsideRoot` | Limite noto: contenimento solo lessicale senza risoluzione di junction e symlink | `Rischio` | `Path traversal` | Il controllo è esclusivamente lessicale e non risolve junction, symlink o mount point interni a `rootPath`: un collegamento collocato dentro `rootPath` ma puntato all'esterno consente comunque la lettura del file bersaglio. |
| `ContextBundler/Cli/SmartAssFileResolver.cs` / `SmartAssFileResolver` / `TryResolve` | Spostamento automatico da `Downloads` e assunzione `rootPath = ".."` | `Rischio` | `Path traversal` | In assenza di argomenti posizionali seleziona il file `context-request*.md` più recente in `UserProfile/Downloads`, elimina l'eventuale omonimo in `cwd` e lo sposta in `cwd` impostando `rootPath = ".."` e `outputFile = context-out-<desc>.md`. Se avviato da una directory che non è figlia diretta della radice attesa, `rootPath` punta a una directory superiore errata; operazioni prive di `try/catch`. |
| `ContextBundler/Services/SecretScanner.cs` / `SecretScanner` / `Scan` (+ `BundleFormatConstants.SecretPatterns`, `BundleWarnings.SecretHit`, `BundleHeaderBuilder.AppendWarnings`) | Scansione euristica dei segreti e segnalazione senza valori sensibili | `Controllo` | `Segreti e credenziali` | Applica sei pattern `[GeneratedRegex]` (`password/pwd`, `connection string`, `api key`, `bearer token`, `private key block`, `AWS key`) sul contenuto incluso (intero o per singolo segmento di range), calcolando la riga sorgente e deduplicando `SecretHit`. Nell'header `# SecretWarnings` e in console emette solo `<path> | <tipo> | riga <numero>`, senza mai riportare il valore del segreto. |
| `ContextBundler/Services/SecretScanner.cs` / `SecretScanner` / `Scan` (+ `BundleGenerator.Generate`, `GitInfoProvider.AppendGitBlock`) | Segnalazione solo informativa, possibili falsi negativi e metadati `git` non scansionati | `Rischio` | `Segreti e credenziali` | Il rilevamento non blocca l'inclusione del file, non redige i valori e lascia `ExitCode` a `0` (in assenza di esclusioni). Segreti con formati non coperti dalle sei espressioni regolari o presenti nell'output di `git` non vengono segnalati. |
| `ContextBundler/Program.cs`, `FileBlockBuilder.cs`, `SessionDirectiveConfig.cs`, `SmartAssFileResolver.cs`, `GitInfoProvider.cs` | Assenza di autenticazione, autorizzazione ed elevazione privilegi | `Controllo` | `Permessi, autenticazione e autorizzazione` | Strumento CLI locale monoutente: non implementa autenticazione, ruoli né elevazione dei privilegi. Tutte le operazioni su filesystem e sottoprocessi avvengono esclusivamente con i permessi dell'utente di sistema chiamante. |
| `ContextBundler/ContextBundler.csproj` | Superficie dipendenze dell'eseguibile ridotta al solo runtime `.NET 10` | `Controllo` | `Dipendenze` | Configurato con `net10.0` e `PublishAot=True`, privo di pacchetti NuGet di terze parti (`PackageReference` assenti): utilizza solo le librerie standard .NET (`System.Security.Cryptography`, `System.Text.Json`, `System.Text.RegularExpressions`, `System.Diagnostics`). Nessuna chiamata di rete. |
| `ContextBundler.Tests/ContextBundler.Tests.csproj` | Dipendenze di test NuGet e accesso ai membri `internal` | `Rischio` | `Dipendenze` | Il progetto di test (`IsPackable=false`, `net10.0`, `PlatformTarget=x64`) dichiara `xunit.v3` (`4.0.4`), `xunit.runner.visualstudio` (`4.0.2`, `PrivateAssets="all"`) e `Microsoft.NET.Test.Sdk` (`18.13.0`), accedendo ai servizi `internal` tramite `InternalsVisibleTo`. Stato vulnerabilità/advisory non verificato (`Da verificare` con scanner dedicato). |

## 2. Riepilogo dei meccanismi di sicurezza per area

### Validazione input

- **Argomenti CLI e ambiente**: `Program.cs` separa i flag `--stdout` e `--base64` dagli argomenti posizionali; la modalità Base64 segue la precedenza `--base64` > `TURBOAI_CONTEXTBUNDLER_OUTPUT_BASE64` > `false`, accettando dalla variabile d'ambiente soltanto valori booleani validi (`bool.TryParse`).
- **Manifest e range**: le righe del file di richiesta vengono normalizzate (`Trim`, esclusione di righe vuote e `#`, rimozione di eventuali bullet `-`/`*`, `Distinct`). `EntryParser.Parse` isola `:start-end[,start2-end2]` solo quando `:` compare oltre il secondo carattere (`idx > 1`), preservando così i path radicati Windows (`C:\...`) affinché vengano intercettati dal controllo di contenimento.
- **Formati strutturati e diagnostiche**: `JsonValidator.TryParse` usa `JsonDocument.Parse` in sola validazione; `SessionDirectiveConfig.Parse` usa `JsonNode.Parse` (compatibile con `PublishAot`); `LiteralControlSequenceScanner`, `MarkdownFenceScanner` ed `EncodingDiagnostics` operano in sola lettura/diagnostica senza alterare il testo dei file sorgenti (salvo la rimozione del BOM UTF-8 in `StripBom`).

### Path traversal

- **Contenimento lessicale in `rootPath`**: `FileBlockBuilder.Build` invoca `TryResolveInsideRoot` prima di verificare l'esistenza o leggere i byte del file. Sono rifiutati tutti i path radicati (`Path.IsPathRooted`) e tutti i percorsi la cui risoluzione tramite `Path.GetFullPath` e `Path.GetRelativePath` produce una radice diversa o risale con `..`.
- **Tracciamento nell'header ed exit code**: le entry rifiutate sono raccolte in `BundleWarnings.OutsideRoot` (e `Rooted` se applicabile), emesse nell'header prima dei blocchi Git sotto `# ExcludedEntries: <n>` con motivo `#   <entry> | assoluto` oppure `#   <entry> | fuori root` (accanto a `mancante` e `binario`), e determinano il codice di uscita `2`.
- **Limite noto (junction e symlink)**: il controllo è puramente lessicale sui nomi di percorso normalizzati; junction, symlink o mount point già presenti dentro `rootPath` non vengono risolti verso la destinazione fisica.

### Segreti e credenziali

- **Scansione e formati coperti**: `SecretScanner.Scan` applica le sei espressioni regolari `[GeneratedRegex]` di `BundleFormatConstants.SecretPatterns` (`password/pwd`, `connection string`, `api key`, `bearer token`, `private key block`, `AWS key`) sul contenuto effettivamente incluso nel bundle (file intero o singoli segmenti estratti).
- **Esposizione controllata negli avvisi**: i riscontri sono registrati in `SecretHit(Path, Type, Line)` e riportati sia su console/`stderr` sia nell'header sotto `# SecretWarnings: <n>` nel formato `#   <path> | <tipo> | riga <numero>`. Né il bundle né i log riportano mai il valore intercettato.
- **Natura non bloccante**: gli avvisi sui segreti non impediscono la generazione del bundle e non modificano l'exit code (`0` se tutte le entry sono incluse). Il controllo non sostituisce una redazione automatica né uno scanner ad alta entropia.

### Permessi, autenticazione e autorizzazione

- L'applicativo non gestisce identità, sessioni, credenziali proprie, token di accesso né controllo degli accessi: ogni operazione è vincolata esclusivamente ai permessi dell'utente locale del sistema operativo.

### Dipendenze e superficie esterna

- **Eseguibile `ContextBundler`**: zero pacchetti di terze parti; compilato per `net10.0` (`PublishAot=True`), impiega solo API della Base Class Library .NET.
- **Progetto di test `ContextBundler.Tests`**: utilizza `xunit.v3` (`4.0.4`), `xunit.runner.visualstudio` (`4.0.2`) e `Microsoft.NET.Test.Sdk` (`18.13.0`), non destinato alla distribuzione (`IsPackable=false`).
- **Processi esterni e rete**: nessuna comunicazione di rete; l'unico sottoprocesso esterno è `git` (`GitInfoProvider.RunGit`) invocato in sola lettura in `rootPath` con argomenti fissi.

## 3. Ambito non ispezionato

Per attenersi al solo codice verificato, si dichiara che non sono stati ispezionati nella presente analisi e pertanto eventuali ulteriori controlli o rischi al loro interno non risultano confermati (l'assenza di segnalazioni non equivale ad assenza di rischi):

- La sezione privata `SplitLines` e il corpo interno del ciclo di estrazione dei range di `ContextBundler/Services/FileBlockBuilder.cs`.
- La mappa estensioni `LangMap` di `ContextBundler/Constants/BundleFormatConstants.cs`.
- I file sorgente e le fixture sotto `ContextBundler.Tests/` (inclusi `PathContainmentTests.cs`, `BundleReportingTests.cs`, `GoldenFileBundleTests.cs` e la cartella `Golden/`).
- Il file `ContextBundler/appsettings.json` su disco e la configurazione di build `Directory.Build.props`.
- L'esecuzione di strumenti automatici di analisi vulnerabilità sulle dipendenze (es. `dotnet list package --vulnerable`) o di test dinamici.
