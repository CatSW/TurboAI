### 2.7 — Skill `plan-definer` e `plan-updater` (con base comune condivisa e handoff strutturato)
<task tid="2.7">
**Titolo:** Skill dei ruoli `plan-definer` e `plan-updater`, base comune condivisa via `<include>` e protocollo handoff `for-plan-updater.md`

**Obiettivo:**
Definire e implementare le skill dei ruoli `plan-definer` e `plan-updater` (le uniche che ricevono il piano attivo nel bundle di startup, come previsto da `2.4`), estraendo una base comune condivisa tramite `<include>` per eliminare duplicazioni tra ruoli e canali, e formalizzando il flusso di handoff da `plan-executor` a `plan-updater` (e relativo ripristino via `role-recover`). Le skill di `M3`/`M4` restano segnaposto.

**Rischio:** R2 · **Dipendenze:** 2.5, 2.6.1

**Gate di Revisione Critica Obbligatoria (Prima di Generare Codice/Skill):**
- **NON applicare ciecamente questa specifica.** Agisci da revisore tecnico critico e verifica se l'architettura proposta migliora realmente l'*AS-IS* (`TurboAI.md` §7/§11 e `skill-uso-tools.md`).
- **Verifica puntuale richiesta:**
  1. Controlla che la meccanica `<include path="default/plan-common.md" />` implementata in `2.4` supporti correttamente l'inclusione di file in `skills/default/` senza conflitti con il resolver e senza regressioni sui token o sul frontmatter.
  2. Valuta se il flusso di handoff `.ai-context/temp/for-plan-updater.md` + `role-recover` presenta edge case (es. crash a metà aggiornamento, file temporaneo rimasto sporco, conflitti con `2.9`).
  3. Verifica eventuali contraddizioni residue con `.turbo-ai/aux-skills/plan-legacy-to-task.md`, `extract-next-task.py` o `startup-llm-session.py`.
- **Regola di stop:** Se rilevi scelte subottimali, punti deboli, ambiguità o rischi di regressione, **fermati prima della consegna**, esponi chiaramente le tue obiezioni/proposte alternative e fai domande mirate all'utente per un eventuale giro di affinamento. Procedi con la generazione solo se tutto risulta solido o dopo l'accordo con l'utente.

