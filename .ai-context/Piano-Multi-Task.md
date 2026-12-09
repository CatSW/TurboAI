---
title: Piano Multi-Task — TurboAI: ZebraVerde 
solution: TurboAI
solution_id: TAI
release_target: TurboAI 1.4.0
workflow: TDM 1.0
project_alias: ZebraVerde
status: IN_PROGRESS
active_milestone: M1
updated: 2026-12-09
---

# Piano Multi-Task — TurboAI: ZebraVerde 

## Regole Generali del Piano
- **Approccio incrementale:** solo la milestone attiva (`M1`) è dettagliata in task atomici; `M2`–`M6` sono mantenute in stato bozza e verranno rifinite singolarmente al termine della milestone precedente.
- **Allineamento continuo del TDM (`TurboAI.md`):** ogni milestone prevede esplicitamente un task finale dedicato ad adeguare il documento metodologico `TurboAI.md` (TDM, attualmente alla v1.2, con incremento di versione es. `1.3`, `1.4`, ..., `2.0`) e il relativo riferimento nel front-matter del piano quando la milestone introduce evoluzioni metodologiche o operative.
- **Formato task & tracciamento:** i task usano `<task tid="a.b.c">...</task>` con `tid` numerici gerarchici ordinati (`1`, `1.1`, `1.1.1`, `1.2`, `2`, ...). I task completati sono tracciati nei commit Git tramite `[TAI-ZebraVerde-<TID>]` (in generale `[<SOLUTION_ID>-<PROJECT_ALIAS>-<TID>]`).
- **Vincoli di implementazione:** codice nuovo `.NET` (es. `M5` WebView2 ed eventuali interventi su `ContextBundler`) in **.NET 11** e **C# 15**; script operativi in Python UTF-8 ove applicabile; ogni milestone aggiorna documentazione TurboAI e `Documentation/Changelog.md`.
- **Contenimento token:** ogni task deve essere autosufficiente, denso, sintetico e completabile in una singola sessione con LLM free tier.

---

## M1 — Nuovo Meccanismo `<task tid="...">`, Retrocompatibilità `<next_task>` e Tool di Estrazione/Diagnosi [DETTAGLIATA]

### <task tid="1.0">
**Titolo:** Discovery del tool di estrazione esistente e specifica contratto `<task tid="...">` + diagnostica

**Obiettivo:**
Individuare lo script/tool attuale che estrae `<next_task>` e definire il contratto tecnico completo per il supporto ai tag `<task tid="a.b.c">...</task>`, la retrocompatibilità con `<next_task>` e le regole di diagnostica/autodiagnosi.

**Azioni:**
1. Eseguire inventario file o `rg` mirato in `.turbo-ai` per individuare lo script che legge `Piano-Multi-Task.md` ed estrae `<next_task>`.
2. Acquisire con `ContextBundler` i file rilevanti del tool di estrazione e di `start-session`.
3. Definire e documentare il contratto di parsing/estrazione:
   - Sintassi `<task tid="a.b.c">...</task>` con `tid` composto da segmenti interi positivi separati da `.` (`a.b.c...n`).
   - Precedenza in fase transitoria (`M1` pre-`tai-state.json`): se presente `<next_task>`, vince `<next_task>` con emissione di `WARNING`; se coesistono anche tag `<task tid="...">`, segnalare fase di transizione; se mancano i tag `<task tid="...">` quando `tai-state.json` (M2) sarà attivo, proporre lo switch a stato `plan-updater` con prompt per generare i tag `<task tid="...">`.
   - Opzioni CLI per selezione esplicita `--tid <tid>` e modalità diagnostica `--diagnose` (più autodiagnosi automatica durante l'estrazione se viene rilevata un'anomalia).
   - Regole di diagnostica: `tid` duplicati, formato `tid` non valido, ordinamento crescente violato confrontando le tuple numeriche (es. `1` < `1.1` < `1.1.1` < `1.2` < `2`), tag `<task>` aperti e non chiusi, chiusure orfane, annidamenti/accavallamenti di tag, presenze multiple di `<next_task>`.

**Criteri di accettazione:**
- File sorgenti del tool di estrazione identificati e ispezionati senza assunzioni.
- Specifica tecnica completa pronta per l'implementazione in `1.1` e `1.2`.
</task>

### <task tid="1.1">
**Titolo:** Implementazione estrazione `<task tid="...">`, fallback `<next_task>` e diagnostica CLI/autodiagnosi

**Obiettivo:**
Aggiornare il tool di estrazione del piano per supportare `<task tid="a.b.c">...</task>`, mantenere la retrocompatibilità con `<next_task>` e fornire diagnosi strutturale su CLI e autodiagnosi in fase di estrazione.

