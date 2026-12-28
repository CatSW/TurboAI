---
title: Allegato 01A — Contratto Formato Bundle v3 e Ingressi
copyright: "© 2026 Stefano Vesco (IK0VCK) - CatSW. All rights reserved."
author: IK0VCK
type: functional-specs-attachment
product: Turbo-AI Tools
solution: ContextBundler
project: ContextBundler
version: 1.6
updated: 2026-12-28
---
# Allegato 01A — Contratto Formato Bundle v3 e Ingressi

Documento normativo allegato a [01-Specifiche-Funzionali.md](./01-Specifiche-Funzionali.md). Definisce i formati di ingresso, la configurazione esterna e il formato di uscita `BundleFormatVersion: 3`.

---

## 1. Contratto di ingresso: file manifest

- **Convenzione nome in modalità automatica**: `context-request*.md`; il prefisso `context-request-` (case-insensitive) viene rimosso per derivare `<desc>` del file di uscita `context-out-<desc>.md`.
- **Convenzione nome per direttiva di sessione**: `context-request-start-session-*.md` (case-insensitive).
- **Encoding lettura**: UTF-8 con rilevamento BOM.
- **Normalizzazione riga per riga**:
  1. Rimozione degli spazi bianchi iniziali e finali.
  2. Scarto delle righe vuote e di quelle che iniziano con `#` (commenti).
  3. Rimozione dei caratteri iniziali ripetuti `-`, `*`, spazio e successiva rimozione degli spazi bianchi esterni (accettazione tollerante dei bullet Markdown).
  4. Scarto di eventuali righe divenute vuote dopo la rimozione dei bullet.
  5. Deduplicazione esatta case-sensitive preservando l'ordine della prima apparizione.

### 1.1 Sintassi delle entry e dei range

| Forma | Semantica |
|---|---|
| `<path>` | Richiede l'intero file relativo a `rootPath`. |
| `<path>:<a>-<b>` | Richiede le righe da `a` a `b` (1-based, inclusivi). |
| `<path>:<a>-<b>,<c>-<d>` | Richiede più intervalli nell'ordine specificato, separati da virgola (spazi intorno ai segmenti ignorati; segmenti vuoti dopo virgola ignorati). |

Regole di parsing:

- Il separatore di range è l'**ultimo** carattere `:` avente indice di posizione `> 1` (indice `0` e `1` esclusi per preservare identificatori di unità disco come `C:\...` o `C:...`).
- Se la sottostringa successiva a `:` è vuota oppure contiene anche un solo segmento non conforme a `<intero>-<intero>` (con `-` a indice `> 0` ed entrambi gli estremi interpretabili come interi), l'**intera** entry viene trattata come percorso letterale privo di range.
- I segmenti validi non vengono riordinati né fusi automaticamente.
- Ciascun segmento viene limitato (clamped) a `[1, N]` dove `N` è il numero di righe del file; se `inizio > fine` dopo il clamping (es. range oltre la fine del file o invertito), il segmento viene saltato.
- Se tutti i segmenti vengono saltati, il blocco prodotto ha contenuto vuoto e attributo `lines=""`.

---

## 2. Configurazione esterna e ambiente

### 2.1 Variabile d'ambiente Base64

- **Nome**: `TURBOAI_CONTEXTBUNDLER_OUTPUT_BASE64`.
- **Valori riconosciuti**: `true` o `false` (dopo rimozione degli spazi esterni, case-insensitive).
- **Precedenza**: flag CLI `--base64` > `TURBOAI_CONTEXTBUNDLER_OUTPUT_BASE64` > disattivo.
- **Comportamento con valori invalidi**: qualunque altro valore viene ignorato silenziosamente con ricaduta su disattivo (`source=default`).

### 2.2 File `appsettings.json`

