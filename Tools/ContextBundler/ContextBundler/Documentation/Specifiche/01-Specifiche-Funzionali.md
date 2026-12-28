---
title: Specifiche Funzionali ContextBundler
copyright: "© 2026 Stefano Vesco (IK0VCK) - CatSW. All rights reserved."
author: IK0VCK
type: functional-specs
product: Turbo-AI Tools
solution: ContextBundler
project: ContextBundler
version: 1.6
updated: 2026-12-28
---
# Specifiche Funzionali ContextBundler

Questo documento definisce il contratto funzionale invariante di `ContextBundler`, espresso in modo indipendente dalla tecnologia e dal runtime di implementazione. I dettagli architetturali, di build e di piattaforma sono esclusi da questa specifica.

Documenti allegati collegati (tutti in `Documentation/Specifiche/`):

- [01A-Contratto-Formato-Bundle-v3.md](./01A-Contratto-Formato-Bundle-v3.md) — Contratto completo del formato di ingresso, configurazione esterna e output `BundleFormatVersion 3`.
- [01B-Diagnostiche-Warning-ExitCode.md](./01B-Diagnostiche-Warning-ExitCode.md) — Semantica di esclusioni, avvisi euristici, stream di uscita ed exit code.
- [01C-Matrice-Tracciabilita-Funzionale.md](./01C-Matrice-Tracciabilita-Funzionale.md) — Matrice di tracciabilità `RF-*` verso sorgenti e test, più ambito non ispezionato.

---

## 1. Scopo e confini del sistema

`ContextBundler` è uno strumento a riga di comando che aggrega un insieme esplicito di file (interi o per estratti di righe) relativi a una directory radice in un unico documento testuale deterministico e verificabile (`BundleFormatVersion 3`), corredato di metadati di contesto, hash di integrità e diagnostiche non distruttive.

### 1.1 Attori

| Attore | Ruolo funzionale |
|---|---|
| Operatore CLI | Invoca il programma (in modalità esplicita o automatica), fornisce il file manifest di richiesta e legge stato ed exit code. |
| Filesystem locale | Ospita la directory radice (`rootPath`), i file sorgenti richiesti, l'eventuale cartella `Downloads` dell'utente, il file di configurazione locale e il file bundle di uscita. |
| Client `git` locale (opzionale) | Fornisce, se disponibile e se `rootPath` appartiene a un repository `git`, ultimo commit sintetico e stato breve della working tree. |
| Consumatore del bundle | Riceve il testo generato (su file o `stdout`, in chiaro o Base64) e utilizza header, delimitatori `<<<FILE ...>>>`, `bytes`, `sha256` e segnalazioni. |

### 1.2 In scope e Out of scope