**Azioni:**
1. **Estrazione Base Comune (`.turbo-ai/skills/default/plan-common.md` — proposta da convalidare):**
   - Creare un file condiviso in `.turbo-ai/skills/default/plan-common.md` (incluso tramite `<include path="default/plan-common.md" />` sia da `plan-definer.md` sia da `plan-updater.md`, così da evitare copia-incolla e disallineamenti tra ruoli e canali).
   - Contenuto del modulo comune (inglese denso, zero prosa esplicativa):
     - **Eccezione esplicita di accesso al piano:** dichiarare che, a differenza di `plan-executor`, questi ruoli hanno il piano attivo incluso nel bundle di startup; ricordare che `SOLUTION_GOVERNANCE.md` resta minimale e contiene solo le peculiarità della solution.
     - **Struttura del Piano e Sintassi Task:** milestone `## M<n> — <Titolo>`; ogni task preceduto su riga propria da heading Markdown `### <Titolo sintetico>` e racchiuso a capo tra `<task tid="a.b.c">` e `</task>`, ciascun tag su riga propria e fuori da blocchi fenced (altrimenti `extract-next-task.py` fallisce: E01/E10). `tid` composti da interi separati da `.`, senza zeri iniziali (es. `1.0`, `1.1`, `1.1.1`, `2`), in ordine strettamente crescente; sotto-livelli ammessi per inserimenti intermedi.
     - **Principi di Granularità e Token Efficiency (recuperati e raffinati da TDM §7/§11):**
       - *Closed-Book Execution:* ogni task deve essere completamente autocontenuto ed eseguibile in una sessione pulita leggendo solo `info_next_task.md`, `SOLUTION_GOVERNANCE.md` e i file allegati, senza conoscere il resto del piano.
       - *Single-Session Free-Tier Sizing:* dimensione atomica completabile in una singola sessione su LLM free tier, consentendo all'utente di ruotare modello tra un task e l'altro senza esaurire la finestra/quota a metà lavoro.
       - *Zero sovrastrutture:* evitare capitoli introduttivi prolissi; testo denso, sintetico, ad alta resa informativa e basso consumo token.
       - *Propagazione esplicita:* ogni decisione, path o chiave fissata in un task va scritta per esteso nei task successivi impattati (no *leakage* implicito tra task); in discovery prevedere `PROPAGATE TO <tid>: <valore>`.
     - **Anatomia Standard del Task:**
       - `Titolo` e `Obiettivo` (chiaro, verificabile).
       - `Rischio` (`R1`–`R4`) e `Dipendenze` (esplicite, acicliche).
       - `Target Paths` / `Azioni` (path esatti relativi a `TurboAiWorkingRoot`, azioni puntuali di creazione/modifica/test; nessun path inventato: se il layout è ignoto, prevedere discovery `list-files.cmd` -> `ls.txt` -> `context-request`).
       - `Criteri di accettazione` (condizioni oggettive di chiusura + eventuali `PROPAGATE TO`).
       - `Fuori scope` e `Rollback` (quando rilevante).
       - `Extra Startup Files` (path esatti dei file propedeutici già noti a stesura piano; l'LLM può comunque emettere `context-request` a runtime per file aggiuntivi).
     - **Vincoli trasversali di progetto nei piani:** prevedere aggiornamento continuo della documentazione e del changelog della solution secondo governance, oltre all'eventuale task finale di allineamento metodologico/architetturale quando previsto dal piano.
     - **Validazione obbligatoria:** prima di chiudere qualsiasi generazione o modifica del piano, verificare con `extract-next-task.py <piano> --diagnose` (0 errori) e `--list`.

2. **Skill `plan-definer` (`.turbo-ai/skills/default/plan-definer.md`):**
   - Include `<include path="default/plan-common.md" />`.
   - **Pre-check piano precedente:** se esiste già un piano concluso, indicare all'utente di spostarlo in `.ai-context/PianiCompletati/` prima di attivare il nuovo.
   - **Protocollo di definizione (TDM §7.2):**
     1. Raccolta requisiti tecnico-funzionali dall'utente (e ispezione codebase via `ls.txt` / `context-request` se su progetto esistente).
     2. Analisi delle lacune e questionario sintetico di chiarimento prima di scrivere il piano.
     3. Stesura del piano: dettagliare solo la milestone attiva (`M1`) in task atomici pronti all'esecuzione e mantenere le milestone successive (`M2`..`Mn`) in bozza sintetica da rifinire al passaggio di milestone (mitigando over-engineering e consumo token).
   - **Consegna & Chiusura:** consegnare il file piano tramite ZIP `FromLlm` in `.ai-context/<alias>/` (o path configurato in governance); eseguire `--diagnose` e `--list`; indicare all'utente i comandi esatti per impostare `tai-state.json` (`role: "plan-executor"`, `tid: "<primo_tid>"`, `role-recover: ""`) e aggiornare `Active Plan` in `SOLUTION_GOVERNANCE.md`.

3. **Skill `plan-updater` (`.turbo-ai/skills/default/plan-updater.md`):**
   - Include `<include path="default/plan-common.md" />`.
   - **Protocollo di attivazione e lettura input (`for-plan-updater.md`):**
     - All'avvio della sessione, controllare per prima cosa se esiste `.ai-context/temp/for-plan-updater.md` (lasciato da `plan-executor` prima di commutare stato).
     - Se presente, leggerlo come specifica prioritaria dell'intervento richiesto; se assente (e non c'è una diagnostica esplicita di piano corrotto/legacy), chiedere all'utente cosa modificare.
     - Una volta applicato e verificato l'aggiornamento, **eliminare `.ai-context/temp/for-plan-updater.md`** (via script nel ZIP di consegna) per non lasciare stato residuo sporco.
   - **Casi d'uso gestiti:**
     - *Inserimento/correzione task in corso d'opera:* aggiungere sotto-task (es. `2.6.2` o `1.1.1`) o aggiornare task futuri senza **mai rinumerare `tid` di task già completati**; eseguire *Blast-Radius Check* sui task successivi per propagare eventuali impatti e annotare eventuali problemi noti già coperti da task futuri affinché `plan-executor` non apra task duplicati.
     - *Conversione piani legacy (`<next_task>` -> `<task tid>`):* integrare o richiamare in modo deterministico le regole di `.turbo-ai/aux-skills/plan-legacy-to-task.md` (conversione ai tag `<task tid>`, impostazione in `tai-state.json` del `tid` corrispondente al task che era racchiuso in `<next_task>`, rimozione definitiva di `<next_task>`). Dichiarare nell'ESITO se `plan-legacy-to-task.md` resta utile come aux-skill manuale standalone o se va allineata.
     - *Riparazione anomalie strutturali:* risolvere errori segnalati da `TAI-DIAGNOSTICS` (`tid` duplicati/fuori ordine, tag non chiusi).
   - **Chiusura & Ripristino Ruolo (`role-recover`):**
     - Eseguire `extract-next-task.py <piano> --diagnose` (0 errori) e `--list`.
     - Salvo diversa istruzione esplicita dell'utente (es. aggiungere altre milestone o proseguire il brainstorming), ripristinare in `tai-state.json` il ruolo salvato in `role-recover` (default `plan-executor`), svuotare `role-recover` (`""`) e impostare `tid` al prossimo `tid` valido successivo a quello corrente (preservando `channel` e `solution-id`).
     - Se il piano risulta interamente completato (nessun `tid` successivo), impostare `tid: "end"` e `role: "prepare-expert-system"` (con `role-recover: ""`).

