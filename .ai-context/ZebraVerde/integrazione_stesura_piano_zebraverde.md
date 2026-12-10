# Integrazione e Stesura del Piano ZebraVerde (TurboAI)

## 1. Finalità e Metodo
Questo documento registra tutte le specifiche estratte dai documenti di design/brainstorming allegati e tutte le decisioni, correzioni e vincoli emersi nella fase **M0** per la definizione del piano **ZebraVerde** (`.ai-context/Piano-Multi-Task.md`).
- **Principio guida:** non riassumere né omettere dettagli operativi, percorsi, nomi di file, vincoli di token, regole di retrocompatibilità o scelte tecnologiche.
- **Approccio evolutivo:** solo **M1** è dettagliata in task esecutivi; **M2**–**M6** sono definite come bozze complete dei requisiti raccolti e verranno rifinite singolarmente al termine della milestone precedente, validando ogni incremento in dogfooding o su progetti pilota prima di procedere oltre.

## 2. Specifiche Consolidate dalle Fonti Allegate e dalle Decisioni M0

### 2.1 File di Stato, Canali A/B/C e Scomposizione Modulare delle Skill
- **File di stato canonico:** `.turbo-ai/tai-state.json`.
  - Contiene lo stato operativo corrente (es. `plan-executor`, `plan-definer`, `plan-updater`, `expert-system`, `bug-hunter-killer`), il `tid` del task corrente da estrarre ed includere nel bundle iniziale di `start-session`, i dati di sospensione/ripristino per lo stato `bug-hunter-killer` e il selettore di canale/variante (es. `channel: "AB"`, `channel: "B"`, `channel: "AB-Copilot"`).
- **Riduzione del costo in token:** la scomposizione della skill monolitica non serve ad aggiungere testo, ma a **ridurre il costo in token per roundtrip** caricando esclusivamente il kernel comune e la sotto-skill necessaria allo stato attivo.
- **Struttura cartelle skill e override per canale:**
  - Evoluzione dell'attuale `.turbo-ai/docs/tool-skillsets` in una gerarchia `skills/default/` + `skills/<channel>/` (es. `skills/AB/`, `skills/B/`, `skills/AB-Copilot/`).
  - I file presenti in `skills/<channel>/` fungono da **override selettivo** rispetto ai file omonimi in `skills/default/`.
  - Esempio di file in `skills/default/`:
    - `turbo-core.md` (kernel comune: protocollo semi-agentico, catalogo tool, regole base di interazione e co-evoluzione)
    - `plan-executor.md`
    - `plan-definer.md`
    - `plan-updater.md`
    - `expert-system.md`
    - `bug-hunter-killer.md`
  - `switch-skill.cmd` va aggiornato per leggere il campo `channel` (e lo stato attivo) da `.turbo-ai/tai-state.json`, risolvere l'eventuale override da `skills/<channel>/` su `skills/default/` e generare/copiare il file attivo in `.turbo-ai/docs/skill-uso-tools.md`.
- **Scomposizione distribuita su più milestone:** le skill vengono create e introdotte progressivamente lungo le milestone (`M1` `aux-skill` conversione `<next_task>`; `M2` `turbo-core`, `plan-executor`, `plan-definer`, `plan-updater`; `M3` `expert-system`; `M4` `bug-hunter-killer`).

### 2.2 Nuovo Meccanismo `<task tid="...">`, Retrocompatibilità `<next_task>` e Diagnostica
- **Sintassi dei task nel piano:** `<task tid="a.b.c">...</task>`, dove `tid` è una sequenza numerica gerarchica a profondità arbitraria (`1`, `1.1`, `1.1.1`, `1.2`, `2`, `3`, ...).
  - Inserimento dinamico: se durante l'esecuzione di `1.1` emerge la necessità di un nuovo task prima di `1.2`, `plan-updater` inserisce `<task tid="1.1.1">...</task>` senza rinumerare l'intero piano.
  - Cambio task senza attrito: a fine task si aggiorna il `tid` in `.turbo-ai/tai-state.json` senza dover modificare il file del piano per spostare marcatori.
