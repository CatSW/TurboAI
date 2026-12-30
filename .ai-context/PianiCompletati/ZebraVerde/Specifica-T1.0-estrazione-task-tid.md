# Specifica T1.0 – Estrazione task con `tid` (extract-next-task v2.0)

Destinatari: implementazione in T1.1 (`extract-next-task.py`) e T1.2 (`startup-llm-session.py`, test).
Scopo di M1: predisporre M2 (automa a stati + `tai-state.json`). L'estrattore non decide transizioni di stato: legge, estrae, diagnostica.

## 1. Stato as-is (verificato sul sorgente)

- `extract-next-task.py` v1.1: regex DOTALL, tag solo su riga propria, primo blocco `<next_task>`, nessuna opzione CLI.
- Nessun tag: stampa `# No <next_task> tags found in plan.` ed exit 0. Più blocchi: ignora i successivi. Tag non chiuso: risponde "nessun tag".
- `startup-llm-session.py` v2.1 lo invoca con il solo path del piano. Considera fallita ogni exit != 0. Logga stderr solo in quel caso. Dal testo estratto ricava `Extra Startup Files|CONTEXT REQUEST` e `OverrideChangeLogPath`.
- Nota minore: il log dice "startup-llm-session v2.0" mentre l'header dice 2.1.

## 2. Grammatica dei tag

Un tag è riconosciuto solo se è **solo sulla sua riga** (spazi/tab ammessi ai lati). Questo evita i riferimenti in prosa.

| Tag | Forma |
|---|---|
| apertura task | `<task tid="X">` |
| chiusura task | `</task>` |
| apertura/chiusura legacy | `<next_task>` / `</next_task>` |