**Azioni:**
1. Implementare il parser/estrattore in Python UTF-8 (o adeguare lo script esistente mantenendo compatibilità con `start-session.cmd`) per:
   - Estrarre il blocco corrispondente a `--tid <tid>` se richiesto;
   - Applicare fallback retrocompatibile su `<next_task>` (con `WARNING` esplicito e distinzione tra piano in transizione con `<task tid>` presenti e piano legacy privo di `<task tid>`, suggerendo l'uso dell'apposita `aux-skill` o lo switch a `plan-updater` quando `tai-state.json` è attivo).
2. Implementare la modalità CLI `--diagnose` (invocabile anche da script Python generati dall'LLM) e l'autodiagnosi automatica durante l'estrazione ordinaria quando emergono anomalie:
   - Tag `<task>` non chiusi, chiusure spaiate o accavallamenti;
   - `tid` malformati, duplicati o non strettamente crescenti (confronto tuple numeriche `a.b.c...n`);
   - Presenza di `<next_task>` multipli o malformati.
3. Scrivere test automatici di verifica su piani validi, piani in transizione, piani legacy e piani corrotti (tag non chiusi, accavallati, `tid` fuori ordine, `next_task` multipli).

**Criteri di accettazione:**
- Estrazione corretta sia con `--tid` sia con fallback `<next_task>`.
- Tutti i casi di errore strutturale rilevati con messaggi chiari e exit code coerente.
- Test verdi eseguiti e documentati in `ToLlm.txt`.
### Extra Startup Files
- `.ai-context/ZebraVerde/Specifica-T1.0-estrazione-task-tid.md`
- `.turbo-ai/artifacts/extract-next-task.py`
</task>

### <task tid="1.2">
**Titolo:** Creazione `aux-skill` di conversione piani legacy, verifica dogfooding e aggiornamento documentazione/changelog

**Obiettivo:**
Predisporre la micro-skill ausiliaria per convertire piani legacy `<next_task>` al nuovo formato `<task tid="...">`, validare il tool aggiornato sul piano `ZebraVerde` e aggiornare documentazione e `Documentation/Changelog.md`. La micro-skill di conversione piano dovrà fare riferimento a TDM 1.0 come formato next_task e TDM a partire da 1.1 per il nuovo formato con tag task.

**Azioni:**
1. Creare in `.turbo-ai/aux-skills/` la micro-skill di conversione da `<next_task>` a `<task tid="a.b.c">...</task>` (compatibile con piani esistenti senza rimuovere contenuti operativi).
2. Eseguire `--diagnose` ed estrazione di prova su `.ai-context/Piano-Multi-Task.md` verificando assenza di errori e corretto riconoscimento della fase transitoria (`<next_task>` + `<task tid="...">`).
3. Aggiornare la documentazione interna di TurboAI (`.turbo-ai/docs/`) e `Documentation/Changelog.md` (allineando l'eventuale versione front-matter secondo `SOLUTION_GOVERNANCE.md`).

**Criteri di accettazione:**
- Micro-skill di conversione presente e sintetica (basso impatto token).
- Diagnostica verificata sul piano corrente.
- Documentazione TurboAI e `Documentation/Changelog.md` aggiornati e coerenti.
### Extra Startup Files
- `.ai-context/ZebraVerde/Specifica-T1.0-estrazione-task-tid.md`
- `.turbo-ai/artifacts/extract-next-task.py`
- `.turbo-ai/artifacts/startup-llm-session.py`
</task>

### <task tid="1.3">
**Titolo:** Allineamento TDM (`TurboAI.md`) per `M1` e preparazione passaggio a `M2`

**Obiettivo:**
Adeguare il documento metodologico `TurboAI.md` (TDM) alle novità introdotte in `M1` incrementandone la versione e preparare la transizione verso la rifinitura di `M2`.

**Azioni:**
1. Individuare la posizione canonica di `TurboAI.md` nel repository e aggiornarne le sezioni impattate da `M1` (nuova sintassi `<task tid="a.b.c">...</task>`, retrocompatibilità `<next_task>`, diagnostica/autodiagnosi del tool di estrazione e `aux-skill` di migrazione).
2. Incrementare la versione nel front-matter di `TurboAI.md` (es. da `1.2` a `1.3`) e aggiornare la data `updated` e il riferimento `workflow` nel front-matter del piano se previsto.
3. Preparare il passaggio a `M2` lasciando come prossimo passo la rifinitura dettagliata dei task di `M2`.

**Criteri di accettazione:**
- `TurboAI.md` aggiornato in modo coerente con le specifiche reali implementate in `M1` e versione incrementata.
- Coerenza verificata tra `TurboAI.md`, `Documentation/Changelog.md` e front-matter del piano.
</task>

---

## M2 — Macchina a Stati (`.turbo-ai/tai-state.json`), Canali A/B/C, Scomposizione Skill e Tracciamento `TID` [BOZZA DA RIFINIRE A FINE M1]

### <task tid="2.0">
**Titolo:** Definizione dei task di `M2` (macchina a stati, skill modulari, tracciamento `TID`)

**Obiettivo:**
Sostituire la bozza di `M2` con task `<task tid="2.x">` autosufficienti, ordinati per dipendenza e pronti per l'esecuzione. Nessuna implementazione in questo task.

**Contesto:**
`plan-definer` è un deliverable di `M2` e non esiste ancora: la definizione si fa a mano in Canale B. Il piano è dell'utente: l'LLM non lo legge né lo modifica, consegna i task in un file.

**Azioni:**
1. Leggere `Bozza-M2.md` e la specifica T1.0. Verificare nel codice reale (`startup-llm-session.py` v2.2, `extract-next-task.py` v2.0) il path effettivo di `tai-state.json`: deve essere in`.ai-context/`. Se il layout di `tool-skillsets` e di `switch-skill.cmd` non è noto, chiedere `ls.txt`.
2. Scomporre gli obiettivi della bozza in task `2.1…2.n` (sotto-livelli `a.b.c` ammessi). Ogni task: titolo, obiettivo, azioni, criteri di accettazione, rischio R1-R4, dipendenze, eventuali Extra Startup Files propri (path esatti, niente wildcard).
3. Ordine imposto: primi task = estrazione per `tid` da `tai-state.json` con test in dogfooding del cambio task senza spostare tag; poi riorganizzazione `skills/default` + `skills/<channel>` con `switch-skill.cmd`; poi scomposizione skill; poi tracciamento `tid` e tag nei commit; ultimo = allineamento TDM (`TurboAI.md`) e `Documentation/Changelog.md` con incremento di versione.
4. Ogni task deve bastare da solo a una sessione nuova (nessun accesso al piano), denso, senza capitoli introduttivi. Le skill di `M3`/`M4` restano segnaposto finché non definite.
5. Consegnare `M2-task-definiti.md` (task in sintassi `### <task tid>`, LF) in `.ai-context/ZebraVerde/` via ZIP FromLlm e indicare cosa sostituire nel piano (la sezione bozza di `M2`).

**Criteri di accettazione:**
- Ogni task di `M2` è eseguibile da una sessione nuova con solo governance, info git, `tid` e i propri Extra Startup Files.
- Nessuna dipendenza circolare; ordine dei `tid` coerente con le dipendenze dichiarate.
- Path di `tai-state.json` verificato nel codice e uniforme in tutti i task.
- Presente un task finale di allineamento TDM con incremento di versione.

##### Extra Startup Files
- `.ai-context/ZebraVerde/Bozza-M2.md`
- `.ai-context/ZebraVerde/Specifica-T1.0-estrazione-task-tid.md`
</task>

---

## M3 — Stato Sistema Esperto (`PROJECT_MAP.md`), Osservabilità Watcher e `.turbo-ai/aux-skills/` [BOZZA DA RIFINIRE A FINE M2]

**Obiettivi e specifiche raccolte:**
- **Stato e skill `expert-system.md`:** attivabile a chiusura piano/milestone o on-demand per reverse-engineering del codice reale e allineamento della mappa architetturale.
- **Mappa architetturale scalabile (`PROJECT_MAP.md` / equivalente multi-project):** adattare l'idea di mappa sintetica (`< 150–200` righe, sezioni su identità/vincoli, grafo moduli/dipendenze, flusso dati/lifecycle, stato binario `[IMPLEMENTATO]` vs `[PIANIFICATO - NON ASSUMERE ESISTENTE]`, *known issues*) affinché scali anche su solution `.NET` multi-project e non solo su piccoli progetti web, mantenendo basso il costo in token.
- **Regola di co-evoluzione:** aggiornamento contestuale della mappa nei task che modificano confini/dipendenze/contratti/stato implementativo, senza appesantire `SOLUTION_GOVERNANCE.md` (che resta minimale e specifica solo le peculiarità della solution).
- **Osservabilità watcher `ToLlm` e comando `aux-skill.cmd`:** verifica deterministica nel watcher `ToLlm` dell'esito delle operazioni critiche (es. cambi di stato) e comando `aux-skill.cmd` con menu dinamico sui file `.md` presenti in `.turbo-ai/aux-skills/`, che copia la micro-skill scelta in `Downloads` avvisando l'utente di allegarla in chat (in attesa dell'automazione in `M5`).
- **Aggiornamento continuo & Allineamento TDM:** documentazione TurboAI, `Documentation/Changelog.md` e **task finale dedicato all'allineamento del TDM (`TurboAI.md`) con incremento di versione** (introduzione dello stato `expert-system`, mappa architetturale e catalogo `aux-skills`).

---

## M4 — Stato `bug-hunter-killer` [BOZZA DA RIFINIRE A FINE M3]

**Obiettivi e specifiche raccolte:**
- **Modalità di stato dedicata (non semplice `aux-skill`):** `bug-hunter-killer` è uno stato vero e proprio della macchina a stati in `tai-state.json` con relativa skill `bug-hunter-killer.md` in `skills/default` (più eventuali override per canale).
- **Flusso "piano alternativo a singolo task" senza alterare il piano principale:** consente di gestire con urgenza un bug o una regressione sospendendo il task corrente del piano principale (salvando stato/contesto di rientro in `tai-state.json`), isolando e risolvendo il bug in modo mirato e riprendendo poi il piano esattamente dal `tid` dove era stato interrotto (oppure invocando `plan-updater` se la diagnosi rivela un impatto strutturale sul piano).
- **Aggiornamento continuo & Allineamento TDM:** documentazione TurboAI, `Documentation/Changelog.md` e **task finale dedicato all'allineamento del TDM (`TurboAI.md`) con incremento di versione** (gestione interruzioni d'emergenza tramite stato `bug-hunter-killer`).

---

## M5 — App Windows `.NET 11` + `C# 15` + `WebView2` per Automazione Semi-Agentica [BOZZA DA RIFINIRE A FINE M4]

**Obiettivi e specifiche raccolte:**
- **Stack tecnologico:** applicazione desktop Windows nativa sviluppata in **.NET 11** e **C# 15** con `Microsoft.Web.WebView2` e best practice aggiornate.
- **Automazione del ciclo di scambio file e `aux-skills`:**
  - Canale Read-Only (`context-request` $\rightarrow$ `ContextBundler` $\rightarrow$ `context-out` $\rightarrow$ allegato e invio automatico).
  - Canale Write/Execute (`patch .zip` + script $\rightarrow$ `ToLlm`) con doppio livello configurabile: **1-Click Approval** (default man-in-the-loop) e **Full Autopilot** (con paracadute di commit Git atomici a fine task e rollback/arresto su errore nei check di `ToLlm`).
  - Automazione dell'iniezione delle `aux-skills` (sostituendo la copia manuale in `Downloads` di `aux-skill.cmd`).
- **Rilevamento input umano (`AwaitingUserDecision`):** se a fine streaming l'LLM non emette artefatti previsti dal protocollo, emissione di avviso sonoro e cambio cromatico ad alto contrasto dell'UI finché l'utente non risponde.
- **Profili multi-provider esterni (`providers/*.json`) e graceful degradation:** selettori download, upload deterministico via CDP `DOM.setFileInputFiles` e controlli prompt/streaming esternalizzati in JSON per aggiornamento a caldo senza ricompilazione; fallback immediato e non bloccante al flusso manuale passthrough in caso di timeout/rottura dei selettori DOM.
- **Aggiornamento continuo & Allineamento TDM:** documentazione TurboAI, `Documentation/Changelog.md` e **task finale dedicato all'allineamento del TDM (`TurboAI.md`) con incremento di versione** (evoluzione operativa semi-agentica tramite host desktop `WebView2`).

---

## M6 — Caso di Studio `ContextBundler` (.NET 11 Native AOT / C# 15) [BOZZA A BASSA PRIORITÀ]

**Obiettivi e specifiche raccolte:**
- **Priorità:** milestone a bassa priorità (può essere posposta ulteriormente se emergono milestone più urgenti; nota: qualora milestone precedenti richiedano modifiche funzionali al `ContextBundler`, l'upgrade a `.NET 11` / `C# 15` verrà anticipato prima di tali modifiche).
- **Perimetro:**
  - Upgrade puro da `.NET 10` a **.NET 11 Native AOT single-file** e **C# 15** con benchmark comparativi isolati (script Python riproducibili su dataset piccoli/medi/grandi, modalità testuale e Base64 per target come Copilot).
  - Valutazione ed eventuale refactoring verso pipeline a stadi con ordine deterministico preservato, buffer pooling (`ArrayPool<byte>` / `Span<T>`) e backpressure controllata per singoli SSD consumer.
  - Verifica byte-for-byte / decodifica Base64, tabelle comparative e aggiornamento documentazione / `Documentation/Changelog.md`.
- **Allineamento TDM:** prevedere un task finale di verifica/allineamento di `TurboAI.md` (con incremento versione se vengono introdotte nuove opzioni/vincoli metodologici nel bundling o nel benchmark).