- **Densità e autonomia dei task:** `plan-definer` e `plan-updater` devono scrivere task autosufficienti, densi e sintetici, evitando capitoli introduttivi o sovrastrutture inutili che aumentano il consumo di token. In fase di esecuzione il tool estrae solo il task corrente; in fase di `plan-definer` o `plan-updater` l'LLM accede al piano (in toto o in parte secondo convenienza).
- **Retrocompatibilità e transizione da `<next_task>`:**
  - Fino all'attivazione di `tai-state.json` (inizio `M2`), `<next_task>` resta il meccanismo attivo.
  - In presenza di `<next_task>`, `<task>` legacy continua a funzionare ma il tool emette un `WARNING`.
  - Se coesistono `<next_task>` e `<task tid="...">`, il tool segnala che il piano è in fase di transizione (o che `M2` non è ancora attivo).
  - Se `M2` (`tai-state.json`) è già attivo ma nel piano mancano i tag `<task tid="...">`, il tool propone lo switch allo stato `plan-updater` con prompt dedicato per generare i tag `<task tid="...">`.
  - Una `aux-skill` dedicata guida la conversione dei piani legacy al nuovo formato.
- **Diagnostica CLI e autodiagnosi:**
  - Il tool di estrazione espone opzioni su riga di comando (es. `--diagnose`, `--tid <tid>`) invocabili anche dagli script Python generati dall'LLM, ed esegue **autodiagnosi automatica** durante l'estrazione del task corrente quando rileva un'anomalia.
  - Controlli richiesti: tag `<task>` aperti e non chiusi, chiusure orfane, accavallamenti/annidamenti non validi, `tid` malformati, `tid` duplicati, violazioni dell'ordinamento crescente delle tuple numeriche (`a.b.c...n`), presenza di `<next_task>` multipli.
