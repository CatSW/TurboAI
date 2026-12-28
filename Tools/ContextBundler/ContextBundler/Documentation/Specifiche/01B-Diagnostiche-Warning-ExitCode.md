---
title: Allegato 01B — Diagnostiche, Warning ed Exit Code
copyright: "© 2026 Stefano Vesco (IK0VCK) - CatSW. All rights reserved."
author: IK0VCK
type: functional-specs-attachment
product: Turbo-AI Tools
solution: ContextBundler
project: ContextBundler
version: 1.6
updated: 2026-12-28
---
# Allegato 01B — Diagnostiche, Warning ed Exit Code

Documento normativo allegato a [01-Specifiche-Funzionali.md](./01-Specifiche-Funzionali.md). Definisce i codici di uscita, l'instradamento degli stream, le esclusioni, le regole euristiche di scansione e i messaggi diagnostici visibili dall'esterno.

---

## 1. Codici di uscita (Exit Code)

| Exit Code | Significato | Bundle scritto? | Condizione di attivazione |
|---|---|---|---|
| `0` | Successo completo | Sì | Tutte le entry normalizzate del manifest sono state incluse (nessuna esclusione), anche in presenza di avvisi su segreti, mojibake, control sequence, JSON, fence Markdown, range troncati o soglia dimensione. |
| `1` | Errore d'uso o input mancante | No | Meno di due argomenti posizionali in avvio esplicito; nessun manifest `context-request*.md` trovato in `cwd` o `Downloads` in modalità automatica; file manifest indicato inesistente. |
| `2` | Successo parziale con esclusioni | Sì | Il bundle è stato generato e scritto, ma almeno una entry è stata esclusa (`fuori root`, `assoluto`, `mancante` o `binario`). |

---

## 2. Instradamento degli stream (`stdout` / `stderr`)

| Modalità | Destinazione bundle | Destinazione log, riepilogo e avvisi | Destinazione errori fatali (`exit 1`) |
|---|---|---|---|
| Scrittura su file (default) | `<outputFile>` (UTF-8 senza BOM) | `stdout` | `stderr` |
| `--stdout` | `stdout` | `stderr` | `stderr` |

Messaggio iniziale di stato sempre emesso sul canale di log:
- `ContextBundler output mode: base64=<booleano> (source=<cli|env|default>)`

Riepilogo emesso a valle della generazione sul canale di log:
- Con destinazione su file: `Bundle generato: <percorso> (<incluse>/<totali> entry incluse, <KB con 1 decimale> KB)[ [base64]]`
- Con `--stdout`: `Bundle generato (stdout) (<incluse>/<totali> entry incluse, <KB con 1 decimale> KB)[ [base64]]`

Nota: la dimensione in `KB` e il controllo della soglia informativa si riferiscono esclusivamente alla somma delle lunghezze in byte UTF-8 dei contenuti inclusi nei blocchi file, al netto di header, delimitatori `<<<FILE ...>>>` ed eventuale `<session_directive>`.

---

## 3. Categorie di esclusione (`# ExcludedEntries`)

Ogni entry esclusa impedisce la creazione del relativo blocco file, viene tracciata nell'header sotto `# ExcludedEntries: <n>` con la stringa esatta presente nella richiesta (incluso eventuale suffisso `:range`) e viene elencata sul canale di log.