- `tid` = segmenti interi separati da `.`: regex `^(0|[1-9]\d*)(\.(0|[1-9]\d*))*$`. Lo zero è valido (`1.0`). Niente zeri iniziali (`01` non valido).
- Ordinamento: confronto per tuple di interi (`1 < 1.0 < 1.1 < 1.2 < 1.10 < 2`). L'ordine dei task nel piano deve essere strettamente crescente.
- Blocchi **fenced** (``` e ~~~, chiusura con stesso carattere e lunghezza >=) sono ignorati: i tag dentro esempi di codice non contano.
- Righe che sembrano tag ma non rispettano la grammatica (es. `<task>` senza tid, `<task tid=1.0>`, `</Task>`) → diagnostica E01, mai ignorate in silenzio. Rilevatore lasco: `^\s*</?(task|next_task)\b.*>\s*$`.

## 3. Modello dei casi

| Caso | Come si riconosce | Comportamento |
|---|---|---|
| Nuovo formato | `<task>` presenti, nessun `<next_task>` | Task corrente = `tid` in `tai-state.json` |
| Legacy | `<next_task>` senza `<task>` dentro | Estrae il corpo. `TID: (legacy)`. Segnala conversione |
| Transitorio | `<task>` **dentro** `<next_task>` | Come legacy ma `TID` = tid del task interno. Segnala conversione |
| Corrotto | tutto il resto | Diagnostica, nessuna selezione implicita |

`<next_task>` ha sempre priorità sullo stato. Il tool **non converte** il piano: segnala e propone lo switch a plan-updater (conversione ai tag `task`, impostazione del tid in `tai-state.json`, rimozione di `<next_task>`). La conversione è lavoro del ruolo plan-updater (M2), non dell'estrattore.

## 4. Selezione del task (ordine di valutazione)

1. `--tid X` esplicito → estrae X (errore E08 se assente). Serve a plan-updater e al debug. Vince su tutto.
2. Esiste un `<next_task>` (il primo) → caso legacy/transitorio. Se in `tai-state.json` c'è un tid diverso da quello interno: W04 (conflitto, vince `<next_task>`).
3. Altrimenti: `tid` da `tai-state.json` → deve esistere nel piano.
4. Altrimenti errore, nessun fallback "primo task": stato assente o senza tid (E09), piano senza alcun tag (E10: piano non definito o legacy privo di `<next_task>`, switch a plan-definer/plan-updater).

Il "prossimo" non è calcolato in estrazione: è una funzione separata (`--next-after TID`, §5) per M2.

## 5. CLI

```
extract-next-task.py <Piano.md> [--state <tai-state.json>] [--tid X]
extract-next-task.py <Piano.md> --diagnose [--state ...]     # solo diagnostica, nessuna estrazione
extract-next-task.py <Piano.md> --list                       # tid in ordine di documento, uno per riga
extract-next-task.py <Piano.md> --next-after X               # tid successivo a X, o "(none)" se ultimo
```

- Retrocompatibile: la sola invocazione con il path continua a funzionare.
- `tai-state.json`: oggetto JSON con campo stringa `tid`; altri campi ignorati; tollera BOM; assente o JSON invalido → E09 / E11. Percorso di default passato da startup: `.ai-context/tai-state.json` (assunzione, vedi §10).

## 6. Output e canali

**stdout (payload)**, prima riga sempre `TID: <tid>` (oppure `TID: (legacy)` / `TID: (nessuno)`), riga vuota, poi il corpo del task.

- Nuovo formato: corpo = contenuto tra `<task>` e `</task>`, senza i tag.
- Legacy: corpo = contenuto di `<next_task>`, come oggi (strip dei `\n` ai bordi).
- Transitorio: contenuto di `<next_task>` meno le due righe `<task tid>` / `</task>` del task interno.

**stderr (diagnostica)**: una riga per voce, formato fisso e grep-abile:

```
[TAI-DIAG] <ERROR|WARNING> <codice> (riga N): <messaggio>
[TAI-DIAG] ACTION: <azione suggerita, es. "switch a plan-updater">
```

Perché due canali: la diagnostica non contamina il testo su cui startup applica i parser di `Extra Startup Files` e `OverrideChangeLogPath`. Per non perdere i messaggi, **startup-llm-session** (T1.2) deve:
1. loggare stderr dell'estrattore **sempre** (anche con exit 0) tramite `log()`, quindi in `ToLlm.txt`;
2. accodare a `info_next_task.md` un blocco finale esplicito:

```
---
## TAI-DIAGNOSTICS (generato dal tool, NON fa parte del piano)
- [WARNING W01] riga 12: ...
- ACTION: switch a plan-updater
```

3. applicare i parser di extra-files solo al corpo del task, non al blocco diagnostico.

## 7. Diagnostiche

| Codice | Sev. | Condizione |
|---|---|---|
| E01 | ERROR | tag malformato o `<task>` senza tid / tid non valido |
| E02 | ERROR | tid duplicato (riportato solo come duplicato, non anche come E03) |
| E03 | ERROR | ordine non strettamente crescente |
| E04 | ERROR | tag aperto e mai chiuso |
| E05 | ERROR | chiusura orfana o non corrispondente |
| E06 | ERROR | annidamento non ammesso (`task`⊂`task`, `next_task`⊂`task`, `next_task`⊂`next_task`) |
| E07 | ERROR | più di un `<next_task>` (vince il primo) |
| E08 | ERROR | tid richiesto (stato o `--tid`) non presente nel piano |
| E09 | ERROR | `tai-state.json` assente o senza `tid`, con task presenti nel piano |
| E10 | ERROR | nessun tag riconoscibile nel piano |
| E11 | ERROR | `tai-state.json` non leggibile / JSON invalido |
| W01 | WARNING | `<next_task>` legacy presente: proporre conversione con plan-updater |
| W02 | WARNING | `<next_task>` contiene più di un `<task>` (transitorio ambiguo: nessun TID dedotto) |
| W03 | WARNING | `<next_task>` coesiste con `<task>` esterni a esso |
| W04 | WARNING | tid di `tai-state.json` diverso da quello del `<next_task>` |

Politica: un blocco richiesto malformato (non chiuso, ecc.) → nessuna estrazione, exit 2. Anomalie in altre parti del piano → solo diagnostica, l'estrazione procede.
`ACTION` per ogni ERROR: "il piano ha problemi: passare alla modalità plan-updater e correggerlo".

## 8. Algoritmo di parsing (robusto, lineare)

Scanner a righe, una passata, O(n), senza regex DOTALL:

1. Leggere con `read_text(encoding="utf-8")` (newline universali); numerare le righe da 1.
2. Mantenere stato fence (carattere e lunghezza) e uno stack di elementi aperti `(kind, tid, riga_apertura)`.
3. Per ogni riga fuori da fence: classificare con regex stretta (§2) o rilevatore lasco (→ E01).
4. Apertura: controllare le regole di nesting (§7 E06; unica eccezione ammessa `task` dentro `next_task`), poi push.
5. Chiusura: se il top coincide, pop e registrare il blocco `(kind, tid, riga_apertura, riga_chiusura, parent)`. Se non coincide ma il tipo esiste più in basso: segnalare E04 per gli elementi saltati e pop fino a lì. Se non esiste: E05, riga ignorata.
6. A fine file: ogni elemento residuo → E04.
7. Dopo la scansione: validare ordine e duplicati sulla sequenza dei tid in ordine di documento (inclusi quelli dentro `next_task`).
8. Esporre `analyze(text) -> PlanModel` (blocchi + diagnostiche) importabile, così i test non passano dalla CLI.

## 9. Exit code

- `0`: payload prodotto (anche con warning).
- `2`: errori di diagnostica; il payload contiene comunque `TID: (nessuno)` e un messaggio leggibile se non è stato possibile estrarre.
- `1`: uso scorretto / file piano non trovato (come oggi).

`startup-llm-session.py` oggi tratta ogni != 0 come fallimento: in T1.2 deve accettare `{0, 2}` e usare comunque stdout/stderr. `1` resta fallimento.

## 10. Impatto e assunzioni

**Componenti da modificare**
- T1.1: `extract-next-task.py` → v2.0 (CLI, scanner, diagnostica).
- T1.2: `startup-llm-session.py` (passa `--state`, accetta exit 2, logga stderr, compone `info_next_task.md`); test dedicati.
- Da verificare in T1.1/T1.2, non ispezionati: `SessionDirectiveBuilder.cs` e `SessionDirectiveConfig.cs` (testi sul tag `next_task`), `ToolsTests/skill-verification` (validators.py e fixture-task.md dei 7 scenari).
- M2: skill riviste (se il piano ha problemi → modalità plan-updater), plan-definer, plan-updater, schema completo di `tai-state.json`.

**Assunzioni da confermare**
- A1: `tai-state.json` in `.ai-context/`, campo `tid` stringa.
- A2: `--tid` esplicito vince su `<next_task>`.
- A3: exit code 0/1/2 come in §9.
- A4: nel transitorio il wrapper del task interno viene rimosso dall'output (il TID è già nella prima riga).

**Nota per M2 (fuori scope M1)**: il commit `[<id-solution>-<alias-piano>-<tid>]` va fatto dopo l'aggiornamento di stato; il `<tid>` nel messaggio deve essere quello del task **completato**, non quello nuovo, altrimenti il messaggio punta al task successivo.

## 11. Test di accettazione

1. Legacy puro: output identico a v1.1 salvo la riga `TID: (legacy)`; W01.
2. Nessun tag: E10, exit 2.
3. Transitorio con un solo `<task tid="1.0">` interno: `TID: 1.0`, wrapper rimosso, W01.
4. Transitorio con due `<task>` interni: W02, `TID: (legacy)`.
5. Nuovo formato + stato valido: estrae il task dello stato, exit 0, nessuna diagnostica.
6. Nuovo formato, stato assente: E09.
7. Stato con tid inesistente: E08.
8. `<next_task>` + stato con tid diverso: W04, vince `<next_task>`.
9. `--tid` esplicito su piano con `<next_task>`: estrae il tid richiesto.
10. Duplicato `1.1`/`1.1`: solo E02. Ordine `1.2` prima di `1.1`: E03.
11. `1.10` dopo `1.2`: valido (confronto numerico).
12. Task non chiuso richiesto: E04 e nessuna estrazione; non chiuso altrove: estrazione ok più E04.
13. `<task>` dentro `<task>` e `<next_task>` dentro `<task>`: E06.
14. Tag di esempio dentro blocco ``` ignorati; tag citati in prosa ignorati.
15. Tag malformati (`<task>`, `tid=1.0` senza virgolette, `tid="01"`): E01.
16. `--next-after` sull'ultimo tid → `(none)`; `--list` in ordine di documento.
17. CRLF e BOM nel piano e nello stato.
18. Integrazione startup: con diagnostica presente, `info_next_task.md` contiene il blocco TAI-DIAGNOSTICS, `ToLlm.txt` le righe `[TAI-DIAG]`, e i parser di extra-files non leggono il blocco.