4. **Allineamento sentinella di uscita in `plan-executor.md` (`.turbo-ai/skills/default/plan-executor.md`):**
   - Verificare e integrare in `plan-executor.md` la regola di deviazione: se durante l'implementazione o i test emerge un bug, una lacuna o un requisito mancante non previsto nel task corrente:
     1. Controllare prima (tramite `rg` o lettura mirata del piano) che il problema non sia già coperto da un altro task pianificato; se è già coperto, segnalarlo senza creare duplicati.
     2. Se il problema è nuovo e impatta il piano, scrivere `.ai-context/temp/for-plan-updater.md` (con `tid` corrente, descrizione sintetica del problema, evidenze/file coinvolti e modifica suggerita al piano) e guidare l'aggiornamento di `.ai-context/tai-state.json` impostando `role: "plan-updater"` e `role-recover: "plan-executor"` (mantenendo invariato il `tid` corrente e gli altri campi).

5. **Test di verifica:**
   - Verificare che `startup-llm-session.py` risolva e materializzi correttamente `plan-definer` e `plan-updater` espandendo `<include path="default/plan-common.md" />` senza errori `S02`/`S03`.
   - Testare con fixture minima un piano generato secondo `plan-common.md` (`###` + `<task tid="...">`) tramite `extract-next-task.py --diagnose` (exit 0) e `--list`.
   - Misurare e riportare nell'ESITO i byte di `plan-common.md`, `plan-definer.md`, `plan-updater.md` e il confronto rispetto alla skill monolitica originale.

**Criteri di accettazione:**
- Gate di revisione critica eseguito con l'utente prima della consegna definitiva.
- `plan-definer` e `plan-updater` si caricano per i rispettivi ruoli con espansione `<include>` funzionante e senza `S02`/`S03`.
- Handoff `for-plan-updater.md` + `role-recover` coerente tra `plan-executor.md` e `plan-updater.md`, senza alterare gli altri campi di `tai-state.json`.
- Fixture di piano validata con 0 errori da `extract-next-task.py --diagnose`.
- Riduzione netta dei token/byte rispetto alla skill monolitica documentata nell'ESITO.

**Fuori scope:** automazione CLI di `advance` / `enter-role` / `restore` in `tai-state.py` (restano di `2.9`), contenuto definitivo delle skill di `M3`/`M4` (`prepare-expert-system`, `expert-system`, `bug-hunter-killer`), aggiornamento di `TurboAI.md` (resta di `2.10`). **Rollback:** revert del commit.

##### Extra Startup Files
- `.turbo-ai/skills/default/plan-executor.md`
- `.turbo-ai/aux-skills/plan-legacy-to-task.md`
- `.turbo-ai/artifacts/startup-llm-session.py`
- `.turbo-ai/artifacts/resolve-skills.py`
- `.turbo-ai/artifacts/extract-next-task.py`
- `.ai-context/ZebraVerde/Specifica-T1.0-estrazione-task-tid.md`
</task>