| Categoria | Motivo in header | Criterio funzionale | Apertura contenuto file? | Intestazione log console/`stderr` |
|---|---|---|---|---|
| Percorso radicato / assoluto | `assoluto` | Il percorso relativo estratto dalla entry è radicato/assoluto (es. `C:\...`, `C:...`, `\...`, `/...`). | No | `Entry rifiutate perché fuori da rootPath (file non aperti):` |
| Risalita esterna alla radice | `fuori root` | Il percorso risolto lessicalmente rispetto a `rootPath` risale all'esterno della radice (`..` o unità/radice diversa). | No | `Entry rifiutate perché fuori da rootPath (file non aperti):` |
| File inesistente | `mancante` | Il percorso ricade lessicalmente in `rootPath`, ma non esiste alcun file al percorso risolto. | No | `File non trovati (verifica i path relativi a rootPath):` |
| File binario | `binario` | Il file esiste, ma contiene almeno un byte `0x00` nei primi `8000` byte (o nell'intero file se più corto). | Sì (lettura byte grezzi per ispezione) | `File binari esclusi automaticamente:` |

Limiti noti delle regole di esclusione:

- Il contenimento in `rootPath` è **esclusivamente lessicale**: symlink, junction o mount point collocati dentro `rootPath` che puntano all'esterno non vengono risolti e possono consentire l'accesso al file bersaglio.
- File binari privi di byte `0x00` nei primi `8000` byte superano il filtro binario; viceversa, file testuali UTF-16 o UTF-32 contengono byte `0x00` e vengono classificati come `binario`.

---

## 4. Scansione segreti (`# SecretWarnings`)

La scansione esamina il testo effettivamente incluso nel blocco (intero file dalla riga `1`, oppure ciascun segmento di range dalla riga iniziale effettiva). I riscontri sono deduplicati per `(percorso, tipo, riga)`.

| Tipo segnalato | Regola di rilevamento euristico (case-sensitivity) |
|---|---|
| `password/pwd` | Case-insensitive: parola `password` o `pwd`, seguita da `:` o `=`, eventuale `"`, e almeno 3 caratteri non-spazio/non-virgoletta. |
| `connection string` | Case-insensitive: `Server` o `Data Source`, seguito da `=`, caratteri sulla stessa riga e `Password` o `Pwd` seguito da `=`. |
| `api key` | Case-insensitive: `api_key`, `api-key`, `api.key`, `apikey`, `secret_key`, `secret-key`, `secret.key`, `secretkey`, seguito da `:` o `=`, eventuale `"`, e almeno 10 caratteri alfanumerici/`_`/`-`. |
| `bearer token` | Case-insensitive: `Bearer` seguito da spazi e almeno 10 caratteri tra alfanumerici, `_`, `-`, `.`. |
| `private key block` | Case-sensitive: intestazione PEM `-----BEGIN PRIVATE KEY-----`, `-----BEGIN RSA PRIVATE KEY-----` o `-----BEGIN EC PRIVATE KEY-----`. |
| `AWS key` | Case-sensitive: prefisso `AKIA` seguito esattamente da 16 caratteri `[0-9A-Z]`. |

Garanzie di formato degli avvisi segreti:

- **In header**: `# SecretWarnings: <n>` con righe `#   <path normalizzato con '/'> | <tipo> | riga <numero>`.
- **In console/`stderr`**: intestazione `Possibili dati sensibili nel bundle (verifica prima di incollarlo in chat):` seguita da righe `  - <path>: possibile <tipo> (riga <numero>)`.
- **Divieto di esposizione**: il valore corrispondente al pattern non è mai memorizzato né emesso.
- **Impatto**: puramente informativo; il file rimane incluso nel bundle senza redazione e l'exit code resta `0` (salvo altre entry escluse).

---

## 5. Altre diagnostiche e avvisi

| Diagnostica | Condizione di attivazione | Visibile in header? | Visibile in blocco file? | Visibile su log? | Impatto su inclusione / exit code |
|---|---|---|---|---|---|
| **BOM UTF-8** | Primi 3 byte uguali a `0xEF 0xBB 0xBF`. | Sì (`# SourceBOM`) | No (BOM rimosso) | No | Nessuno (il BOM è rimosso dal contenuto). |
| **Sequenze di controllo letterali** | Caratteri letterali `\r`, `\n` o `\t` all'interno di un code span delimitato da backtick `` `...` `` su singola riga. | Sì (`# LiteralControlSequences`) | No | Sì (`Sequenze di controllo letterali (\r \n \t) rilevate in code span, contenuto non alterato:`) | Nessuno (contenuto non alterato). |
| **Mojibake** | Presenza di almeno uno dei caratteri `ï`, `┬`, `Ã`, `Å` nel contenuto incluso. | No | No | Sì (`Possibili sequenze di mojibake rilevate (UTF-8 riletto con encoding errato), verifica manuale consigliata:`) | Nessuno (nessuna correzione automatica). |
| **Validazione JSON** | File `.json` (case-insensitive) con sintassi non valida sul testo intero post-BOM e/o sul contenuto emesso (es. estratto parziale). | No | Sì (`json_parse_before`, `json_parse_after`) | Sì (`File .json con validazione JSON fallita (prima e/o dopo l'inclusione nel bundle):`) | Nessuno (contenuto non alterato). |
| **Fence Markdown dispari** | File `.md` (case-insensitive) in cui il conteggio di ` ``` ` a inizio riga nel contenuto emesso è dispari. | No | No | Sì (`File .md con possibile fence Markdown non chiuso (numero dispari di marcatori):`) | Nessuno (nessuna chiusura automatica). |
| **Troncamento range** | Un intervallo richiesto eccede `[1, N]` dove `N` è il numero di righe del file. | No | Indiretto (`lines` riflette i soli range validi troncati) | Sì (`Attenzione: range richiesto ... troncato a ...`) | Se `inizio > fine`, il segmento viene saltato. |
| **Soglia dimensione** | Somma dei byte UTF-8 dei contenuti inclusi `> 307.200` (`300 * 1024` byte). | No | No | Sì (`Attenzione: bundle sopra 300 KB, valuta di ridurre la lista o usare estratti mirati.`) | Nessuno (soglia solo informativa). |
| **Configurazione `appsettings.json`** | File assente, non scrivibile, non leggibile, JSON invalido o `DirectiveLines` mancante/vuoto. | No | No | Sì (messaggio informativo di creazione o fallback) | Fallback trasparente su configurazione predefinita in memoria. |

### 5.1 Etichetta `label` nelle diagnostiche log e header

- Per file interi: `label` coincide con il percorso normalizzato con `/`.
- Per estratti a range: `label` assume la forma `<percorso normalizzato> (righe <range1, range2, ...> di <N>)`.
- Questa `label` è usata in `# LiteralControlSequences` e nei log per mojibake, sequenze di controllo letterali, errori JSON, fence Markdown dispari e troncamenti di range.

### 5.2 Classificazione estensioni

Il classificatore mappa per estensione (case-insensitive) i seguenti tipi verso un nome di linguaggio: `.cs` (`csharp`), `.csproj`/`.xml`/`.config`/`.xaml`/`.resx`/`.props`/`.targets` (`xml`), `.sln`/`.txt`/`.gitignore` (`text`), `.json` (`json`), `.ps1` (`powershell`), `.md` (`markdown`), `.yml`/`.yaml` (`yaml`), `.editorconfig` (`ini`), o l'estensione senza punto iniziale per estensioni non mappate (`text` se privo di estensione). Nel contratto attuale questa classificazione viene eseguita internamente ma non produce attributi né output esterni.