| In scope | Out of scope |
|---|---|
| Risoluzione argomenti esplicita o automatica da manifest `context-request*.md`. | Connessioni di rete, servizi remoti o persistenza su database. |
| Validazione lessicale del contenimento dei path entro `rootPath`. | Risoluzione fisica di symlink, junction o mount point interni a `rootPath` (limite noto). |
| Lettura binaria grezza, filtraggio file binari, rimozione BOM UTF-8 e decodifica UTF-8. | Modifica, formattazione o normalizzazione dei file sorgenti inclusi (EOL originali preservati, nessun escaping). |
| Estrazione di uno o più range di righe 1-based con marcatore di omissione. | Ordinamento o fusione automatica di range sovrapposti o disordinati. |
| Scansione euristica non bloccante di segreti, mojibake, control sequence, JSON e fence Markdown. | Redazione o mascheramento automatico dei segreti rilevati nel contenuto dei file. |
| Generazione header, blocco condizionale `<session_directive>` e codifica Base64 opzionale. | Autenticazione, autorizzazione o controllo accessi applicativo (eseguito con i soli permessi dell'utente locale). |

---

## 2. Capacità funzionali e casi d'uso

### CU-01 — Avvio esplicito da riga di comando

- **Trigger**: invocazione con almeno due argomenti posizionali (`<rootPath> <inputFile> [outputFile]`) e flag opzionali `--stdout`, `--base64`.
- **Precondizioni**: `<inputFile>` deve esistere ed essere leggibile; almeno due argomenti posizionali presenti.
- **Flusso principale**:
  1. Separa i flag `--stdout` e `--base64` dagli argomenti posizionali (eventuali argomenti posizionali oltre il terzo vengono ignorati).
  2. Risolve `<rootPath>` al percorso canonico assoluto.
  3. Se `<outputFile>` è omesso, imposta la destinazione predefinita `<rootPath>/context_bundle.md`.
  4. Esegue la pipeline di generazione del bundle (`CU-03` .. `CU-09`).
- **Percorsi alternativi**:
  - Un solo argomento posizionale: stampa la sintassi d'uso su `stderr` e termina con exit code `1`.
  - `<inputFile>` inesistente: stampa messaggio d'errore su `stderr` e termina con exit code `1`.
- **Postcondizioni**: output scritto su `<outputFile>` o `stdout`; log su `stdout` o `stderr`; exit code `0` o `2`.

### CU-02 — Avvio in modalità automatica (senza argomenti posizionali)

- **Trigger**: invocazione con zero argomenti posizionali (eventualmente con `--stdout` e/o `--base64`).
- **Precondizioni**: esiste almeno un file `context-request*.md` nella directory corrente (`cwd`) oppure nella cartella `Downloads` del profilo utente.
- **Flusso principale**:
  1. Cerca i file `context-request*.md` in `cwd` e seleziona quello con data di ultima modifica UTC più recente.
  2. Se assente in `cwd`, verifica l'esistenza della cartella `Downloads` e vi cerca il file `context-request*.md` con ultima modifica UTC più recente.
  3. Se trovato in `Downloads`, elimina l'eventuale file omonimo in `cwd` e **sposta** il file selezionato da `Downloads` in `cwd`.
  4. Ricava `<desc>` dal nome del file senza estensione rimuovendo l'eventuale prefisso `context-request-` (confronto case-insensitive); in assenza di tale prefisso `<desc>` coincide con l'intero nome senza estensione.
  5. Imposta gli argomenti equivalenti: `rootPath = ".."`, `inputFile = <file selezionato>`, `outputFile = <cwd>/context-out-<desc>.md`.
- **Percorsi alternativi**:
  - Nessun candidato trovato né in `cwd` né in `Downloads`: emette errore su `stderr` e termina con exit code `1`.
- **Postcondizioni**: il file di richiesta risiede in `cwd` e la pipeline procede come in `CU-01`.

### CU-03 — Risoluzione della codifica Base64

- **Trigger**: avvio del programma (prima di aprire il manifest).
- **Flusso principale**: determina l'opzione booleana di uscita Base64 secondo la precedenza decrescente:
  1. Flag CLI `--base64` presente → attivo (sorgente `cli`).
  2. Variabile d'ambiente `TURBOAI_CONTEXTBUNDLER_OUTPUT_BASE64` (dopo rimozione spazi esterni, parsing booleano case-insensitive `true`/`false`) → valore letto (sorgente `env`).
  3. Valore predefinito → disattivo (sorgente `default`).
- **Percorsi alternativi**: se la variabile d'ambiente è assente, vuota o contiene un valore diverso da `true`/`false`, il sistema ricade silenziosamente sul valore disattivo (`source=default`) senza errori né avvisi.
- **Postcondizioni**: la modalità effettiva è registrata nei log iniziali (`base64=<valore> (source=<cli|env|default>)`).

### CU-04 — Lettura e normalizzazione del manifest

- **Trigger**: file `<inputFile>` esistente.
- **Flusso principale**: per ogni riga letta dal manifest:
  1. Rimuove gli spazi bianchi iniziali e finali.
  2. Scarta le righe vuote e le righe che iniziano con `#`.
  3. Rimuove eventuali prefissi bullet ripetuti (`-`, `*`, spazi) e applica nuovamente la rimozione degli spazi bianchi esterni.
  4. Scarta le righe divenute vuote.
  5. Applica deduplicazione esatta (ordinale case-sensitive) mantenendo l'ordine di prima occorrenza.
- **Postcondizioni**: lista ordinata e deduplicata di entry testuali pronta per `CU-05`.

### CU-05 — Parsing dei percorsi ed estrazione a range

- **Trigger**: elaborazione di ciascuna entry normalizzata.
- **Flusso principale**:
  1. Cerca l'ultimo carattere `:` a indice `> 1` (per non interpretare come separatore di range i prefissi di unità disco tipo `C:\...`).
  2. Se presente, suddivide la porzione successiva per `,` (ignorando spazi intorno ai segmenti e segmenti vuoti) e verifica che esista almeno un segmento e che ciascun segmento rispetti la sintassi `<intero>-<intero>`.
  3. Se tutti i segmenti sono validi, separa il percorso relativo dalla sequenza di intervalli di righe `(inizio, fine)`; in caso contrario, l'intera entry è trattata come percorso letterale senza range.
  4. Per file inclusi con uno o più range: suddivide il testo preservando per ogni riga il terminatore originale (`CRLF`, `LF`, `CR`, stringa vuota sull'ultima riga priva di terminatore), limita ciascun intervallo a `[1, N]` (segnalando eventuali troncamenti nei log), salta gli intervalli in cui `inizio > fine` dopo il troncamento, e concatena i segmenti validi inserendo tra segmenti non contigui il separatore `>>>> [righe <fine_prec+1>-<inizio_succ-1> omesse] <<<<` delimitato dal terminatore dell'ultima riga del segmento precedente (o dal separatore nativo della piattaforma se assente).
- **Postcondizioni**: contenuto estratto pronto per diagnostiche e calcolo hash, con attributo `lines` se erano presenti range.

### CU-06 — Contenimento lessicale, esistenza e filtro file binari

- **Trigger**: risoluzione di ogni entry prima di qualsiasi lettura di contenuto.
- **Flusso principale**:
  1. Verifica lessicale del contenimento prima di verificare l'esistenza del file:
     - Se il percorso relativo è radicato/assoluto, la entry è rifiutata e registrata sia come `fuori root` che come `assoluto` (il file non viene mai aperto).
     - Se il percorso relativo risolto rispetto a `rootPath` risale all'esterno della radice (`..` o radice differente), la entry è rifiutata come `fuori root`.
  2. Verifica l'esistenza del file risolto: se assente, la entry è esclusa come `mancante`.
  3. Legge i byte grezzi e ispeziona fino ai primi `8000` byte: se contiene almeno un byte `0x00`, la entry è esclusa come `binario`.
- **Postcondizioni**: ogni entry esclusa viene registrata mantenendo la stringa originale della richiesta (compreso l'eventuale suffisso `:range`) e impedisce la generazione del corrispondente blocco `<<<FILE ...>>>`.

### CU-07 — Decodifica, BOM e diagnostiche sui contenuti

- **Trigger**: file ammesso da `CU-06`.
- **Flusso principale**:
  1. Rileva e rimuove l'eventuale BOM UTF-8 iniziale (`EF BB BF`), registrando il file per `# SourceBOM`.
  2. Decodifica il buffer residuo come UTF-8 (senza alterare i terminatori di riga né applicare escaping).
  3. Esegue in sola lettura:
     - scansione segreti (sull'intero file dalla riga `1`, oppure per singolo segmento dalla sua riga iniziale effettiva);
     - rilevamento euristico di mojibake;
     - rilevamento di sequenze di controllo letterali (`\r`, `\n`, `\t`) in code span Markdown;
     - validazione sintattica JSON (prima e dopo l'eventuale estrazione a range) per file `.json`;
     - conteggio marcatori fence a inizio riga per file `.md` (segnalando conteggi dispari).
  4. Calcola lunghezza in byte UTF-8 e digest `SHA-256` (esadecimale minuscolo) sul solo contenuto emesso nel blocco.
- **Postcondizioni**: blocco `<<<FILE ...>>>` / `<<<END FILE>>>` pronto per l'assemblaggio.

### CU-08 — Assemblaggio header, metadati `git` e direttiva di sessione

- **Trigger**: completamento della scansione di tutte le entry.
- **Flusso principale**:
  1. Costruisce l'intestazione `# CONTEXT BUNDLE` (`BundleFormatVersion: 3`), includendo i metadati fissi, `# SourceBOM`, `# LiteralControlSequences`, gli eventuali blocchi condizionali `# ExcludedEntries` e `# SecretWarnings`, e gli eventuali blocchi `git log -1 --oneline` e `git status --short` (omessi silenziosamente se `git` fallisce o `rootPath` non è un repository `git`).
  2. Carica la configurazione locale della direttiva di sessione (`appsettings.json` nella directory di esecuzione del programma, creandola con i default se assente).
  3. Se la direttiva è abilitata e il nome del file manifest inizia con `context-request-start-session-` (confronto case-insensitive), accoda in chiusura il blocco `<session_directive>`.
  4. Se la codifica Base64 è attiva, converte l'intero bundle in byte UTF-8 e lo codifica in una singola stringa Base64 priva di interruzioni di riga.

### CU-09 — Scrittura output, report diagnostico ed exit code

- **Trigger**: bundle assemblato in memoria.
- **Flusso principale**:
  1. Se `--stdout` è attivo, scrive il bundle su `stdout` e dirotta tutti i messaggi di stato/avviso su `stderr`; altrimenti scrive `<outputFile>` in UTF-8 senza BOM (sovrascrivendo l'eventuale file esistente) e stampa i messaggi su `stdout`.
  2. Emette il riepilogo (entry incluse su totali, dimensione totale dei contenuti in `KB`, eventuale indicazione `[base64]`).
  3. Se la somma dei byte UTF-8 dei contenuti inclusi supera `307.200` byte (`300 KiB`), emette un avviso informativo non bloccante.
  4. Emette gli eventuali elenchi di esclusione e diagnostica.
  5. Ritorna exit code `2` se almeno una entry è stata esclusa, altrimenti `0`.

---

## 3. Contratti di ingresso e uscita

Tutti i dettagli normativi di formato, attributi, ordinamento delle righe e configurazione sono specificati nell'allegato [01A-Contratto-Formato-Bundle-v3.md](./01A-Contratto-Formato-Bundle-v3.md). In sintesi il prodotto garantisce:

- **Ingresso primario**: file testuale UTF-8 con elenco di percorsi relativi a `rootPath` ed eventuali estratti `:start-end[,start2-end2]`.
- **Configurazione opzionale**: file `appsettings.json` nella directory dell'eseguibile (creato automaticamente se assente) e variabile d'ambiente `TURBOAI_CONTEXTBUNDLER_OUTPUT_BASE64`.
- **Uscita**: documento `BundleFormatVersion: 3` (UTF-8 senza BOM o Base64 ASCII su singola riga) composto da intestazione dichiarativa `# CONTEXT BUNDLE`, zero o più blocchi `<<<FILE ...>>>` / `<<<END FILE>>>`, ed eventuale blocco finale `<session_directive>`.

---

## 4. Regole di dominio e invarianti

Ogni reimplementazione del sistema deve preservare i seguenti invarianti comportamentali:

| ID | Invariante |
|---|---|
| `RI-01` | **Prevenzione accesso esterno**: nessuna operazione di apertura o verifica di esistenza su filesystem può avvenire prima che il controllo lessicale abbia confermato che il percorso ricade sotto `rootPath`. |
| `RI-02` | **Integrità del contenuto sorgente**: il testo estratto non subisce escaping (`MarkdownEscaping: none`) né alterazioni di sequenze `\r`, `\n`, `\t` letterali; l'unica trasformazione ammessa sui byte letti è la rimozione del BOM UTF-8 iniziale (`EF BB BF`). |
| `RI-03` | **Preservazione terminatori di riga**: i terminatori originali (`\r\n`, `\r`, `\n` e combinazioni miste nello stesso file) devono restare identici sia nei file interi sia negli estratti a range. |
| `RI-04` | **Coerenza hash e byte**: gli attributi `bytes` e `sha256` di ogni blocco `<<<FILE ...>>>` sono calcolati esclusivamente sui byte UTF-8 del contenuto racchiuso tra le righe delimitatrici del blocco (dopo eventuale rimozione BOM e slicing a range). |
| `RI-05` | **Validazione JSON simmetrica**: per ogni file `.json`, l'esito sintattico viene valutato sia sul testo completo post-BOM (`json_parse_before`) sia sul contenuto effettivamente incluso nel blocco (`json_parse_after`). |
| `RI-06` | **Numerazione sorgente dei segreti**: il numero di riga segnalato in `# SecretWarnings` e nei log corrisponde sempre alla riga nel file sorgente originale, anche quando il contenuto è un estratto multi-range. |
| `RI-07` | **Non esposizione dei segreti**: nessun valore sensibile intercettato può comparire nell'header `# SecretWarnings` né nei log console/`stderr` (vengono emessi soltanto percorso, categoria e numero di riga). |
| `RI-08` | **Semantica non bloccante delle diagnostiche**: avvisi su segreti, mojibake, sequenze di controllo letterali, JSON invalido, fence dispari e superamento della soglia di dimensione non escludono il file e producono exit code `0` (in assenza di entry escluse). |
| `RI-09` | **Semantica delle esclusioni**: ogni entry esclusa (`assoluto`, `fuori root`, `mancante`, `binario`) non genera alcun blocco file, compare in `# ExcludedEntries` con la stringa originale della richiesta e impone exit code `2`, pur scrivendo il bundle. |
| `RI-10` | **Deduplicazione richieste e avvisi segreti**: le entry normalizzate del manifest sono deduplicate mantenendo l'ordine di prima occorrenza; gli avvisi sui segreti sono deduplicati per tupla `(percorso, tipo, riga)`. |
| `RI-11` | **Precedenza Base64**: `--base64` da CLI prevale sempre su `TURBOAI_CONTEXTBUNDLER_OUTPUT_BASE64`, che a sua volta prevale sul default disattivo; valori d'ambiente non booleani non generano errore e ricadono sul valore disattivo. |
| `RI-12` | **Separazione stream su `--stdout`**: con `--stdout` attivo, il solo bundle occupa `stdout`; ogni riga di stato, riepilogo e diagnostica deve uscire su `stderr`. |

---

## 5. Encoding, diagnostiche e semantica degli errori

Il dettaglio completo dei codici di uscita, delle categorie di esclusione, dei messaggi di diagnostica, dei pattern euristici e delle regole di encoding/newline è definito nell'allegato [01B-Diagnostiche-Warning-ExitCode.md](./01B-Diagnostiche-Warning-ExitCode.md).

In sintesi:

- **Exit code `0`**: bundle generato senza entry escluse (anche in presenza di avvisi sui segreti o altre diagnostiche sul contenuto).
- **Exit code `1`**: errore d'uso (meno di due argomenti posizionali), nessun manifest trovato in modalità automatica o file manifest specificato inesistente; nessun bundle viene scritto.
- **Exit code `2`**: bundle scritto correttamente, ma almeno una entry del manifest è stata esclusa (`assoluto`, `fuori root`, `mancante`, `binario`).
- **Ripristino/fallback**: errori su `git` comportano la sola omissione dei relativi blocchi header; errori di creazione, lettura o parsing su `appsettings.json` attivano il fallback sicuro in memoria senza interrompere la generazione del bundle.

---

## 6. Tracciabilità e ambito non ispezionato

La mappatura completa tra requisiti funzionali (`RF-01` .. `RF-18`), componenti del codice e test automatici di verifica, insieme all'elenco esplicito degli elementi non ispezionati, è riportata nell'allegato [01C-Matrice-Tracciabilita-Funzionale.md](./01C-Matrice-Tracciabilita-Funzionale.md).