- **Tracciamento completamento su Git:** i task completati sono verificabili nella storia Git tramite il prefisso `[<SOLUTION_ID>-<PROJECT_ALIAS>-<TID>]` nei messaggi di commit (es. `[TAI-ZebraVerde-1.1]`, dove `TAI` identifica la solution TurboAI e `ZebraVerde` è l'alias del progetto corrente, che cambia al progetto successivo).

### 2.3 Governance, `SOLUTION_GOVERNANCE.md`, `Readme.md` e `PROJECT_MAP.md`
- **`SOLUTION_GOVERNANCE.md`:** deve restare estremamente snello ed essenziale, contenendo solo le peculiarità specifiche della solution/progetto in lavorazione; non deve contenere dati da aggiornare ad ogni task.
- **`Readme.md` della solution:** funge da semplice proxy sintetico verso gli altri documenti della solution e l'URL del repository remoto; non viene letto/aggiornato ordinariamente nei task.
- **Distinzione tra progetto in corso e template per nuove solution:** non mescolare convenzioni specifiche di altre solution (es. `master` vs `main`) con quelle di `TurboAI`.
- **Sistema Esperto (`PROJECT_MAP.md` / mappa architetturale scalabile):**
  - Mappa tecnica sintetica (`< 150–200` righe, 5 sezioni: Identità e Vincoli Globali; Grafo Dipendenze e Mappa Moduli; Flusso Dati e Lifecycle; Stato Funzionalità `[IMPLEMENTATO]` vs `[PIANIFICATO - NON ASSUMERE ESISTENTE]`; Limiti/Debito Tecnico/Known Issues) con regola di co-evoluzione e audit anti-allucinazione in stato `expert-system`.
  - **Requisito di scalabilità:** deve essere progettata per adattarsi anche a solution `.NET` multi-project (evitando esplosione di dettaglio a livello di singolo file quando la solution ha molti progetti) e non solo a piccoli progetti `html+js+css`.

### 2.4 Osservabilità Watcher `ToLlm` e `.turbo-ai/aux-skills/`
- **Osservabilità watcher `ToLlm`:** evidenzia in modo deterministico l'esito delle operazioni critiche (es. transizioni di stato in `tai-state.json`).
- **Cartella `.turbo-ai/aux-skills/` e comando `aux-skill.cmd`:**
  - Sostituisce la denominazione `recovery-skills`.
  - `aux-skill.cmd` genera dinamicamente un menu dai file `.md` presenti in `.turbo-ai/aux-skills/` (es. riallineamento sintassi tool, cambio stato, conversione `<next_task>`), copia la micro-skill selezionata in `Downloads` e invita l'utente ad allegarla in chat. In `M5` questo passaggio viene automatizzato tramite la shell `WebView2`.

### 2.5 Stato `bug-hunter-killer` (`M4`)
- Non è una semplice micro-skill ausiliaria ma uno **stato operativo** della macchina a stati (`tai-state.json` + `bug-hunter-killer.md`).
- Permette di gestire con urgenza un bug sospendendo temporaneamente il piano principale (preservando `tid` e stato corrente), operando come su un piano alternativo a singolo task di diagnosi/fix/verifica e rientrando poi esattamente al punto lasciato nel piano principale (oppure attivando `plan-updater` se emerge impatto strutturale sul piano).

### 2.6 Automazione Desktop `WebView2` (`M5`) e Caso di Studio `ContextBundler` (`M6`)
- **M5 — App Windows `.NET 11` + `C# 15` + `WebView2`:**
  - Automazione canale Read-Only (`context-request` $\rightarrow$ `ContextBundler` $\rightarrow$ `context-out` $\rightarrow$ upload e invio).
  - Automazione canale Write/Execute (`patch .zip` + script $\rightarrow$ `ToLlm`) con **1-Click Approval** (default) e **Full Autopilot** (con commit Git granulari a fine task come rete di sicurezza).
  - Automazione dell'invio delle `aux-skills`.
  - Stato `AwaitingUserDecision` a fine streaming senza artefatti (avviso sonoro + cambio cromatico ad alto contrasto dell'UI).
  - Profili multi-provider esterni `providers/*.json` (download, upload via CDP `DOM.setFileInputFiles`, prompt/streaming) e *graceful degradation* immediata al flusso manuale passthrough in caso di timeout/rottura selettori DOM.
- **M6 — Evoluzione `ContextBundler` (Bassa Priorità):**
  - Upgrade da `.NET 10` a **.NET 11 Native AOT single-file** e **C# 15** con benchmark isolati (testuale + Base64 per Copilot) prima di eventuali ottimizzazioni architetturali (pipeline a stadi con ordine preservato, buffer pooling, backpressure compatibile con SSD consumer).
  - Se milestone precedenti richiedono modifiche funzionali al `ContextBundler`, l'upgrade a `.NET 11` / `C# 15` viene eseguito preliminarmente.

## 3. Risoluzione delle Lacune M0 (Riepilogo Decisioni)
1. **File di stato:** `.turbo-ai/tai-state.json`.
2. **Tag chiusura task:** `<task tid="a.b.c">...</task>`; avanzamento tracciato aggiornando `tid` in `tai-state.json` e verificabile nei commit Git `[<SOLUTION_ID>-<PROJECT_ALIAS>-<TID>]`.
3. **Ordinamento `tid`:** gerarchico numerico `a.b.c...n` (`1` < `1.1` < `1.1.1` < `1.2` < `2`), verificato dalla diagnostica del tool di estrazione.
4. **Accesso al piano:** il tool estrae solo il `tid` corrente in esecuzione; `plan-definer` e `plan-updater` accedono al piano completo o parziale secondo necessità.
5. **Toolchain `.NET 11` / `C# 15`:** già disponibile nell'ambiente di sviluppo; non servono task preliminari di verifica installazione.
6. **Branch Git:** dipendenti dalle convenzioni della singola solution (nessuna commistione con convenzioni di altri repository).
7. **Priorità `ContextBundler`:** collocato in `M6` a bassa priorità (salvo anticipo dell'upgrade `.NET 11` se altre milestone richiedono modifiche al tool).