Collocato nella directory base di esecuzione del programma (accanto all'eseguibile). Se assente all'avvio, il sistema tenta di crearlo in UTF-8 senza BOM con terminatori `LF` (`\n`) e contenuto predefinito.

Schema JSON atteso:

```json
{
  "SessionDirective": {
    "Enabled": true,
    "DirectiveLines": [
      "Read this bundle's governance, info_next_task.md, and the attached skill in full before asking for anything else.",
      "If the state is clear (no material contradiction), proceed directly per the skill contract - do not wait for a \"go\" or ask for confirmation.",
      "If something is missing or genuinely ambiguous, name the exact missing value or decision and request only that."
    ]
  }
}
```

Regole di interpretazione e fallback:

- Se la creazione automatica fallisce per errore I/O, il sistema opera in memoria con `Enabled = true` e le 3 righe predefinite di fallback.
- Se il file esiste ma è illeggibile o contiene JSON malformato, il sistema opera con `Enabled = true` e le 3 righe predefinite di fallback.
- Se `SessionDirective.Enabled` è omesso, assume `true`; se impostato a `false`, disabilita l'emissione di `<session_directive>`.
- Se `DirectiveLines` è assente, vuoto o privo di stringhe non vuote, vengono usate le 3 righe predefinite di fallback mantenendo però il valore `Enabled` letto dal file.

---

## 3. Formato di uscita: Header (`BundleFormatVersion: 3`)

Quando la codifica Base64 non è attiva, il file di uscita è scritto in UTF-8 senza BOM. L'header è emesso all'inizio del bundle nell'ordine esatto indicato di seguito (ciascuna riga terminata dal separatore di riga nativo della piattaforma):

| Ordine | Condizione | Formato esatto della riga / blocco |
|---|---|---|
| 1 | Sempre | `# CONTEXT BUNDLE` |
| 2 | Sempre | `# BundleFormatVersion: 3` |
| 3 | Sempre | `# ContextBundler V<versione> by IK0VCK @ CatSW` |
| 4 | Sempre | `# TurboAiWorkingRoot: <percorso canonico di rootPath>` |
| 5 | Sempre | `# Generated: <yyyy-MM-dd HH:mm:ss>` (ora locale) |
| 6 | Sempre | `# Source list: <nome file del manifest (senza directory)>` |
| 7 | Sempre | `# MarkdownEscaping: none` |
| 8 | Sempre | `# ContentEncoding: UTF-8` |
| 9 | Sempre | `# NewlineRepresentation: preserved` |
| 10 | Sempre | `# SourceBOM: nessun file sorgente aveva BOM` oppure `# SourceBOM: BOM rilevato e rimosso in <n> file: <path1, path2, ...>` (con `/` come separatore) |
| 11 | Sempre | `# LiteralControlSequences: nessuna sequenza di controllo letterale (\r \n \t) rilevata in code span` oppure `# LiteralControlSequences: rilevate in <n> file (contenuto non alterato, verifica manuale consigliata): <label1, label2, ...>` |
| 12 | Solo se almeno una entry è esclusa | `# ExcludedEntries: <n>` seguito da una riga per ciascuna entry esclusa nell'ordine di categoria (prima fuori root/assoluti, poi mancanti, poi binari): `#   <entry come nella richiesta> \| <assoluto\|fuori root\|mancante\|binario>` |
| 13 | Solo se almeno un segreto è rilevato | `# SecretWarnings: <n>` seguito da una riga per ogni avviso: `#   <path> \| <tipo> \| riga <numero>` |
| 14 | Solo se `git log -1 --oneline` riesce | `# git log -1 --oneline` seguito da `# (nessun output)` oppure dalle righe di stdout prefissate da `# ` |
| 15 | Solo se `git status --short` riesce | `# git status --short` seguito da `# (nessun output)` oppure dalle righe di stdout prefissate da `# ` |
| 16 | Sempre | Riga vuota di separazione prima dei blocchi file |

Note sul contratto dell'header:

- Se non vi sono entry escluse, nessuna riga `# ExcludedEntries` compare nell'header.
- Se non vi sono avvisi sui segreti, nessuna riga `# SecretWarnings` compare nell'header.
- I motivi di esclusione ammessi in `# ExcludedEntries` sono esclusivamente: `assoluto`, `fuori root`, `mancante`, `binario`.
- Per i segreti, `<path>` usa `/` come separatore e non include mai il suffisso `:range`; il valore del potenziale segreto non compare mai.
- Se `git` non è disponibile o `rootPath` non appartiene a un repository `git`, i punti 14 e 15 vengono omessi silenziosamente senza errori.

---

## 4. Formato di uscita: Blocchi file

Ogni entry inclusa genera un blocco strutturato nella sequenza seguente (separatori di struttura con terminatore nativo della piattaforma, contenuto interno con terminatori originali preservati):

| Elemento del blocco | Contenuto / Formato |
|---|---|
| Riga di apertura | `<<<FILE path="<pathAttr>" bytes="<N>" sha256="<hex64>"[ lines="<r1, r2>"][ json_parse_before="<esito>" json_parse_after="<esito>"]>>>` |
| Corpo del blocco | `<contenuto testuale del blocco>` (UTF-8 senza BOM, senza escaping, EOL originali preservati) |
| Riga di chiusura | `<<<END FILE>>>` (preceduta dal terminatore nativo della piattaforma e seguita da due terminatori nativi per lasciare una riga vuota tra blocchi consecutivi) |

Specifiche degli attributi:

| Attributo | Presenza | Formato e valore |
|---|---|---|
| `path` | Obbligatorio | Percorso relativo della richiesta normalizzato con `/`, privo di `:range`. |
| `bytes` | Obbligatorio | Lunghezza esatta in byte della codifica UTF-8 del corpo del blocco. |
| `sha256` | Obbligatorio | Hash SHA-256 in esadecimale minuscolo (64 caratteri) calcolato sui medesimi byte UTF-8 di `bytes`. |
| `lines` | Condizionale (solo se la entry aveva range validi) | Elenco dei range effettivamente estratti dopo clamping, separati da `", "` (es. `lines="10-20, 40-50"`). Vuoto (`lines=""`) se tutti i segmenti risultano fuori dai limiti del file. |
| `json_parse_before` | Condizionale (solo file `.json`, case-insensitive) | `"ok"` oppure `"invalid (<messaggio senza CR/LF>)"` calcolato sul testo completo post-BOM prima dell'estrazione a range. |
| `json_parse_after` | Condizionale (solo file `.json`, case-insensitive) | `"ok"` oppure `"invalid (<messaggio senza CR/LF>)"` calcolato sul contenuto finale inserito nel blocco. |

### 4.1 Marcatore di omissione e newline nei range

- In presenza di più segmenti validi `[inizio_prec, fine_prec]` e `[inizio_succ, fine_succ]`:
  - Sia `separator` il terminatore originale della riga `fine_prec` del file sorgente (oppure il separatore nativo della piattaforma se l'ultima riga ne era priva).
  - Dopo il testo del segmento precedente viene emesso `separator`.
  - Se `inizio_succ > fine_prec + 1`, viene emessa la riga `>>>> [righe <fine_prec + 1>-<inizio_succ - 1> omesse] <<<<` seguita nuovamente da `separator`, poi il testo del segmento successivo.
  - Se i due segmenti sono contigui (`inizio_succ == fine_prec + 1`) o sovrapposti, non viene emesso alcun marcatore di omissione.
- Il separatore di fine riga tra le righe interne di ciascun segmento resta esattamente quello letto dal file sorgente (`\r\n`, `\r`, `\n` o misto).

---

## 5. Blocco condizionale `<session_directive>`

Se `SessionDirective.Enabled` è `true` e il nome del file manifest inizia con `context-request-start-session-` (case-insensitive):

- Eventuali caratteri di spaziatura o interruzione di riga finali dopo l'ultimo blocco file vengono rimossi, e vengono accodati `\n\n` + blocco `<session_directive>` + `\n`.
- Struttura interna del blocco (terminatori `\n`):

```text
<session_directive>
<riga 1>
<riga 2>
...
</session_directive>
```

---

## 6. Output in modalità Base64

Quando l'uscita Base64 è attiva:

- L'intero documento assemblato (header + blocchi file + eventuale `<session_directive>`) viene convertito in sequenza di byte UTF-8.
- La sequenza di byte viene codificata in Base64 standard (`A-Z`, `a-z`, `0-9`, `+`, `/`, padding `=`) su una singola riga continua priva di interruzioni di riga.
- La decodifica Base64 → UTF-8 restituisce esattamente il documento testuale `BundleFormatVersion: 3`.
