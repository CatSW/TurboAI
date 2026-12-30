---
title: Piano Multi-Task — TurboAI: ZebraVerde 
solution: TurboAI
solution_id: TAI
release_target: TurboAI 1.5.3
workflow: TDM 1.5.2
project_alias: ZebraVerde
status: IN_PROGRESS
updated: 2026-12-30
---

# Piano Multi-Task — TurboAI: ZebraVerde 

## Regole Generali del Piano
- **Approccio incrementale:** solo le milestone già dettagliate hanno task atomici; le altre restano in bozza e hanno un task `M.0` che le definisce: l'executor lo esegue al termine della milestone precedente e consegna un handoff a plan-updater, che inserisce i task `M.1...M.n`.
- **Allineamento continuo del TDM (`TurboAI.md`):** ogni milestone prevede esplicitamente un task finale dedicato ad adeguare il documento metodologico `TurboAI.md` (TDM, attualmente alla v1.4, con incremento di versione es. `1.5`, ..., `2.0`) e il relativo riferimento nel front-matter del piano quando la milestone introduce evoluzioni metodologiche o operative.
- **Formato task & tracciamento:** i task usano `<task tid="a.b.c">...</task>` con `tid` numerici gerarchici ordinati (secondo livello = sequenza della milestone, `M.0` = definizione della milestone, terzo livello riservato agli inserimenti: un task mancante fra `3.1` e `3.2` si chiama `3.1.1`). I task completati sono tracciati nei commit Git tramite `[TAI-ZebraVerde-<TID>]` (in generale `[<SOLUTION_ID>-<PROJECT_ALIAS>-<TID>]`).
- **Vincoli di implementazione:** codice nuovo `.NET` (es. `M5` WebView2 ed eventuali interventi su `ContextBundler`) in **.NET 11** e **C# 15**; script operativi in Python UTF-8 ove applicabile; ogni milestone aggiorna documentazione TurboAI e `Documentation/Changelog.md`.
- **Contenimento token:** ogni task deve essere autosufficiente, denso, sintetico e completabile in una singola sessione con LLM free tier.

---

## M1 — Nuovo Meccanismo `<task tid="...">`, Retrocompatibilità `<next_task>` e Tool di Estrazione/Diagnosi [DETTAGLIATA]

<task tid="1.0">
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

<task tid="1.1">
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
#### Extra Startup Files
- `.ai-context/ZebraVerde/Specifica-T1.0-estrazione-task-tid.md`
- `.turbo-ai/artifacts/extract-next-task.py`
</task>

<task tid="1.2">
**Titolo:** Creazione `aux-skill` di conversione piani legacy, verifica dogfooding e aggiornamento documentazione/changelog

**Obiettivo:**
Predisporre la micro-skill ausiliaria per convertire piani legacy `<next_task>` al nuovo formato `<task tid="...">`, validare il tool aggiornato sul piano `ZebraVerde` e aggiornare documentazione e `Documentation/Changelog.md`. La micro-skill di conversione piano dovrà fare riferimento a TDM 1.2 come formato next_task e TDM a partire da 1.3 per il nuovo formato con tag task.

**Azioni:**
1. Creare in `.turbo-ai/aux-skills/` la micro-skill di conversione da `<next_task>` a `<task tid="a.b.c">...</task>` (compatibile con piani esistenti senza rimuovere contenuti operativi).
2. Eseguire `--diagnose` ed estrazione di prova su `.ai-context/Piano-Multi-Task.md` verificando assenza di errori e corretto riconoscimento della fase transitoria (`<next_task>` + `<task tid="...">`).
3. Aggiornare la documentazione interna di TurboAI (`.turbo-ai/docs/`) e `Documentation/Changelog.md` (allineando l'eventuale versione front-matter secondo `SOLUTION_GOVERNANCE.md`).

**Criteri di accettazione:**
- Micro-skill di conversione presente e sintetica (basso impatto token).
- Diagnostica verificata sul piano corrente.
- Documentazione TurboAI e `Documentation/Changelog.md` aggiornati e coerenti.
#### Extra Startup Files
- `.ai-context/ZebraVerde/Specifica-T1.0-estrazione-task-tid.md`
- `.turbo-ai/artifacts/extract-next-task.py`
- `.turbo-ai/artifacts/startup-llm-session.py`
</task>

<task tid="1.3">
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

## M2 — Macchina a stati (`.ai-context/tai-state.json`), skill modulari per canale e ruolo, tracciamento `tid`

### 2.0 — Definizione dei task di `M2`
<task tid="2.0">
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

### 2.1 — Stato come sorgente del task: schema v1 e `tai-state.py` base
<task tid="2.1">
**Titolo:** Stato `tai-state.json` come sorgente del task: schema v1 e tool `tai-state.py` (show/validate/set)

**Obiettivo:**
Fissare lo schema di `.ai-context/tai-state.json` e dotarlo di un unico tool di lettura/scrittura. L'estrazione per `tid` è già in produzione (`extract-next-task.py` v2.0 legge `tid` da `--state`; `startup-llm-session.py` v2.2 passa `.ai-context/tai-state.json`): si consolida, non si riscrive.

**Rischio:** R2 · **Dipendenze:** nessuna

**Azioni:**
1. Schema v1 (chiavi e ordine fissi, UTF-8 senza BOM, LF): `{"channel": "B", "role": "plan-executor", "tid": "2.2", "role-recover": "", "solution-id": "TAI"}`. `channel`: stringa non vuota (validazione sulle cartelle `skills/` solo da 2.3). `role` ∈ plan-executor, plan-definer, plan-updater, prepare-expert-system, expert-system, bug-hunter-killer. `tid`: grammatica `TID_RE` dell'estrattore, oppure `end`, oppure vuoto. `role-recover`: vuoto o un role valido. `solution-id`: prefisso dei tag di commit, alfanumerico, vuoto ammesso, statico (nessun task lo modifica); sta qui e non in governance, che deve restare stabile. Chiavi sconosciute preservate; l'estrattore continua a leggere solo `tid`.
2. Nuovo `.turbo-ai/artifacts/tai-state.py` (CLI + funzioni importabili; riusa `TID_RE` e `tid_key` dell'estrattore): `show`, `validate`, `set [--channel] [--role] [--tid] [--role-recover] [--solution-id]`. Path di default ricavato dalla posizione dello script (root = antenato con `.turbo-ai` e `.ai-context`), `--state` per override. Scrittura atomica (temp + replace). Exit 0 ok, 1 uso scorretto, 2 validazione fallita (`[TAI-DIAG] ERROR S01 …` su stderr).
3. `startup-llm-session.py`: dopo la lettura dello stato registrare (anche in `ToLlm.txt`) `tai-state: channel=… role=… tid=…`, oppure il motivo per cui manca o è invalido; errori di schema nel blocco TAI-DIAGNOSTICS esistente con codice `S01`. Nessuna modifica a manifest e selezione del task.
4. `.ai-context/tai-state.json` (oggi untracked): portarlo allo schema v1 con `channel` "B", `role` "plan-executor", `tid` "2.2", `solution-id` "TAI". Il file va versionato: verificare con `git check-ignore -v .ai-context/tai-state.json` (output vuoto) e togliere eventuali regole di ignore.
5. Test unitari con la stessa convenzione dei test dell'estrattore (individuarne la cartella con `rg -l "analyze" ToolsTests`; non creare un layout nuovo): valori validi e invalidi, chiavi sconosciute preservate, BOM e CRLF in lettura, scrittura atomica che cambia solo la chiave richiesta.
6. A chiusura: chiedere all'utente di convertire il piano ai tag `<task tid>` rimuovendo `<next_task>` (operazione sua, con `.turbo-ai/aux-skills/plan-legacy-to-task.md`) prima di avviare 2.2. Finché `<next_task>` esiste vince lui e lo stato è ignorato (W04).

**Criteri di accettazione:**
- Un solo path per lo stato (`.ai-context/tai-state.json`) in tool, startup e test; nessuna occorrenza di `.turbo-ai/tai-state.json` nel codice (`rg`).
- `set --tid X` modifica solo `tid`; le altre chiavi restano identiche, comprese quelle sconosciute.
- Stesso piano e stesso stato: `info_next_task.md` identico a prima (TID e corpo).
- `tai-state.json` versionato e valido (`validate` exit 0).

##### Extra Startup Files
- `.ai-context/tai-state.json`
- `.turbo-ai/artifacts/startup-llm-session.py`
- `.turbo-ai/artifacts/extract-next-task.py`
</task>

### 2.2 — Dogfooding del cambio task via stato
<task tid="2.2">
**Titolo:** Dogfooding del cambio task via `tai-state.json`, senza spostare tag

**Obiettivo:**
Provare in uso reale che il `tid` dello stato decide il task e che ogni anomalia è visibile, prima di costruirci sopra le skill di M2. Precondizione a cura dell'utente (il piano è suo): piano convertito ai tag `<task tid>`, `<next_task>` rimosso. La prova che è soddisfatta è la sessione stessa: `info_next_task.md` mostra `TID: 2.2` senza W01/W04.

**Rischio:** R2 · **Dipendenze:** 2.1

**Azioni:**
1. Leggere `info_next_task.md`: `TID: 2.2` e nessuna diagnostica. Se compare W01 o W04 fermarsi e chiedere la conversione del piano; non aggirarla.
2. Consegnare un solo script di verifica (ZIP FromLlm) che lavora su COPIE di piano e stato in `.turbo-ai/temp/` (mai sui file veri) ed esegue `extract-next-task.py` v2.0 nei casi: (a) tid valido → `TID: x`, exit 0; (b) tid cambiato nella copia → altro task; (c) tid inesistente → E08, exit 2; (d) stato assente → E09; (e) JSON invalido → E11; (f) `<next_task>` reintrodotto nella copia → W04 e vince `<next_task>`; (g) chiavi `channel`, `role`, `role-recover` presenti → ignorate; (h) `--list` e `--next-after` coerenti con l'ordine del piano. Esito per caso in `ToLlm.txt`.
3. Prova end-to-end reale, a cura dell'utente: `tai-state.py set --tid 2.3`, rilancio dell'avvio sessione → `info_next_task.md` con `TID: 2.3`; sha256 di `Piano-Multi-Task.md` identico prima e dopo.
4. Bug nel perimetro (estrattore, startup, `tai-state.py`): correggerli qui. Fuori perimetro: annotarli nell'ESITO.
5. Lo stato resta a `tid` "2.3": è la chiusura del task.

**Criteri di accettazione:**
- Casi (a)-(h) PASS con i codici attesi.
- Piano invariato (sha256) e nessun tag spostato per cambiare task.
- Sessione successiva avviata direttamente su `TID: 2.3`.

##### Extra Startup Files
- `.turbo-ai/artifacts/tai-state.py`
- `.turbo-ai/artifacts/extract-next-task.py`
</task>

### 2.3 — Layout `skills/default` + `skills/<channel>`, resolver e `switch-skill` su stato
<task tid="2.3">
**Titolo:** Layout `.turbo-ai/skills/default` + `.turbo-ai/skills/<channel>`, resolver e `switch-skill` che scrive il canale nello stato

**Obiettivo:**
Sostituire `.turbo-ai/docs/tool-skillsets/` e la copia `.turbo-ai/docs/skill-uso-tools.md` con `skills/default` e `skills/<channel>` (override selettivo per file). `switch-skill` scrive `channel` in `.ai-context/tai-state.json`. L'avvio sessione non cambia finché non arriva 2.4: resta una copia compatibile.

**Rischio:** R3 · **Dipendenze:** 2.1

**Azioni:**
1. Inventario riferimenti: chiedere all'utente l'output di `rg -n "skill-uso-tools|tool-skillsets|switch-skill" --glob '!old.*' | Set-Clipboard -PassThru` e usarlo come elenco completo dei file da adeguare (non assumere che siano solo quelli degli Extra).
2. Migrazione con `git mv` (storia preservata), via script FromLlm: `.turbo-ai/docs/tool-skillsets/skill-tools-use-channels-a-b_en.md` → `.turbo-ai/skills/AB/turbo-core.md`; `…-b_en.md` → `.turbo-ai/skills/B/turbo-core.md`; `…-c_en.md` → `.turbo-ai/skills/C/turbo-core.md`; `.turbo-ai/docs/tool-skillsets/gemini-micro-skill-markdown-encapsulation.md` → `.turbo-ai/aux-skills/gemini-micro-skill-markdown-encapsulation.md` (decisione dell'utente: non è una skill di canale). Contenuto invariato salvo `title`, `version`, `updated` nel frontmatter. Rimuovere `.turbo-ai/docs/tool-skillsets/` se vuota.
3. `.turbo-ai/skills/default/`: creare gli stub dei ruoli di M3/M4 (`expert-system.md`, `prepare-expert-system.md`, `bug-hunter-killer.md`): frontmatter + poche righe in inglese (ruolo non ancora implementato, informare l'utente, non improvvisare, proporre il ritorno a `role-recover` o a plan-executor). Il contenuto vero arriva con M3/M4.
4. Nuovo `.turbo-ai/artifacts/resolve-skills.py` (CLI + importabile): regola `skills/<channel>/<name>.md`, altrimenti `skills/default/<name>.md`; `--channel C --name N` stampa il path risolto, errore esplicito se non risolve; `--list-channels` = sottocartelle di `skills/` escluso `default`.
5. `switch-skill.py` v2.0: menu dai canali di `--list-channels`; la scelta scrive `channel` con `tai-state.py set` (stato creato se assente con `role` "plan-executor", `tid` e `solution-id` vuoti). Compatibilità transitoria: copia di `skills/<channel>/turbo-core.md` in `.turbo-ai/docs/skill-uso-tools.md` (rimossa in 2.4). `switch-skill.cmd` resta wrapper (CRLF).
6. Test: risoluzione (override, fallback, errore), `--list-channels`, e la scelta del canale separata dal menu (`apply_channel()`) per renderla testabile.

**Fuori scope:** manifest e avvio sessione, `aaa-startup-llm-session.cmd`, contenuto delle skill. **Rollback:** revert del commit (i `git mv` tornano indietro).

**Criteri di accettazione:**
- Tre canali selezionabili (AB, B, C); la scelta scrive `channel` preservando le altre chiavi.
- Avvio sessione invariato: stesso manifest, skill = `turbo-core` del canale scelto.
- Nessun riferimento a `tool-skillsets` nel codice (`rg`); micro-skill Gemini in `aux-skills`.

##### Extra Startup Files
- `.turbo-ai/artifacts/switch-skill.py`
- `.turbo-ai/switch-skill.cmd`
- `.turbo-ai/artifacts/tai-state.py`
</task>

### 2.4 — Avvio per canale e ruolo: `<include>` e skill materializzate
<task tid="2.4">
**Titolo:** Avvio per canale e ruolo: skill risolte, direttiva `<include>`, skill materializzate nel bundle

**Obiettivo:**
`startup-llm-session.py` carica `turbo-core` + la skill del ruolo indicati dallo stato, materializzandole dal sorgente a ogni avvio. Così sparisce la copia `docs/skill-uso-tools.md`, che può restare indietro rispetto alla variante sorgente (oggi la copia caricata è v2.1.4 del 21/08, la variante B è stata modificata il 24/08).

**Rischio:** R3 · **Dipendenze:** 2.3

**Azioni:**
1. Dallo stato: `channel` (obbligatorio) e `role` (se vuoto `plan-executor`). Stato assente o `channel` non valido: errore leggibile; `aaa-startup-llm-session.cmd` (oggi controlla `docs\skill-uso-tools.md`) richiama `switch-skill.cmd` quando stato o `channel` mancano. Una solution cliente senza `tai-state.json` e con piano legacy deve ripartire dopo `switch-skill`.
2. Risoluzione con `resolve-skills.py`: core = `turbo-core`, ruolo = `<role>`. Ruolo non risolvibile → WARNING `S02` nel blocco TAI-DIAGNOSTICS e si carica solo il core (atteso per `plan-executor` fino a 2.5).
3. Direttiva `<include path="X/nome.md" />` su riga propria: path relativo a `.turbo-ai/skills/`, file esatto, nessun fallback. In avvio la riga è sostituita dal contenuto del file incluso privo di frontmatter; profondità massima 5; ciclo o file mancante → errore `S03` con riga e path. Il file di primo livello resta verbatim.
4. Output: `.ai-context/info_start_session/info_skill_<name>.md` (verificare con `git check-ignore -v` che la cartella sia ignorata, altrimenti aggiungere la regola). Manifest: al posto di `.turbo-ai/docs/skill-uso-tools.md` mettere `info_skill_turbo-core.md` e poi `info_skill_<role>.md`. Per i ruoli plan-definer e plan-updater il manifest aggiunge anche il piano attivo: path dal blocco `Active Plan` → `File` di governance con parsing dedicato (`_read_governance_key` non ha confini di parola), fallback al path attuale; lo stesso path va all'estrattore al posto del valore cablato.
5. Rimuovere da `switch-skill.py` la copia transitoria e cancellare `docs/skill-uso-tools.md`.
6. Audit: adeguare ogni riferimento funzionale sotto `.turbo-ai/` (output `rg` di 2.3); quelli in `ToolsTests/` sono di 2.8. Verificare con `rg -n "next_task|attached skill" --glob "*.cs"` se `SessionDirectiveBuilder.cs` e `SessionDirectiveConfig.cs` producono la direttiva di sessione citando solo `<next_task>`: se sì allinearla (task corrente = `TID:` di `info_next_task.md`, skill al plurale) con rebuild di `ContextBundler.exe`; se sproporzionato, dichiararlo come debito per 2.10.
7. Test: espansione include (ciclo, profondità, file mancante, frontmatter), composizione del manifest per i ruoli plan-executor e plan-definer, parser degli extra-files e dell'override del changelog invariati sul solo corpo del task.

**Fuori scope:** contenuto delle skill. **Rollback:** revert del commit.

**Criteri di accettazione:**
- Sessione su canale B: bundle con core e ruolo materializzati, nessun `docs/skill-uso-tools.md`.
- Fixture di test con `<include>` espanso correttamente; il vero canale AB arriva con 2.6.
- `ToLlm.txt` riporta le skill risolte; solution legacy senza stato riparte dopo `switch-skill`.

##### Extra Startup Files
- `.turbo-ai/artifacts/startup-llm-session.py`
- `.turbo-ai/aaa-startup-llm-session.cmd`
- `.turbo-ai/artifacts/resolve-skills.py`
- `.turbo-ai/artifacts/tai-state.py`
- `.turbo-ai/artifacts/switch-skill.py`
</task>

### 2.5 — Scomposizione: `turbo-core` e `plan-executor`
<task tid="2.5">
**Titolo:** Scomposizione della skill B monolitica in `turbo-core` e `plan-executor`

**Obiettivo:**
Spezzare la skill di canale B in `turbo-core` (caricato sempre) e `plan-executor` (ruolo di esecuzione task), così i ruoli che non eseguono task (plan-definer, plan-updater) caricano solo il core.

**Rischio:** R3 · **Dipendenze:** 2.4

**Azioni:**
1. Sorgente: `.turbo-ai/skills/B/turbo-core.md`, già nel bundle come skill materializzata (canale attivo B; altrimenti `switch-skill.cmd` prima di iniziare). Mappare ogni paragrafo del monolite a core o executor in una tabella nell'ESITO: nessuna regola persa, nessuna duplicata. Partenza proposta: core = §1-8 e §12 (ruolo, stile, sessione e context-request, rischio, script e UTF-8, contratto ZIP, comandi, artefatti, controllo secondario); executor = §9 (verifica e Git), §10 (piano, governance, chiusura), §11 (documentazione e changelog) + ciclo del task (leggere `TID:` in `info_next_task.md`, eseguire il contratto del task).
2. Nel core una sezione breve "state and roles" in inglese: stato in `.ai-context/tai-state.json`; il ruolo attivo è la skill caricata dopo il core; il cambio ruolo lo propone l'LLM e lo esegue l'utente con `tai-state.py`; rimandi `§N` interni riscritti.
3. Nuovo `.turbo-ai/skills/default/plan-executor.md` con regola di chiusura transitoria: a task completato chiedere all'utente di aggiornare `tid` con `tai-state.py set --tid <prossimo>`. L'automazione è di 2.9: non anticiparla.
4. Frontmatter (`title`, `version`, `updated`, `audience`, `mode`) coerente; testi in inglese, zero prosa esplicativa (token discipline di governance).
5. Misurare e riportare nell'ESITO i byte di monolite, core, core+executor.
6. Governance snellita, con modifica una tantum via ZIP con script (preservando i fine riga del file): spostare in `turbo-core` il blocco "Token Discipline" (skill senza prosa esplicativa; governance sintetica e senza stato del piano; piano di proprietà dell'utente che l'LLM non legge, salvo i ruoli plan-definer e plan-updater di 2.7) e toglierlo dalla governance. Nel blocco di override documentazione aggiornare il riferimento obsoleto a `skill-uso-tools.md §11` con nome e sezione nuovi (la sezione 11 passa a plan-executor). In governance restano solo Identity, Active Plan, ContextBundler, override documentazione e regola `versione-turbo-ai`. Dopo questo task i task di M2 non toccano più la governance.
7. Riscrivere in `plan-executor` il §10 attuale, che impone di chiedere all'utente di aggiornare `SOLUTION_GOVERNANCE.md` a ogni cambio di stato operativo e di salvarvi le info per riprendere la sessione. Con M2 lo stato sta in `tai-state.json` e il resto in `info_git.txt` e `info_next_task.md`: nessun aggiornamento di governance per le transizioni di task. Nel §9 la frase "commit boundaries and messages follow project governance" rimanda per ora alla regola del task (il tag di commit arriva con 2.9).

**Fuori scope:** varianti AB e C (2.6), plan-definer e plan-updater (2.7), automazione del `tid` (2.9), altre modifiche a governance oltre al punto 6. **Rollback:** revert del commit.

**Criteri di accettazione:**
- Tabella di mappatura completa: nessuna regola persa.
- core+executor ≤ monolite; il core non contiene regole di esecuzione task (Git, chiusura).
- Avvio su B carica core+executor senza `S02`; nessun rimando a sezioni inesistenti.
- Governance con le sole sezioni elencate al punto 6 e nessuna regola persa dal blocco rimosso (mappatura nell'ESITO); il §10 non chiede più aggiornamenti di governance a ogni task.

##### Extra Startup Files
- nessuno
</task>

### 2.6 — Varianti AB e C sulla scomposizione
<task tid="2.6">
**Titolo:** Varianti AB e C riscritte come delta sulla scomposizione di B

**Obiettivo:**
Portare i canali AB e C sul nuovo layout riducendo la duplicazione rispetto a B: dove la variante è B più aggiunte usare `<include path="B/turbo-core.md" />` e scrivere solo il delta.

**Rischio:** R2 · **Dipendenze:** 2.5

**Azioni:**
1. Diff ragionato tra i monoliti attuali di AB e C e il testo di B (core e executor di 2.5 sono nel bundle come skill materializzate).
2. AB: `.turbo-ai/skills/AB/turbo-core.md` = frontmatter + `<include path="B/turbo-core.md" />` + solo il delta del canale A (ruolo agentico esecutore, passaggi B↔A). Se il diff tocca regole di esecuzione task, override `.turbo-ai/skills/AB/plan-executor.md` con `<include path="default/plan-executor.md" />` + delta.
3. C: stessa tecnica se C è B più aggiunte. Se C sostituisce o rimuove parti (consegna senza ZIP con `FromC-*.py`), resta standalone: `<include>` non supporta rimozioni e non va esteso. Override del solo `plan-executor.md` se serve. Dichiarare la scelta nell'ESITO.
4. Checklist di non-regressione nell'ESITO: ogni § dei due monoliti originali è nel delta, ereditato via include o scartato di proposito.
5. Test: espansione del vero AB e confronto con il testo atteso.

**Fuori scope:** modifiche a B, plan-definer e plan-updater. **Rollback:** revert del commit.

**Criteri di accettazione:**
- Flatten di AB e di C equivale ai vecchi monoliti per regole (checklist completa).
- Duplicazione ridotta rispetto a B, con byte prima e dopo nell'ESITO.
- Avvio con canale AB e con canale C senza `S02` né `S03`.

##### Extra Startup Files
- `.turbo-ai/skills/AB/turbo-core.md`
- `.turbo-ai/skills/C/turbo-core.md`
</task>

<task tid="2.6.1">

**Titolo:** Rimozione di `<next_task>` dal runtime: skill di base e direttiva ContextBundler

**Obiettivo:**
Il runtime lavora solo con `tai-state.json` e `info_next_task.md`. `<next_task>` resta supportato dall'estrattore e dalla micro-skill `aux-skills/plan-legacy-to-task.md`, e non compare più nelle skill di base né nella direttiva di sessione.

**Rischio:** R2 · **Dipendenze:** 2.6

**Azioni:**
1. `.turbo-ai/skills/B/turbo-core.md`, §3 "At startup":
   - punto 1: togliere "active plan" dall'elenco di lettura (contraddice §10);
   - punto 3: sostituire "sole `<next_task>` marker" con il confronto tra `tai-state.json`, `info_next_task.md`, `info_git.txt`, governance, baseline e scope corrente;
   - aggiungere una riga: se `info_next_task.md` contiene un blocco `TAI-DIAGNOSTICS`, riportarlo per primo e seguire l'azione indicata.
2. `.turbo-ai/skills/C/turbo-core.md`, §3 "At startup": stessa modifica, stesso testo di B.
3. `.turbo-ai/skills/default/plan-executor.md`:
   - §3: togliere la parentesi "legacy plan without tids: move the sole `<next_task>` block";
   - chiusura finale: togliere "moves the marker to `T42 - Piano Completato`"; restano `COMPLETED`, contesto storico e obblighi di startup rimossi.
4. Direttiva di sessione in `Tools/ContextBundler/ContextBundler/appsettings.json`, `Services/SessionDirectiveBuilder.cs`, `Services/SessionDirectiveConfig.cs`: sostituire "the active plan's `<next_task>` block" con `info_next_task.md`. Allineare la copia in `.turbo-ai/artifacts/appsettings.json` (rigenerarla con il publish se è generata, altrimenti stessa modifica).
5. Sola verifica, senza modifiche: il percorso legacy è raggiungibile (diagnostica `<next_task>` → plan-updater → `aux-skills/plan-legacy-to-task.md`) e la micro-skill imposta il tid in `tai-state.json` e rimuove il tag. Eventuali buchi vanno nell'ESITO.
6. Bump patch di versione e `updated` nelle skill toccate.
7. Test: stesso confronto riga per riga di 2.6 contro HEAD per B, AB, C ed executor, con scarti dichiarati; `rg -n --hidden -i "next_task|T42" .turbo-ai/skills` senza occorrenze; bundle di prova con `session_directive` senza `next_task`.

**Fuori scope:** contenuto di plan-definer, plan-updater e micro-skill (solo lettura); `.turbo-ai/docs/TurboAI.md` (§7.1.3, diagramma, §8 parlano ancora di avanzare `<next_task>`); fixture di skill-verification 02–07 e scenario 01; `extract-next-task.py`. **Rollback:** revert del commit e rigenerazione della copia ContextBundler.

**Criteri di accettazione:**
- Nessun riferimento a `<next_task>` o al marker `T42` in `skills/` (escluso `aux-skills/`) né nella direttiva ContextBundler.
- Flatten di B, AB, C ed executor invariati salvo i punti 1–3.
- Avvio con canale AB e con canale C senza nuove diagnostiche; un piano legacy resta segnalato dal blocco `TAI-DIAGNOSTICS`.

##### Extra Startup Files
- `.turbo-ai/skills/B/turbo-core.md`
- `.turbo-ai/skills/C/turbo-core.md`
- `.turbo-ai/skills/default/plan-executor.md`
- `.turbo-ai/aux-skills/plan-legacy-to-task.md`
- `Tools/ContextBundler/ContextBundler/appsettings.json`
- `Tools/ContextBundler/ContextBundler/Services/SessionDirectiveBuilder.cs`
- `Tools/ContextBundler/ContextBundler/Services/SessionDirectiveConfig.cs`

</task>

### 2.7 — Skill `plan-definer` e `plan-updater` (con base comune condivisa e handoff strutturato)
<task tid="2.7">
**Titolo:** Skill dei ruoli `plan-definer` e `plan-updater`, base comune condivisa via `<include>` e protocollo handoff `for-plan-updater.md`

**Obiettivo:**
Definire e implementare le skill dei ruoli `plan-definer` e `plan-updater` (le uniche che ricevono il piano attivo nel bundle di startup, come previsto da `2.4`), estraendo una base comune condivisa tramite `<include>` per eliminare duplicazioni tra ruoli e canali, e formalizzando il flusso di handoff da `plan-executor` a `plan-updater` (e relativo ripristino via `role-recover`). Le skill di `M3`/`M4` restano segnaposto.

**Rischio:** R2 · **Dipendenze:** 2.5, 2.6.1

**Gate di Revisione Critica Obbligatoria (Prima di Generare Codice/Skill):**
- leggi anche il documento `RevisioseGrokSuTID-2.7.md` ma consideralo solo come controllo incrociato da parte di Grok per mettere in luce eventuali punti deboli, non prenderlo come direttive ma solo come spunto di verifica!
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

ESITO T2.7 - completato.
- plan-common.md (incluso) + plan-definer.md + plan-updater.md; plan-executor v1.1.0 (sezione Deviation + formato for-plan-updater.md); turbo-core v3.0.2 (riga `cr`).
- startup-llm-session v2.5: for-plan-updater.md nel manifest solo per plan-updater e solo se esiste.
- plan-apply.py v1.0 (--edits | --candidate | --init): diagnostica a 0 errori, guard task completati, backup, scrittura atomica, rimozione handoff, stampa del comando tai-state.py set.
- Handoff a metà task: "Mancante" copiato nel task di completamento X.n a valle dei task nuovi; tid dopo l'update = successivo a X.
- Test: 22 nuovi (ToolsTests/UnitTests/PlanRoles) + 30 + 41 esistenti, tutti PASS.
- Byte per sessione (core + ruolo): executor 13391 (era 12157), definer 14168, updater 15601; monolitica v2.1.4: 11708. L'include risparmia 2061 B rispetto a copiare plan-common due volte.
- Non toccata: plan-legacy-to-task.md (regola 6 sovrascrive lo stato; dichiarata superata in plan-updater).
- Note differite: .ai-context/ZebraVerde/Note-differite-2.7.md.
PROPAGATE TO 2.9: restore/enter-role sostituiscono i comandi `tai-state.py set` stampati da plan-apply.py e indicati all'executor.
PROPAGATE TO 2.10: documentare in TurboAI.md l'handoff e plan-apply.py.

##### Extra Startup Files
- `.turbo-ai/skills/default/plan-executor.md`
- `.turbo-ai/aux-skills/plan-legacy-to-task.md`
- `.turbo-ai/artifacts/startup-llm-session.py`
- `.turbo-ai/artifacts/resolve-skills.py`
- `.turbo-ai/artifacts/extract-next-task.py`
- `.ai-context/ZebraVerde/Specifica-T1.0-estrazione-task-tid.md`
- `.ai-context/ZebraVerde/RevisioseGrokSuTID-2.7.md`
</task>

### 2.8 — Adeguamento di `ToolsTests/skill-verification` al nuovo layout
<task tid="2.8">
**Titolo:** Adeguamento della suite `ToolsTests/skill-verification` al layout skill di M2

**Obiettivo:**
La suite usa la "skill di Canale B corrente" copiata da `docs/skill-uso-tools.md`, che non esiste più. Riallinearla alle skill risolte per canale e ruolo senza aggiungere scenari.

**Rischio:** R2 · **Dipendenze:** 2.6

**Azioni:**
1. Inventario: `rg -n "skill-uso-tools|tool-skillsets|switch-skill|catsw-utility" ToolsTests` a cura dell'utente (output con `Set-Clipboard -PassThru`). I path degli Extra sono noti dalla struttura della suite e non verificati: se uno manca nel bundle chiedere `ls.txt` con target `ToolsTests`.
2. `verifica-skill.cmd`: la skill da copiare nella testdir dello scenario diventa quella risolta per il `channel` dello scenario (`resolve-skills.py` più espansione degli include di 2.4), non il file `docs/skill-uso-tools.md`.
3. La copia parziale di `.turbo-ai` nelle testdir deve includere i file introdotti da M2 che l'avvio richiede (`skills/`, `resolve-skills.py`, `tai-state.py`, `startup-llm-session.py` aggiornato).
4. `_common/validators.py` e le fixture `info_next_task.md`: verificare che non dipendano dai vecchi percorsi né dall'assenza dell'intestazione `TID:`.
5. Prova minima: `setup` dello scenario 01 con testdir funzionante. Se non eseguita, dichiararla non verificata nell'ESITO con il motivo.

**Fuori scope:** nuovi scenari, rilancio completo dei 7 scenari, progetto canarino. **Rollback:** revert del commit.

**Criteri di accettazione:**
- Nessun riferimento ai vecchi percorsi in `ToolsTests` (`rg`).
- `setup` di almeno lo scenario 01 produce una testdir con le nuove skill, oppure è dichiarato non verificato.

##### Extra Startup Files
- `ToolsTests/skill-verification/README.md`
- `ToolsTests/skill-verification/verifica-skill.cmd`
- `ToolsTests/skill-verification/_common/validators.py`
</task>

### 2.9 — Tracciamento `tid`: avanzamento, cambio ruolo, tag di commit
<task tid="2.9">
**Titolo:** Avanzamento deterministico del `tid`, cambio ruolo con recupero e tag di commit `[<solution-id>-<alias>-<tid>]`

**Obiettivo:**
Chiudere il ciclo del task: a fine task lo stato avanza al `tid` successivo (ordine di documento del piano, già garantito crescente dall'estrattore), i ruoli sospensivi si recuperano, il commit porta il tag del task COMPLETATO.

**Rischio:** R3 · **Dipendenze:** 2.5, 2.7

**Azioni:**
1. `tai-state.py`, nuovi comandi. `advance`: solo con `role` plan-executor e piano senza ERROR né `<next_task>`; usa `extract-next-task.py --next-after <tid>` sul piano attivo (path da governance come in 2.4); `(none)` → `tid` = `end`; errori o legacy → stato intatto, exit 2, ACTION plan-updater; stampa le righe fisse `COMPLETED_TID: x`, `NEXT_TID: y|end`, `COMMIT_TAG: [<solution-id>-<alias>-x]` e con `end` le opzioni plan-updater | plan-definer | expert-system. `enter-role R [--recover X]`: per bug-hunter-killer salva il ruolo corrente in `role-recover`, per prepare-expert-system `--recover expert-system`. `restore`: `role` = `role-recover`, `role-recover` svuotato. Guardia: entrare in plan-executor con `tid` end, vuoto o assente da `--list` → exit 2, messaggio e opzioni, stato intatto. `tag [--tid X]` e `check-commit --tid X [--ref HEAD]` verificano che l'oggetto del commit inizi col tag atteso.
2. Sorgenti del tag: `solution-id` da `.ai-context/tai-state.json` (statico, fissato in 2.1); alias da `Active Plan` → `Alias` di governance, in sola lettura. La governance non si modifica in questo task e non riceve campi nuovi. Se manca `solution-id` o alias: errore con il comando esatto da lanciare (`tai-state.py set --solution-id TAI`).
3. Avvio: con `tid` = end, oppure ruolo plan-executor e `tid` non risolvibile, non estrarre; `info_next_task.md` riporta `TID: end` o `TID: (nessuno)` con spiegazione e opzioni nel blocco TAI-DIAGNOSTICS, non un E08 anonimo.
4. `plan-executor.md`: sostituire la chiusura transitoria di 2.5. Verifica positiva → ZIP di chiusura il cui script esegue `tai-state.py advance`, fa `git add` dello scope verificato più `.ai-context/tai-state.json` e propone `git commit -m "<COMMIT_TAG> - <descrizione breve>"`, poi `check-commit`. Il tag usa sempre il tid completato (nello stato c'è già il prossimo). Nessun commit senza verifica positiva. Con `NEXT_TID` = end proporre il cambio ruolo.
5. Test: avanzamento 2.3 → 2.3.1 → 2.4 (sotto-livelli), ultimo → end, piano con E03 → stato intatto, piano legacy → rifiuto, tag corretto ed errato, `enter-role` e `restore`, guardia su end.

**Fuori scope:** contenuto delle skill di M3/M4, push, hook Git, qualsiasi modifica a governance. **Rollback:** revert del commit; lo stato si ripristina a mano con `tai-state.py set`.

**Criteri di accettazione:**
- Il commit di chiusura di questo stesso task usa `[TAI-ZebraVerde-2.9]`, con `tai-state.json` già sul `tid` successivo, e `check-commit` PASS.
- Con `end` o `tid` non risolvibile l'avvio propone il cambio ruolo senza E08 anonimo.
- Test dei casi del punto 5 PASS.

##### Extra Startup Files
- `.turbo-ai/artifacts/tai-state.py`
- `.turbo-ai/artifacts/extract-next-task.py`
- `.turbo-ai/artifacts/startup-llm-session.py`
</task>

### 2.10 — Allineamento TDM, changelog e versione
<task tid="2.10">
**Titolo:** Allineamento del TDM (`TurboAI.md`), `Documentation/Changelog.md` e incremento di versione

**Obiettivo:**
Documentare M2 come realizzata nel codice: macchina a stati, override per canale, skill modulari, ciclo del `tid`, e incrementare la versione.

**Rischio:** R1 · **Dipendenze:** 2.9

**Azioni:**
1. Individuare `TurboAI.md` (non compare nell'`ls.txt` del target Tools) con `rg --files -g TurboAI.md` a cura dell'utente e richiederlo con context-request.
2. Allineare il TDM a ciò che esiste: `tai-state.json` e ruoli (con recupero), `skills/default` + `skills/<channel>` e `<include>`, skill materializzate in avvio, ciclo `tid` (estrazione, avanzamento, `end`), accesso al piano dei soli plan-definer e plan-updater, tag di commit, `aux-skills`, e il principio che la governance contiene solo le particolarità della solution. Rimuovere dal testo `docs/skill-uso-tools.md` e `tool-skillsets`. Incrementare la versione di `TurboAI.md`.
3. `Documentation/Changelog.md`: nuova sezione sopra l'ultima versione (oggi 1.2.3, da incrementare di minor → 1.3.0), con lo stesso formato di `info_Changelog.md`; storia intatta. Allineare `versione-turbo-ai` in `.turbo-ai/Readme.md` con la regola di governance (con sezione Unreleased, ultima versione incrementata e alpha temporaneo). Per l'override di governance i riferimenti agentici sono ammessi nella documentazione di TurboAI.
4. Elencare nel changelog o nell'ESITO i debiti dichiarati nei task precedenti (es. direttiva di sessione in C# di 2.4).
5. Chiusura di M2: chiedere all'utente il passaggio al primo `tid` di M3 oppure `end`.

**Criteri di accettazione:**
- Il TDM descrive solo ciò che esiste nel codice.
- Versioni di `TurboAI.md`, changelog e `Readme.md` coerenti.
- Nessun riferimento residuo ai vecchi percorsi (`rg`).

##### Extra Startup Files
- `.turbo-ai/Readme.md`
</task>

### Numerazione dei tid, task M.0 e note di documentazione (skill)
<task tid="2.11">
2.11 - Numerazione dei tid, task `M.0` e note di documentazione (skill)

Objective: le skill plan-common, plan-definer, plan-updater e plan-executor applicano le decisioni D1-D4 di `.ai-context/spec/tdm-1.4-numerazione-m0.md` (allegato). Verificabile: i quattro file riportano le regole e `extract-next-task.py <piano> --diagnose --state .ai-context/tai-state.json` resta a 0 errori.
Risk: R1 (solo testo di skill). Dependencies: 2.10 chiuso.
Doc impact: note

Target Paths / Actions:
- `.turbo-ai/skills/default/plan-common.md`: regola di numerazione (D1); campi `Doc impact: none|note` e, per i task di documentazione, `Role: documenter:<plugin>` (un plug-in per task) in "Task anatomy"; task `M.0` per le milestone consegnate come bozza, con la bozza integrale nel corpo (D2); l'ultimo task di una milestone allinea TDM e changelog.
- `.turbo-ai/skills/default/plan-definer.md`: crea `M.0` per ogni milestone in bozza (M1 dettagliata, senza `M.0`).
- `.turbo-ai/skills/default/plan-updater.md`: caso "handoff da `M.0`" (ultimo componente del tid dell'handoff = 0): nuovi task `M.1...M.n` subito dopo `M.0`, intestazione da `[BOZZA ...]` a `[DETTAGLIATA]`, nessun task di completamento (Remaining = none). Il caso "handoff da deviazione" resta `X.1...`.
- `.turbo-ai/skills/default/plan-executor.md`: nuova sezione per i task `M.0` (D3: niente advance e niente commit; consegna = handoff nel layout della sezione 5 + script `enter-role plan-updater --recover plan-executor`; sessione nuova); regola delle note: con `Doc impact: note` lo ZIP di chiusura include `.ai-context/doc-notes/<tid>.md` (D4) e il `git add` lo comprende.
- Incrementare la versione e `updated` di ogni skill modificata. Le skill restano dense e in inglese.
- `.ai-context/doc-notes/2.11.md`: la nota di questo task, nel formato D4 (prima prova del meccanismo).

Acceptance criteria:
- Le quattro skill riportano D1-D4 senza contraddire la sezione 5 (deviazione) di plan-executor.
- `--diagnose` sul piano: 0 errori. Nessun path inesistente citato nelle skill (rg sui nomi file).
- `.ai-context/doc-notes/2.11.md` esiste, formato D4, massimo 15 righe.
Out of scope: codice (`tai-state.py`, `startup-llm-session.py`), ruolo documenter, `tais.cmd`, TurboAI.md (task 2.13).
Rollback: `git restore` dei quattro file.
Delivery: ZIP con i file modificati e la nota, script di verifica; chiusura standard.

##### Extra Startup Files
- .ai-context/spec/tdm-1.4-numerazione-m0.md
- .turbo-ai/skills/default/plan-common.md
- .turbo-ai/skills/default/plan-definer.md
- .turbo-ai/skills/default/plan-updater.md
- .turbo-ai/skills/default/plan-executor.md
</task>

### Comando tais e comandi stampati per l'utente
<task tid="2.12">
2.12 - Comando `tais` e comandi stampati per l'utente

Objective: `.turbo-ai/tais.cmd` esegue `tai-state.py` con gli argomenti dati e mostra l'uso senza argomenti; `plan-apply.py` e la skill plan-executor stampano i comandi per l'utente come `.\tais <comando>` (D5 di `.ai-context/spec/tdm-1.4-numerazione-m0.md`, allegato).
Risk: R1. Dependencies: 2.11.
Doc impact: note

Target Paths / Actions:
- `.turbo-ai/tais.cmd` (nuovo, v1.0, intestazione copyright e licenza come gli altri `.cmd`): `chcp 65001`, `PYTHONUTF8=1`, `PYTHONIOENCODING=utf-8`; senza argomenti stampa l'uso (cartella da cui lanciare, un esempio completo `.\tais ...` per show, validate, set, advance, enter-role, restore, tag, check-commit) ed esce con 1; con argomenti esegue `python "%~dp0artifacts\tai-state.py" %*` e propaga l'exit code.
- `.turbo-ai/artifacts/plan-apply.py` (v1.1): la riga "PROSSIMO PASSO" stampa `.\tais set --role <r> --role-recover= --tid <t>`. Cercare con rg i test che citano `PROSSIMO PASSO` o `tai-state.py set` (cartella `ToolsTests/`) e chiederli con una context-request mirata; aggiornarli.
- `.turbo-ai/skills/default/plan-executor.md`: lo script di chiusura stampa `.\tais check-commit --tid <COMPLETED_TID>` (e `.\tais enter-role <ruolo>` dove serve); i comandi si lanciano da `.turbo-ai`. Incrementare la versione.
- `.ai-context/doc-notes/2.12.md`: nota del task (formato D4).

Acceptance criteria:
- `.\tais` senza argomenti: uso ed exit 1. `.\tais show`: stesso output ed exit code di `python artifacts\tai-state.py show`; stesso exit code 2 di `advance --dry-run` in un repo di prova con stato rifiutato.
- Nessuna occorrenza residua di `python artifacts/tai-state.py set` nel codice che stampa comandi.
- Suite di test esistente di plan-apply: verde.
Out of scope: ruoli, documenter, modifiche a `tai-state.py`, aggiunta di `.turbo-ai` al PATH.
Rollback: `git restore` e rimozione di `tais.cmd`.
Delivery: ZIP con i file e script di verifica; chiusura standard.

##### Extra Startup Files
- .ai-context/spec/tdm-1.4-numerazione-m0.md
- .turbo-ai/artifacts/plan-apply.py
- .turbo-ai/skills/default/plan-executor.md
</task>

### Allineamento TDM e changelog (M2)
<task tid="2.13">
2.13 - Allineamento TDM e changelog (M2)

Objective: `TurboAI.md` e il changelog descrivono solo ciò che 2.11 e 2.12 hanno realizzato (D1-D5 di `.ai-context/spec/tdm-1.4-numerazione-m0.md`, allegato). Verificabile: ogni regola citata esiste nelle skill o nel codice.
Risk: R1. Dependencies: 2.12.
Doc impact: none

Target Paths / Actions:
- `.turbo-ai/docs/TurboAI.md`: la versione resta `1.4` (M2 non ancora chiusa), aggiornare `updated`; §12.3 e §12.5 con numerazione e flusso `M.0`; nuova sottosezione per le note di documentazione (`doc-notes`, un file per tid, formato D4); comandi con `tais` dove oggi c'è `tai-state.py` (sezioni 12.1-12.6). Non descrivere il ruolo documenter: non esiste ancora nel codice.
- `Documentation/Changelog.md`: righe aggiunte alla sezione `[1.3.0]` (non ancora rilasciata): numerazione, `M.0`, note, `tais`. Storia delle altre sezioni intatta.
- `.turbo-ai/README.md`: riga `tais.cmd` nel layout; `versione-turbo-ai` invariata (`1.3.0`).
- Leggere `.ai-context/doc-notes/2.11.md` e `2.12.md` come fonte (non ricostruire da git).

Acceptance criteria:
- Nessun riferimento a funzioni inesistenti; nessun vecchio path di skill.
- Versioni coerenti: TDM `1.4`, changelog prima sezione `1.3.0`, README `1.3.0`.
- Chiusura: `advance` porta al task `3.0`.
Out of scope: codice, skill.
Rollback: `git restore` dei tre file.
Delivery: ZIP con i file modificati e script di verifica; chiusura standard.

##### Extra Startup Files
- .ai-context/spec/tdm-1.4-numerazione-m0.md
- .ai-context/doc-notes/2.11.md
- .ai-context/doc-notes/2.12.md
- .turbo-ai/docs/TurboAI.md
- Documentation/Changelog.md
- .turbo-ai/README.md
</task>

---

## M3 — Stato Sistema Esperto (`PROJECT_MAP.md`), Osservabilità Watcher e `.turbo-ai/aux-skills/` [DETTAGLIATA]

**Obiettivi e specifiche raccolte:**
- **Stato e skill `expert-system.md`:** attivabile a chiusura piano/milestone o on-demand per reverse-engineering del codice reale e allineamento della mappa architetturale.
- **Mappa architetturale scalabile (`PROJECT_MAP.md` / equivalente multi-project):** adattare l'idea di mappa sintetica (`< 150–200` righe, sezioni su identità/vincoli, grafo moduli/dipendenze, flusso dati/lifecycle, stato binario `[IMPLEMENTATO]` vs `[PIANIFICATO - NON ASSUMERE ESISTENTE]`, *known issues*) affinché scali anche su solution `.NET` multi-project e non solo su piccoli progetti web, mantenendo basso il costo in token.
- **Regola di co-evoluzione:** aggiornamento contestuale della mappa nei task che modificano confini/dipendenze/contratti/stato implementativo, senza appesantire `SOLUTION_GOVERNANCE.md` (che resta minimale e specifica solo le peculiarità della solution).
- **Osservabilità watcher `ToLlm` e comando `aux-skills.cmd`:** verifica deterministica nel watcher `ToLlm` dell'esito delle operazioni critiche (es. cambi di stato) e comando `aux-skills.cmd` con menu dinamico sui file `.md` presenti in `.turbo-ai/aux-skills/`, che copia la micro-skill scelta in `Downloads` avvisando l'utente di allegarla in chat (in attesa dell'automazione in `M5`).
- **Aggiornamento continuo & Allineamento TDM:** documentazione TurboAI, `Documentation/Changelog.md` e **task finale dedicato all'allineamento del TDM (`TurboAI.md`) con incremento di versione** (introduzione dello stato `expert-system`, mappa architetturale e catalogo `aux-skills`).

### Definizione dei task di M3
<task tid="3.0">
3.0 - Definizione dei task di M3

Objective: produrre l'handoff `.ai-context/temp/for-plan-updater.md` che definisce i task `3.1...3.k` di M3, pronti per plan-updater (D1-D3 di `.ai-context/spec/tdm-1.4-numerazione-m0.md`). `3.0` non modifica codice né piano.
Risk: R1. Dependencies: 2.13 chiuso.
Doc impact: none

Actions:
1. Leggi la bozza di M3 in fondo a questo testo, integrale.
2. Verifica sul codice reale i fatti che la bozza dà per scontati (context-request mirate; non chiedere il piano intero).
3. Controlla le decisioni delle milestone precedenti che M3 deve rispettare e riscrivile per esteso nei task.
   Punti aperti da decidere qui con l'utente (D12-D13 di `.ai-context/spec/tdm-1.4-ruoli-documenter.md`): definizione di `prepare-expert-system` (la bozza non la specifica), elenco dei ruoli da file invece che da tupla, collocazione del documenter (dentro M3 o milestone nuova in coda), comportamento di `aux-skills.cmd` con la cartella `documenters`.
4. Scrivi l'handoff nel layout di plan-executor sezione 5: prima riga `tid: 3.0`; Problem = "Definizione dei task di M3"; Suggested plan change = elenco completo dei task `3.1...3.k` in formato plan-common (ultimo task = allineamento TDM e changelog) e cambio dell'intestazione da `[BOZZA ...]` a `[DETTAGLIATA]`; Done = verifiche svolte; Remaining = none; Commit = no.
5. Consegna: ZIP con l'handoff e uno script che esegue `tai-state.py enter-role plan-updater --recover plan-executor`. Nessun advance, nessun commit. Poi sessione nuova.

Acceptance criteria:
- Ogni task proposto è closed-book, con tid `3.1...3.k` crescenti (terzo livello riservato agli inserimenti), `Doc impact`, Target Paths esatti o un task di discovery, `##### Extra Startup Files` come ultima sezione.
- Task di documentazione: un solo plug-in per task (`Role: documenter:<plugin>`), in sequenza dopo la parte che documentano; parti funzionalmente indipendenti in milestone distinte.
- Ogni task è eseguibile in una sessione free tier; altrimenti va spezzato.
- L'handoff comincia con la riga `tid: 3.0`.
Out of scope: scrivere il piano, modificare codice o skill.
Rollback: nessuno (solo file temporanei).

Bozza di M3 (testo integrale)
Intestazione: M3 — Stato Sistema Esperto (`PROJECT_MAP.md`), Osservabilità Watcher e `.turbo-ai/aux-skills/` [BOZZA DA RIFINIRE A FINE M2]

**Obiettivi e specifiche raccolte:**
- **Stato e skill `expert-system.md`:** attivabile a chiusura piano/milestone o on-demand per reverse-engineering del codice reale e allineamento della mappa architetturale.
- **Mappa architetturale scalabile (`PROJECT_MAP.md` / equivalente multi-project):** adattare l'idea di mappa sintetica (`< 150–200` righe, sezioni su identità/vincoli, grafo moduli/dipendenze, flusso dati/lifecycle, stato binario `[IMPLEMENTATO]` vs `[PIANIFICATO - NON ASSUMERE ESISTENTE]`, *known issues*) affinché scali anche su solution `.NET` multi-project e non solo su piccoli progetti web, mantenendo basso il costo in token.
- **Regola di co-evoluzione:** aggiornamento contestuale della mappa nei task che modificano confini/dipendenze/contratti/stato implementativo, senza appesantire `SOLUTION_GOVERNANCE.md` (che resta minimale e specifica solo le peculiarità della solution).
- **Osservabilità watcher `ToLlm` e comando `aux-skills.cmd`:** verifica deterministica nel watcher `ToLlm` dell'esito delle operazioni critiche (es. cambi di stato) e comando `aux-skills.cmd` con menu dinamico sui file `.md` presenti in `.turbo-ai/aux-skills/`, che copia la micro-skill scelta in `Downloads` avvisando l'utente di allegarla in chat (in attesa dell'automazione in `M5`).
- **Aggiornamento continuo & Allineamento TDM:** documentazione TurboAI, `Documentation/Changelog.md` e **task finale dedicato all'allineamento del TDM (`TurboAI.md`) con incremento di versione** (introduzione dello stato `expert-system`, mappa architetturale e catalogo `aux-skills`).

##### Extra Startup Files
- .ai-context/spec/tdm-1.4-numerazione-m0.md
- .ai-context/spec/tdm-1.4-ruoli-documenter.md
</task>

### Definizione e attivazione del ruolo prepare-expert-system
<task tid="3.1">
Title: Definizione e attivazione del ruolo prepare-expert-system e base di conoscenza/mappa per LLM
Objective: definire la skill di ruolo prepare-expert-system per preparare una base di conoscenza/mappa densa e ottimizzata per LLM (con lettura eventuale di documentazione e sorgenti se richiesta dalla domanda utente) e abilitarne la risoluzione/uso nel ciclo di sessione.
Risk: R2
Dependencies: 3.0
Doc impact: note

Actions:
1. Definire la skill di ruolo per `prepare-expert-system` (in `.turbo-ai/skills/default/prepare-expert-system.md`) focalizzata sulla preparazione di una base di conoscenza/mappa densa ottimizzata per LLM e sulla lettura mirata di documentazione e sorgenti solo quando richiesta dalla domanda dell'utente.
2. Verificare e allineare `tai-state.py` e `startup-llm-session.py` affinché `prepare-expert-system` sia supportato nello stato e nella materializzazione della skill di sessione (rispettando `role-recover` di default su `expert-system` e senza alterare le regole di `plan-executor` e `plan-updater`).
3. Eseguire verifiche su stato, risoluzione skill e generazione/inclusione della skill materializzata senza modificare `SOLUTION_GOVERNANCE.md`.

Acceptance criteria:
- `prepare-expert-system` è risolvibile e materializzabile in sessione con regole chiare per la base di conoscenza/mappa densa per LLM e la lettura on-demand di documentazione/sorgenti richiesta dall'utente.
- Le decisioni delle milestone precedenti restano invariate: `SOLUTION_GOVERNANCE.md` non viene modificato nelle transizioni di task; `advance` resta riservato a `plan-executor`; le doc-notes (`Doc impact: note`) vanno in `.ai-context/doc-notes/3.1.md` (max 15 righe, prima riga `tid: 3.1`).
Out of scope: implementazione completa di `expert-system` (task 3.2), mappa architetturale multi-project (task 3.3), osservabilità watcher `ToLlm` e `aux-skills.cmd` (task 3.5-3.6).
Rollback: ripristino dei file modificati tramite Git (`git checkout -- <path>`) prima del commit del task.

Target Paths:
- .turbo-ai/skills/default/prepare-expert-system.md
- .turbo-ai/artifacts/tai-state.py
- .turbo-ai/artifacts/startup-llm-session.py

##### Extra Startup Files
- .ai-context/spec/tdm-1.4-ruoli-documenter.md
</task>

### Stato e skill expert-system
<task tid="3.2">
Title: Stato e skill expert-system per reverse-engineering e allineamento mappa architetturale
Objective: implementare il ruolo e la skill `expert-system` attivabile a chiusura piano/milestone o on-demand per il reverse-engineering del codice reale e l'allineamento della mappa architetturale.
Risk: R2
Dependencies: 3.1
Doc impact: note

Actions:
1. Creare/aggiornare la skill `expert-system.md` in `.turbo-ai/skills/default/expert-system.md` per eseguire reverse-engineering mirato sul codice reale e allineare la mappa architetturale a chiusura piano/milestone o su richiesta.
2. Verificare il supporto del ruolo `expert-system` in `tai-state.py` e `startup-llm-session.py` (inclusa la gestione dei ruoli senza task e il rientro/transizione di ruolo).
3. Verificare la risoluzione e materializzazione della skill `expert-system` in sessione.

Acceptance criteria:
- `expert-system` è operativo come skill di ruolo in `.turbo-ai/skills/default/expert-system.md` e risolvibile da `startup-llm-session.py` / `resolve-skills.py`.
- Le regole di governance e chiusura restano invariate: `SOLUTION_GOVERNANCE.md` non viene modificato nelle transizioni di task; con `Doc impact: note` la nota va in `.ai-context/doc-notes/3.2.md` (max 15 righe, prima riga `tid: 3.2`).
Out of scope: formato dettagliato della mappa multi-project (task 3.3), regola di co-evoluzione nei ruoli di piano (task 3.4).
Rollback: ripristino dei file modificati tramite Git (`git checkout -- <path>`) prima del commit del task.

Target Paths:
- .turbo-ai/skills/default/expert-system.md
- .turbo-ai/artifacts/tai-state.py
- .turbo-ai/artifacts/startup-llm-session.py

##### Extra Startup Files
- .ai-context/spec/tdm-1.4-ruoli-documenter.md
- .ai-context/doc-notes/3.1.md
</task>

### Mappa architetturale scalabile multi-project
<task tid="3.3">
Title: Mappa architetturale scalabile multi-project e per solution .NET
Objective: definire e documentare il formato di mappa architetturale sintetica e scalabile (obiettivo < 150-200 righe, sezioni su identità/vincoli, grafo moduli/dipendenze, flusso dati/lifecycle, stato binario [IMPLEMENTATO] vs [PIANIFICATO - NON ASSUMERE ESISTENTE], known issues) adatto anche a solution .NET multi-project a basso costo di token.
Risk: R2
Dependencies: 3.2
Doc impact: note

Actions:
1. Definire la struttura e le convenzioni della mappa architetturale sintetica (< 150-200 righe) con le sezioni richieste (identità/vincoli, grafo moduli/dipendenze, flusso dati/lifecycle, stato binario `[IMPLEMENTATO]` vs `[PIANIFICATO - NON ASSUMERE ESISTENTE]`, known issues) e l'adattamento a solution `.NET` multi-project.
2. Integrare le linee guida della mappa nelle skill `prepare-expert-system.md` ed `expert-system.md` mantenendo basso il consumo di token.

Acceptance criteria:
- Il formato della mappa architetturale è sintetico (< 150-200 righe), copre tutte le sezioni richieste e scala su solution `.NET` multi-project.
- Con `Doc impact: note` la nota va in `.ai-context/doc-notes/3.3.md` (max 15 righe, prima riga `tid: 3.3`).
Out of scope: modifica automatica dei task di piano per la co-evoluzione (task 3.4).
Rollback: ripristino dei file modificati tramite Git (`git checkout -- <path>`) prima del commit del task.

Target Paths:
- .turbo-ai/skills/default/prepare-expert-system.md
- .turbo-ai/skills/default/expert-system.md

##### Extra Startup Files
- .ai-context/doc-notes/3.1.md
- .ai-context/doc-notes/3.2.md
</task>

### Co-evoluzione della mappa architetturale nei ruoli di piano
<task tid="3.4">
Title: Regola di co-evoluzione della mappa architetturale nei ruoli di piano
Objective: introdurre la regola di aggiornamento contestuale della mappa architetturale nei task che modificano confini, dipendenze, contratti o stato implementativo, senza appesantire SOLUTION_GOVERNANCE.md.
Risk: R2
Dependencies: 3.3
Doc impact: note

Actions:
1. Aggiornare `.turbo-ai/skills/default/plan-definer.md` e `.turbo-ai/skills/default/plan-updater.md` (e `.turbo-ai/skills/default/plan-common.md` se necessario) affinché i task che modificano confini, dipendenze, contratti o stato implementativo includano l'aggiornamento contestuale della mappa architetturale e le relative dipendenze di contesto.
2. Mantenere `SOLUTION_GOVERNANCE.md` minimale e invariato per quanto riguarda le peculiarità della solution.

Acceptance criteria:
- I ruoli di definizione/aggiornamento piano applicano la co-evoluzione della mappa architetturale quando cambiano confini, dipendenze, contratti o stato implementativo.
- `SOLUTION_GOVERNANCE.md` non viene appesantito né modificato per transizioni di task.
- Con `Doc impact: note` la nota va in `.ai-context/doc-notes/3.4.md` (max 15 righe, prima riga `tid: 3.4`).
Out of scope: osservabilità `ToLlm` e `aux-skills.cmd` (task 3.5-3.6), ruolo `documenter` (task 3.7).
Rollback: ripristino dei file modificati tramite Git (`git checkout -- <path>`) prima del commit del task.

Target Paths:
- .turbo-ai/skills/default/plan-definer.md
- .turbo-ai/skills/default/plan-updater.md
- .turbo-ai/skills/default/plan-common.md

##### Extra Startup Files
- .ai-context/doc-notes/3.2.md
- .ai-context/doc-notes/3.3.md
</task>

### Osservabilità watcher ToLlm
<task tid="3.5">
Title: Osservabilità watcher ToLlm sull'esito delle operazioni critiche
Objective: rafforzare la verifica deterministica nel flusso/watcher ToLlm dell'esito delle operazioni critiche (inclusi i cambi di stato e le relative diagnostiche/codici di uscita).
Risk: R2
Dependencies: 3.1
Doc impact: note

Actions:
1. Analizzare i punti di log/osservabilità in `startup-llm-session.py` e negli script/wrapper collegati che alimentano `ToLlm.txt` / watcher `ToLlm` sull'esito delle operazioni critiche (es. cambi di stato, `enter-role`, `restore`, `advance`, `check-commit`, errori/diagnostiche).
2. Implementare la verifica deterministica dell'esito delle operazioni critiche e la relativa registrazione/segnalazione chiara.
3. Verificare il comportamento con test mirati e controlli sullo stato.

Acceptance criteria:
- L'esito delle operazioni critiche (inclusi i cambi di stato) è verificato in modo deterministico e tracciato in modo chiaro.
- Con `Doc impact: note` la nota va in `.ai-context/doc-notes/3.5.md` (max 15 righe, prima riga `tid: 3.5`).
Out of scope: comando `aux-skills.cmd` (task 3.6), ruolo `documenter` e plug-in (task 3.7).
Rollback: ripristino dei file modificati tramite Git (`git checkout -- <path>`) prima del commit del task.

Target Paths:
- .turbo-ai/artifacts/startup-llm-session.py
- .turbo-ai/artifacts/tai-state.py

##### Extra Startup Files
- .ai-context/doc-notes/3.1.md
</task>

### Comando aux-skills.cmd
<task tid="3.6">
Title: Comando aux-skills.cmd con menu dinamico e copia in Downloads
Objective: implementare il comando aux-skills.cmd con menu dinamico sui file .md diretti in .turbo-ai/aux-skills/ (ignorando le sottocartelle) che copia la micro-skill scelta in Downloads avvisando l'utente di allegarla in chat.
Risk: R2
Dependencies: 3.5
Doc impact: note

Actions:
1. Creare `.turbo-ai/aux-skills.cmd` (UTF-8 / CRLF coerente con gli altri `.cmd` del repository) con menu dinamico sui soli file `.md` presenti direttamente in `.turbo-ai/aux-skills/` (escludendo le sottocartelle come `documenters/`).
2. Far copiare dalla scelta dell'utente il file `.md` selezionato nella cartella `Downloads` dell'utente e stampare un messaggio chiaro che avvisa di allegarlo in chat.
3. Verificare casi limite (cartella vuota, nessun `.md` diretto, annullamento/scelta non valida, codifica UTF-8).

Acceptance criteria:
- `aux-skills.cmd` elenca solo i file `.md` diretti in `.turbo-ai/aux-skills/` (ignorando le sottocartelle), copia la scelta in `Downloads` e avvisa l'utente di allegarla in chat.
- Con `Doc impact: note` la nota va in `.ai-context/doc-notes/3.6.md` (max 15 righe, prima riga `tid: 3.6`).
Out of scope: gestione plug-in `documenters` in `aux-skills.cmd` (esclusi intenzionalmente per decisione).
Rollback: rimozione o ripristino di `.turbo-ai/aux-skills.cmd` prima del commit del task.

Target Paths:
- .turbo-ai/aux-skills.cmd

##### Extra Startup Files
- .ai-context/spec/tdm-1.4-ruoli-documenter.md
- .ai-context/doc-notes/3.5.md
</task>

### Ruolo documenter e plug-in database
<task tid="3.7">
Title: Ruolo documenter, discovery dei plug-in in aux-skills/documenters e plug-in database
Objective: implementare il ruolo base documenter in .turbo-ai/skills/default/documenter.md, il supporto a documenter:<plug-in> e alla discovery dinamica dei plug-in in .turbo-ai/aux-skills/documenters/ mantenendo esplicita la lista dei ruoli, e creare il plug-in iniziale database.md.
Risk: R3
Dependencies: 3.4, 3.6
Doc impact: note

Actions:
1. Creare `.turbo-ai/skills/default/documenter.md` con le regole non derogabili del ruolo base (nessun riferimento AI nella documentazione delle solution cliente; Canale A non scrive in `Documentation/`; supporto a esecuzione su `tid` con rientro tramite `role-recover` / `restore` e generazione dell'indice dei plug-in quando invocato senza plug-in).
2. Aggiornare `tai-state.py` e `startup-llm-session.py` per supportare `<ruolo>:<plug-in>` per `documenter` (in `role` e `role-recover`), mantenere esplicita la lista dei ruoli (`ROLES`), scoprire dinamicamente i plug-in `.md` in `.turbo-ai/aux-skills/documenters/` (leggendo `description:` dal front matter opzionale per l'indice) e consentire `advance` sul ruolo `documenter`.
3. Creare il plug-in iniziale `.turbo-ai/aux-skills/documenters/database.md` con front matter (`description:`) e linee guida per la documentazione database.
4. Aggiornare `plan-definer.md` e `plan-updater.md` affinché i task di documentazione dichiarino un solo plug-in (`Role: documenter:<plug-in>`) dopo la parte documentata ed elenchino le relative doc-notes in `##### Extra Startup Files`.

Acceptance criteria:
- `documenter.md` è in `.turbo-ai/skills/default/documenter.md` e i plug-in sono in `.turbo-ai/aux-skills/documenters/` (incluso `database.md`).
- La lista dei ruoli resta esplicita e i plug-in vengono scoperti dinamicamente; `documenter` supporta `tid`, `advance` e `role-recover` / `restore`.
- Con `Doc impact: note` la nota va in `.ai-context/doc-notes/3.7.md` (max 15 righe, prima riga `tid: 3.7`).
Out of scope: allineamento finale TDM `TurboAI.md` e `Documentation/Changelog.md` (task 3.8).
Rollback: ripristino dei file modificati/creati tramite Git prima del commit del task.

Target Paths:
- .turbo-ai/skills/default/documenter.md
- .turbo-ai/aux-skills/documenters/database.md
- .turbo-ai/artifacts/tai-state.py
- .turbo-ai/artifacts/startup-llm-session.py
- .turbo-ai/skills/default/plan-definer.md
- .turbo-ai/skills/default/plan-updater.md

##### Extra Startup Files
- .ai-context/spec/tdm-1.4-ruoli-documenter.md
- .ai-context/doc-notes/3.4.md
- .ai-context/doc-notes/3.6.md
</task>

### Allineamento TDM e changelog (M3)
<task tid="3.8">
Title: Allineamento TDM (TurboAI.md), documentazione e Changelog per M3
Objective: allineare TurboAI.md (con incremento di versione), la documentazione e Documentation/Changelog.md alle funzionalità introdotte in M3 (prepare-expert-system, expert-system, mappa architetturale multi-project, co-evoluzione, osservabilità ToLlm, aux-skills.cmd, documenter e plug-in).
Risk: R2
Dependencies: 3.7
Doc impact: none

Actions:
1. Aggiornare `TurboAI.md` (incrementando la versione del documento) e la relativa documentazione per documentare `prepare-expert-system`, `expert-system`, la mappa architetturale scalabile, la regola di co-evoluzione, l'osservabilità `ToLlm`, `aux-skills.cmd` e il ruolo `documenter` con plug-in in `.turbo-ai/aux-skills/documenters/`.
2. Aggiornare `Documentation/Changelog.md` preservando tutte le release storiche e aggiungendo il delta per M3, allineando l'eventuale versione in `.ai-context/Readme.md` (o `.turbo-ai/Readme.md`) secondo `SOLUTION_GOVERNANCE.md`.

Acceptance criteria:
- `TurboAI.md` ha versione incrementata e riflette tutte le novità di M3.
- `Documentation/Changelog.md` conserva tutte le versioni precedenti e include il delta M3.
- `Doc impact: none`.
Out of scope: ulteriori milestone oltre M3.
Rollback: ripristino dei file documentali tramite Git (`git checkout -- <path>`) prima del commit del task.

Target Paths:
- TurboAI.md
- Documentation/Changelog.md

##### Extra Startup Files
- .ai-context/spec/tdm-1.4-ruoli-documenter.md
- .ai-context/doc-notes/3.1.md
- .ai-context/doc-notes/3.2.md
- .ai-context/doc-notes/3.3.md
- .ai-context/doc-notes/3.4.md
- .ai-context/doc-notes/3.5.md
- .ai-context/doc-notes/3.6.md
- .ai-context/doc-notes/3.7.md
</task>

---

## M4 — Stato `bug-hunter-killer` [DETTAGLIATA]

**Obiettivi e specifiche raccolte:**
- **Modalità di stato dedicata (non semplice `aux-skills`):** `bug-hunter-killer` è uno stato vero e proprio della macchina a stati in `tai-state.json` con relativa skill `bug-hunter-killer.md` in `skills/default` (più eventuali override per canale).
- **Flusso "piano alternativo a singolo task" senza alterare il piano principale:** consente di gestire con urgenza un bug o una regressione sospendendo il task corrente del piano principale (salvando stato/contesto di rientro in `tai-state.json`), isolando e risolvendo il bug in modo mirato e riprendendo poi il piano esattamente dal `tid` dove era stato interrotto (oppure invocando `plan-updater` se la diagnosi rivela un impatto strutturale sul piano).
- **Aggiornamento continuo & Allineamento TDM:** documentazione TurboAI, `Documentation/Changelog.md` e **task finale dedicato all'allineamento del TDM (`TurboAI.md`) con incremento di versione** (gestione interruzioni d'emergenza tramite stato `bug-hunter-killer`).

### Definizione dei task di M4
<task tid="4.0">
4.0 - Definizione dei task di M4

Objective: produrre l'handoff `.ai-context/temp/for-plan-updater.md` che definisce i task `4.1...4.k` di M4, pronti per plan-updater (D1-D3 di `.ai-context/spec/tdm-1.4-numerazione-m0.md`). `4.0` non modifica codice né piano.
Risk: R1. Dependencies: 3.n (ultimo task di M3, allineamento TDM) chiuso.
Doc impact: none

Actions:
1. Leggi la bozza di M4 in fondo a questo testo, integrale.
2. Verifica sul codice reale i fatti che la bozza dà per scontati (context-request mirate; non chiedere il piano intero).
3. Controlla le decisioni delle milestone precedenti che M4 deve rispettare e riscrivile per esteso nei task.
4. Scrivi l'handoff nel layout di plan-executor sezione 5: prima riga `tid: 4.0`; Problem = "Definizione dei task di M4"; Suggested plan change = elenco completo dei task `4.1...4.k` in formato plan-common (ultimo task = allineamento TDM e changelog) e cambio dell'intestazione da `[BOZZA ...]` a `[DETTAGLIATA]`; Done = verifiche svolte; Remaining = none; Commit = no.
5. Consegna: ZIP con l'handoff e uno script che esegue `tai-state.py enter-role plan-updater --recover plan-executor`. Nessun advance, nessun commit. Poi sessione nuova.

Acceptance criteria:
- Ogni task proposto è closed-book, con tid `4.1...4.k` crescenti (terzo livello riservato agli inserimenti), `Doc impact`, Target Paths esatti o un task di discovery, `##### Extra Startup Files` come ultima sezione.
- Task di documentazione: un solo plug-in per task (`Role: documenter:<plugin>`), in sequenza dopo la parte che documentano; parti funzionalmente indipendenti in milestone distinte.
- Ogni task è eseguibile in una sessione free tier; altrimenti va spezzato.
- L'handoff comincia con la riga `tid: 4.0`.
Out of scope: scrivere il piano, modificare codice o skill.
Rollback: nessuno (solo file temporanei).

Bozza di M4 (testo integrale)
Intestazione: M4 — Stato `bug-hunter-killer` [BOZZA DA RIFINIRE A FINE M3]

**Obiettivi e specifiche raccolte:**
- **Modalità di stato dedicata (non semplice `aux-skills`):** `bug-hunter-killer` è uno stato vero e proprio della macchina a stati in `tai-state.json` con relativa skill `bug-hunter-killer.md` in `skills/default` (più eventuali override per canale).
- **Flusso "piano alternativo a singolo task" senza alterare il piano principale:** consente di gestire con urgenza un bug o una regressione sospendendo il task corrente del piano principale (salvando stato/contesto di rientro in `tai-state.json`), isolando e risolvendo il bug in modo mirato e riprendendo poi il piano esattamente dal `tid` dove era stato interrotto (oppure invocando `plan-updater` se la diagnosi rivela un impatto strutturale sul piano).
- **Aggiornamento continuo & Allineamento TDM:** documentazione TurboAI, `Documentation/Changelog.md` e **task finale dedicato all'allineamento del TDM (`TurboAI.md`) con incremento di versione** (gestione interruzioni d'emergenza tramite stato `bug-hunter-killer`).

##### Extra Startup Files
- .ai-context/spec/tdm-1.4-numerazione-m0.md
</task>

### Skill bug-hunter-killer in skills/default e override di canale
<task tid="4.1">
4.1 - Skill bug-hunter-killer in skills/default e override di canale

Objective: creare la skill operativa `.turbo-ai/skills/default/bug-hunter-killer.md` e verificare/allineare gli eventuali override di canale per la modalità di emergenza `bug-hunter-killer` (sostituendo il comportamento stub con il flusso mirato di diagnosi, isolamento e risoluzione bug/regressione).
Risk: R2. Dependencies: 4.0.
Doc impact: note

Target Paths:
- .turbo-ai/skills/default/bug-hunter-killer.md
- .turbo-ai/skills/B/bug-hunter-killer.md
- .turbo-ai/skills/C/bug-hunter-killer.md
- .turbo-ai/skills/AB/bug-hunter-killer.md

Actions:
1. Creare `.turbo-ai/skills/default/bug-hunter-killer.md` (inglese tecnico conciso, zero prosa superflua, allineato alle regole di `tai-state.py`, `resolve-skills.py` e `startup-llm-session.py`): definire il ruolo `bug-hunter-killer` per gestire in modo mirato bug o regressioni urgenti senza alterare il piano principale, con raccolta contesto tramite `context-request-*.md` (o `list-files.cmd` / `rg`), patch circoscritta, verifica mirata e gestione del rientro (`.\tais restore` oppure deviazione verso `plan-updater` tramite `.ai-context/temp/for-plan-updater.md` e `.\tais set --role plan-updater --role-recover plan-executor` se emerge un impatto strutturale sul piano).
2. Verificare la risoluzione tramite `.turbo-ai/artifacts/resolve-skills.py` sui canali presenti e aggiungere/aggiornare gli override di canale solo dove necessario per le specificità del canale (senza duplicare inutilmente `default/bug-hunter-killer.md`).
3. Applicare la regola di co-evoluzione architetturale e delle dipendenze di contesto: indicare chiaramente nel task e nella relativa doc-note i confini/moduli/contratti toccati e gli eventuali file di contesto (`##### Extra Startup Files`) per i task successivi.
4. Scrivere `.ai-context/doc-notes/4.1.md` (massimo 15 righe, prima riga `tid: 4.1`, sezioni `## Cosa cambia`, `## Per chi`, `## File e comandi toccati`, `## Decisioni e motivo`, `## Documenti da aggiornare`).

Acceptance criteria:
- `.turbo-ai/skills/default/bug-hunter-killer.md` esiste ed è sintatticamente valido con codifica UTF-8 e fine riga LF.
- `resolve-skills.py` risolve `bug-hunter-killer` senza errori `R01`/`R02`/`R03` sui canali configurati.
- `.ai-context/doc-notes/4.1.md` è presente, ha al più 15 righe e rispetta il formato TDM 1.4 D4.
- PROPAGATE TO 4.2: percorso `.turbo-ai/skills/default/bug-hunter-killer.md`, comportamento di `enter-role bug-hunter-killer` e `restore` in `tai-state.py`, e vincoli di schema v1 di `.ai-context/tai-state.json`.
- PROPAGATE TO 4.7: `.ai-context/doc-notes/4.1.md`.

Out of scope: modificare `tai-state.py`, `startup-llm-session.py`, `plan-apply.py` o `Documentation/Changelog.md`.
Rollback: ripristino dei file creati/modificati tramite `git checkout` / rimozione file non tracciati.

##### Extra Startup Files
- .turbo-ai/artifacts/resolve-skills.py
- .turbo-ai/artifacts/tai-state.py
</task>

### Stato e rientro sul tid sospeso per bug-hunter-killer in tai-state.py
<task tid="4.2">
4.2 - Stato e rientro sul tid sospeso per bug-hunter-killer in tai-state.py

Objective: estendere `.turbo-ai/artifacts/tai-state.py` (schema v1 estensibile con chiavi preservate dopo `KEYS` oppure gestione coerente dello stato di rientro del `tid` sospeso) affinché l'ingresso in `bug-hunter-killer` possa preservare il `tid` interrotto e il ripristino (`restore`) consenta di rientrare sul `tid` sospeso del piano principale senza alterare i task del piano.
Risk: R3. Dependencies: 4.1.
Doc impact: note

Target Paths:
- .turbo-ai/artifacts/tai-state.py

Actions:
1. Mantenere invariate le cinque chiavi obbligatorie dello schema v1 in `KEYS` (`channel`, `role`, `tid`, `role-recover`, `solution-id`) e la conservazione delle chiavi sconosciute/aggiuntive dopo `KEYS` in `canonical()`.
2. Analizzare e implementare in `enter_role` e `restore` il salvataggio e il ripristino del `tid` sospeso quando si entra in `bug-hunter-killer` (ad esempio tramite chiave extra validata nello schema, lasciando vuota la chiave quando non c'è sospensione o dopo `restore`), verificando `guard_executor` sul `tid` ripristinato e mantenendo intatto lo stato (exit 2 con `[TAI-DIAG] ERROR Sxx` e `ACTION` ove previsto) in caso di rifiuto.
3. Preservare il tracciamento deterministico `[TAI-OUTCOME]` su stderr/stdout per le operazioni `enter-role` e `restore`, la scrittura atomica UTF-8 senza BOM con LF e l'uso del comando utente `.\tais`.
4. Scrivere `.ai-context/doc-notes/4.2.md` (massimo 15 righe, prima riga `tid: 4.2`, sezioni `## Cosa cambia`, `## Per chi`, `## File e comandi toccati`, `## Decisioni e motivo`, `## Documenti da aggiornare`).

Acceptance criteria:
- `tai-state.py` valida lo stato, salva il ruolo in `role-recover` e il `tid` sospeso all'ingresso in `bug-hunter-killer` (senza sovrascrivere se già presente salvo esplicita gestione), e con `restore` ripristina `role` e `tid` svuotando i campi di recupero.
- Su rifiuto (exit 2) lo stato su disco rimane invariato.
- `.ai-context/doc-notes/4.2.md` è presente, ha al più 15 righe e rispetta il formato TDM 1.4 D4.
- PROPAGATE TO 4.3: nome esatto della chiave di stato per il `tid` sospeso in `tai-state.py` e comportamento di `restore` / `startup-llm-session.py`.
- PROPAGATE TO 4.7: `.ai-context/doc-notes/4.2.md`.

Out of scope: modificare `Piano-Multi-Task.md`, `Documentation/Changelog.md` o le skill di piano.
Rollback: ripristino di `.turbo-ai/artifacts/tai-state.py` e rimozione di `.ai-context/doc-notes/4.2.md`.

##### Extra Startup Files
- .turbo-ai/artifacts/tai-state.py
- .ai-context/doc-notes/4.1.md
- .turbo-ai/skills/default/bug-hunter-killer.md
- .ai-context/tai-state.json
</task>

### Allineamento avvio sessione e diagnostica per il flusso bug-hunter-killer
<task tid="4.3">
4.3 - Allineamento avvio sessione e diagnostica per il flusso bug-hunter-killer

Objective: allineare `.turbo-ai/artifacts/startup-llm-session.py` affinché la materializzazione delle skill e i controlli di avvio/gate riflettano correttamente la modalità `bug-hunter-killer` e l'eventuale `tid` sospeso/ripristinato, mantenendo i messaggi `[TAI-OUTCOME]` verso `ToLlm.txt`.
Risk: R3. Dependencies: 4.2.
Doc impact: note

Target Paths:
- .turbo-ai/artifacts/startup-llm-session.py

Actions:
1. Verificare `prepare_session_skills`, `task_gate` e `build_manifest_lines` in `.turbo-ai/artifacts/startup-llm-session.py` rispetto alla chiave di `tid` sospeso introdotta in `tai-state.py` (task 4.2) e al ruolo `bug-hunter-killer`.
2. Assicurare che durante la sospensione in `bug-hunter-killer` non scattino falsi errori `N02` quando il task principale è sospeso in modo valido, e che `info_next_task.md` e `[TAI-OUTCOME]` riportino informazioni chiare e deterministiche.
3. Mantenere invariati il limite di profondità `MAX_INCLUDE_DEPTH = 5`, l'errore `S03`, l'inclusione del piano attivo solo per `plan-definer` e `plan-updater` e l'inclusione dell'handoff `.ai-context/temp/for-plan-updater.md` solo per `plan-updater`.
4. Scrivere `.ai-context/doc-notes/4.3.md` (massimo 15 righe, prima riga `tid: 4.3`, sezioni `## Cosa cambia`, `## Per chi`, `## File e comandi toccati`, `## Decisioni e motivo`, `## Documenti da aggiornare`).

Acceptance criteria:
- `startup-llm-session.py` materializza `bug-hunter-killer` e gestisce coerentemente `task_gate` e `[TAI-OUTCOME]` senza regressioni sui ruoli esistenti.
- `.ai-context/doc-notes/4.3.md` è presente, ha al più 15 righe e rispetta il formato TDM 1.4 D4.
- PROPAGATE TO 4.4: regole di interazione tra `bug-hunter-killer`, `restore` e `plan-apply.py` / deviazione verso `plan-updater`.
- PROPAGATE TO 4.7: `.ai-context/doc-notes/4.3.md`.

Out of scope: modificare `tai-state.py`, `plan-apply.py` o `Documentation/Changelog.md`.
Rollback: ripristino di `.turbo-ai/artifacts/startup-llm-session.py` e rimozione di `.ai-context/doc-notes/4.3.md`.

##### Extra Startup Files
- .turbo-ai/artifacts/startup-llm-session.py
- .turbo-ai/artifacts/tai-state.py
- .ai-context/doc-notes/4.2.md
</task>

### Integrazione con plan-apply.py e deviazione strutturale verso plan-updater
<task tid="4.4">
4.4 - Integrazione con plan-apply.py e deviazione strutturale verso plan-updater

Objective: verificare e allineare `.turbo-ai/artifacts/plan-apply.py` quando il flusso `bug-hunter-killer` rivela un impatto strutturale sul piano e richiede una deviazione verso `plan-updater` (con `.ai-context/temp/for-plan-updater.md`), preservando la protezione dei task completati e la numerazione TDM 1.4.
Risk: R2. Dependencies: 4.3.
Doc impact: note

Target Paths:
- .turbo-ai/artifacts/plan-apply.py

Actions:
1. Verificare come `plan-apply.py` gestisce il `tid` corrente e `role-recover` quando l'utente entra in `plan-updater` da `bug-hunter-killer` (`.\tais set --role plan-updater --role-recover plan-executor` oppure `--recover bug-hunter-killer` se il rientro deve passare per la diagnosi/risoluzione del bug).
2. Assicurare che `plan-apply.py` non corrompa o perda il `tid` sospeso e stampi il comando `.\tais set ...` coerente con lo stato risultante, applicando la numerazione TDM 1.4 (task di milestone da `M.1`, terzo livello per inserimenti, `M.0` per definizione milestone) e la protezione dei task già completati.
3. Scrivere `.ai-context/doc-notes/4.4.md` (massimo 15 righe, prima riga `tid: 4.4`, sezioni `## Cosa cambia`, `## Per chi`, `## File e comandi toccati`, `## Decisioni e motivo`, `## Documenti da aggiornare`).

Acceptance criteria:
- `plan-apply.py` valida il piano candidato o `--edits`, rispetta `completed_problems`, rimuove l'handoff solo dopo la scrittura atomica e stampa il comando `.\tais set ...` corretto.
- `.ai-context/doc-notes/4.4.md` è presente, ha al più 15 righe e rispetta il formato TDM 1.4 D4.
- PROPAGATE TO 4.5: esito della verifica e delle modifiche in `tai-state.py`, `startup-llm-session.py` e `plan-apply.py` per la co-evoluzione delle skill di piano.
- PROPAGATE TO 4.7: `.ai-context/doc-notes/4.4.md`.

Out of scope: modificare il piano attivo o `Documentation/Changelog.md`.
Rollback: ripristino di `.turbo-ai/artifacts/plan-apply.py` e rimozione di `.ai-context/doc-notes/4.4.md`.

##### Extra Startup Files
- .turbo-ai/artifacts/plan-apply.py
- .turbo-ai/artifacts/tai-state.py
- .ai-context/doc-notes/4.3.md
</task>

### Co-evoluzione delle skill di piano per bug-hunter-killer e rientro
<task tid="4.5">
4.5 - Co-evoluzione delle skill di piano per bug-hunter-killer e rientro

Objective: allineare le skill di piano (`.turbo-ai/skills/default/plan-common.md`, `plan-executor.md`, `plan-definer.md`, `plan-updater.md`) alle regole di sospensione/ripristino tramite `bug-hunter-killer`, alla numerazione TDM 1.4 D1–D3, all'uso di `.\tais` e alla co-evoluzione della mappa architetturale e delle dipendenze di contesto (`##### Extra Startup Files`).
Risk: R2. Dependencies: 4.4.
Doc impact: note

Target Paths:
- .turbo-ai/skills/default/plan-common.md
- .turbo-ai/skills/default/plan-executor.md
- .turbo-ai/skills/default/plan-definer.md
- .turbo-ai/skills/default/plan-updater.md

Actions:
1. Aggiornare `plan-common.md` e le skill di piano (`plan-executor.md`, `plan-definer.md`, `plan-updater.md`) in inglese tecnico conciso senza introdurre prosa superflua, includendo per esteso le regole TDM 1.4 D1–D6 pertinenti (numerazione `M.1...M.n`, terzo livello per inserimenti, `M.0` per definizione milestone, `Doc impact: none | note` con `.ai-context/doc-notes/<tid>.md` max 15 righe, comandi `.\tais`).
2. Documentare il flusso di sospensione in `bug-hunter-killer` e rientro sul `tid` sospeso (o deviazione verso `plan-updater` con `.ai-context/temp/for-plan-updater.md`), mantenendo la regola di co-evoluzione della mappa architetturale sintetica e di `##### Extra Startup Files` (path espliciti relativi a `TurboAiWorkingRoot`, nessun wildcard, nessun file di avvio automatico).
3. Scrivere `.ai-context/doc-notes/4.5.md` (massimo 15 righe, prima riga `tid: 4.5`, sezioni `## Cosa cambia`, `## Per chi`, `## File e comandi toccati`, `## Decisioni e motivo`, `## Documenti da aggiornare`).

Acceptance criteria:
- Le skill di piano sono coerenti tra loro, espandono correttamente `<include path="default/plan-common.md" />` e non contengono riferimenti obsoleti o comandi errati.
- `.ai-context/doc-notes/4.5.md` è presente, ha al più 15 righe e rispetta il formato TDM 1.4 D4.
- PROPAGATE TO 4.6: elenco dei file e dei comandi verificati per il task documentale con plug-in.
- PROPAGATE TO 4.7: `.ai-context/doc-notes/4.5.md`.

Out of scope: modificare i tool Python in `.turbo-ai/artifacts/` o `Documentation/Changelog.md`.
Rollback: ripristino delle skill modificate in `.turbo-ai/skills/default/` e rimozione di `.ai-context/doc-notes/4.5.md`.

##### Extra Startup Files
- .turbo-ai/skills/default/plan-common.md
- .turbo-ai/skills/default/plan-executor.md
- .turbo-ai/skills/default/plan-definer.md
- .turbo-ai/skills/default/plan-updater.md
- .ai-context/doc-notes/4.4.md
</task>

### Documentazione tecnica di bug-hunter-killer tramite plug-in documenter
<task tid="4.6">
4.6 - Documentazione tecnica di bug-hunter-killer tramite plug-in documenter

Objective: produrre la documentazione tecnica mirata per `bug-hunter-killer` e il rientro sul `tid` sospeso utilizzando un solo plug-in `documenter` (verificando o creando il plug-in dedicato in `.turbo-ai/aux-skills/documenters/` e applicando le regole della skill base `documenter`).
Risk: R1. Dependencies: 4.5.
Role: documenter:bug-hunter-killer
Doc impact: note

Target Paths:
- .turbo-ai/aux-skills/documenters/bug-hunter-killer.md
- .turbo-ai/skills/default/documenter.md

Actions:
1. Verificare `.turbo-ai/skills/default/documenter.md` e creare il plug-in dedicato `.turbo-ai/aux-skills/documenters/bug-hunter-killer.md` con front matter `description:` per la discovery automatica in `startup-llm-session.py` e `.\tais` / `aux-skills.cmd`.
2. Applicare le regole non indebolibili di `documenter.md`: nessun riferimento AI nella documentazione destinata alle solution cliente; un solo plug-in per task documentale (`Role: documenter:bug-hunter-killer`); elencare le doc-notes rilevanti sotto `##### Extra Startup Files`.
3. Scrivere `.ai-context/doc-notes/4.6.md` (massimo 15 righe, prima riga `tid: 4.6`, sezioni `## Cosa cambia`, `## Per chi`, `## File e comandi toccati`, `## Decisioni e motivo`, `## Documenti da aggiornare`).

Acceptance criteria:
- Il plug-in `.turbo-ai/aux-skills/documenters/bug-hunter-killer.md` viene scoperto dinamicamente da `discover_documenter_plugins` con `description:` valorizzata.
- `.ai-context/doc-notes/4.6.md` è presente, ha al più 15 righe e rispetta il formato TDM 1.4 D4.
- PROPAGATE TO 4.7: `.ai-context/doc-notes/4.6.md` e sintesi delle modifiche documentate per l'allineamento finale di M4.

Out of scope: modificare `TurboAI.md` o `Documentation/Changelog.md` (riservati al task finale 4.7).
Rollback: rimozione di `.turbo-ai/aux-skills/documenters/bug-hunter-killer.md` e `.ai-context/doc-notes/4.6.md`.

##### Extra Startup Files
- .turbo-ai/skills/default/documenter.md
- .ai-context/doc-notes/4.1.md
- .ai-context/doc-notes/4.2.md
- .ai-context/doc-notes/4.3.md
- .ai-context/doc-notes/4.4.md
- .ai-context/doc-notes/4.5.md
</task>

### Allineamento TDM (TurboAI.md), versione e Changelog per la chiusura di M4
<task tid="4.7">
4.7 - Allineamento TDM (TurboAI.md), versione e Changelog per la chiusura di M4

Objective: allineare `.turbo-ai/docs/TurboAI.md` (con incremento di versione `TDM-version`), `Documentation/Changelog.md` (nuova sezione release Keep a Changelog preservando lo storico) e `versione-turbo-ai` nel front-matter di `.turbo-ai/Readme.md` secondo `.ai-context/SOLUTION_GOVERNANCE.md` per la chiusura di M4.
Risk: R1. Dependencies: 4.6.
Doc impact: none

Target Paths:
- .turbo-ai/docs/TurboAI.md
- Documentation/Changelog.md
- .turbo-ai/Readme.md

Actions:
1. Aggiornare `.turbo-ai/docs/TurboAI.md` (in particolare la Sezione 12 su stato, ruoli, `bug-hunter-killer`, rientro sul `tid` sospeso, skill e ciclo del `tid`) e incrementare `TDM-version` (da `1.5` a `1.6`) con data `updated: 2026-12-12`.
2. Aggiornare `Documentation/Changelog.md` preservando tutte le release storiche e aggiungendo la nuova sezione per la chiusura di M4 (incremento di versione coerente con la release corrente `1.4.0` -> `1.5.0`, data `2026-12-12`), applicando la governance TurboAI (documentazione del proprio workflow/dogfooding ammessa).
3. Allineare il campo `versione-turbo-ai` nel front-matter di `.turbo-ai/Readme.md` alla versione di `Documentation/Changelog.md` (o alla versione incrementata con `alpha` se `Unreleased`), come prescritto da `.ai-context/SOLUTION_GOVERNANCE.md`.

Acceptance criteria:
- `.turbo-ai/docs/TurboAI.md` ha `TDM-version: 1.6` e descrive accuratamente lo stato `bug-hunter-killer` e il rientro sul `tid` sospeso.
- `Documentation/Changelog.md` contiene la nuova sezione M4 senza alterare le versioni precedenti.
- `.turbo-ai/Readme.md` ha `versione-turbo-ai` allineato a `Documentation/Changelog.md`.

Out of scope: modificare i tool Python in `.turbo-ai/artifacts/` o creare nuovi task di piano.
Rollback: ripristino di `.turbo-ai/docs/TurboAI.md`, `Documentation/Changelog.md` e `.turbo-ai/Readme.md` tramite `git checkout`.

##### Extra Startup Files
- .ai-context/SOLUTION_GOVERNANCE.md
- .turbo-ai/docs/TurboAI.md
- Documentation/Changelog.md
- .turbo-ai/Readme.md
- .ai-context/doc-notes/4.1.md
- .ai-context/doc-notes/4.2.md
- .ai-context/doc-notes/4.3.md
- .ai-context/doc-notes/4.4.md
- .ai-context/doc-notes/4.5.md
- .ai-context/doc-notes/4.6.md
</task>

---

## M5 — App Windows `.NET 11` + `C# 15` + `WebView2` per Automazione Semi-Agentica [SOSPESA E ANNULLATA DA 5.9.2 — RIP]

> **Stato milestone:** i task fino a `5.9.1` restano chiusi; i task `5.9.2`–`5.16` sono annullati (`RIP`) per i vincoli dei termini consumer/robots.txt (vedi `Documentation/Changelog.md`, `Tools/TAIGUI/TAIGUI/Documentation/Changelog.md` e l'archivio tecnico `.ai-context/ZebraVerde/TAIGUI-M5-sospensione-e-propagated.md`). Nessun `PROPAGATE TO` residuo da M5.

**Obiettivi e specifiche raccolte:**
- **Stack tecnologico:** applicazione desktop Windows nativa sviluppata in **.NET 11** e **C# 15** con `Microsoft.Web.WebView2` e best practice aggiornate.
- **Automazione del ciclo di scambio file e `aux-skills`:**
  - Canale Read-Only (`context-request` $\rightarrow$ `ContextBundler` $\rightarrow$ `context-out` $\rightarrow$ allegato e invio automatico).
  - Canale Write/Execute (`patch .zip` + script $\rightarrow$ `ToLlm`) con doppio livello configurabile: **1-Click Approval** (default man-in-the-loop) e **Full Autopilot** (con paracadute di commit Git atomici a fine task e rollback/arresto su errore nei check di `ToLlm`).
  - Automazione dell'iniezione delle `aux-skills` (sostituendo la copia manuale in `Downloads` di `aux-skill.cmd`).
- **Rilevamento input umano (`AwaitingUserDecision`):** se a fine streaming l'LLM non emette artefatti previsti dal protocollo, emissione di avviso sonoro e cambio cromatico ad alto contrasto dell'UI finché l'utente non risponde.
- **Profili multi-provider esterni (`providers/*.json`) e graceful degradation:** selettori download, upload deterministico via CDP `DOM.setFileInputFiles` e controlli prompt/streaming esternalizzati in JSON per aggiornamento a caldo senza ricompilazione; fallback immediato e non bloccante al flusso manuale passthrough in caso di timeout/rottura dei selettori DOM.
- **Aggiornamento continuo & Allineamento TDM:** documentazione TurboAI, `Documentation/Changelog.md` e **task finale dedicato all'allineamento del TDM (`TurboAI.md`) con incremento di versione** (evoluzione operativa semi-agentica tramite host desktop `WebView2`).

### Definizione dei task di M5
<task tid="5.0">
5.0 - Definizione dei task di M5

Objective: produrre l'handoff `.ai-context/temp/for-plan-updater.md` che definisce i task `5.1...5.k` di M5, pronti per plan-updater (D1-D3 di `.ai-context/spec/tdm-1.4-numerazione-m0.md`). `5.0` non modifica codice né piano.
Risk: R1. Dependencies: 4.n (ultimo task di M4, allineamento TDM) chiuso.
Doc impact: none

Actions:
1. Leggi la bozza di M5 in fondo a questo testo, integrale.
2. Verifica sul codice reale i fatti che la bozza dà per scontati (context-request mirate; non chiedere il piano intero).
3. Controlla le decisioni delle milestone precedenti che M5 deve rispettare e riscrivile per esteso nei task.
4. Scrivi l'handoff nel layout di plan-executor sezione 5: prima riga `tid: 5.0`; Problem = "Definizione dei task di M5"; Suggested plan change = elenco completo dei task `5.1...5.k` in formato plan-common (ultimo task = allineamento TDM e changelog) e cambio dell'intestazione da `[BOZZA ...]` a `[DETTAGLIATA]`; Done = verifiche svolte; Remaining = none; Commit = no.
5. Consegna: ZIP con l'handoff e uno script che esegue `tai-state.py enter-role plan-updater --recover plan-executor`. Nessun advance, nessun commit. Poi sessione nuova.

Acceptance criteria:
- Ogni task proposto è closed-book, con tid `5.1...5.k` crescenti (terzo livello riservato agli inserimenti), `Doc impact`, Target Paths esatti o un task di discovery, `##### Extra Startup Files` come ultima sezione.
- Task di documentazione: un solo plug-in per task (`Role: documenter:<plugin>`), in sequenza dopo la parte che documentano; parti funzionalmente indipendenti in milestone distinte.
- Ogni task è eseguibile in una sessione free tier; altrimenti va spezzato.
- L'handoff comincia con la riga `tid: 5.0`.
Out of scope: scrivere il piano, modificare codice o skill.
Rollback: nessuno (solo file temporanei).

Bozza di M5 (testo integrale)
Intestazione: M5 — App Windows `.NET 11` + `C# 15` + `WebView2` per Automazione Semi-Agentica [BOZZA DA RIFINIRE A FINE M4]

**Obiettivi e specifiche raccolte:**
- **Stack tecnologico:** applicazione desktop Windows nativa sviluppata in **.NET 11** e **C# 15** con `Microsoft.Web.WebView2` e best practice aggiornate.
- **Automazione del ciclo di scambio file e `aux-skills`:**
  - Canale Read-Only (`context-request` $\rightarrow$ `ContextBundler` $\rightarrow$ `context-out` $\rightarrow$ allegato e invio automatico).
  - Canale Write/Execute (`patch .zip` + script $\rightarrow$ `ToLlm`) con doppio livello configurabile: **1-Click Approval** (default man-in-the-loop) e **Full Autopilot** (con paracadute di commit Git atomici a fine task e rollback/arresto su errore nei check di `ToLlm`).
  - Automazione dell'iniezione delle `aux-skills` (sostituendo la copia manuale in `Downloads` di `aux-skill.cmd`).
- **Rilevamento input umano (`AwaitingUserDecision`):** se a fine streaming l'LLM non emette artefatti previsti dal protocollo, emissione di avviso sonoro e cambio cromatico ad alto contrasto dell'UI finché l'utente non risponde.
- **Profili multi-provider esterni (`providers/*.json`) e graceful degradation:** selettori download, upload deterministico via CDP `DOM.setFileInputFiles` e controlli prompt/streaming esternalizzati in JSON per aggiornamento a caldo senza ricompilazione; fallback immediato e non bloccante al flusso manuale passthrough in caso di timeout/rottura dei selettori DOM.
- **Aggiornamento continuo & Allineamento TDM:** documentazione TurboAI, `Documentation/Changelog.md` e **task finale dedicato all'allineamento del TDM (`TurboAI.md`) con incremento di versione** (evoluzione operativa semi-agentica tramite host desktop `WebView2`).

##### Extra Startup Files
- .ai-context/spec/tdm-1.4-numerazione-m0.md
</task>

### Scaffold TAIGUI (.NET 11, C# 15) e launcher di sviluppo
<task tid="5.1">
Scaffold TAIGUI (.NET 11, C# 15) e launcher di sviluppo
Objective: esistono tre progetti (Core senza UI, shell WPF con WebView2, test) che compilano e passano il test, e `.turbo-ai/taigui.cmd` avvia la shell passandole la root.
Risk: R1. Dependencies: 5.0 chiuso. Doc impact: note
Conv. M5: `.cs` e `.csproj` CRLF con riga di copyright `© 2026 Stefano Vesco (IK0VCK) - CatSW. All rights reserved.`; `.json`, `.md`, `.py` LF; `.cmd` CRLF con `chcp 65001`, `PYTHONUTF8=1` e header copyright/licenza MIT/Version come gli altri `.cmd`; stack C# 15 su .NET 11 (C# 15 è il linguaggio predefinito di `net11.0`: non impostare `LangVersion`); nuovo codice solo sotto `Tools/TAIGUI/` (cartella della solution `TAIGUI`, in assoluto `C:\Repo\CatSW\TurboAI\Tools\TAIGUI`; nome fissato dal proprietario); Core `net11.0`, shell `net11.0-windows`, test `net11.0`; niente Native AOT (WPF non lo supporta); test xunit.v3; ContextBundler resta `net10.0` e non si tocca.
Actions:
1. Ambiente (riporta in ToLlm): `dotnet --list-sdks` deve contenere una 11.x, altrimenti fermati e chiedi all'utente di installarla (non scaricare nulla). Se esiste un `global.json` che fissa un SDK 10, segnalalo e non modificarlo senza chiedere. Se `Tools/TAIGUI` esiste già, fermati e chiedi.
2. `.gitignore` in root: con `rg -n "artifacts" .gitignore` verifica se `Tools/TAIGUI/artifacts/` è ignorato; se no, aggiungi quella riga (se `.gitignore` non esiste in root, chiedi).
3. Crea `Tools/TAIGUI/Directory.Build.props` con lo schema di quello di ContextBundler (file in Extra): `ArtifactsRoot=$(MSBuildThisFileDirectory)artifacts\`, `BaseOutputPath=$(ArtifactsRoot)bin\$(MSBuildProjectName)\`, `BaseIntermediateOutputPath=$(ArtifactsRoot)obj\$(MSBuildProjectName)\`, `PublishDir=$(ArtifactsRoot)publish\`, `AppendTargetFrameworkToOutputPath=false`, `AppendRuntimeIdentifierToOutputPath=false`.
4. Crea `Tools/TAIGUI/TAIGUI.Core/TAIGUI.Core.csproj` (`net11.0`, ImplicitUsings, Nullable enable, Copyright) e `AppInfo.cs` con `public const string Name = "TAIGUI";`.
5. Crea `Tools/TAIGUI/TAIGUI/TAIGUI.csproj`: `OutputType WinExe`, `net11.0-windows`, `UseWPF true`, ImplicitUsings, Nullable enable, ProjectReference a Core, PackageReference `Microsoft.Web.WebView2` all'ultima versione stabile (no preview; riporta la versione). Niente `PublishAot`, niente `Microsoft.Web.WebView2.DevToolsProtocolExtension` (deprecato). `App.xaml`, `App.xaml.cs`, `MainWindow.xaml(.cs)`: WebView2 a sinistra, colonna destra vuota di 320 px con testo "TAIGUI"; user data folder di WebView2 in `%LOCALAPPDATA%\TAIGUI\WebView2` (mai dentro il repo); naviga a `about:blank`. Argomento `--root <path>` obbligatorio, mostrato nel titolo; se assente, messaggio ed exit 2. Argomento `--selftest-start`: attende `CoreWebView2InitializationCompleted` e termina con exit 0 entro 20 s (exit 1 altrimenti).
6. Crea `Tools/TAIGUI/TAIGUI.Tests/TAIGUI.Tests.csproj` modellato su ContextBundler.Tests (file in Extra) con `net11.0`, ProjectReference a Core e un test che verifica `AppInfo.Name`. Se il restore fallisce per le versioni dei pacchetti di test, usa le ultime stabili e riportale.
7. Nella cartella `Tools/TAIGUI` esegui `dotnet new sln -n TAIGUI` e aggiungi i tre progetti (formato predefinito dell'SDK, `.sln` o `.slnx`: riporta il nome effettivo).
8. Crea `.turbo-ai/taigui.cmd` (v1.0): calcola la root come cartella padre di `%~dp0`; se esiste `Tools\TAIGUI\artifacts\publish\TAIGUI.exe` lo avvia con `--root "<root>"`, altrimenti esegue `dotnet run --project Tools\TAIGUI\TAIGUI\TAIGUI.csproj -c Release -- --root "<root>"`.
9. Doc-note `.ai-context/doc-notes/5.1.md`: layout, comando di publish per l'utente `dotnet publish Tools\TAIGUI\TAIGUI\TAIGUI.csproj -c Release -r win-x64 --self-contained false`, WebView2 user data fuori dal repo, ContextBundler invariato.
Acceptance criteria:
- `dotnet build` dei tre `.csproj` in Release: 0 errori, 0 warning nuovi.
- L'eseguibile di test `Tools/TAIGUI/artifacts/bin/TAIGUI.Tests/Release/TAIGUI.Tests.exe` passa (non dipendere da `dotnet test`; riporta se funziona).
- `TAIGUI.exe --root <root> --selftest-start` termina con exit 0.
- `git status --short` non mostra modifiche sotto `Tools/ContextBundler`; i file nuovi sono solo quelli elencati più `.gitignore` se serviva.
- PROPAGATE TO 5.2: nome effettivo della solution, versione di `Microsoft.Web.WebView2`, SDK .NET 11 in uso.
Out of scope: logica di shell, profili, Native AOT, modifiche a ContextBundler.
Rollback: elimina `Tools/TAIGUI`, `.turbo-ai/taigui.cmd` e la riga aggiunta a `.gitignore`.
##### Extra Startup Files
- Tools/ContextBundler/Directory.Build.props
- Tools/ContextBundler/ContextBundler.Tests/ContextBundler.Tests.csproj
- .turbo-ai/process-from-llm.cmd
</task>

### Core: opzioni, cartella Downloads e classificatore degli artefatti
<task tid="5.2">
Quello che il 5.2 deve sapere dal 5.1:
Solution: TAIGUI.slnx
Microsoft.Web.WebView2: 1.0.4370.26
SDK .NET in uso: 11.0.101

Core: opzioni, cartella Downloads e classificatore degli artefatti
Objective: Core espone `ShellOptions` e `ArtifactClassifier`, coerenti con ciò che il watcher Python già fa, coperti da test.
Risk: R1. Dependencies: 5.1. Doc impact: none
Conv. M5: `.cs` CRLF con riga di copyright `© 2026 Stefano Vesco (IK0VCK) - CatSW. All rights reserved.`; `.json`, `.md`, `.py` LF; codice sotto `Tools/TAIGUI/`; Core `net11.0`; test xunit.v3 eseguiti da `Tools/TAIGUI/artifacts/bin/TAIGUI.Tests/Release/TAIGUI.Tests.exe`; build per `.csproj`.
Actions:
1. Leggi i file in Extra e riporta in ESITO: (a) come il watcher risolve la cartella Downloads; (b) i pattern esatti dei nomi che lancia; (c) la regola di stabilità del file; (d) la normalizzazione dei nomi "adornati" (es. `FromLlm-x (1).zip`).
2. `Tools/TAIGUI/TAIGUI.Core/ShellOptions.cs`: parsing di `--root <path>` (obbligatorio; esistono `<root>/.turbo-ai` e `<root>/.ai-context`), `--downloads <path>` (solo test e selftest; default = risoluzione (a) replicata in C#), `--selftest <nome>`. Derivati: `TurboAiDir`, `AuxSkillsDir`, `HistoryDir`, `StatePath` (`<root>/.ai-context/tai-state.json`), `PendingDir` (`%LOCALAPPDATA%\TAIGUI\pending`), `UserDataDir` (`%LOCALAPPDATA%\TAIGUI\WebView2`), `MaxArtifactBytes` (25 MB). Nessun path di repo o utente hardcoded.
3. `Tools/TAIGUI/TAIGUI.Core/ArtifactClassifier.cs`: `Classify(fileName)` restituisce `ContextRequest`, `FromLlmZip`, `FromLlmScript`, `FromCScript` o `Unknown`, con pattern (b) e normalizzazione (d), case-insensitive.
4. Test in `Tools/TAIGUI/TAIGUI.Tests/`: opzioni valide e non valide, nomi adornati, falsi positivi (`context-request.txt`, `notes-FromLlm.zip`).
Acceptance criteria:
- I pattern in C# coincidono con quelli del watcher; l'eventuale differenza è motivata in ESITO.
- Build e test PASS.
- PROPAGATE TO 5.5: (a), (b), (d) come riportati in ESITO. PROPAGATE TO 5.6: regola di stabilità (c).
Out of scope: watcher di file, WebView2, UI.
Rollback: elimina i file creati.
##### Extra Startup Files
- .turbo-ai/artifacts/from-llm-watcher.py
- .turbo-ai/from-llm-watcher.json
- .turbo-ai/artifacts/process-from-llm.py
</task>

### [Extra-Milestone] Fix attributi BundleFormatVersion 3 nella skill Canale C
<task tid="5.2.1">
[Extra-Milestone] Fix attributi BundleFormatVersion 3 e allineamento skill Canale C
Nota di perimetro: task estemporaneo extra-milestone (intervento correttivo sul framework TurboAI emerso durante M5, fuori dal perimetro del tool TAIGUI).
Objective: correggere `.turbo-ai/skills/C/turbo-core.md` affinché il formato `<<<FILE ...>>>` usi l'ordine attributi `path="..." bytes="..." sha256="..."` compatibile con `GeneraZip` e `ContextBundler`, allineare i disallineamenti residui rispetto a `.turbo-ai/skills/B/turbo-core.md`, e registrare l'intervento nel Changelog di TurboAI (`Documentation/Changelog.md`).
Risk: R1. Dependencies: 5.2. Doc impact: none
Actions:
1. Ispeziona `.turbo-ai/skills/C/turbo-core.md` (§6.3, §6.4, §6.6 e header di esempio `# ContextBundler`): sostituisci `<<<FILE bytes="N" path="relative/path" sha256="hex">>>` e `<<<FILE bytes="..." path="..." sha256="...">>>` con `<<<FILE path="..." bytes="..." sha256="...">>>` coerente con `ContextBundler`, `GeneraZip` e `.turbo-ai/docs/TurboAI.md` (aggiornando anche l'esempio `# ContextBundler V1.5.0.0` e mantenendo il marker `# Generated by Channel C - description: <description>`).
2. Verifica con `rg -n "<<<FILE bytes=" .turbo-ai` che non restino altre occorrenze errate nelle skill/artefatti di TurboAI.
3. Confronta `.turbo-ai/skills/C/turbo-core.md` con `.turbo-ai/skills/B/turbo-core.md` e allinea i disallineamenti comuni senza alterare la consegna Canale C (es. §3.2 `.turbo-ai/skills/` invece di `.turbo-ai/docs/`, gestione esplicita del blocco `TAI-DIAGNOSTICS` in `At startup`, abbreviazione `cr`, regola comandi `.\tais` e avvertenza su `::` in PowerShell). Incrementa `version` e `updated` nel front-matter.
4. Aggiorna `Documentation/Changelog.md` (Changelog di TurboAI sotto `## [Unreleased]`, da non confondere con `Tools/TAIGUI/TAIGUI/Documentation/Changelog.md`) con una breve nota correttiva per la rettifica del formato `<<<FILE path="..." bytes="..." sha256="...">>>` e l'allineamento del Canale C, verificando `versione-turbo-ai` in `.turbo-ai/Readme.md` secondo `.ai-context/SOLUTION_GOVERNANCE.md`.
Acceptance criteria:
- Nessuna occorrenza residua di `<<<FILE bytes=` in `.turbo-ai/skills/C/turbo-core.md` (e nelle altre skill di `.turbo-ai/`).
- Nessun disallineamento residuo tra `skills/C/turbo-core.md` e `skills/B/turbo-core.md` sulle regole comuni di sessione/strumenti.
- `Documentation/Changelog.md` riporta la breve menzione dell'intervento correttivo `5.2.1` sotto `## [Unreleased]` (LF).
Out of scope: modifiche a `Tools/TAIGUI/` o a `Tools/TAIGUI/TAIGUI/Documentation/Changelog.md`, modifiche alla logica di `plan-apply.py` (task `5.2.2`).
Rollback: `git restore` dei file modificati.
##### Extra Startup Files
- .turbo-ai/skills/C/turbo-core.md
- .turbo-ai/skills/B/turbo-core.md
- Documentation/Changelog.md
- .turbo-ai/Readme.md
</task>

### [Extra-Milestone] Modificabilità del tid corrente non eseguito da plan-updater
<task tid="5.2.2">
[Extra-Milestone] Modificabilità del tid corrente non eseguito da plan-updater
Nota di perimetro: task estemporaneo extra-milestone (intervento correttivo sul framework TurboAI emerso durante M5, fuori dal perimetro del tool TAIGUI).
Objective: consentire a `plan-updater` e `plan-apply.py` di modificare direttamente il `tid` corrente quando non è ancora stato eseguito (anche in presenza di handoff), riservando la creazione di nuovi `tid` (`X.1`) ai casi in cui serve un nuovo task o esiste lavoro parziale già completato, allineando tutte le skill core dei canali, le skill in `default/`, i test, il TDM e il Changelog di TurboAI (`Documentation/Changelog.md`).
Risk: R2. Dependencies: 5.2.1. Doc impact: none
Actions:
1. Discovery mirata: esegui `rg -n "with a handoff|completed_problems|tid <=|for-plan-updater|X\.1" .turbo-ai ToolsTests` per individuare tutti i file coinvolti (in particolare i test sotto `ToolsTests/`) e acquisisci quelli mancanti con `context-request` / Canale C.
2. Aggiorna `.turbo-ai/artifacts/plan-apply.py` (e i test in `ToolsTests/`):
   - i task già chiusi (`tid < current`) restano non modificabili;
   - il task corrente (`tid == current`) è modificabile da `plan-updater` anche con handoff quando non è stato eseguito (es. `Done` assente/`none` o revisione diretta di `X`), mentre resta protetto solo se `X` ha lavoro già completato che richiede un task `X.n` di completamento;
   - quando l'handoff su `X` aggiorna `X` stesso senza inserire nuovi task `X.1...` dopo `X`, il comando stampato da `plan-apply.py` mantiene `--tid X` (o indica `.\tais restore` per tornare a `plan-executor` su `X`), avanzando a `X.1` solo quando sono stati inseriti nuovi task dopo `X`.
3. Verifica e aggiorna `.turbo-ai/skills/default/plan-updater.md`, `.turbo-ai/skills/default/plan-executor.md` e tutte le skill core dei canali e di `default/` (`.turbo-ai/skills/B/turbo-core.md`, `.turbo-ai/skills/AB/turbo-core.md`, `.turbo-ai/skills/C/turbo-core.md`, `.turbo-ai/skills/default/plan-common.md`, `.turbo-ai/skills/default/plan-definer.md`, `.turbo-ai/skills/default/bug-hunter-killer.md`): assicurati che la regola sia coerente ovunque (il `tid` corrente non eseguito è modificabile da `plan-updater`; un nuovo `tid` si crea solo se serve un nuovo task o un completamento). Incrementa `version` e `updated` nelle skill modificate.
4. Aggiorna `.turbo-ai/docs/TurboAI.md` e `Documentation/Changelog.md` (Changelog di TurboAI sotto `## [Unreleased]`, da non confondere con `Tools/TAIGUI/TAIGUI/Documentation/Changelog.md`) con una breve menzione della rettifica `5.2.2`, mantenendo coerente `.turbo-ai/Readme.md` secondo `.ai-context/SOLUTION_GOVERNANCE.md`.
5. Esegui la suite di test di `plan-apply.py` e verifica `extract-next-task.py --diagnose` (0 errori).
Acceptance criteria:
- Tutti i test unitari (esistenti + nuovi casi: modifica diretta di `tid == current` con handoff e `Done: none`, blocco invariato su `tid < current`, inserimento `X.1` quando serve un nuovo task) PASS.
- Tutte le skill core dei canali (`B`, `AB`, `C`) e `default/` risultano verificate e coerenti con la regola.
- `.turbo-ai/docs/TurboAI.md` e `Documentation/Changelog.md` (sezione `## [Unreleased]`, LF) aggiornati con breve menzione dell'intervento correttivo.
Out of scope: modifiche al codice di `Tools/TAIGUI/` o a `Tools/TAIGUI/TAIGUI/Documentation/Changelog.md`.
Rollback: `git restore` dei file modificati.
##### Extra Startup Files
- .turbo-ai/artifacts/plan-apply.py
- .turbo-ai/skills/default/plan-updater.md
- .turbo-ai/skills/default/plan-executor.md
- .turbo-ai/skills/default/plan-common.md
- .turbo-ai/skills/default/plan-definer.md
- .turbo-ai/skills/default/bug-hunter-killer.md
- .turbo-ai/skills/B/turbo-core.md
- .turbo-ai/skills/AB/turbo-core.md
- .turbo-ai/skills/C/turbo-core.md
- .turbo-ai/docs/TurboAI.md
- Documentation/Changelog.md
- .turbo-ai/Readme.md
</task>

### Profili provider JSON con ricarica a caldo
<task tid="5.3">
Profili provider JSON con ricarica a caldo
Objective: Core carica, valida e ricarica a caldo i profili `providers/*.json`, senza ricompilare né ripubblicare.
Risk: R1. Dependencies: 5.1. Doc impact: note
Conv. M5: `.cs` CRLF con riga di copyright `© 2026 Stefano Vesco (IK0VCK) - CatSW. All rights reserved.`; `.json`, `.md` LF; codice sotto `Tools/TAIGUI/`; Core `net11.0`; test xunit.v3; per `Tools/TAIGUI/TAIGUI/Documentation/Changelog.md` fornisci all'utente il solo delta sintetico (Keep a Changelog 1.1.0, sotto `## [Unreleased]` -> `### Added`) senza leggere né allegare il file.
Actions:
1. Schema v1 (tutte le chiavi tranne `schemaVersion`, `providerName`, `chatUrl` hanno default):
   - `schemaVersion` (1), `providerName`, `chatUrl` (https), `allowedHosts` (default: host di `chatUrl`).
   - `downloadDetection`: `selectors` (CSS), `attributePatterns` (regex).
   - `uploadMechanism`: `fileInputSelector` (CSS), `openUploadSelector` (CSS o null).
   - `promptControls`: `inputSelector`, `sendSelector`, `streamingIndicatorSelector`, `completedIndicatorSelector` (null ammesso).
   - `autoSendText` (default `Allegato.`), `timeouts`: `stepMs` 8000, `streamEndDebounceMs` 1200, `artifactGraceMs` 4000.
2. `ProviderProfileLoader` in Core: legge `*.json` da due cartelle, quella accanto all'eseguibile (`providers/`, copiata in output con `CopyToOutputDirectory`) e `%LOCALAPPDATA%\TAIGUI\providers`; a parità di nome file vince la seconda. Un profilo non valido produce un errore di validazione con file e chiave, non un'eccezione, e non blocca gli altri. `FileSystemWatcher` con debounce 500 ms ricarica e notifica `ProfilesChanged`. Le regex vengono compilate in validazione.
3. Aggiungi in `Tools/TAIGUI/TAIGUI/providers/` solo `_template.json`: profilo di esempio con selettori segnaposto, `providerName` "TEMPLATE" e `chatUrl` `https://example.invalid/`, ignorato dal selettore di profilo (nome che inizia con `_`).
4. Test: profilo valido, chiavi mancanti con default, regex invalida, override utente, ricarica dopo modifica del file.
5. Doc-note `.ai-context/doc-notes/5.3.md`: schema, cartelle, regola di override.
6. Fornisci all'utente il solo delta sintetico (Keep a Changelog 1.1.0, LF, da inserire in cima sotto `## [Unreleased]` -> `### Added`) per `ProviderProfileLoader`, schema profili v1, ricarica a caldo e `_template.json`.
Acceptance criteria:
- Build e test PASS.
- Un profilo rotto non impedisce il caricamento degli altri.
- Delta sintetico per `Tools/TAIGUI/TAIGUI/Documentation/Changelog.md` (sotto `## [Unreleased]`) fornito all'utente senza allegare il file.
- PROPAGATE TO 5.4, 5.5, 5.7, 5.9: schema v1 come sopra, `allowedHosts`, `timeouts`, `autoSendText`.
Out of scope: uso dei profili nel browser, selettori reali dei provider (5.9).
Rollback: elimina i file creati.
##### Extra Startup Files
- Documentation/bozze-idee/ZebraVerde/architettura_shell_net_10_webview2_evoluzione_tecnica_turboai.md
</task>

### Spike upload via CDP (go/no-go)
<task tid="5.4">
Spike upload via CDP (go/no-go)
Objective: stabilire con una prova eseguibile se `DOM.setFileInputFiles`, chiamato con `CoreWebView2.CallDevToolsProtocolMethodAsync`, popola un `<input type="file">` con un file locale; produrre la classe `Uploader` se funziona.
Risk: R2. Dependencies: 5.2. Doc impact: none
Conv. M5: `.cs` CRLF con riga di copyright `© 2026 Stefano Vesco (IK0VCK) - CatSW. All rights reserved.`; `.json`, `.md`, `.html` LF; codice sotto `Tools/TAIGUI/`; shell `net11.0-windows`; niente `Microsoft.Web.WebView2.DevToolsProtocolExtension` (deprecato); gli argomenti da riga di comando sono quelli di `ShellOptions` (5.2: `--root`, `--downloads`, `--selftest <nome>`). Per `Tools/TAIGUI/TAIGUI/Documentation/Changelog.md` fornisci all'utente il solo delta sintetico (Keep a Changelog 1.1.0, sotto `## [Unreleased]`) senza leggere né allegare il file.
Actions:
1. Crea `Tools/TAIGUI/TAIGUI/selftest/upload-test.html` (copiato in output): `<input type="file" id="f">` con listener `change` che scrive in `document.title` il numero di file e il nome del primo.
2. Crea `Uploader` nella shell, con `UploadAsync(string cssSelector, string absolutePath)`: sequenza CDP da provare in quest'ordine, fermandosi alla prima che funziona: `DOM.getDocument` e `DOM.querySelector` per ottenere `nodeId`, poi `DOM.setFileInputFiles` con `files` e `nodeId`; se serve, `DOM.enable` prima; in alternativa `objectId` ottenuto da `Runtime.evaluate` (`returnByValue` false). Il path è assoluto e verificato esistente prima della chiamata.
3. Modalità `--selftest upload`: carica `upload-test.html`, genera un file temporaneo, chiama `Uploader`, poi con `ExecuteScriptAsync` controlla `files.length == 1`, il nome del file e il titolo aggiornato dal `change`. Exit 0 se tutto coincide, 1 altrimenti, con il dettaglio su stdout.
4. Esito NO-GO ammesso: se nessuna variante popola l'input, documenta le evidenze in ESITO, non implementare alternative e consegna un handoff al plan-updater con le opzioni (A: iniezione di un `File` via `DataTransfer` con contenuto base64 a blocchi tramite `ExecuteScriptAsync`, con limite di dimensione; B: altra via da valutare con l'utente).
5. Fornisci all'utente il solo delta sintetico (Keep a Changelog 1.1.0, LF, da inserire in cima sotto `## [Unreleased]`) con l'esito dello spike (`Uploader` / `upload-test.html` o stato NO-GO).
Acceptance criteria:
- `--selftest upload` exit 0 con evidenza in ToLlm (variante CDP funzionante) oppure NO-GO documentato come sopra.
- Build PASS.
- PROPAGATE TO 5.9, 5.10, 5.11, 5.12: variante CDP funzionante (`nodeId` o `objectId`), se serve `DOM.enable`, limiti osservati di dimensione.
- Delta sintetico per `Tools/TAIGUI/TAIGUI/Documentation/Changelog.md` (sotto `## [Unreleased]`) fornito all'utente senza allegare il file.
Out of scope: provider reali, profili, UI, invio del prompt.
Rollback: elimina `Uploader`, `selftest/upload-test.html` e la modalità di selftest.
##### Extra Startup Files
- Documentation/bozze-idee/ZebraVerde/architettura_shell_net_10_webview2_evoluzione_tecnica_turboai.md
</task>

### Chiusura di 5.4: advance e commit dello spike upload
<task tid="5.4.1">
Chiusura di 5.4: advance e commit dello spike upload
Nota di perimetro: task di completamento di 5.4 (lavoro già eseguito e verificato in una sessione precedente; nessuna modifica di codice).
Objective: chiudere 5.4 con `tai-state.py advance`, `git add` dello scope verificato, commit e `check-commit`.
Risk: R1. Dependencies: 5.4. Doc impact: none
Done: 5.4 completato e verificato (build, regressione 5.1 e selftest upload PASS). `advance` e commit non ancora eseguiti.
Remaining: Solo la chiusura di 5.4: `tai-state.py advance`, `git add` dello scope verificato, commit con tag 5.4 e `check-commit`, dopo il rientro in plan-executor. Nessuna modifica di codice.
Commit (partial work committed): no
Uncommitted files (dall'handoff di 5.4):
- ` M Tools/TAIGUI/TAIGUI/App.xaml.cs`
- ` M Tools/TAIGUI/TAIGUI/MainWindow.xaml.cs`
- ` M Tools/TAIGUI/TAIGUI/TAIGUI.csproj`
- `?? Tools/TAIGUI/TAIGUI/UploadSelfTest.cs`
- `?? Tools/TAIGUI/TAIGUI/Uploader.cs`
- `?? Tools/TAIGUI/TAIGUI/selftest/`
Actions:
1. Esegui `git status --short` e confronta con l'elenco sopra: lo scope del commit è quello elencato più l'eventuale delta già applicato dall'utente a `Tools/TAIGUI/TAIGUI/Documentation/Changelog.md`; segnala ogni altro file modificato senza includerlo in silenzio.
2. Consegna lo ZIP di chiusura secondo plan-executor: `tai-state.py advance`, `git add` dei soli file dello scope, messaggio di commit sullo spike upload CDP di 5.4 con il tag che stampa `.\tais tag`, poi `check-commit`.
Acceptance criteria:
- Commit creato e `check-commit` PASS.
- `git status --short` non mostra più i file dello scope.
- Nessuna modifica di codice.
Out of scope: modifiche a `Tools/TAIGUI/` oltre al commit dei file già verificati.
Rollback: `git revert` del commit.
##### Extra Startup Files
- nessuno
</task>

### Intercettazione dei download e gate di approvazione
<task tid="5.5">
Intercettazione dei download e gate di approvazione
Objective: la shell cattura i download della chat, li classifica e li instrada secondo `ApprovalPolicy`, senza mai estrarre né eseguire: i file approvati finiscono nella cartella Downloads, dove il watcher Python esistente li elabora.
Risk: R2. Dependencies: 5.2, 5.3. Doc impact: note
Conv. M5: `.cs` CRLF con riga di copyright `© 2026 Stefano Vesco (IK0VCK) - CatSW. All rights reserved.`; codice sotto `Tools/TAIGUI/`; Core `net11.0`, shell `net11.0-windows`; test xunit.v3. `ArtifactClassifier` e `ShellOptions` (5.2) e il profilo con `allowedHosts` (5.3) esistono già. Per `Tools/TAIGUI/TAIGUI/Documentation/Changelog.md` fornisci all'utente il solo delta sintetico (Keep a Changelog 1.1.0, sotto `## [Unreleased]`) senza leggere né allegare il file.
Actions:
1. Core: `ApprovalMode { OneClick (default), Autopilot }`, `ApprovalDecision { AutoApprove, AskUser, Reject, PassThrough }`, `ApprovalPolicy.Decide(kind, mode, hostAllowed, sizeBytes)`: `Unknown` dà PassThrough; host non consentito o dimensione oltre `MaxArtifactBytes` dà Reject; `ContextRequest` dà AutoApprove in ogni modalità; `FromLlmZip`, `FromLlmScript`, `FromCScript` danno AskUser in OneClick e AutoApprove in Autopilot (la selezione di Autopilot arriva in 5.13, la policy e i test la prevedono già).
2. Shell: `DownloadInterceptor` su `CoreWebView2.DownloadStarting`. Host consentito se l'host di `CoreWebView2.Source` è in `allowedHosts` del profilo attivo. AutoApprove: `e.ResultFilePath` nella cartella Downloads con il nome originale e `e.Handled = true`. AskUser: scarica in `PendingDir` (`Handled = true`); a download completato (`StateChanged`) emette `PendingArtifact(path, kind, size, entries)` dove `entries` sono i soli nomi delle voci ZIP letti con `ZipFile.OpenRead` (mai estrarre). `Approve()` sposta il file in Downloads (se il nome esiste, suffisso `-N` prima dell'estensione), `Reject()` lo elimina. PassThrough non tocca `e` (comportamento predefinito del browser); Reject imposta `e.Cancel = true`.
3. Test Core su policy e nome unico. Modalità `--selftest download`: `HttpListener` su `127.0.0.1` porta libera che serve come attachment `FromLlm-selftest.zip` (ZIP minimo in memoria) e `context-request-selftest.md`; pagina locale con i due link cliccati via `ExecuteScriptAsync`; profilo di test che consente `127.0.0.1`; sempre con `--downloads <cartella temporanea>`. Attesi: la context-request arriva nella cartella temporanea senza interazione; lo ZIP passa da `PendingDir` e dopo `Approve()` programmatico arriva nella cartella temporanea. Exit 0 o 1.
4. Doc-note `.ai-context/doc-notes/5.5.md`: regole del gate, tetto 25 MB, host consentiti, anteprima delle voci.
5. Fornisci all'utente il solo delta sintetico (Keep a Changelog 1.1.0, LF, da inserire in cima sotto `## [Unreleased]`) con `ApprovalPolicy`, `DownloadInterceptor` e `--selftest download`.
Acceptance criteria:
- Build e test PASS; `--selftest download` exit 0.
- Durante i test non compare alcun file nella vera cartella Downloads (verifica prima e dopo).
- PROPAGATE TO 5.8, 5.10, 5.12, 5.13: firma di `ApprovalPolicy.Decide`, eventi `PendingArtifact`, metodi `Approve` e `Reject`.
- Delta sintetico per `Tools/TAIGUI/TAIGUI/Documentation/Changelog.md` (sotto `## [Unreleased]`) fornito all'utente senza allegare il file.
Out of scope: ToLlm, upload, pannello UI, Autopilot.
Rollback: elimina i file creati.
##### Extra Startup Files
- .turbo-ai/from-llm-watcher.json
- .turbo-ai/artifacts/from-llm-watcher.py
</task>

### [Extra-Milestone] Auto-rename dei download AI Studio (Canale C): script e watcher
<task tid="5.5.1">
[Extra-Milestone] Auto-rename dei download AI Studio (Canale C): script e watcher
Nota di perimetro: task estemporaneo extra-milestone (intervento sul framework TurboAI emerso durante M5, fuori dal perimetro del tool TAIGUI). Ordine di esecuzione: 5.5 -> 5.5.1 -> 5.5.2 -> 5.6.
Objective: Google AI Studio salva i blocchi di codice solo come `ai_studio_code.<ext>` (`py`, `txt`, `md`; con duplicati `ai_studio_code (1).py`...), e oggi l'utente li rinomina a mano in `FromC-<description>.py` o `context-request-<short-description>.md`. Il watcher di Downloads riconosce questi file, legge il nome di destinazione da un marker scritto dal modello nelle prime righe, rinomina in sicurezza (tenendo il duplicato più recente ed eliminando i più vecchi dello stesso target) e lascia partire il flusso esistente.
Risk: R3 (rename e unlink nella cartella Downloads dell'utente). Dependencies: 5.5. Doc impact: note
Conv.: `.py` e `.md` LF, UTF-8 senza BOM; intestazione copyright/licenza/Version come gli altri `.py` di `.turbo-ai/artifacts/`; solo libreria standard; stdout UTF-8 (`reconfigure`); path derivati dalla posizione dello script, nessun path hardcoded. I test non toccano mai la vera Downloads (solo directory temporanee).
Formato del marker (fissato qui, usato da 5.5.2):
- `.txt` e `.md` (context-request): front matter nelle prime righe del file, `---` / `filename: context-request-<short-description>.md` / `---`, poi `# files needed for ...`.
- `.py` (generatore FromC): un front matter non è Python valido, quindi il marker è un commento entro le prime 5 righe: `# filename: FromC-<description>.py`.
- Fallback solo per `.py`, per i generatori già emessi senza marker: la riga `# Generated by Channel C - description: <D>` (con `<D>` di soli `A-Za-z0-9._-`) vale `FromC-<D>.py`.
Actions:
1. Discovery: leggi `from-llm-watcher.py` (v1.5) e `process-from-llm.py` (file in Extra). Riporta in ESITO se il lettore dei `context-request` tollera righe iniziali diverse da `# files needed for`. Decisione già presa, non rimetterla in discussione: per `.txt`/`.md` il blocco front matter viene sempre tolto durante la rinomina, quindi il lettore resta invariato.
2. Crea `.turbo-ai/artifacts/aistudio-rename.py` (v1.0, importabile e CLI con `--downloads <path>` (default `%USERPROFILE%\Downloads`) e `--dry-run`):
   - Candidati: nome file che combacia, senza distinzione di maiuscole, con `^ai_studio_code(?:\s*\(\d+\))?\.(py|txt|md)$`. File parziali (`.crdownload`, `.tmp`, `.part`) non combaciano e restano ignorati.
   - Lettura del marker: solo i primi 2 KB, UTF-8 con `errors="replace"`, prime 8 righe, con le tre varianti del formato sopra. Senza marker valido il file non viene mai toccato (può essere un download AI Studio non destinato a TurboAI).
   - Whitelist del nome di destinazione: basename piatto, lunghezza massima 120, nessun `/`, `\`, `:`, `..`, spazio o carattere di controllo; per sorgente `.py` solo `^FromC-[A-Za-z0-9._-]+\.py$`; per sorgente `.txt` o `.md` solo `^context-request-[A-Za-z0-9._-]+\.md$`. Fuori whitelist: log diagnostico e file intatto.
   - Raggruppa i candidati validi per nome di destinazione. In ogni gruppo vince il file con `st_mtime` più alto (a parità, l'indice `(n)` più alto; il file senza `(n)` vale 0). Il vincitore viene prima rinominato con `os.replace` sul target (sostituisce atomicamente un target già presente in Downloads); solo se la rinomina riesce, gli altri `ai_studio_code*` dello stesso gruppo vengono eliminati. Per `.txt`/`.md` il contenuto viene riscritto senza il blocco front matter (file temporaneo nella stessa cartella + `os.replace`, LF); il contenuto restante comincia con `# files needed for`. Per `.py` il contenuto resta identico.
   - Invarianti: mai eliminare un `ai_studio_code*` privo di marker valido o con marker fuori whitelist; nessun altro file toccato; un errore di I/O (file bloccato) produce un risultato con errore, non un'eccezione, e non perde file.
   - API: `find_candidates(dir)`, `read_target(path)`, `is_valid_target(ext, name)`, `process(dir, dry_run=False)` che restituisce una lista di `RenameResult(source, target, removed, error)`.
3. `.turbo-ai/artifacts/from-llm-watcher.py` v1.6: carica `aistudio-rename.py` con `importlib` dal file accanto allo script, dentro try/except; se manca o fallisce, avviso in log e il watcher prosegue come prima. I candidati entrano nel ciclo esistente (`on_created`, `on_modified`, polling, `process_existing`) con la stessa stabilità del file (`STABLE_SECONDS`). Aggiungi `on_moved` al gestore watchdog: su Windows una rinomina genera un evento di spostamento, non di creazione. A stabilità raggiunta chiama `process`; per ogni target rinominato lo registra come già stabile e chiama subito `try_process(target)`, così parte il flusso esistente (`process-from-llm.cmd`) senza aspettare altri eventi. Log in console `[AISTUDIO] <sorgente> -> <target> (duplicati rimossi: n)`. Aggiorna versione e banner. Non modificare `is_fromllm`, `is_context_request`, `process-from-llm.*` né TAIGUI (`ArtifactClassifier` vede `ai_studio_code.*` come `Unknown`: PassThrough, se ne occupa il watcher Python).
4. Test in `ToolsTests/UnitTests/AiStudioRename/test_aistudio_rename.py`, con la stessa convenzione del test di rotazione in Extra, su directory temporanea: singolo `.py` con marker che diventa `FromC-demo.py`; `ai_studio_code.py`, `ai_studio_code (1).py`, `ai_studio_code (2).py` con lo stesso target (resta solo il più recente rinominato, zero residui `ai_studio_code*`, anche con `st_mtime` pari); `.txt` e `.md` con front matter che diventano `context-request-demo.md` senza front matter e con primo rigo `# files needed for`; fallback `# Generated by Channel C`; nessun marker (intatto); marker `../test.py`, `foo.exe`, `FromC-x.txt` da sorgente `.py`, `context-request-x.md` da sorgente `.py` (tutti intatti); due target diversi nella stessa cartella (due rinomine, ciascuna con i propri duplicati); target già presente sostituito; `ai_studio_code.py.crdownload` ignorato; errore di I/O simulato senza perdita di file. Esegui i nuovi test e quelli di rotazione (regressione).
5. Doc-note `.ai-context/doc-notes/5.5.1.md` (formato D4, massimo 15 righe, prima riga `tid: 5.5.1`): formato del marker, regole di sicurezza, il watcher va riavviato per caricare la v1.6.
Acceptance criteria:
- Test nuovi e di rotazione PASS; `python -m py_compile` PASS su `aistudio-rename.py` e `from-llm-watcher.py`.
- Verifica manuale dell'utente dopo il riavvio del watcher: un `ai_studio_code.py` con `# filename: FromC-demo.py` in Downloads viene rinominato e parte la catena; un `ai_studio_code.py` senza marker resta intatto.
- PROPAGATE TO 5.5.2: formato esatto del marker (front matter per `.txt`/`.md`, commento per `.py`), whitelist dei nomi, fallback `# Generated by Channel C`, necessità di riavviare il watcher.
Out of scope: skill Canale C e `Documentation/Changelog.md` (5.5.2), `process-from-llm.*`, TAIGUI.
Rollback: `git restore` di `from-llm-watcher.py`; elimina `aistudio-rename.py`, la cartella di test e la doc-note.
##### Extra Startup Files
- .turbo-ai/artifacts/from-llm-watcher.py
- .turbo-ai/artifacts/process-from-llm.py
- ToolsTests/UnitTests/Rotation/test_rotation_t6_5.py
</task>

### [Extra-Milestone] Skill Canale C: rilevamento del canale e marker per AI Studio
<task tid="5.5.2">
[Extra-Milestone] Skill Canale C: rilevamento del canale e marker per AI Studio
Nota di perimetro: task estemporaneo extra-milestone (intervento sul framework TurboAI emerso durante M5, fuori dal perimetro del tool TAIGUI).
Objective: `.turbo-ai/skills/C/turbo-core.md` rileva dalle capacità della sessione su quale canale sta davvero operando; solo in Google AI Studio emette il marker `filename` negli artefatti (così il watcher di 5.5.1 rinomina da solo), segnala il disallineamento se la sessione potrebbe operare come Canale A o B, e resta invariata per ogni altro caso.
Risk: R1. Dependencies: 5.5.1. Doc impact: none
Conv.: skill in inglese, zero prosa esplicativa (token discipline), LF; `Documentation/Changelog.md` in LF sotto `## [Unreleased]` (da non confondere con `Tools/TAIGUI/TAIGUI/Documentation/Changelog.md`).
Decisioni già prese con l'utente (non rimetterle in discussione):
- Nessun flag in `SOLUTION_GOVERNANCE.md`: il rilevamento è per capacità, a ogni sessione.
- Si parla solo se serve: sessione non Gemini, nessuna riga. Canale C su Canvas, nessuna riga. Canale A o B rilevato, una riga di avviso. AI Studio, una riga fissa.
- Il disallineamento A/B è un avviso: la sessione prosegue con le regole del Canale C, senza cambiare comportamento.
- La consegna su Canvas resta quella del §6 (generatore in code fence); non si introduce un recapito via Canvas.
Actions:
1. In `.turbo-ai/skills/C/turbo-core.md` incrementa `version` (2.2.0 -> 2.3.0) e `updated`, poi aggiungi tra l'introduzione e il §1 una sezione breve `## 0. Channel detection (Gemini only)` che dice: se il modello non è Gemini, ignorare la sezione; se è Gemini, classificare per capacità con la prima regola che combacia: (1) Channel A: strumenti di filesystem o shell locali sul workspace dell'utente; (2) Channel B: nessun filesystem/shell ma può esporre uno `.zip` scaricabile con nome scelto; (3) Channel C - Canvas: nessun filesystem/shell/zip, ma un editor Canvas/export produce un singolo file con nome scelto; (4) Channel C - AI Studio: nessun filesystem/shell/zip/Canvas e nessun controllo sul nome file (l'interfaccia assegna `ai_studio_code.<ext>`). Esito: A o B -> una riga all'utente che dice che è stato selezionato il Canale C ma la sessione potrebbe operare come A o B e che il canale si cambia con `switch-skill.cmd`, poi si prosegue con le regole C; C-Canvas -> silenzio; C-AI Studio -> una riga "Channel C - AI Studio" e si applica il §6.7.
2. Aggiungi il §6.7 `AI Studio marker` (applicabile solo al ramo 4): mai promettere link di download né nomi file; l'utente salva con il nome che l'interfaccia assegna e il watcher rinomina dal marker. Generatore del §6.4: subito dopo `from pathlib import Path`, la riga `# filename: FromC-<description>.py`, mantenendo anche `# Generated by Channel C - description: <description>`. Context-request del §3.1: il blocco copiabile comincia con le tre righe di front matter (`---`, `filename: context-request-<short-description>.md`, `---`) e poi `# files needed for ...`. Istruzione utente del §6.5 al punto 1 in AI Studio: salvare in Downloads senza rinominare.
3. Adegua, senza cambiare il comportamento fuori da AI Studio: l'introduzione (oggi dice di rinominare il file se l'interfaccia impone un nome fisso: aggiungi "tranne in AI Studio, dove rinomina il watcher dal marker"), il §3.1 punto 2 e il §6.5 punto 1 con un rimando a §6.7, e il §6.6 con una voce di self-check (in AI Studio il marker è presente e il nome coincide con `<description>`).
4. `Documentation/Changelog.md`: sotto `## [Unreleased]` aggiungi voci brevi (LF) per l'auto-rename dei download AI Studio (`aistudio-rename.py`, `from-llm-watcher.py` v1.6, 5.5.1) e per la skill C (`turbo-core.md` v2.3.0, rilevamento del canale e marker, 5.5.2). Verifica `versione-turbo-ai` in `.turbo-ai/Readme.md` con la regola di governance (con una sezione Unreleased: ultima versione incrementata con suffisso alpha) e allineala solo se non lo è già.
5. Verifica: `rg -n "# filename:|^filename:|ai_studio" .turbo-ai/skills` mostra le occorrenze solo nelle sezioni previste; `git diff` della skill tocca solo introduzione, §0, §3.1, §6.5, §6.6, §6.7 e il front matter; le skill B, AB e `default/` risultano non modificate.
Acceptance criteria:
- La skill C contiene §0 e §6.7 e il front matter aggiornato; nessun cambiamento di comportamento fuori da AI Studio e dall'avviso A/B.
- Il formato del marker coincide in tutto con quello definito in 5.5.1 (front matter per `.txt`/`.md`, commento per `.py`).
- `Documentation/Changelog.md` riporta le voci sotto `## [Unreleased]` (LF); `versione-turbo-ai` coerente.
- PROPAGATE TO 5.16: le voci di 5.5.1 e 5.5.2 sotto `## [Unreleased]` confluiscono nella sezione `## [1.6.0]`; la nota 5.5.1 (`.ai-context/doc-notes/5.5.1.md`) alimenta `TurboAI.md`.
Out of scope: skill B, AB e `default/`, governance, watcher e script (5.5.1), TAIGUI.
Rollback: `git restore` dei file modificati.
##### Extra Startup Files
- .turbo-ai/skills/C/turbo-core.md
- Documentation/Changelog.md
- .turbo-ai/Readme.md
- .ai-context/doc-notes/5.5.1.md
</task>

### Watcher di context-out e ToLlm, sonda del watcher
<task tid="5.6">
Watcher di context-out e ToLlm, sonda del watcher
Objective: Core notifica quando un `context-out` è pronto e quando ToLlm viene aggiornato (con esito parsato), e sa dire se `from-llm-watcher.py` è in esecuzione.
Risk: R2. Dependencies: 5.2. Doc impact: none
Conv. M5: `.cs` CRLF con riga di copyright `© 2026 Stefano Vesco (IK0VCK) - CatSW. All rights reserved.`; codice sotto `Tools/TAIGUI/`; Core `net11.0`; la sonda concreta sta nella shell (Windows); test xunit.v3 con implementazioni finte. Per `Tools/TAIGUI/TAIGUI/Documentation/Changelog.md` fornisci all'utente il solo delta sintetico (Keep a Changelog 1.1.0, sotto `## [Unreleased]`) senza leggere né allegare il file.
Actions:
1. Leggi i file in Extra e riporta in ESITO: schema di alternanza del nome ToLlm in Downloads dopo `tick-tack.cmd`; cosa configura `tail-watch.json`.
2. Dalla root esegui `rg -n "RISULTATO" .turbo-ai/skills .turbo-ai/artifacts .turbo-ai/docs ToolsTests` e riporta in ESITO se esiste una riga `RISULTATO:` standard nei ToLlm e con quali valori. Se non esiste, `ToLlmResult` resta `Unknown` e 5.13 richiede esplicitamente `Ok` (quindi l'Autopilot non si attiva): annotalo come PROPAGATE.
3. `ContextOutWatcher`: `FileSystemWatcher` su `<root>/.turbo-ai` con filtro `context-out-*.md`; dopo la stabilità del file (regola (c) di 5.2) emette `ContextOutReady(path, requestName)` con `requestName = context-request-<X>.md` se il file è `context-out-<X>.md`.
4. `ToLlmWatcher`: osserva Downloads per i nomi ToLlm del punto 1; dopo la stabilità emette `ToLlmUpdated(path, text, ToLlmResult)` con `ToLlmResult { Ok, Failed, Unknown }` dal punto 2.
5. `IWatcherProbe.IsWatcherRunningAsync()` in Core; implementazione nella shell via WMI (`Win32_Process`, `python.exe`, riga di comando contenente `from-llm-watcher.py`, pacchetto `System.Management`; riporta la versione). Se `System.Management` non è utilizzabile, ripiega su `powershell -NoProfile -Command` con la stessa interrogazione di `aaa-startup-llm-session.cmd`.
6. Test: eventi su file creato, file ancora in scrittura, nomi non corrispondenti, parsing di esiti, sonda finta.
7. Fornisci all'utente il solo delta sintetico (Keep a Changelog 1.1.0, LF, da inserire in cima sotto `## [Unreleased]`) con `ContextOutWatcher`, `ToLlmWatcher` e `IWatcherProbe`.
Acceptance criteria:
- Build e test PASS.
- ESITO riporta schema ToLlm e presenza o assenza di `RISULTATO:`.
- PROPAGATE TO 5.10, 5.12, 5.13: eventi `ContextOutReady`, `ToLlmUpdated`, valori di `ToLlmResult` e firma della sonda.
- Delta sintetico per `Tools/TAIGUI/TAIGUI/Documentation/Changelog.md` (sotto `## [Unreleased]`) fornito all'utente senza allegare il file.
Out of scope: upload in chat, UI.
Rollback: elimina i file creati.
##### Extra Startup Files
- .turbo-ai/tick-tack.cmd
- .turbo-ai/tail-watch.json
- .turbo-ai/process-from-llm.cmd
- .turbo-ai/artifacts/move-to-history.py
</task>

### [Extra-Milestone] Propagazione automatica dei valori tra task (TDM 1.5)
<task tid="5.6.1">
[Extra-Milestone] Propagazione automatica dei valori tra task (TDM 1.5)
Nota di perimetro: task estemporaneo extra-milestone (intervento correttivo sul framework TurboAI emerso durante M5, fuori dal perimetro del tool TAIGUI).
Objective: i valori dichiarati con `PROPAGATE TO` viaggiano da un task al successivo senza modificare il piano: l'esecutore li scrive in `.ai-context/propagated/<plan-alias>-<tid>.md` nello ZIP di chiusura; `tai-state.py advance` rifiuta l'avanzamento se mancano; il contesto di avvio del task destinatario li riporta in testa filtrando per piano corrente; le skill di tutti i canali (B, AB, C) e di `default/` lo descrivono e lo applicano; il TDM passa da 1.4 a 1.5.
Risk: R3. Dependencies: none. Doc impact: none
Conv.: `.py` e `.md` LF, UTF-8 senza BOM; i `.py` con intestazione copyright/licenza/Version come gli altri di `.turbo-ai/artifacts/`, solo libreria standard, stdout UTF-8, path derivati dalla posizione dello script; skill in inglese, zero prosa esplicativa (token discipline), con `version` e `updated` incrementati nel front matter di ogni skill modificata; `Documentation/Changelog.md` in LF sotto `## [Unreleased]` (da non confondere con `Tools/TAIGUI/TAIGUI/Documentation/Changelog.md`). I test lavorano solo su directory temporanee e COPIE di piano e stato, mai sui file veri.
Decisioni già prese con l'utente (non rimetterle in discussione):
- Il piano non viene modificato per propagare: `PROPAGATE TO <tid>: <cosa>` resta nel piano come dichiarazione (cosa portare), i valori reali stanno in `.ai-context/propagated/<plan-alias>-<tid-origine>.md` (es. `zebra-verde-5.6.md`), tracciati su Git. Questo sostituisce la regola "riscrivere per esteso nel testo del task successivo" per i valori prodotti dall'esecuzione; le decisioni note al momento della scrittura del piano restano scritte per esteso nei task che le usano.
- Formato del file `.ai-context/propagated/<plan-alias>-<tid>.md`: prima riga `tid: <tid>` (opzionalmente `plan: <plan-alias>`); poi una o più sezioni `## TO <tid>[, <tid>...]` seguite da righe `- <valore o decisione scritto per esteso>`. Valori reali, non previsti. Un solo file per `<plan-alias>-<tid>`, mai in append. Il file `.ai-context/propagated/5.6.md` (da rinominare in `<plan-alias>-5.6.md`) è il primo esempio e va tenuto come modello.
- Dichiarazione nel piano: `PROPAGATE TO <tid>[, <tid>...]:` seguita dal testo; più dichiarazioni sulla stessa riga sono ammesse; `tid` = interi separati da `.`.
- Il blocco ereditato è raggiunto anche dai sotto-task del destinatario (`5.10` vale per `5.10.1`): un tid destinatario vale per ogni tid che lo ha come prefisso per componenti, limitatamente ai file del `<plan-alias>` corrente (evitando collisioni tra piani diversi con gli stessi `tid`).
Actions:
1. Discovery: leggi i file in Extra e riporta in ESITO: dove viene definito e letto l'alias del piano corrente (front matter del piano, file di stato o nome file piano); quale script genera `.ai-context/info_start_session/info_next_task.md` e dove inserire il blocco; dove `advance` di `tai-state.py` ottiene il testo del task corrente e come esce con errore (exit 2 e ACTION); come i tre canali consegnano lo ZIP di chiusura (`turbo-core.md` di B, AB, C; per C il generatore del §6); dove stanno i test esistenti di questi script (convenzione sotto `ToolsTests/UnitTests/`) e se esiste la suite `ToolsTests/skill-verification` (acquisisci i file mancanti con context-request).
2. Crea `.turbo-ai/artifacts/propagated.py` (v1.0, importabile): `resolve_plan_alias(plan_path, state)` (risolve lo slug/alias del piano attivo), `propagated_filename(plan_alias, tid)` (`<plan-alias>-<tid>.md`), `parse_declarations(task_text)` (destinazioni e testo, anche più per riga), `parse_file(path)` (sezioni per destinazione), `missing_destinations(task_text, file_path)` (destinazioni dichiarate senza sezione o con sezione vuota) e `collect_for(tid, propagated_dir, plan_alias)` (blocco da iniettare filtrato su `<plan-alias>-*.md`). Caricamento da `tai-state.py` ed `extract-next-task.py` con lo stesso schema di `aistudio-rename.py` (`importlib` dal file accanto allo script).
3. `tai-state.py advance`: dopo i controlli esistenti e prima di modificare lo stato, se il task corrente dichiara `PROPAGATE TO`, richiede `.ai-context/propagated/<plan-alias>-<tid>.md` con una sezione non vuota per ogni destinazione dichiarata; altrimenti exit 2, stato intatto, nessun `git add`, ACTION che indica il file esatto da scrivere e le destinazioni mancanti. Destinazioni inesistenti nel piano o già chiuse: solo avviso, non bloccano. Nessuna retroattività per i task chiusi prima di questo.
4. Iniezione: lo script individuato al punto 1 inserisce in `info_next_task.md`, subito dopo l'intestazione `TID:` e prima del testo del task, il blocco `##### Ereditato dai task chiusi`: per ogni file `<plan-alias>-*.md` di `.ai-context/propagated/` (in ordine di tid di origine, ignorando file di altri piani) le sezioni `## TO ...` che includono il tid corrente o un suo antenato, ciascuna preceduta da `Da <tid-origine>:`. Nessun blocco se non c'è nulla. `--diagnose` e `--list` non cambiano.
5. Test in `ToolsTests/UnitTests/Propagated/test_propagated.py` (convenzione scoperta al punto 1): dichiarazioni multiple per riga, liste di tid, nessuna dichiarazione; sezione assente, vuota, completa; `advance` bloccato (exit 2, stato intatto) e consentito, su copie; iniezione con match diretto, per antenato, nessun blocco, isolamento tra `<plan-alias>` diversi (file di altro piano con stesso `tid` ignorati) e ordine per tid di origine. Esegui anche le suite esistenti di `plan-apply.py` e dello stato (regressione) e `extract-next-task.py --diagnose` (0 errori).
6. Skill, tutte con `version` e `updated` incrementati: `.turbo-ai/skills/default/plan-executor.md` (alla chiusura di un task che dichiara `PROPAGATE TO` scrivere `.ai-context/propagated/<plan-alias>-<tid>.md` con i valori reali, includerlo nello ZIP di chiusura e nel `git add`; `advance` rifiuta senza; l'ESITO continua a riportare i valori; pulizia opzionale con `git rm` dei file `<plan-alias>-*.md` solo alla chiusura formale del piano), `default/plan-common.md` (criteri di accettazione, sezione Granularity "no implicit leakage" riformulata, comandi di stato), `default/plan-definer.md` e `default/plan-updater.md` (dichiarare `PROPAGATE TO` per valori che emergono dall'esecuzione, non copiarli nei task successivi; nel Blast-Radius Check cercare anche `rg -n "TO <tid>" .ai-context/propagated/<plan-alias>-*` quando si cambia o rimuove un tid destinatario), `default/bug-hunter-killer.md` (se una correzione cambia un valore già propagato, aggiornare `.ai-context/propagated/<plan-alias>-<tid>.md`), e `B/turbo-core.md`, `AB/turbo-core.md`, `C/turbo-core.md` (contratto dello ZIP di chiusura con `.ai-context/propagated/<plan-alias>-<tid>.md`; per il Canale C il generatore lo scrive come gli altri file; il blocco "Ereditato dai task chiusi" di `info_next_task.md` è contesto vincolante). Cerca altre occorrenze con `rg -n -i "propagat|restated in full|riscritt|no implicit leakage" .turbo-ai/skills .turbo-ai/aux-skills` e allineale.
7. TDM 1.5: in `.turbo-ai/docs/TurboAI.md` aggiorna la regola "Propagazione Esplicita" (righe 297-298 e 319), la checklist §7.1.3, il diagramma FASE 4 e la nota sulla forma normativa; aggiungi una sottosezione che descrive formato `<plan-alias>-<tid>.md`, guardia di `advance` e iniezione; porta a 1.5 ogni riferimento alla versione corrente del TDM (`rg -n "TDM" .turbo-ai/docs/TurboAI.md`). Crea `.ai-context/spec/tdm-1.5-propagazione.md` (massimo 40 righe, come `tdm-1.4-numerazione-m0.md`) con formato, regole e motivazione.
8. Scenari di verifica: se esiste la suite `ToolsTests/skill-verification`, aggiungi scenari secondo le sue convenzioni per: esecutore che chiude un task con `PROPAGATE TO` (scrive `.ai-context/propagated/<plan-alias>-<tid>.md` nel formato, lo include nello ZIP e nel `git add`) ed esecutore che riceve `info_next_task.md` con il blocco ereditato e lo usa; riporta in ESITO se non sono eseguibili qui.
9. Backfill: rinomina `.ai-context/propagated/5.6.md` in `.ai-context/propagated/<plan-alias>-5.6.md` e, per ogni altro task già chiuso con `PROPAGATE TO` verso task ancora aperti (in particolare 5.3 verso 5.7 e 5.9; 5.4 verso 5.9, 5.10, 5.11, 5.12; 5.5 verso 5.8, 5.10, 5.12, 5.13), crea `.ai-context/propagated/<plan-alias>-<tid>.md` ricavando i valori dal codice reale e dalle doc-note (`.ai-context/doc-notes/`) con context-request, senza inventarli; riporta in ESITO quali valori il testo dei task destinatari già contiene (non duplicarli) e quali destinazioni sono già chiuse (omettile).
10. `Documentation/Changelog.md` (TurboAI, sotto `## [Unreleased]`, LF): voce breve per la propagazione automatica e TDM 1.5; verifica `versione-turbo-ai` in `.turbo-ai/Readme.md` con `.ai-context/SOLUTION_GOVERNANCE.md` come in 5.2.1. Non toccare il front matter del piano.
Acceptance criteria:
- Test nuovi e di regressione PASS; `extract-next-task.py <piano> --diagnose` con 0 errori.
- Con una copia dello stato su `5.10`, `info_next_task.md` contiene il blocco con i valori di `.ai-context/propagated/<plan-alias>-5.6.md` e ignora eventuali file di altri piani con lo stesso `tid`; su `5.10.1` (copia) idem.
- Su copia, `advance` esce con 2 e stato intatto quando manca `.ai-context/propagated/<plan-alias>-<tid>.md` o una destinazione; con file completo procede.
- Ogni skill modificata ha `version` e `updated` incrementati; `rg -n -i "restated in full in each later task|riscritto per esteso nel testo del task successivo" .turbo-ai` non mostra regole contraddittorie residue; `rg -n "TDM.{0,12}1\.4" .turbo-ai/docs/TurboAI.md` mostra solo riferimenti storici.
- Changelog con la voce sotto `## [Unreleased]` (LF); `versione-turbo-ai` coerente.
- PROPAGATE TO 5.16: la voce di 5.6.1 sotto `## [Unreleased]` e TDM 1.5 confluiscono in `## [1.6.0]`; l'azione 1 di 5.16 ("Il TDM resta 1.4 salvo che il documento indichi altro") va letta come TDM 1.5.
Out of scope: codice di `Tools/TAIGUI/`, `SOLUTION_GOVERNANCE.md`, ContextBundler, modifica del testo di task già nel piano, retroattività della guardia sui task chiusi.
Rollback: `git restore` dei file modificati; elimina `propagated.py`, la cartella di test, `.ai-context/propagated/` e la spec `tdm-1.5-propagazione.md`.
##### Extra Startup Files
- .turbo-ai/artifacts/tai-state.py
- .turbo-ai/artifacts/extract-next-task.py
- .turbo-ai/artifacts/startup-llm-session.py
- .turbo-ai/skills/default/plan-executor.md
- .turbo-ai/skills/default/plan-common.md
- .turbo-ai/skills/default/plan-definer.md
- .turbo-ai/skills/default/plan-updater.md
- .turbo-ai/skills/default/bug-hunter-killer.md
- .turbo-ai/skills/B/turbo-core.md
- .turbo-ai/skills/AB/turbo-core.md
- .turbo-ai/skills/C/turbo-core.md
- .turbo-ai/docs/TurboAI.md
- .ai-context/spec/tdm-1.4-numerazione-m0.md
- .ai-context/propagated/5.6.md
- Documentation/Changelog.md
- .turbo-ai/Readme.md
</task>

### Controlli del prompt, rilevamento dello streaming e macchina a stati
<task tid="5.7">
Controlli del prompt, rilevamento dello streaming e macchina a stati
Objective: la shell scrive e invia un prompt tramite i selettori del profilo, rileva fine dello streaming e, se il turno non produce artefatti del protocollo, entra in `AwaitingUserDecision`.
Risk: R2. Dependencies: 5.3. Doc impact: none
Conv. M5: `.cs` CRLF con riga di copyright `© 2026 Stefano Vesco (IK0VCK) - CatSW. All rights reserved.`; codice sotto `Tools/TAIGUI/`; Core `net11.0`, shell `net11.0-windows`; test xunit.v3. I selettori vengono sempre incorporati negli script con serializzazione JSON, mai concatenati come testo. Per `Tools/TAIGUI/TAIGUI/Documentation/Changelog.md` fornisci all'utente il solo delta sintetico (Keep a Changelog 1.1.0, sotto `## [Unreleased]`) senza leggere né allegare il file.
Actions:
1. Core `TurnStateMachine` con orologio iniettabile. Stati: `Idle`, `Streaming`, `AwaitingUserDecision`, `AutomationDegraded`. Eventi: `StreamingStarted`, `StreamingEnded`, `ArtifactDetected`, `UserSubmitted`, `Degraded`, `Recovered`. Regola: `StreamingEnded` avvia un'attesa `artifactGraceMs` (profilo, default 4000); se in quel tempo arriva `ArtifactDetected` (download classificato come artefatto del protocollo o corrispondenza di `downloadDetection`) torna `Idle`, altrimenti `AwaitingUserDecision`, che termina solo con `UserSubmitted`. `StreamingEnded` si considera dopo `streamEndDebounceMs` (default 1200) senza indicatore di streaming.
2. Shell `DomBridge`: inietta con `AddScriptToExecuteOnDocumentCreatedAsync` uno script generato dal profilo con un `MutationObserver` (throttle 250 ms) che invia con `window.chrome.webview.postMessage` `{type:"state", streaming:true|false}` in base a `streamingIndicatorSelector`, e ascolta in fase di capture il click su `sendSelector` e `Enter` nell'input per inviare `{type:"user-submit"}`. Il bridge accetta solo messaggi la cui origine è in `allowedHosts`.
3. Shell `PromptDriver.SendAsync(text)`: per `textarea` o `input` usa il setter nativo del valore e invia l'evento `input`; per `contenteditable` mette il focus e usa `document.execCommand('insertText', false, text)`; attende che `sendSelector` sia abilitato (non `disabled`, non `aria-disabled="true"`) e lo clicca. Ogni passo ha il timeout `stepMs` e, se scade, solleva `Degraded`.
4. Test Core sulla macchina a stati con orologio finto: turno con artefatto, turno senza artefatto, ritorno a `Idle` dopo `UserSubmitted`, doppio `StreamingEnded`, grace che scade durante nuovo streaming.
5. Fornisci all'utente il solo delta sintetico (Keep a Changelog 1.1.0, LF, da inserire in cima sotto `## [Unreleased]`) con `TurnStateMachine`, `DomBridge` e `PromptDriver`.
Acceptance criteria:
- Build e test PASS.
- `PromptDriver` e `DomBridge` compilano; la verifica sul DOM reale avviene in 5.9.
- PROPAGATE TO 5.8, 5.9, 5.10: stati, eventi e firma di `PromptDriver.SendAsync`.
- Delta sintetico per `Tools/TAIGUI/TAIGUI/Documentation/Changelog.md` (sotto `## [Unreleased]`) fornito all'utente senza allegare il file.
Out of scope: UI, calibrazione di selettori reali.
Rollback: elimina i file creati.
##### Extra Startup Files
- Documentation/bozze-idee/ZebraVerde/architettura_shell_net_10_webview2_evoluzione_tecnica_turboai.md
</task>

### Pannello laterale, stato e allerta AwaitingUserDecision
<task tid="5.8">
Pannello laterale, stato e allerta AwaitingUserDecision
Objective: la shell mostra un pannello con selettore di profilo, stato di TurboAI, interruttore di modalità, approvazione degli artefatti in attesa e log, e segnala `AwaitingUserDecision` con suono e cornice ad alto contrasto.
Risk: R1. Dependencies: 5.5, 5.6, 5.7. Doc impact: none
Conv. M5: `.cs` e `.xaml` CRLF con riga di copyright `© 2026 Stefano Vesco (IK0VCK) - CatSW. All rights reserved.`; codice sotto `Tools/TAIGUI/`; shell `net11.0-windows`, WPF; il layout è WebView2 a sinistra e pannello di 320 px a destra (nessun controllo sovrapposto al WebView2). La shell non scrive mai `tai-state.json`: lo legge soltanto. Per `Tools/TAIGUI/TAIGUI/Documentation/Changelog.md` fornisci all'utente il solo delta sintetico (Keep a Changelog 1.1.0, sotto `## [Unreleased]`) senza leggere né allegare il file.
Actions:
1. Pannello (binding su un view-model testabile): `ComboBox` dei profili da `ProviderProfileLoader` (5.3; ricarica su `ProfilesChanged`, errori di validazione elencati nel log); navigazione a `chatUrl` alla selezione.
2. Riga di stato di TurboAI letta da `<root>/.ai-context/tai-state.json` con `FileSystemWatcher` (campi `channel`, `role`, `tid`): sola lettura, tollerante a file assente o in riscrittura. Indicatore del watcher (`IWatcherProbe`, 5.6) ogni 15 s.
3. Interruttore di modalità `1-Click` (default) / `Full Autopilot`: in questo task l'opzione Autopilot è visibile ma disabilitata con tooltip "disponibile dal task 5.13". Lo stato non è persistito: a ogni avvio si parte da `1-Click`.
4. Sezione "In attesa di approvazione" legata a `PendingArtifact` (5.5): nome, tipo, dimensione, elenco delle voci dello ZIP, pulsanti "Approva ed Esegui" e "Rifiuta" (chiamano `Approve()` e `Reject()`).
5. Log scorrevole (ultimi 500 eventi) con orario e fonte.
6. Allerta: all'ingresso in `AwaitingUserDecision` (5.7) suona `System.Media.SystemSounds.Exclamation` una volta, la cornice della finestra (bordo di 6 px) diventa ambra `#FFB000` con banda testuale "In attesa di risposta utente" (non solo colore), la finestra lampeggia nella barra delle applicazioni se non è in primo piano (`FlashWindowEx`). Alla `UserSubmitted` la cornice torna normale.
7. Fornisci all'utente il solo delta sintetico (Keep a Changelog 1.1.0, LF, da inserire in cima sotto `## [Unreleased]`) con pannello laterale, vista stato, approvazione artefatti, log e allerta `AwaitingUserDecision`.
Acceptance criteria:
- Build PASS; test del view-model PASS (selezione profilo, parsing dello stato con file assente o troncato, approvazione e rifiuto, transizione di allerta).
- `TAIGUI.exe --root <root> --selftest-start` exit 0.
- Verifica manuale dell'utente: si apre con profilo `_template` escluso dal selettore, lo stato mostra `tid` e ruolo correnti.
- PROPAGATE TO 5.9, 5.10, 5.11, 5.12, 5.13: nomi dei controlli del pannello e punto di registrazione dei comandi.
- Delta sintetico per `Tools/TAIGUI/TAIGUI/Documentation/Changelog.md` (sotto `## [Unreleased]`) fornito all'utente senza allegare il file.
Out of scope: automazioni DOM, Autopilot, selettori reali.
Rollback: ripristina i file XAML e del view-model alla versione di 5.7.
##### Extra Startup Files
- Documentation/bozze-idee/ZebraVerde/architettura_shell_net_10_webview2_evoluzione_tecnica_turboai.md
</task>

### Calibrazione del primo profilo reale con sonda DOM
<task tid="5.9">
Calibrazione del primo profilo reale con sonda DOM
Objective: esiste un profilo funzionante per un provider scelto dall'utente, ottenuto con una sonda che estrae dal DOM reale gli elementi candidati.
Risk: R2. Dependencies: 5.4, 5.7, 5.8. Doc impact: note
Conv. M5: `.cs` CRLF con riga di copyright `© 2026 Stefano Vesco (IK0VCK) - CatSW. All rights reserved.`; `.json`, `.md` LF; codice sotto `Tools/TAIGUI/`; shell `net11.0-windows`. Compito svolto con l'utente: i selettori si ricavano dal DOM reale, non si inventano. Per `Tools/TAIGUI/TAIGUI/Documentation/Changelog.md` fornisci all'utente il solo delta sintetico (Keep a Changelog 1.1.0, sotto `## [Unreleased]`) senza leggere né allegare il file.
Esito spike 5.4 (GO, verificato): `Uploader.UploadAsync(string cssSelector, string absolutePath)` (`Tools/TAIGUI/TAIGUI/Uploader.cs`) popola un `<input type="file">` con `DOM.setFileInputFiles` via `CallDevToolsProtocolMethodAsync`. Variante funzionante: `nodeId` (`DOM.getDocument`, `DOM.querySelector`, `DOM.setFileInputFiles`); `DOM.enable` non serve; fallback già presenti nell'`Uploader`: `nodeId`+`DOM.enable`, `objectId`, `objectId`+`DOM.enable`. Limiti: nessun problema verificato fino a 25 MiB (26214400 byte), oltre non verificato; CDP riceve solo il path, non il contenuto. Il path deve essere assoluto e il file esistente, altrimenti `UploadAsync` lancia eccezione; restituisce un `UploadResult` con la variante usata e il log dei tentativi. L'evento `change` della pagina scatta da solo dopo `setFileInputFiles` ed è asincrono: per verificarlo serve un breve polling (3 s nel selftest).
Actions:
1. Chiedi all'utente quale provider calibrare per primo e se ha verificato che i termini d'uso consentano l'automazione dell'interfaccia; senza questa conferma fermati.
2. Aggiungi nel pannello il comando "Sonda DOM": esegue uno script che raccoglie gli elementi candidati (input file anche nascosti; `textarea` e `contenteditable`; pulsanti con `aria-label`, `data-testid`, `type`; ancore con `download` o `href` che inizia con `blob:`; pulsanti di stop o interruzione dello streaming) e produce un JSON con tag, attributi utili, selettore CSS stabile proposto (preferisci `data-testid`, `aria-label`, id; evita classi generate) e testo troncato a 80 caratteri. Salva il JSON in `%LOCALAPPDATA%\TAIGUI\probe\<profilo>-<yyyyMMdd-HHmmss>.json` e copia il percorso negli appunti. Aggiungi anche il comando "DevTools" (`OpenDevToolsWindow`).
3. L'utente, loggato nel provider dentro la shell, lancia la sonda in tre momenti (chat vuota, risposta in streaming, risposta con file scaricabile) e consegna i JSON tramite context-request.
4. Scrivi il profilo in `%LOCALAPPDATA%\TAIGUI\providers\<nome>.json` (cartella utente, 5.3) e, se l'utente lo vuole, una copia in `Tools/TAIGUI/TAIGUI/providers/`. Prova a mano con l'utente: caricare un file con `Uploader` (5.4), inviare un prompt con `PromptDriver` (5.7), rilevamento dello streaming, rilevamento del link di download.
5. Doc-note `.ai-context/doc-notes/5.9.md`: come si calibra un profilo, dove stanno i file, cosa fare quando un provider cambia la UI.
6. Fornisci all'utente il solo delta sintetico (Keep a Changelog 1.1.0, LF, da inserire in cima sotto `## [Unreleased]`) con i comandi "Sonda DOM", "DevTools" e il profilo reale calibrato.
Acceptance criteria:
- Upload, invio, streaming e download funzionano sul profilo con evidenza (output della sonda, esito osservato dall'utente).
- I selettori non contengono classi generate né testi localizzati fragili, oppure il limite è annotato in ESITO.
- PROPAGATE TO 5.10, 5.11, 5.12: nome del profilo e provider calibrato, selettori che si sono rivelati instabili.
- Delta sintetico per `Tools/TAIGUI/TAIGUI/Documentation/Changelog.md` (sotto `## [Unreleased]`) fornito all'utente senza allegare il file.
Out of scope: più di un provider, canali automatici end-to-end.
Rollback: elimina il profilo creato e il comando di sonda.
Delivery: nessuna verifica automatica del DOM reale; lo script di verifica compila e lancia i test, l'esito dell'interazione viene riportato dall'utente.
##### Extra Startup Files
- Documentation/bozze-idee/ZebraVerde/architettura_shell_net_10_webview2_evoluzione_tecnica_turboai.md
</task>

### Uploader: verifica dell'upload per evento
<task tid="5.9.1">
Uploader: verifica dell'upload per evento
Objective: `Uploader.UploadAsync` riconosce il successo anche quando la pagina azzera l'input dopo `change` e non carica mai lo stesso file più di una volta.
Risk: R2. Dependencies: 5.9. Doc impact: none
Conv. M5: `.cs` CRLF con riga di copyright `© 2026 Stefano Vesco (IK0VCK) - CatSW. All rights reserved.`; codice sotto `Tools/TAIGUI/`; shell `net11.0-windows`; test xunit.v3. Per `Tools/TAIGUI/TAIGUI/Documentation/Changelog.md` fornisci all'utente il solo delta sintetico (Keep a Changelog 1.1.0, sotto `## [Unreleased]`) senza leggere né allegare il file.
Problema (da 5.9): `VerifyAsync` legge `files.length` subito dopo la chiamata CDP; claude.ai azzera l'input nel gestore `change`, quindi falso negativo, tutte e 4 le varianti (`nodeId`, `nodeId+DOM.enable`, `objectId`, `objectId+DOM.enable`) vengono eseguite, il file è allegato 4 volte e l'esito è `Success=false`. Osservato con un ascoltatore `change` in cattura: 4 eventi, `files.length` 1 in ciascuno. Modello di verifica corretta: `InstallChangeListenerAsync` e `ReadUploadEvidenceAsync` in `Tools/TAIGUI/TAIGUI/ProfileTrial.cs`.
Actions:
1. Prima di ogni variante installa `window.addEventListener("change", ..., true)` che registra `files.length` e nome del primo file al momento dell'evento; azzera il registro a ogni chiamata.
2. Dopo la chiamata CDP attendi fino a 3 s (polling 250 ms): è successo un evento registrato con `count == 1` e nome atteso, oppure `input.files` popolato con quel file.
3. Passa alla variante successiva solo se la chiamata CDP fallisce con errore. Se CDP accetta la chiamata ma non c'è evidenza, fermati con `Success=false` ed esito "incerto": ritentare può duplicare l'allegato.
4. Mantieni `UploadResult` e `Attempts`, indicando quale evidenza ha dato il successo.
5. Estendi `--selftest upload` con un secondo caso in cui la pagina di prova azzera l'input nel gestore `change` (un solo evento `change`, successo); il primo caso resta valido. Individua il sorgente del selftest con `rg -n "selftest" Tools/TAIGUI/TAIGUI` e chiedilo con context-request.
6. Fornisci il delta sintetico del changelog (`Fixed`: verifica dell'upload per evento, niente allegati duplicati).
Acceptance criteria:
- Build senza avvisi, test PASS, `--selftest upload` exit 0 nei due casi.
- Nel caso con input azzerato: `Success=true` e un solo evento `change`.
Out of scope: altri provider, `PromptDriver` e `DomBridge`, rimozione delle varianti CDP, prova su claude.ai (5.9.2).
Rollback: ripristina `Uploader.cs` e il selftest.
##### Extra Startup Files
- Tools/TAIGUI/TAIGUI/Uploader.cs
- Tools/TAIGUI/TAIGUI/ProfileTrial.cs
</task>

### [RIP — ANNULLATO] Completamento della calibrazione: prove sul DOM reale e chiusura
<task tid="5.9.2">
[RIP — ANNULLATO: NON ESEGUIRE] Vedi `Documentation/Changelog.md`, `Tools/TAIGUI/TAIGUI/Documentation/Changelog.md` e `.ai-context/ZebraVerde/TAIGUI-M5-sospensione-e-propagated.md`.
Completamento della calibrazione: prove sul DOM reale e chiusura
Objective: upload, invio, streaming e download funzionano sul profilo Claude con evidenza, con `Uploader` corretto, e il lavoro di 5.9 è chiuso.
Risk: R2. Dependencies: 5.9, 5.9.1. Doc impact: note
Conv. M5: `.cs` CRLF con riga di copyright `© 2026 Stefano Vesco (IK0VCK) - CatSW. All rights reserved.`; codice sotto `Tools/TAIGUI/`; shell `net11.0-windows`; test xunit.v3. Per `Tools/TAIGUI/TAIGUI/Documentation/Changelog.md` fornisci all'utente il solo delta sintetico (Keep a Changelog 1.1.0, sotto `## [Unreleased]`) senza leggere né allegare il file. `.json`, `.md` LF. Compito svolto con l'utente: i selettori si ricavano dal DOM reale, non si inventano.
Done (da 5.9, integrale):
Passo 1 (provider e termini d'uso): provider Claude (https://claude.ai/chat), termini d'uso verificati dall'utente.
Passo 2: nel pannello laterale i comandi "Sonda DOM" (salva in `%LOCALAPPDATA%\TAIGUI\probe\<profilo>-<yyyyMMdd-HHmmss>.json` e copia il percorso negli appunti), "DevTools" e "Prova profilo". File: `TAIGUI.Core/DomProbeScript.cs`, `TAIGUI/DomProbe.cs`, `TAIGUI/ProfileTrial.cs`, `TAIGUI/MainWindow.xaml(.cs)`, test `TAIGUI.Tests/DomProbeScriptTests.cs`. La sonda raccoglie input file, campi di testo, pulsanti, link `download`/`blob:`, pulsanti stop e indizi di streaming, con selettore proposto, numero di corrispondenze, fragilita' e visibilita'; non legge mai il testo digitato; email sostituite da `<email>`, query string tolte dagli URL.
Passo 4 (profilo): `%LOCALAPPDATA%\TAIGUI\providers\claude.json` (schema v1, `chatUrl` https://claude.ai/new, `allowedHosts` claude.ai) con: input `div[data-testid="chat-input"]`; invio `button[data-testid="chat-input-send"]` (disabilitato e invisibile a input vuoto); file `input[data-testid="file-upload"]`; streaming `[data-testid="assistant-message"][data-is-streaming="true"]` (osservato a `true` durante la risposta, `completedIndicatorSelector` null); `downloadDetection.selectors` `[data-testid="file-card-open"]` (card del file nella risposta), `attributePatterns` vuoto. Copia in `Tools/TAIGUI/TAIGUI/providers/` non fatta (scelta dell'utente aperta).
Evidenze funzionali sul DOM reale (log di "Prova profilo"): selettori `input=1, send=1, fileInput=1, streaming=0` a riposo; invio con `PromptDriver` riuscito (`invio rilevato (user-submit)`); streaming rilevato dal `DomBridge` (`iniziato` 22:27:24, `finito` 22:27:28, e di nuovo sull'invio manuale delle 22:28:26); upload effettivo a livello di pagina (vedi Problem).
Selettori da NON usare su Claude: `aria-label` (localizzati e con titoli di chat o nome utente), id generati `_r_xx_` e `base-ui-_r_...`, id dell'input file (`chat-input-file-upload-onpage`/`-bottom`), il pulsante "Scarica <file>" (nessun `data-testid`, `aria-label` dinamico, id generato). Pulsante stop stabile osservato: `button[data-testid="chat-input-stop"]` (lo schema v1 non ha un campo per lo stop). Altri segnali di streaming: `article[data-perf-row-streaming="true"]`, `#dock[data-busy="true"]`.
Verifica: build senza avvisi, 327 test verdi.
Remaining (da 5.9, integrale; "5.9.2" è questo task):
Tutto confluisce in `5.9.2` (dopo `5.9.1`): (1) evidenza del download (premere "Scarica" nella card del file, verificare l'artefatto in attesa del pannello, non ancora provato); (2) evidenza dell'upload ripetuta con `Uploader` corretto: un solo allegato e `Success=true`; (3) passi finali del contratto: nota di documentazione, delta del changelog, valori da propagare a 5.10, 5.11, 5.12, `advance` e commit di chiusura.
Stato ereditato: commit `partial` di 5.9 con i sei file dello scope: yes. Uncommitted files: none.
Actions:
1. L'utente rilancia "Prova profilo" su Claude (profilo già installato): attesi un solo allegato, `Success=true`, invio riuscito, streaming `iniziato` e `finito`.
2. Prova del download: far creare un file a Claude, premere "Scarica" nella shell, verificare che compaia tra gli artefatti in attesa (`DownloadInterceptor`).
3. Chiedi se copiare il profilo anche in `Tools/TAIGUI/TAIGUI/providers/`.
4. Doc-note `.ai-context/doc-notes/5.9.2.md`: come si calibra un profilo (sonda, "DevTools", "Prova profilo"), dove stanno i file, cosa fare quando un provider cambia la UI.
5. Delta sintetico del changelog con "Sonda DOM", "DevTools", "Prova profilo" e il profilo Claude calibrato.
6. Scrivi `.ai-context/propagated/zebra-verde-5.9.2.md`, poi `advance` e commit di chiusura.
Acceptance criteria:
- Upload, invio, streaming e download funzionano con evidenza nel ToLlm e nel log del pannello.
- I selettori non contengono classi generate né testi localizzati fragili, oppure il limite è annotato in ESITO.
- Delta sintetico fornito all'utente senza allegare il file.
Out of scope: altri provider, collegamento dei comandi al flusso automatico.
Rollback: elimina il profilo creato.
Delivery: nessuna verifica automatica del DOM reale; l'esito dell'interazione è riportato dall'utente.
</task>

### [RIP — ANNULLATO] Canale read-only automatico con degrado controllato
<task tid="5.10">
[RIP — ANNULLATO: NON ESEGUIRE] Vedi `Documentation/Changelog.md`, `Tools/TAIGUI/TAIGUI/Documentation/Changelog.md` e `.ai-context/ZebraVerde/TAIGUI-M5-sospensione-e-propagated.md`.
Canale read-only automatico con degrado controllato
Objective: un `context-request` emesso dal chat viene scaricato, elaborato dal watcher esistente e il `context-out` risultante è caricato in chat e inviato, senza intervento; se un passo DOM fallisce la shell degrada senza bloccarsi.
Risk: R2. Dependencies: 5.4, 5.5, 5.6, 5.7, 5.8, 5.9.2. Doc impact: note
Nota 5.9.1: `Uploader.UploadAsync` verifica l'esito tramite evento `change` (la pagina può azzerare l'input) e cambia variante solo su errore CDP; un esito incerto è `Success=false` e non va ritentato. Sostituisce quanto detto sulla verifica nell'esito dello spike 5.4.
Conv. M5: `.cs` CRLF con riga di copyright `© 2026 Stefano Vesco (IK0VCK) - CatSW. All rights reserved.`; codice sotto `Tools/TAIGUI/`; Core `net11.0`, shell `net11.0-windows`; test xunit.v3. Il `context-out` vive in `<root>/.turbo-ai` e viene archiviato all'arrivo del file successivo: va caricato subito. Il formato dei bundle ha righe `<<<FILE path="..." bytes=... sha256=...>>>`. Per `Tools/TAIGUI/TAIGUI/Documentation/Changelog.md` fornisci all'utente il solo delta sintetico (Keep a Changelog 1.1.0, sotto `## [Unreleased]`) senza leggere né allegare il file.
Esito spike 5.4 (GO, verificato): `Uploader.UploadAsync(string cssSelector, string absolutePath)` (`Tools/TAIGUI/TAIGUI/Uploader.cs`) popola un `<input type="file">` con `DOM.setFileInputFiles` via `CallDevToolsProtocolMethodAsync`. Variante funzionante: `nodeId` (`DOM.getDocument`, `DOM.querySelector`, `DOM.setFileInputFiles`); `DOM.enable` non serve; fallback già presenti nell'`Uploader`: `nodeId`+`DOM.enable`, `objectId`, `objectId`+`DOM.enable`. Limiti: nessun problema verificato fino a 25 MiB (26214400 byte), oltre non verificato; CDP riceve solo il path, non il contenuto. Il path deve essere assoluto e il file esistente, altrimenti `UploadAsync` lancia eccezione; restituisce un `UploadResult` con la variante usata e il log dei tentativi. L'evento `change` della pagina scatta da solo dopo `setFileInputFiles` ed è asincrono: per verificarlo serve un breve polling (3 s nel selftest).
Actions:
1. Core `ContextOutGuard.Check(path, root)`: legge solo le righe `<<<FILE path=` e restituisce `Ok` o `NeedsConfirmation(motivo)` se un path è assoluto, contiene `..`, oppure il nome o l'estensione rientra in `.env`, `.env.*`, `*.pfx`, `*.p12`, `*.key`, `*.pem`, `id_rsa*`, `*.kdbx`, `*secret*`. Test.
2. `AutomationStep`: esegue un passo DOM con timeout `stepMs`; al fallimento porta la macchina (5.7) in `AutomationDegraded`, mostra un banner non bloccante con il testo esatto "Automazione DOM non riuscita — Fallback manuale attivo" e disattiva i passi DOM fino a "Riprova automazione" o ricarica del profilo. Download e watcher continuano a funzionare e l'utente può scaricare e trascinare a mano.
3. `ReadOnlyChannel`: a context-request approvata (5.5) attende `ContextOutReady` con `requestName` corrispondente (5.6); timeout 120 s con messaggio "context-out non prodotto: controlla il watcher". Se la sonda indica watcher spento, avviso immediato. Ricevuto il `context-out`: `ContextOutGuard` (se `NeedsConfirmation`, chiede un click all'utente nel pannello), poi `Uploader.UploadAsync` con la variante CDP stabilita in 5.4, poi `PromptDriver.SendAsync(profilo.autoSendText)`.
4. Modalità `--selftest readonly` con pagina finta, context-out finto depositato in una cartella temporanea e profilo di test: percorso felice e percorso degradato (selettore assente: banner, nessuna eccezione).
5. Doc-note `.ai-context/doc-notes/5.10.md`: flusso, guardia sui path, comportamento di degrado, differenza rispetto al flusso manuale.
6. Fornisci all'utente il solo delta sintetico (Keep a Changelog 1.1.0, LF, da inserire in cima sotto `## [Unreleased]`) con `ContextOutGuard`, `AutomationStep`, `ReadOnlyChannel` e `--selftest readonly`.
Acceptance criteria:
- Build e test PASS; `--selftest readonly` exit 0 nei due scenari.
- Verifica manuale dell'utente con il profilo di 5.9: context-request, context-out in chat, invio.
- Delta sintetico per `Tools/TAIGUI/TAIGUI/Documentation/Changelog.md` (sotto `## [Unreleased]`) fornito all'utente senza allegare il file.
Out of scope: canale write, ToLlm, Autopilot.
Rollback: elimina i file creati.
##### Extra Startup Files
- Documentation/bozze-idee/ZebraVerde/architettura_shell_net_10_webview2_evoluzione_tecnica_turboai.md
</task>

### [RIP — ANNULLATO] Iniezione delle aux-skills dal pannello
<task tid="5.11">
[RIP — ANNULLATO: NON ESEGUIRE] Vedi `Documentation/Changelog.md`, `Tools/TAIGUI/TAIGUI/Documentation/Changelog.md` e `.ai-context/ZebraVerde/TAIGUI-M5-sospensione-e-propagated.md`.
Iniezione delle aux-skills dal pannello
Objective: il pannello elenca le micro-skill di `.turbo-ai/aux-skills` e ne carica una scelta nella chat con un click, al posto della copia manuale in Downloads di `aux-skills.cmd`.
Risk: R1. Dependencies: 5.4, 5.8, 5.9.2. Doc impact: note
Nota 5.9.1: `Uploader.UploadAsync` verifica l'esito tramite evento `change` (la pagina può azzerare l'input) e cambia variante solo su errore CDP; un esito incerto è `Success=false` e non va ritentato. Sostituisce quanto detto sulla verifica nell'esito dello spike 5.4.
Conv. M5: `.cs` e `.xaml` CRLF con riga di copyright `© 2026 Stefano Vesco (IK0VCK) - CatSW. All rights reserved.`; codice sotto `Tools/TAIGUI/`; shell `net11.0-windows`; test xunit.v3. `.turbo-ai/aux-skills.cmd` resta invariato (serve anche senza shell). Per `Tools/TAIGUI/TAIGUI/Documentation/Changelog.md` fornisci all'utente il solo delta sintetico (Keep a Changelog 1.1.0, sotto `## [Unreleased]`) senza leggere né allegare il file.
Esito spike 5.4 (GO, verificato): `Uploader.UploadAsync(string cssSelector, string absolutePath)` (`Tools/TAIGUI/TAIGUI/Uploader.cs`) popola un `<input type="file">` con `DOM.setFileInputFiles` via `CallDevToolsProtocolMethodAsync`. Variante funzionante: `nodeId` (`DOM.getDocument`, `DOM.querySelector`, `DOM.setFileInputFiles`); `DOM.enable` non serve; fallback già presenti nell'`Uploader`: `nodeId`+`DOM.enable`, `objectId`, `objectId`+`DOM.enable`. Limiti: nessun problema verificato fino a 25 MiB (26214400 byte), oltre non verificato; CDP riceve solo il path, non il contenuto. Il path deve essere assoluto e il file esistente, altrimenti `UploadAsync` lancia eccezione; restituisce un `UploadResult` con la variante usata e il log dei tentativi. L'evento `change` della pagina scatta da solo dopo `setFileInputFiles` ed è asincrono: per verificarlo serve un breve polling (3 s nel selftest).
Actions:
1. Core `AuxSkillCatalog.List(auxSkillsDir)`: stessa regola di `aux-skills.cmd`, solo i `*.md` diretti della cartella (nessuna sottocartella, quindi esclusa `documenters/`), ordinati per nome; elenco vuoto o cartella mancante gestiti senza eccezioni. Test.
2. Pannello: menu "Aux-skills" con l'elenco; la scelta carica il file con `Uploader.UploadAsync` direttamente dal percorso sorgente (nessuna copia in Downloads). Non invia il turno: l'utente aggiunge il suo testo e invia. Se il passo DOM fallisce, degrada come in 5.10 e mostra nel log il percorso del file da trascinare a mano.
3. Doc-note `.ai-context/doc-notes/5.11.md`.
4. Fornisci all'utente il solo delta sintetico (Keep a Changelog 1.1.0, LF, da inserire in cima sotto `## [Unreleased]`) con `AuxSkillCatalog` e menu "Aux-skills" del pannello.
Acceptance criteria:
- Build e test PASS.
- Verifica manuale dell'utente: la micro-skill compare come allegato nella chat del profilo di 5.9.
- Delta sintetico per `Tools/TAIGUI/TAIGUI/Documentation/Changelog.md` (sotto `## [Unreleased]`) fornito all'utente senza allegare il file.
Out of scope: aux-skills in sottocartelle, ruoli `documenter`, modifica di `aux-skills.cmd`.
Rollback: elimina i file creati e il menu.
##### Extra Startup Files
- .turbo-ai/aux-skills.cmd
</task>

### [RIP — ANNULLATO] Canale write con approvazione 1-Click e ritorno di ToLlm
<task tid="5.12">
[RIP — ANNULLATO: NON ESEGUIRE] Vedi `Documentation/Changelog.md`, `Tools/TAIGUI/TAIGUI/Documentation/Changelog.md` e `.ai-context/ZebraVerde/TAIGUI-M5-sospensione-e-propagated.md`.
Canale write con approvazione 1-Click e ritorno di ToLlm
Objective: dopo "Approva ed Esegui" lo ZIP entra in Downloads, il watcher Python lo applica, e il ToLlm risultante viene caricato in chat e inviato.
Risk: R3. Dependencies: 5.10. Doc impact: note
Nota 5.9.1: `Uploader.UploadAsync` verifica l'esito tramite evento `change` (la pagina può azzerare l'input) e cambia variante solo su errore CDP; un esito incerto è `Success=false` e non va ritentato. Sostituisce quanto detto sulla verifica nell'esito dello spike 5.4.
Conv. M5: `.cs` CRLF con riga di copyright `© 2026 Stefano Vesco (IK0VCK) - CatSW. All rights reserved.`; codice sotto `Tools/TAIGUI/`; Core `net11.0`, shell `net11.0-windows`; test xunit.v3. La shell NON estrae ZIP, NON esegue script e NON invoca ContextBundler: il contratto FromLlm (ZIP `FromLlm-*.zip` senza cartella contenitore, un solo script in `.turbo-ai/temp`, validazione e archiviazione in `.turbo-ai/history`) resta di `process-from-llm.py` e `process-zip-and-scripts-from-llm.py`. Per `Tools/TAIGUI/TAIGUI/Documentation/Changelog.md` fornisci all'utente il solo delta sintetico (Keep a Changelog 1.1.0, sotto `## [Unreleased]`) senza leggere né allegare il file.
Esito spike 5.4 (GO, verificato): `Uploader.UploadAsync(string cssSelector, string absolutePath)` (`Tools/TAIGUI/TAIGUI/Uploader.cs`) popola un `<input type="file">` con `DOM.setFileInputFiles` via `CallDevToolsProtocolMethodAsync`. Variante funzionante: `nodeId` (`DOM.getDocument`, `DOM.querySelector`, `DOM.setFileInputFiles`); `DOM.enable` non serve; fallback già presenti nell'`Uploader`: `nodeId`+`DOM.enable`, `objectId`, `objectId`+`DOM.enable`. Limiti: nessun problema verificato fino a 25 MiB (26214400 byte), oltre non verificato; CDP riceve solo il path, non il contenuto. Il path deve essere assoluto e il file esistente, altrimenti `UploadAsync` lancia eccezione; restituisce un `UploadResult` con la variante usata e il log dei tentativi. L'evento `change` della pagina scatta da solo dopo `setFileInputFiles` ed è asincrono: per verificarlo serve un breve polling (3 s nel selftest).
Actions:
1. `WriteChannel`: su `Approve()` di un `PendingArtifact` (5.5) memorizza l'istante di approvazione e attende un `ToLlmUpdated` (5.6) più recente di quell'istante, con timeout configurabile (default 15 minuti). Allo scadere: banner "ToLlm non aggiornato: controlla il watcher" e nessun invio.
2. A `ToLlmUpdated`: mostra l'esito nel log; poi `Uploader.UploadAsync` del file ToLlm indicato dal watcher (5.6, non un nome fisso) e `PromptDriver.SendAsync(profilo.autoSendText)` tramite `AutomationStep` (5.10). Se l'esito è `Failed` lo invia comunque (il modello deve vederlo) ed evidenzia l'errore nel pannello.
3. Una sola approvazione in volo alla volta: un secondo `PendingArtifact` resta in coda finché il ciclo precedente non termina o scade.
4. Test Core con orologio e watcher finti: ciclo completo, timeout, doppio artefatto, esito `Failed`. Modalità `--selftest write`: pagina finta, ZIP finto in `PendingDir`, `ToLlm` finto depositato in cartella temporanea (mai la vera Downloads).
5. Doc-note `.ai-context/doc-notes/5.12.md`: flusso a 1 click, cosa vede l'utente prima di approvare (voci dello ZIP), cosa fa il watcher dopo.
6. Fornisci all'utente il solo delta sintetico (Keep a Changelog 1.1.0, LF, da inserire in cima sotto `## [Unreleased]`) con `WriteChannel`, ritorno `ToLlm` e `--selftest write`.
Acceptance criteria:
- Build e test PASS; `--selftest write` exit 0.
- Verifica manuale dell'utente con un ZIP innocuo (uno script che scrive solo ToLlm): approvazione, esecuzione da parte del watcher, ToLlm in chat.
- Delta sintetico per `Tools/TAIGUI/TAIGUI/Documentation/Changelog.md` (sotto `## [Unreleased]`) fornito all'utente senza allegare il file.
Out of scope: Autopilot, commit.
Rollback: elimina i file creati.
##### Extra Startup Files
- .turbo-ai/artifacts/process-zip-and-scripts-from-llm.py
- Documentation/bozze-idee/ZebraVerde/architettura_shell_net_10_webview2_evoluzione_tecnica_turboai.md
</task>

### [RIP — ANNULLATO] Full Autopilot con guardie e commit a fine task
<task tid="5.13">
[RIP — ANNULLATO: NON ESEGUIRE] Vedi `Documentation/Changelog.md`, `Tools/TAIGUI/TAIGUI/Documentation/Changelog.md` e `.ai-context/ZebraVerde/TAIGUI-M5-sospensione-e-propagated.md`.
Full Autopilot con guardie e commit a fine task
Objective: in modalità Full Autopilot la shell approva e invia in automatico i cicli write di un task, si ferma al primo errore o a fine task, e a fine task esegue il commit atomico con il messaggio stampato dallo ZIP di chiusura, verificandolo.
Risk: R3. Dependencies: 5.12, 5.6. Doc impact: note
Conv. M5: `.cs` CRLF con riga di copyright `© 2026 Stefano Vesco (IK0VCK) - CatSW. All rights reserved.`; codice sotto `Tools/TAIGUI/`; Core `net11.0`, shell `net11.0-windows`; test xunit.v3. Un task si chiude con uno ZIP il cui script esegue `advance` (che sposta `tid` in `.ai-context/tai-state.json`), `git add`, e stampa `git commit -m "<TAG> - <descrizione>"` e `.\tais check-commit --tid <X>`; ogni task parte in una sessione pulita, quindi l'Autopilot si ferma a fine task. Non esegue mai `git push`, `git add` né `git reset`. Per `Tools/TAIGUI/TAIGUI/Documentation/Changelog.md` fornisci all'utente il solo delta sintetico (Keep a Changelog 1.1.0, sotto `## [Unreleased]`) senza leggere né allegare il file.
Actions:
1. Sondaggio del formato reale: chiedi con context-request un campione, ad esempio `rg -l "git commit -m" .turbo-ai/history` dalla root, e leggi uno o due ToLlm di chiusura per fissare il parsing della riga `git commit -m "..."`.
2. Attivazione: l'interruttore Autopilot (5.8) si abilita solo se `IWatcherProbe` dice watcher attivo, `ToLlmResult` è parsabile (se in 5.6 risultava `Unknown` per assenza di `RISULTATO:`, l'Autopilot resta disabilitato e va rinviato a un task di allineamento), e `git status --short` è vuoto o contiene solo file non tracciati. Stato non persistito, parte sempre da `1-Click`.
3. `ApprovalPolicy` (5.5) in Autopilot: AutoApprove per ZIP e script solo se l'host è consentito, la dimensione entro il tetto, le voci dello ZIP non hanno path assoluti né `..`, e c'è al più uno script in `.turbo-ai/temp/FromLlm-*.py|ps1`; altrimenti ricade su AskUser.
4. Ciclo: dopo ogni ToLlm con `Ok` invia in automatico (5.12). Si ferma, disattiva l'Autopilot e lancia un'allerta (suono, cornice come in 5.8) se: `ToLlmResult` non è `Ok`; passano 10 cicli automatici consecutivi senza chiusura; il watcher si ferma; un passo DOM degrada.
5. Rilevamento di fine task: `tid` in `tai-state.json` cambia rispetto all'istante di approvazione. Il tid completato `X` è il valore precedente. Commit: estrai dal ToLlm la riga `git commit -m "<messaggio>"`; verifica con `.\tais tag --tid X` (cmd `.turbo-ai/tais.cmd`) che il messaggio inizi con il tag atteso; verifica che l'indice contenga qualcosa (`git diff --cached --quiet` con exit 1); poi `git commit` con `ProcessStartInfo.ArgumentList` (nessuna interpolazione di shell) nella root; poi `tais check-commit --tid X` che deve dare exit 0. Qualunque verifica fallita: nessun commit, allerta e messaggio con la causa. Fine task: l'Autopilot si disattiva.
6. Errore: nessun ripristino automatico. Il pannello mostra l'ultimo commit sicuro (`git log -1 --oneline`) e un pulsante che copia negli appunti `git reset --hard <hash>` senza eseguirlo.
7. Test Core con orologio, watcher e git finti: ciclo felice, errore a metà, limite dei 10 cicli, rilevamento di fine task, messaggio con tag sbagliato, indice vuoto, ZIP con path non ammessi (ricade su AskUser). Modalità `--selftest autopilot` su repository git temporaneo creato dal test.
8. Doc-note `.ai-context/doc-notes/5.13.md`: guardie, cosa non fa (push, add, reset), rischio residuo (script generati da un modello eseguiti senza lettura umana), consiglio d'uso solo su task a rischio basso.
9. Fornisci all'utente il solo delta sintetico (Keep a Changelog 1.1.0, LF, da inserire in cima sotto `## [Unreleased]`) con modalità Full Autopilot, guardie, commit atomico e `--selftest autopilot`.
Acceptance criteria:
- Build e test PASS; `--selftest autopilot` exit 0 su repository temporaneo.
- Nessun test tocca il repository vero né la vera Downloads.
- Verifica manuale dell'utente su un task R1 innocuo: ciclo automatico, commit con tag corretto, `check-commit` PASS.
- Delta sintetico per `Tools/TAIGUI/TAIGUI/Documentation/Changelog.md` (sotto `## [Unreleased]`) fornito all'utente senza allegare il file.
Out of scope: aprire la chat del task successivo, `git push`, `git reset` automatico.
Rollback: disabilita l'interruttore (nessuno stato persistito); elimina i file creati.
Delivery: la verifica manuale a fine task è dell'utente; lo script di verifica esegue build e test.
##### Extra Startup Files
- Documentation/bozze-idee/ZebraVerde/architettura_shell_net_10_webview2_evoluzione_tecnica_turboai.md
</task>

### [RIP — ANNULLATO] Plug-in documenter shell-desktop
<task tid="5.14">
[RIP — ANNULLATO: NON ESEGUIRE] Vedi `Documentation/Changelog.md`, `Tools/TAIGUI/TAIGUI/Documentation/Changelog.md` e `.ai-context/ZebraVerde/TAIGUI-M5-sospensione-e-propagated.md`.
Plug-in documenter shell-desktop
Objective: esiste il plug-in `.turbo-ai/aux-skills/documenters/shell-desktop.md`, usabile come `documenter:shell-desktop`.
Risk: R1. Dependencies: 5.13. Doc impact: none
Conv. M5: `.md` LF; file di skill senza prosa esplicativa superflua (sintetici, in inglese come gli altri); un plug-in = una competenza; i plug-in non sono micro-skill da allegare a mano (stanno in `aux-skills/documenters/`, scoperti dinamicamente, front matter facoltativo, `description:` alimenta l'indice).
Actions:
1. Leggi `documenter.md` e `bug-hunter-killer.md` (Extra) per forma, front matter e regole non indebolibili del ruolo base.
2. Crea `.turbo-ai/aux-skills/documenters/shell-desktop.md`: `description:` di una riga; linee guida per documentare la shell: installazione e avvio (`.turbo-ai/taigui.cmd`, publish), profili provider e calibrazione, canali read-only e write, modalità 1-Click e Full Autopilot con i rischi, avvisi sui termini d'uso dei provider, risoluzione dei problemi (watcher spento, selettori rotti, degrado), cosa la shell non fa. Massimo 40 righe.
Acceptance criteria:
- Il file esiste in `.turbo-ai/aux-skills/documenters/`, ha la forma degli altri plug-in e non supera 40 righe.
Out of scope: scrivere la documentazione (5.15).
Rollback: elimina il file.
##### Extra Startup Files
- .turbo-ai/skills/default/documenter.md
- .turbo-ai/aux-skills/documenters/bug-hunter-killer.md
</task>

### [RIP — ANNULLATO] Documentazione della shell desktop
<task tid="5.15">
[RIP — ANNULLATO: NON ESEGUIRE] Vedi `Documentation/Changelog.md`, `Tools/TAIGUI/TAIGUI/Documentation/Changelog.md` e `.ai-context/ZebraVerde/TAIGUI-M5-sospensione-e-propagated.md`.
Documentazione della shell desktop
Role: documenter:shell-desktop
Objective: esiste `Documentation/TAIGUI.md`, guida in italiano per utente e sviluppatore costruita dalle doc-note di M5.
Risk: R1. Dependencies: 5.14. Doc impact: none
Conv. M5: `.md` LF; la documentazione di TurboAI può citare il proprio workflow agentico (override di governance). Ingresso nel ruolo: `.\tais enter-role documenter:shell-desktop --recover plan-executor`.
Actions:
1. Leggi le doc-note elencate in Extra e scrivi `Documentation/TAIGUI.md`: scopo, requisiti (SDK .NET 11 per sviluppare, runtime e WebView2 per usare), avvio (`.turbo-ai/taigui.cmd`, publish), struttura dei progetti, profili provider (schema v1, cartelle, override, calibrazione con la sonda), canale read-only, canale write a 1 click, Full Autopilot e relative guardie, aux-skills, stato `AwaitingUserDecision`, degrado controllato, risoluzione dei problemi, limiti e avvertenza sui termini d'uso dei provider.
2. Non duplicare ciò che sta già nelle doc-note oltre il necessario; il documento resta navigabile (indice in cima).
Acceptance criteria:
- Il documento copre tutte le sezioni elencate e cita i comandi esatti delle doc-note.
- Nessun percorso o comando non presente nelle doc-note o nel codice.
Out of scope: aggiornare `TurboAI.md`, `Changelog.md` (5.16).
Rollback: elimina il file.
Delivery: dopo `advance`, se il ruolo non è tornato a `plan-executor`, lo ZIP stampa `.\tais restore` per l'utente.
##### Extra Startup Files
- .ai-context/doc-notes/5.1.md
- .ai-context/doc-notes/5.3.md
- .ai-context/doc-notes/5.5.md
- .ai-context/doc-notes/5.9.2.md
- .ai-context/doc-notes/5.10.md
- .ai-context/doc-notes/5.11.md
- .ai-context/doc-notes/5.12.md
- .ai-context/doc-notes/5.13.md
</task>

### [RIP — ANNULLATO] Allineamento TDM, versione e Changelog per la chiusura di M5
<task tid="5.16">
[RIP — ANNULLATO: NON ESEGUIRE] Vedi `Documentation/Changelog.md`, `Tools/TAIGUI/TAIGUI/Documentation/Changelog.md` e `.ai-context/ZebraVerde/TAIGUI-M5-sospensione-e-propagated.md`. L'allineamento TDM/Changelog per i task chiusi fino a `5.9.1` (inclusi `5.5.1`, `5.5.2`, `5.6.1`) confluisce in `6.1`.
Allineamento TDM, versione e Changelog per la chiusura di M5
Objective: `TurboAI.md`, `README.md` di `.turbo-ai` e `Documentation/Changelog.md` descrivono TurboAI 1.6.0 con la shell desktop.
Risk: R1. Dependencies: 5.15. Doc impact: none
Conv. M5: `.md` LF; modifiche con script che applica sostituzioni ancorate al testo (mai frasi da copiare dalla chat); Changelog in formato Keep a Changelog, si aggiunge solo il nuovo delta senza toccare le versioni storiche; versione di TurboAI attuale 1.5.0, TDM 1.4; regola di governance `versione-turbo-ai`: la versione nel front matter di `README.md` si allinea a `Documentation/Changelog.md`.
Actions:
1. In `.turbo-ai/docs/TurboAI.md`: aggiorna l'introduzione della sezione 12 da "versione 1.5.0 (Milestone M2, M3 e M4)" a "versione 1.6.0 (Milestone M2, M3, M4 e M5)"; aggiungi la sottosezione `### 12.10 Shell desktop (TAIGUI)` con architettura (progetti Core, shell, test; nessuna esecuzione propria: delega al watcher), canali read-only e write, modalità 1-Click e Full Autopilot e guardie, profili provider, `AwaitingUserDecision`, degrado, aux-skills, e rinvio a `Documentation/TAIGUI.md`; allinea i riferimenti alla versione corrente con `rg -n "1\.5\.0" .turbo-ai/docs/TurboAI.md`. Il TDM resta 1.4 salvo che il documento indichi altro; non toccare il front matter del piano (è del proprietario).
2. `.turbo-ai/README.md`: porta `versione-turbo-ai` a 1.6.0 e aggiorna eventuali menzioni dei componenti (`taigui.cmd`).
3. `Documentation/Changelog.md`: consolida l'eventuale sezione `## [Unreleased]` (incluse le menzioni correttive di `5.2.1` e `5.2.2`) in una nuova `## [1.6.0] - <data odierna>` prima di `## [1.5.0]` con `### Added` (shell desktop, canale read-only automatico, canale write a 1 click, Full Autopilot, profili provider, aux-skills dal pannello, `taigui.cmd`) e `### Notes` (ContextBundler invariato su .NET 10; shell su .NET 11; avvertenza termini d'uso).
4. Verifica finale di `Tools/TAIGUI/TAIGUI/Documentation/Changelog.md` (Keep a Changelog 1.1.0, LF): controlla la coerenza delle voci sotto `## [Unreleased]` per i task `5.1`–`5.13` ed esegui l'eventuale taglio versione previsto per TAIGUI.
Acceptance criteria:
- `rg -n "1\.6\.0"` mostra la stessa versione in TurboAI.md, README e Changelog; nessun riferimento residuo a 1.5.0 come versione corrente.
- Le sezioni storiche del Changelog sono invariate (diff solo di aggiunta).
- `Tools/TAIGUI/TAIGUI/Documentation/Changelog.md` verificato per coerenza delle voci `## [Unreleased]` e dell'eventuale taglio versione (Keep a Changelog 1.1.0, LF).
- `git diff --stat` coerente con i file documentali modificati (incluso `Tools/TAIGUI/TAIGUI/Documentation/Changelog.md` se aggiornato) più lo ZIP di chiusura standard.
Out of scope: modificare il piano, le skill o il codice.
Rollback: `git restore` dei file modificati.
##### Extra Startup Files
- Documentation/TAIGUI.md
- .turbo-ai/docs/TurboAI.md
- .turbo-ai/README.md
- Tools/TAIGUI/TAIGUI/Documentation/Changelog.md
</task>

---

## M6 — Banco di prova e messa a punto della macchina a stati multiruolo [DETTAGLIATA]

**Obiettivi e specifiche raccolte:**
- **Obiettivo e rilascio in due tranche (`TurboAI 1.5.1` -> `TurboAI 1.5.2`):** nell'uso attuale (chat manuale, senza `TAIGUI`) dare valore concreto e misurato ai ruoli operativi, usando il codice attuale di `ContextBundler` (`.NET 10`, senza upgrade a `.NET 11` / `C# 15`) come caso di studio.
- **Tranche 1 — Urgente per rilascio `TurboAI 1.5.1`:**
  - **`6.1` Allineamento M5 minimale:** aggiornamento essenziale di `TurboAI.md` (TDM 1.5), `Documentation/Changelog.md` e `.turbo-ai/Readme.md` per i soli interventi TurboAI chiusi in `M5` (`5.2.1`, `5.2.2`, `5.5.1`, `5.5.2`, `5.6.1`, fix ordine commit), senza riscrivere quanto già riportato dall'utente nei changelog su `TAIGUI`/`ZebraVerde-M5`.
  - **Ordine `documenter` prima del sistema esperto + passaggi tra ruoli + fine piano + uso `rg`/`ContextBundler`:**
    - Provare e affinare **`documenter`** prima di `prepare-expert-system`/`expert-system`: struttura base fissa `00-Indice-Documentazione.md` + `Changelog.md` + `n` documenti numerati `nn-<Argomento>.md`.
    - **Ciclo `doc-notes` (`.ai-context/doc-notes/`):** prefisso con alias di progetto (`<Alias>-<tid>.md`, es. `ZebraVerde-5.5.md`, da `Active Plan` → `Alias` in governance) per evitare collisioni tra piani; dopo l'uso da parte di `documenter`, cancellazione o spostamento in `.ai-context/doc-notes/processed/`; allineamento delle skill e bonifica delle note già presenti.
    - Verificare i passaggi fra ruoli (`enter-role`, `restore`, `plan-updater`, `bug-hunter-killer`) e assicurare che a fine piano (`tid: end` in `tai-state.py`, `startup-llm-session.py`, `plan-apply.py` e skill) venga proposto di passare in **`prepare-expert-system`** (e non direttamente/solo in `expert-system`).
    - Aggiungere in `plan-apply.py` un parametro opzionale (es. `--message "<descrizione>"`) e aggiornare il template di `plan-updater.md` per valorizzarlo sempre, così `ToLlm.txt` stampa direttamente il comando `git commit` pronto senza il segnaposto `<descrizione>`.
    - Verificare che le skill guidino all'uso appropriato di **`rg`** (`ripgrep`) e **`ContextBundler`** per estrarre porzioni mirate di file evitando di leggere interi file soprattutto se di grandi dimensioni.
  - **`prepare-expert-system` e `expert-system` su `ContextBundler`:**
    - Verificare se `prepare-expert-system` debba poter ingaggiare `documenter` quando la documentazione manca o è incompleta.
    - Far produrre a `prepare-expert-system` un **documento sintetico ad uso esclusivo** per rispondere prontamente alle domande dell'utente senza fare reverse engineering dell'intera solution (consultando all'occorrenza file mirati in `Documentation/` tramite `00-Indice-Documentazione.md` e porzioni via `rg`/`ContextBundler`).
    - Criterio di uscita: per ogni ruolo tenere, semplificare o togliere ciò che costa più di quanto rende.
  - **Taglio e pubblicazione `TurboAI 1.5.1`:** chiusura `Documentation/Changelog.md` (`## [1.5.1]`), `versione-turbo-ai: 1.5.1` in `.turbo-ai/Readme.md`, eventuale delta `TurboAI.md`.
- **Tranche 2 — Proseguimento `M6` per rilascio `TurboAI 1.5.2` (propedeutico a `M7`):**
  - **Set completo di plug-in `documenter` (`.turbo-ai/aux-skills/documenters/`):**
    - Verificare/estendere `database.md` (`nn-Database.md`) affinché tracci ogni operazione DB (`Lettura`, `Inserimento`, `Modifica`, `Cancellazione`) indicando oggetto/query/stored procedure e **File / Classe / Metodo** lato codice.
    - Aggiungere/verificare i plug-in mancanti: `file-flows.md` (`nn-Flussi-File.md` con tracciabilità `File/Classe/Metodo ↔ Operazione`), `architecture.md` (`nn-Architettura.md`), `security.md` (`nn-Sicurezza.md` con tracciabilità codice).
    - Plug-in per estrarre da solution legacy le **specifiche** (per sanare specifiche assenti/incomplete e supportare porting su nuova tecnologia rispettando le specifiche funzionali e distinguendo quelle tecniche modificabili): separati per mantenere un solo plug-in per task (`functional-specs.md` e `technical-specs.md`), con output splittato in **minimo due documenti** (Specifiche Funzionali e Specifiche Tecniche) dentro la sottocartella **`Documentation/Specifiche/`** insieme a **tutti gli allegati referenziati**, collegati da `00-Indice-Documentazione.md`.
  - **Leggibilità `tail-watch` e compattezza `ToLlm.txt`:** migliorare la leggibilità di `tail-watch` (gerarchia visiva/colori su stati, warning, errori e comandi) e ridurre la doppia stampa ridondante `[TAI-OUTCOME] ... status=OK diag=none` mantenendo la compatibilità con i test in `ToolsTests/`.
  - **Benchmark finale vs baseline monolitica da Git (in coda a `M6`, propedeutico a `M7`):** definire la baseline sulla singola skill monolitica (recuperata da Git) sugli stessi task di prova su `ContextBundler` (`.NET 10`) — metriche: consegna al primo tentativo, prompt per chiudere il task, byte bundle/skill, interventi manuali — snellimento finale, taglio **`TurboAI 1.5.2`** e allineamento finale `TurboAI.md`.
- **Deroga (`6.6.1`, `6.6.2`):** correzione di sicurezza su ContextBundler (contenimento dei path, segnalazioni nel bundle) su `.NET 10`, senza anticipare l'upgrade a `.NET 11` / `C# 15`.

### Definizione dei task di M6
<task tid="6.0">
6.0 - Definizione dei task di M6

Objective: produrre l'handoff `.ai-context/temp/for-plan-updater.md` che definisce i task `6.1...6.k` di M6, pronti per plan-updater (D1-D3 di `.ai-context/spec/tdm-1.4-numerazione-m0.md` e `.ai-context/spec/tdm-1.5-propagazione.md`). `6.0` non modifica codice né piano.
Risk: R1. Dependencies: M5 chiusa per annullamento.
Doc impact: none

Actions:
1. Leggi la bozza di M6 in fondo a questo testo, integrale, e i file di contesto ereditati dai task TurboAI di M5 (`.ai-context/propagated/zebra-verde-5.5.2.md`, `.ai-context/propagated/zebra-verde-5.6.1.md`, `.ai-context/ZebraVerde/TAIGUI-M5-sospensione-e-propagated.md`).
2. Organizza M6 in due tranche di rilascio (`TurboAI 1.5.1` urgente e `TurboAI 1.5.2` fino alla soglia di `M7`):
   - In `1.5.1`: `6.1` minimale (allineamento TDM/Changelog dei soli interventi TurboAI chiusi in M5 senza duplicare ciò che l'utente ha già scritto su TAIGUI); poi **prima** i task per `documenter` (struttura `00-Indice-Documentazione.md` + `Changelog.md` + `nn-*.md`, convenzione `doc-notes` `<Alias>-<tid>.md` + post-uso `processed/` o rimozione e bonifica file attuali, passaggi fra ruoli, opzione `prepare-expert-system` proposta a `end`, `--message` in `plan-apply.py` + `plan-updater.md` per commit pronto senza `<descrizione>`, uso appropriato di `rg`/`ContextBundler` su file grandi), **poi** `prepare-expert-system` + `expert-system` su `ContextBundler` `.NET 10` (verifica ingaggio `documenter`, creazione documento sintetico esclusivo leggendo miratamente `Documentation/` e porzioni via `rg`), e taglio **`TurboAI 1.5.1`**.
   - In `1.5.2`: set completo plug-in `documenter` (`database.md` CRUD↔Codice, `file-flows.md`, `architecture.md`, `security.md`, `functional-specs.md` + `technical-specs.md` in `Documentation/Specifiche/` con minimo 2 documenti + allegati referenziati), miglioramento leggibilità `tail-watch` / `ToLlm.txt`, e in fondo (propedeutico a `M7`) confronto/benchmark vs baseline monolitica da Git + taglio **`TurboAI 1.5.2`** e allineamento TDM finale.
3. Verifica sul codice reale (`.turbo-ai/artifacts/`, `.turbo-ai/skills/`, `.turbo-ai/aux-skills/documenters/`, `.ai-context/doc-notes/`, `tail-watch`, `Tools/ContextBundler/`) i path esatti tramite `list-files.cmd` / `rg` / `context-request` mirate (non chiedere il piano intero, non fare upgrade `.NET 11`).
4. Controlla le decisioni delle milestone precedenti che M6 deve rispettare e riscrivile per esteso nei task (per i valori prodotti a runtime dichiara `PROPAGATE TO <tid>: <valore>` secondo TDM 1.5).
5. Scrivi l'handoff nel layout di plan-executor sezione 5: prima riga `tid: 6.0`; Problem = "Definizione dei task di M6"; Suggested plan change = elenco completo dei task `6.1...6.k` in formato plan-common (primo task `6.1` = allineamento minimale TDM/Changelog per TurboAI in M5; ultimo task = allineamento TDM e changelog per `1.5.2`) e cambio dell'intestazione da `[BOZZA]` a `[DETTAGLIATA]`; Done = verifiche svolte; Remaining = none; Commit = no.
6. Consegna: ZIP con l'handoff e uno script che esegue `tai-state.py enter-role plan-updater --recover plan-executor`. Nessun advance, nessun commit. Poi sessione nuova.

Acceptance criteria:
- Ogni task proposto è closed-book, con tid `6.1...6.k` crescenti (terzo livello riservato agli inserimenti), `Doc impact`, Target Paths esatti o un task di discovery, `##### Extra Startup Files` come ultima sezione.
- Rispetta la sequenza concordata (`1.5.1` urgente con `documenter`/`doc-notes`/`end`->`prepare-expert-system`/`rg` prima di `prepare-expert-system`+`expert-system`; poi `1.5.2` con plug-in completi incluse `Documentation/Specifiche/`, `tail-watch`, e benchmark vs baseline monolitica in fondo prima di `M7`).
- Task di documentazione: un solo plug-in per task (`Role: documenter:<plugin>`), in sequenza dopo la parte che documentano; parti funzionalmente indipendenti in milestone distinte.
- Ogni task è eseguibile in una sessione free tier; altrimenti va spezzato.
- L'handoff comincia con la riga `tid: 6.0`.
Out of scope: scrivere il piano, modificare codice o skill, fare l'upgrade di `ContextBundler` a `.NET 11`, aggiungere verifiche sui termini d'uso di terzi o sull'esclusione open source di `Tools/TAIGUI`.
Rollback: nessuno (solo file temporanei).

Bozza di M6 (testo integrale)
Intestazione: M6 — Banco di prova e messa a punto della macchina a stati multiruolo [BOZZA]

**Obiettivi e specifiche raccolte:**
- **Obiettivo e rilascio in due tranche (`TurboAI 1.5.1` -> `TurboAI 1.5.2`):** nell'uso attuale (chat manuale, senza `TAIGUI`) dare valore concreto e misurato ai ruoli operativi, usando il codice attuale di `ContextBundler` (`.NET 10`, senza upgrade a `.NET 11` / `C# 15`) come caso di studio.
- **Tranche 1 — Urgente per rilascio `TurboAI 1.5.1`:**
  - **`6.1` Allineamento M5 minimale:** aggiornamento essenziale di `TurboAI.md` (TDM 1.5), `Documentation/Changelog.md` e `.turbo-ai/Readme.md` per i soli interventi TurboAI chiusi in `M5` (`5.2.1`, `5.2.2`, `5.5.1`, `5.5.2`, `5.6.1`, fix ordine commit), senza riscrivere quanto già riportato dall'utente nei changelog su `TAIGUI`/`ZebraVerde-M5`.
  - **Ordine `documenter` prima del sistema esperto + passaggi tra ruoli + fine piano + uso `rg`/`ContextBundler`:**
    - Provare e affinare **`documenter`** prima di `prepare-expert-system`/`expert-system`: struttura base fissa `00-Indice-Documentazione.md` + `Changelog.md` + `n` documenti numerati `nn-<Argomento>.md`.
    - **Ciclo `doc-notes` (`.ai-context/doc-notes/`):** prefisso con alias di progetto (`<Alias>-<tid>.md`, es. `ZebraVerde-5.5.md`, da `Active Plan` → `Alias` in governance) per evitare collisioni tra piani; dopo l'uso da parte di `documenter`, cancellazione o spostamento in `.ai-context/doc-notes/processed/`; allineamento delle skill e bonifica delle note già presenti.
    - Verificare i passaggi fra ruoli (`enter-role`, `restore`, `plan-updater`, `bug-hunter-killer`) e assicurare che a fine piano (`tid: end` in `tai-state.py`, `startup-llm-session.py`, `plan-apply.py` e skill) venga proposto di passare in **`prepare-expert-system`** (e non direttamente/solo in `expert-system`).
    - Aggiungere in `plan-apply.py` un parametro opzionale (es. `--message "<descrizione>"`) e aggiornare il template di `plan-updater.md` per valorizzarlo sempre, così `ToLlm.txt` stampa direttamente il comando `git commit` pronto senza il segnaposto `<descrizione>`.
    - Verificare che le skill guidino all'uso appropriato di **`rg`** (`ripgrep`) e **`ContextBundler`** per estrarre porzioni mirate di file evitando di leggere interi file soprattutto se di grandi dimensioni.
  - **`prepare-expert-system` e `expert-system` su `ContextBundler`:**
    - Verificare se `prepare-expert-system` debba poter ingaggiare `documenter` quando la documentazione manca o è incompleta.
    - Far produrre a `prepare-expert-system` un **documento sintetico ad uso esclusivo** per rispondere prontamente alle domande dell'utente senza fare reverse engineering dell'intera solution (consultando all'occorrenza file mirati in `Documentation/` tramite `00-Indice-Documentazione.md` e porzioni via `rg`/`ContextBundler`).
    - Criterio di uscita: per ogni ruolo tenere, semplificare o togliere ciò che costa più di quanto rende.
  - **Taglio e pubblicazione `TurboAI 1.5.1`:** chiusura `Documentation/Changelog.md` (`## [1.5.1]`), `versione-turbo-ai: 1.5.1` in `.turbo-ai/Readme.md`, eventuale delta `TurboAI.md`.
- **Tranche 2 — Proseguimento `M6` per rilascio `TurboAI 1.5.2` (propedeutico a `M7`):**
  - **Set completo di plug-in `documenter` (`.turbo-ai/aux-skills/documenters/`):**
    - Verificare/estendere `database.md` (`nn-Database.md`) affinché tracci ogni operazione DB (`Lettura`, `Inserimento`, `Modifica`, `Cancellazione`) indicando oggetto/query/stored procedure e **File / Classe / Metodo** lato codice.
    - Aggiungere/verificare i plug-in mancanti: `file-flows.md` (`nn-Flussi-File.md` con tracciabilità `File/Classe/Metodo ↔ Operazione`), `architecture.md` (`nn-Architettura.md`), `security.md` (`nn-Sicurezza.md` con tracciabilità codice).
    - Plug-in per estrarre da solution legacy le **specifiche** (per sanare specifiche assenti/incomplete e supportare porting su nuova tecnologia rispettando le specifiche funzionali e distinguendo quelle tecniche modificabili): separati per mantenere un solo plug-in per task (`functional-specs.md` e `technical-specs.md`), con output splittato in **minimo due documenti** (Specifiche Funzionali e Specifiche Tecniche) dentro la sottocartella **`Documentation/Specifiche/`** insieme a **tutti gli allegati referenziati**, collegati da `00-Indice-Documentazione.md`.
  - **Leggibilità `tail-watch` e compattezza `ToLlm.txt`:** migliorare la leggibilità di `tail-watch` (gerarchia visiva/colori su stati, warning, errori e comandi) e ridurre la doppia stampa ridondante `[TAI-OUTCOME] ... status=OK diag=none` mantenendo la compatibilità con i test in `ToolsTests/`.
  - **Benchmark finale vs baseline monolitica da Git (in coda a `M6`, propedeutico a `M7`):** definire la baseline sulla singola skill monolitica (recuperata da Git) sugli stessi task di prova su `ContextBundler` (`.NET 10`) — metriche: consegna al primo tentativo, prompt per chiudere il task, byte bundle/skill, interventi manuali — snellimento finale, taglio **`TurboAI 1.5.2`** e allineamento finale `TurboAI.md`.

##### Extra Startup Files
- .ai-context/spec/tdm-1.4-numerazione-m0.md
- .ai-context/spec/tdm-1.5-propagazione.md
- .ai-context/propagated/zebra-verde-5.5.2.md
- .ai-context/propagated/zebra-verde-5.6.1.md
- .ai-context/ZebraVerde/TAIGUI-M5-sospensione-e-propagated.md
</task>

### Allineamento M5 minimale per TurboAI
<task tid="6.1">
6.1 - Allineamento M5 minimale per TurboAI

Objective: allineare `.turbo-ai/docs/TurboAI.md`, `.turbo-ai/README.md` e `Documentation/Changelog.md` per i soli interventi TurboAI chiusi in M5 (`5.2.1`, `5.2.2`, `5.5.1`, `5.5.2`, `5.6.1` e fix ordine modifiche→stato→commit singolo), senza riscrivere né duplicare ciò che è già riportato su TAIGUI / ZebraVerde-M5.
Risk: R1 · Dependencies: 6.0 · Doc impact: none

Target Paths:
- .turbo-ai/docs/TurboAI.md
- .turbo-ai/README.md
- Documentation/Changelog.md

Actions:
1. Aggiornare `.turbo-ai/docs/TurboAI.md`:
   - verificare `TDM-version: 1.5` nel frontmatter e coerenza con `.ai-context/spec/tdm-1.5-propagazione.md` e §7.1.6;
   - aggiornare §2.1, §3.1 e §3.2 sostituendo il flusso manuale obsoleto con la catena automatica del watcher da `FromC-<descrizione>.py` fino a `Downloads/ToLlm.txt` (`genera-zip.cmd` solo come fallback) e integrando il contenuto di `.ai-context/doc-notes/5.5.1.md` (`aistudio-rename.py`, marker `filename` per txt/md/py, whitelist `FromC-*.py` e `context-request-*.md`);
   - aggiornare §12 integrando le novità M5 lato TurboAI (modificabilità diretta del `tid` corrente non ancora eseguito in `plan-updater`/`plan-apply.py` v1.3, ordine modifiche→cambio stato `.\tais`→commit singolo in `plan-apply.py` v1.4, riferimento a TDM 1.5).
2. Aggiornare `.turbo-ai/README.md` §6 allineando il flusso watcher Canale C (`genera-zip.cmd` come fallback) e `updated`; mantenere `versione-turbo-ai: 1.5.1-alpha` fino al task di taglio `1.5.1`.
3. Verificare `Documentation/Changelog.md` sotto `## [Unreleased]`: preservare integralmente l'avviso su TAIGUI, la sezione `Deprecated` e le voci esistenti, completando solo eventuali dettagli mancanti sugli interventi TurboAI di M5 (lasciando `## [Unreleased]` aperto fino al taglio `1.5.1`, superando il riferimento storico a `1.6.0` presente nei file propagati di `5.5.2`/`5.6.1`).

Acceptance criteria:
- `TurboAI.md`, `.turbo-ai/README.md` e `Documentation/Changelog.md` riflettono esattamente lo stato dei soli task TurboAI chiusi in M5 senza duplicare o riscrivere le note TAIGUI.
- Nessun riferimento ad hash di commit nei file tracciati; ordine chiusura: modifiche -> `.\tais advance` -> commit singolo -> `.\tais check-commit --tid 6.1`.

Out of scope:
- Taglio di `## [1.5.1]` e cambio di `versione-turbo-ai` a `1.5.1`; modifica di skill o script Python; verifica ToS di terzi o esclusione open-source di `Tools/TAIGUI`.

##### Extra Startup Files
- .ai-context/doc-notes/5.5.1.md
- .ai-context/propagated/zebra-verde-5.5.2.md
- .ai-context/propagated/zebra-verde-5.6.1.md
- .turbo-ai/docs/TurboAI.md
- .turbo-ai/README.md
- Documentation/Changelog.md
</task>

### Affinamento documenter, struttura fissa e ciclo doc-notes
<task tid="6.2">
6.2 - Affinamento documenter, struttura fissa e ciclo doc-notes

Objective: codificare nella skill `documenter` la struttura fissa della documentazione (`00-Indice-Documentazione.md`, `Changelog.md`, `nn-<Argomento>.md`), introdurre la convenzione `doc-notes` con prefisso alias (`<Alias>-<tid>.md`, es. `ZebraVerde-5.5.md`, da `## Active Plan` → `Alias` in `.ai-context/SOLUTION_GOVERNANCE.md`) e ciclo post-uso (spostamento in `.ai-context/doc-notes/processed/`), allineare le skill/spec e bonificare le 19 note già presenti in `.ai-context/doc-notes/`.
Risk: R2 · Dependencies: 6.1 · Doc impact: note

Target Paths:
- .turbo-ai/skills/default/documenter.md
- .turbo-ai/skills/default/plan-common.md
- .turbo-ai/skills/default/plan-executor.md
- .turbo-ai/skills/default/plan-definer.md
- .turbo-ai/skills/default/plan-updater.md
- .turbo-ai/skills/default/expert-system.md
- .turbo-ai/skills/default/prepare-expert-system.md
- .turbo-ai/aux-skills/documenters/bug-hunter-killer.md
- .ai-context/spec/tdm-1.4-numerazione-m0.md
- .ai-context/doc-notes/processed/

Actions:
1. Aggiornare `.turbo-ai/skills/default/documenter.md` definendo la struttura base fissa in `Documentation/` (`00-Indice-Documentazione.md` + `Changelog.md` + `n` documenti numerati `nn-<Argomento>.md`), il divieto di duplicare indici paralleli e la regola post-uso delle doc-notes: al termine del task di documentazione che le consuma, il ruolo `documenter` sposta i soli file `<Alias>-<tid>.md` letti come input in `.ai-context/doc-notes/processed/` (includendo l'operazione in Git, senza spostare un'eventuale nota appena prodotta per il task corrente).
2. Aggiornare la convenzione `doc-notes` in `plan-common.md`, `plan-executor.md` (§3 e §4, richiedendo `plan-executor.md` via `context-request` se necessario), `plan-definer.md`, `plan-updater.md`, `expert-system.md`, `prepare-expert-system.md`, `aux-skills/documenters/bug-hunter-killer.md` e `tdm-1.4-numerazione-m0.md` (D4):
   - formato nome: `.ai-context/doc-notes/<Alias>-<tid>.md` (dove `<Alias>` è il valore esatto di `Alias` sotto `## Active Plan` in `SOLUTION_GOVERNANCE.md`, es. `ZebraVerde-6.2.md`);
   - layout invariato: max 15 righe, prima riga `tid: <tid>`, sezioni `## Cosa cambia`, `## Per chi`, `## File e comandi toccati`, `## Decisioni e motivo`, `## Documenti da aggiornare`;
   - mai append, un file per `(Alias, tid)`; in `##### Extra Startup Files` dei task di documentazione vanno elencati i path esatti `.ai-context/doc-notes/<Alias>-<tid>.md`.
3. Bonificare i 19 file preesistenti in `.ai-context/doc-notes/`: spostare `2.11.md`, `2.12.md`, `3.1.md`–`3.7.md`, `4.1.md`–`4.6.md`, `5.1.md`, `5.3.md`, `5.5.md`, `5.5.1.md` (già consumati in M2–M4, archiviati in M5 o integrati in `6.1`) dentro `.ai-context/doc-notes/processed/` rinominandoli con il prefisso `ZebraVerde-` (es. `ZebraVerde-2.11.md` ... `ZebraVerde-5.5.1.md`), lasciando `.ai-context/doc-notes/` pulita.
4. Produrre per questo task la nota `.ai-context/doc-notes/ZebraVerde-6.2.md` secondo la nuova convenzione e includerla nello ZIP di chiusura e in `git add`.

Acceptance criteria:
- Tutte le skill elencate e `tdm-1.4-numerazione-m0.md` riportano `.ai-context/doc-notes/<Alias>-<tid>.md` e la regola di spostamento post-uso in `.ai-context/doc-notes/processed/`.
- `.ai-context/doc-notes/` contiene esclusivamente `processed/` (con i 19 file rinominati `ZebraVerde-*.md`) e `ZebraVerde-6.2.md`.
- PROPAGATE TO 6.8, 6.18: convenzione esatta `doc-notes` (`<Alias>-<tid>.md`, spostamento in `processed/` dopo consolidamento) e struttura fissa `00-Indice-Documentazione.md` + `Changelog.md` + `nn-<Argomento>.md`.

Out of scope:
- Modifiche a `tai-state.py`, `startup-llm-session.py` o `plan-apply.py`; creazione di nuovi plug-in in `.turbo-ai/aux-skills/documenters/`.

Rollback: ripristino dei file spostati con `git mv` / `git checkout` prima del commit.

##### Extra Startup Files
- .turbo-ai/skills/default/documenter.md
- .turbo-ai/skills/default/plan-common.md
- .turbo-ai/skills/default/plan-updater.md
- .turbo-ai/skills/default/plan-definer.md
- .turbo-ai/skills/default/expert-system.md
- .turbo-ai/skills/default/prepare-expert-system.md
- .turbo-ai/aux-skills/documenters/bug-hunter-killer.md
</task>

### Passaggi fra ruoli e proposta prepare-expert-system a tid end
<task tid="6.3">
6.3 - Passaggi fra ruoli e proposta prepare-expert-system a tid end

Objective: verificare e allineare i passaggi fra ruoli (`enter-role`, `restore`, `plan-updater`, `bug-hunter-killer`, `documenter`, `prepare-expert-system`, `expert-system`) e garantire che a fine piano (`tid: end` e diagnostiche `N01`/`N02` in `tai-state.py`, `startup-llm-session.py` e skill) venga proposto `prepare-expert-system` al posto di `expert-system`.
Risk: R2 · Dependencies: 6.2 · Doc impact: note

Target Paths:
- .turbo-ai/artifacts/tai-state.py
- .turbo-ai/artifacts/startup-llm-session.py
- .turbo-ai/skills/default/documenter.md
- .turbo-ai/skills/default/prepare-expert-system.md
- .turbo-ai/skills/default/expert-system.md
- .turbo-ai/skills/default/bug-hunter-killer.md
- .turbo-ai/skills/default/plan-executor.md
- ToolsTests/tai-state/test_tai_state.py
- ToolsTests/UnitTests/StartupSkills/test_startup_skills.py

Actions:
1. Allineare `.turbo-ai/artifacts/tai-state.py`:
   - aggiornare `NO_TASK_ROLES` / `NO_TASK_OPTIONS` sostituendo `expert-system` con `prepare-expert-system` (`plan-updater | plan-definer | prepare-expert-system`) in `advance` (`NEXT_TID: end` → `OPTIONS:`) e nei messaggi `ACTION` di `guard_executor` / `advance`;
   - mantenere `expert-system` valido in `BASE_ROLES` e raggiungibile via `enter-role prepare-expert-system` (`role-recover` = `expert-system`) + `restore` o `enter-role expert-system`;
   - verificare `enter-role` e `restore` per tutti i ruoli (`bug-hunter-killer` con `tid-recover`, `documenter:<plug-in>` con eventuale `--recover`, `plan-updater` con `role-recover`, `prepare-expert-system`), assicurando assenza di stati incoerenti.
2. Allineare `.turbo-ai/artifacts/startup-llm-session.py`: aggiornare `NO_TASK_OPTIONS` in `task_gate` (`N01` e `N02`) a `plan-updater | plan-definer | prepare-expert-system`.
3. Verificare e allineare le transizioni di ruolo in `documenter.md`, `prepare-expert-system.md`, `expert-system.md`, `bug-hunter-killer.md` e `plan-executor.md` (richiedere `plan-executor.md` via `context-request` se necessario modificarlo) chiarendo: ingresso e rientro con `.\tais enter-role` / `.\tais restore`, ordine modifiche→cambio stato→commit singolo e uso di `prepare-expert-system` a fine piano (`NEXT_TID: end`).
4. Aggiornare e far passare `ToolsTests/tai-state/test_tai_state.py`, `ToolsTests/UnitTests/StartupSkills/test_startup_skills.py` e i test collegati in `ToolsTests/`.
5. Creare `.ai-context/doc-notes/ZebraVerde-6.3.md` (convenzione `<Alias>-<tid>.md`, max 15 righe).

Acceptance criteria:
- `tai-state.py advance` verso `end` e `startup-llm-session.py` (`N01`/`N02`) stampano `plan-updater | plan-definer | prepare-expert-system`.
- Tutti i passaggi fra ruoli documentati nelle skill coincidono con il comportamento verificato di `tai-state.py` e `plan-apply.py`.
- Tutti i test Python in `ToolsTests/` passano con exit code 0.

Out of scope:
- Parametro `--message` di `plan-apply.py`; modifiche a `ContextBundler`; modifiche ai plug-in in `aux-skills/documenters/`.

##### Extra Startup Files
- .turbo-ai/artifacts/tai-state.py
- .turbo-ai/artifacts/startup-llm-session.py
- .turbo-ai/skills/default/documenter.md
- .turbo-ai/skills/default/prepare-expert-system.md
- .turbo-ai/skills/default/expert-system.md
- .turbo-ai/skills/default/bug-hunter-killer.md
- ToolsTests/tai-state/test_tai_state.py
- ToolsTests/UnitTests/StartupSkills/test_startup_skills.py
</task>

### Parametro --message in plan-apply e template plan-updater
<task tid="6.4">
6.4 - Parametro --message in plan-apply e template plan-updater

Objective: aggiungere il parametro opzionale `--message` (`-m`) in `.turbo-ai/artifacts/plan-apply.py` e aggiornare `.turbo-ai/skills/default/plan-updater.md` affinché il template dello script valorizzi sempre `--message`, facendo stampare in `ToLlm.txt` il comando `git commit -m "<COMMIT_TAG> - <descrizione>"` pronto senza il segnaposto `<descrizione>`.
Risk: R2 · Dependencies: 6.2 · Doc impact: note

Target Paths:
- .turbo-ai/artifacts/plan-apply.py
- .turbo-ai/skills/default/plan-updater.md
- .turbo-ai/skills/default/plan-definer.md
- ToolsTests/UnitTests/PlanRoles/test_plan_roles.py

Actions:
1. Aggiornare `.turbo-ai/artifacts/plan-apply.py` (v1.5):
   - aggiungere l'opzione `--message` / `-m` in `build_parser()`;
   - sanificare eventuali newline/spazi superflui e gestire l'escape sicuro per il comando `git commit -m "..."` stampato in `PROSSIMO PASSO` (sostituendo `<descrizione>` con il testo passato; mantenendo il fallback `<descrizione>` solo se `--message` è omesso o vuoto);
   - preservare l'ordine modifiche→`.\tais set`→`git add`→`git commit` e il comportamento su `tid-recover` e `--no-restore`.
2. Aggiornare `.turbo-ai/skills/default/plan-updater.md` (e verificare `.turbo-ai/skills/default/plan-definer.md`) includendo `--message` nel template Python e istruendo l'LLM a valorizzarlo sempre con una descrizione sintetica della modifica al piano.
3. Aggiungere casi di test per `--message` (valorizzato, omesso/vuoto, caratteri speciali) in `ToolsTests/UnitTests/PlanRoles/test_plan_roles.py` e rieseguire i test.
4. Creare `.ai-context/doc-notes/ZebraVerde-6.4.md` (convenzione `<Alias>-<tid>.md`, max 15 righe).

Acceptance criteria:
- `plan-apply.py --message "Aggiornamento M6"` stampa in stdout e `ToLlm.txt` il comando `git commit` completo senza `<descrizione>`.
- `plan-apply.py` senza `--message` mantiene il comportamento retrocompatibile (`<descrizione>`).
- `ToolsTests/UnitTests/PlanRoles/test_plan_roles.py` passa integralmente.

Out of scope:
- Esecuzione automatica di `git` da parte di `plan-apply.py`; modifica di `tai-state.py`.

##### Extra Startup Files
- .turbo-ai/artifacts/plan-apply.py
- .turbo-ai/skills/default/plan-updater.md
- .turbo-ai/skills/default/plan-definer.md
- ToolsTests/UnitTests/PlanRoles/test_plan_roles.py
</task>

### Uso mirato di rg e range ContextBundler su file grandi nelle skill
<task tid="6.5">
6.5 - Uso mirato di rg e range ContextBundler su file grandi nelle skill

Objective: aggiornare le skill operative di canale e di ruolo affinché guidino esplicitamente l'LLM a usare `rg -n` per individuare simboli/righe e la sintassi a range di `ContextBundler` (`path/file:start-end[,start2-end2]`) nelle `context-request-*.md` su file grandi, evitando la lettura di interi file voluminosi.
Risk: R1 · Dependencies: 6.2, 6.3, 6.4 · Doc impact: note

Target Paths:
- .turbo-ai/skills/B/turbo-core.md
- .turbo-ai/skills/C/turbo-core.md
- .turbo-ai/skills/default/documenter.md
- .turbo-ai/skills/default/prepare-expert-system.md
- .turbo-ai/skills/default/expert-system.md
- .turbo-ai/skills/default/bug-hunter-killer.md
- .turbo-ai/skills/default/plan-executor.md

Actions:
1. Verificare in `Tools/ContextBundler/ContextBundler/Services/EntryParser.cs` e `Tools/ContextBundler/ContextBundler/Documentation/00-Indice-Documentazione.md` l'esatta sintassi dei range supportata (`path/file.ext:120-180,340-410`).
2. Aggiornare `.turbo-ai/skills/B/turbo-core.md` (inclusa automaticamente anche da `AB/turbo-core.md`) e `.turbo-ai/skills/C/turbo-core.md` (§3 / §3.1 / §7, richiedendo i `turbo-core.md` non inclusi automaticamente tramite `context-request` se necessario) specificando che prima di chiedere file grandi o numerosi occorre usare `rg -n` per localizzare righe/simboli e poi richiedere solo le porzioni mirate tramite `path:start-end` in `context-request-*.md`.
3. Allineare allo stesso principio (in forma densa a basso costo token) `documenter.md`, `prepare-expert-system.md`, `expert-system.md`, `bug-hunter-killer.md` e `plan-executor.md`.
4. Verificare che le skill mantengano la compattezza (nessuna prosa superflua) e rieseguire `ToolsTests/UnitTests/StartupSkills/test_startup_skills.py`.
5. Creare `.ai-context/doc-notes/ZebraVerde-6.5.md` (convenzione `<Alias>-<tid>.md`, max 15 righe).

Acceptance criteria:
- `B/turbo-core.md`, `C/turbo-core.md` (e per inclusione `AB/turbo-core.md`) e le skill di ruolo operative indicano esplicitamente la sequenza `rg -n` -> `context-request` con range `:start-end` su file grandi.
- `ToolsTests/UnitTests/StartupSkills/test_startup_skills.py` passa; incremento byte delle skill contenuto al minimo essenziale.

Out of scope:
- Modifiche al codice C# di `ContextBundler` o upgrade a `.NET 11`.

##### Extra Startup Files
- Tools/ContextBundler/ContextBundler/Services/EntryParser.cs
- Tools/ContextBundler/ContextBundler/Documentation/00-Indice-Documentazione.md
- .turbo-ai/skills/default/documenter.md
- .turbo-ai/skills/default/prepare-expert-system.md
- .turbo-ai/skills/default/expert-system.md
- .turbo-ai/skills/default/bug-hunter-killer.md
- ToolsTests/UnitTests/StartupSkills/test_startup_skills.py
</task>

### Prova prepare-expert-system su ContextBundler e ingaggio documenter
<task tid="6.6">
6.6 - Prova prepare-expert-system su ContextBundler e ingaggio documenter

Objective: testare sul codice reale di `ContextBundler` (`.NET 10`) il ruolo `prepare-expert-system`, verificare e codificare nella skill se/quando debba proporre l'ingaggio di `documenter` per documentazione mancante o incompleta, e produrre un documento sintetico ad uso esclusivo del sistema esperto leggendo miratamente `Documentation/` e porzioni via `rg`/range.
Risk: R2 · Dependencies: 6.5 · Doc impact: note

Target Paths:
- .turbo-ai/skills/default/prepare-expert-system.md
- Tools/ContextBundler/.ai-context/EXPERT_KB.md

Actions:
1. Attivare/simulare la verifica nel flusso di `prepare-expert-system` su `Tools/ContextBundler/` (senza modificare codice C# né fare upgrade a `.NET 11`):
   - partire da `Tools/ContextBundler/ContextBundler/Documentation/00-Indice-Documentazione.md`, `01-Guida-CLI.md`, `Changelog.md` e da `ContextBundler.csproj` / `Program.cs` (porzioni via `rg -n` e range `:start-end` in `context-request` senza mai chiedere interi dump);
   - valutare la copertura documentale attuale di `ContextBundler` (mancano architettura, flussi file, sicurezza, specifiche).
2. Definire in `.turbo-ai/skills/default/prepare-expert-system.md` la regola di ingaggio `documenter`: quando `Documentation/` è assente o incompleta rispetto alle aree necessarie, `prepare-expert-system` segnala i gap specifici e propone all'utente di attivare `.\tais enter-role documenter:<plug-in> --recover prepare-expert-system` (o pianificare i task `documenter` mancanti) prima o in alternativa al reverse-engineering diretto; applicare il criterio di uscita tenendo solo ciò che rende in rapporto al costo token.
3. Produrre il documento sintetico ad uso esclusivo del sistema esperto in `Tools/ContextBundler/.ai-context/EXPERT_KB.md` (< 180 righe, conforme alle 5 sezioni obbligatorie e alle regole multi-project/.NET di `prepare-expert-system.md`, con puntatori esatti a `Documentation/00-Indice-Documentazione.md` e ai simboli/righe chiave per rispondere rapidamente senza reverse engineering integrale).
4. Creare `.ai-context/doc-notes/ZebraVerde-6.6.md` (convenzione `<Alias>-<tid>.md`, max 15 righe).

Acceptance criteria:
- `Tools/ContextBundler/.ai-context/EXPERT_KB.md` esiste, rispetta il budget (< 180 righe) e consente di orientarsi su CLI, range, scanner, Base64, AOT `.NET 10` e test senza leggere l'intera solution.
- `.turbo-ai/skills/default/prepare-expert-system.md` esplicita la regola di ingaggio `documenter` su gap documentali e risulta snellita rispetto al valore reso.
- PROPAGATE TO 6.7, 6.8: path esatto del documento sintetico esclusivo (`Tools/ContextBundler/.ai-context/EXPERT_KB.md`), gap documentali rilevati su `ContextBundler` e regola di ingaggio `documenter` introdotta in `prepare-expert-system.md`.

Out of scope:
- Modifiche al codice C# di `ContextBundler` o upgrade a `.NET 11`; scrittura dei documenti in `Tools/ContextBundler/ContextBundler/Documentation/` (demandati ai plug-in `documenter` in Tranche 2).

##### Extra Startup Files
- .turbo-ai/skills/default/prepare-expert-system.md
- Tools/ContextBundler/ContextBundler/Documentation/00-Indice-Documentazione.md
- Tools/ContextBundler/ContextBundler/Documentation/01-Guida-CLI.md
- Tools/ContextBundler/ContextBundler/Documentation/Changelog.md
- Tools/ContextBundler/ContextBundler/ContextBundler.csproj
</task>

### Contenimento dei path in ContextBundler
<task tid="6.6.1">
6.6.1 - Contenimento dei path in ContextBundler

Objective: ContextBundler (`.NET 10`) non deve leggere né includere file fuori da `rootPath`: le context-request sono scritte da un LLM e oggi path assoluti e `..\` finiscono nel bundle (`Services/FileBlockBuilder.cs:17`, `Path.GetFullPath(Path.Combine(rootPath, rel))` senza controlli; rilevato leggendo il codice, da riprodurre con un test).
Risk: R3 · Dependencies: 6.6 · Doc impact: note

Deroga: la nota di M7 (upgrade a `.NET 11` / `C# 15` prima di modifiche funzionali a ContextBundler) non si applica a questo task. Correzione di sicurezza piccola; `6.11`-`6.17` sono definiti su `.NET 10`.

Target Paths:
- Tools/ContextBundler/ContextBundler/Services/FileBlockBuilder.cs
- Tools/ContextBundler/ContextBundler/Program.cs
- Tools/ContextBundler/ContextBundler.Tests/
- Tools/ContextBundler/ContextBundler/ContextBundler.csproj
- Tools/ContextBundler/ContextBundler/Documentation/Changelog.md
- Tools/ContextBundler/.ai-context/EXPERT_KB.md

Actions:
1. Prima di modificare: con `rg` verificare chi invoca ContextBundler (`.turbo-ai/`, `ToolsTests/`) e se qualche chiamante o context-request legittima include file esterni a `rootPath`. Se sì, fermarsi e chiedere all'utente: nessun opt-in aggiunto di iniziativa.
2. Con `rg -n "Path\.Combine|GetFullPath|File\.(Read|Open|Exists)" Tools/ContextBundler/ContextBundler` individuare tutti i punti che aprono file a partire da una entry del manifest e farli passare da un unico controllo, eseguito prima di qualsiasi lettura (contenuto, BOM, scanner).
3. Regola: rifiutare la entry se `Path.IsPathRooted(rel)`; altrimenti `full = Path.GetFullPath(Path.Combine(root, rel))`, `r = Path.GetRelativePath(root, full)` e rifiutare se `Path.IsPathRooted(r)`, `r == ".."` o `r` inizia con `".." + Path.DirectorySeparatorChar` (non `StartsWith("..")`: `..note.md` è valido). La entry rifiutata produce un warning in console e il file non viene aperto.
4. Limite accettato: junction e symlink dentro la root non vengono risolti; annotarlo in `EXPERT_KB.md`.
5. Test: `..\` in uscita, path assoluto, path con unità senza separatore (`C:file`), path radicato (`\file`), `..` interno che resta nella root, nome che inizia con `..`, entry con range fuori root.
6. Versione `1.6.0` nel csproj e sezione `## [1.6.0]` nel Changelog di ContextBundler. Eseguire i test, poi publish dell'exe con `Properties/PublishProfiles/FolderProfile.pubxml` dopo aver verificato dove scrive.
7. Aggiornare `EXPERT_KB.md`, creare `.ai-context/doc-notes/ZebraVerde-6.6.1.md`.

Acceptance criteria:
- Nessun contenuto esterno a `rootPath` compare nel bundle (testo e Base64); i test del punto 5 e quelli esistenti passano.
- Exe pubblicato, Changelog e `EXPERT_KB.md` (< 180 righe) allineati.
- PROPAGATE TO 6.6.2: esito della verifica sui chiamanti (chi legge l'exit code e come), tipi/metodi che rappresentano le entry rifiutate, comando di publish usato.

Out of scope:
- Upgrade a `.NET 11`; segnalazioni nell'header del bundle, exit code, newline nei range (`6.6.2`).

Rollback: `git revert` del commit e nuovo publish.

##### Extra Startup Files
- Tools/ContextBundler/.ai-context/EXPERT_KB.md
- Tools/ContextBundler/ContextBundler/Services/FileBlockBuilder.cs
- Tools/ContextBundler/ContextBundler/ContextBundler.csproj
- Tools/ContextBundler/ContextBundler/Documentation/Changelog.md
</task>

### Segnalazioni nel bundle di ContextBundler
<task tid="6.6.2">
6.6.2 - Segnalazioni nel bundle di ContextBundler

Objective: l'LLM che riceve il bundle deve sapere quali entry sono state escluse e quali avvisi sui segreti sono scattati (oggi solo in console, `Program.cs:181` ritorna 0); i range devono conservare i newline originali, come dichiara l'header (`Services/FileBlockBuilder.cs:68` li ricompone con `Environment.NewLine`).
Risk: R2 · Dependencies: 6.6.1 · Doc impact: note

Deroga: la nota di M7 (upgrade a `.NET 11` / `C# 15` prima di modifiche funzionali a ContextBundler) non si applica a questo task.

Target Paths:
- Tools/ContextBundler/ContextBundler/Services/BundleHeaderBuilder.cs
- Tools/ContextBundler/ContextBundler/Services/FileBlockBuilder.cs
- Tools/ContextBundler/ContextBundler/Program.cs
- Tools/ContextBundler/ContextBundler.Tests/
- Tools/ContextBundler/ContextBundler/Documentation/Changelog.md
- Tools/ContextBundler/ContextBundler/Documentation/01-Guida-CLI.md
- Tools/ContextBundler/.ai-context/EXPERT_KB.md

Actions:
1. Nell'header del bundle, come righe di commento `#`, elencare le entry escluse (path come scritto nella richiesta; motivo: fuori root, assoluto, mancante, binario) e gli avvisi sui segreti (path, tipo, riga). Mai il valore del segreto né parte di esso. Nessuna riga se non c'è nulla da segnalare. `BundleFormatVersion` resta `3` (righe additive); prima verificare con `rg` che nessun consumer dipenda dalla posizione delle righe di header.
2. Exit code: se secondo la verifica di `6.6.1` nessun chiamante scarta il bundle su codice diverso da 0, ritornare `2` quando ci sono entry escluse, scrivendo comunque il bundle; altrimenti lasciare `0` e documentarlo. I soli avvisi sui segreti non cambiano l'exit code.
3. Nei range conservare i terminatori di riga originali (CRLF, LF, misti).
4. Test: header per ciascun motivo, assenza del valore del segreto, exit code, newline nei range.
5. Aggiungere le voci a `## [1.6.0]` del Changelog, aggiornare `01-Guida-CLI.md` ed `EXPERT_KB.md`, eseguire i test e ripubblicare l'exe.
6. Creare `.ai-context/doc-notes/ZebraVerde-6.6.2.md`.

Acceptance criteria:
- Un bundle con entry escluse o avvisi li riporta nell'header senza valori segreti; testo e Base64 coerenti; test verdi; exe pubblicato.
- PROPAGATE TO 6.13, 6.14: formato esatto delle righe di header, motivi di esclusione, exit code adottato e limite su junction/symlink.

Out of scope:
- Upgrade a `.NET 11`; nuovi formati o refactoring della pipeline.

Rollback: `git revert` del commit e nuovo publish.

##### Extra Startup Files
- Tools/ContextBundler/.ai-context/EXPERT_KB.md
- Tools/ContextBundler/ContextBundler/Services/BundleHeaderBuilder.cs
- Tools/ContextBundler/ContextBundler/Services/FileBlockBuilder.cs
- Tools/ContextBundler/ContextBundler/Documentation/Changelog.md
- Tools/ContextBundler/ContextBundler/Documentation/01-Guida-CLI.md
</task>

### Verifica expert-system su ContextBundler e snellimento ruoli
<task tid="6.7">
6.7 - Verifica expert-system su ContextBundler e snellimento ruoli

Objective: verificare il funzionamento di `expert-system` appoggiandosi al documento sintetico esclusivo `Tools/ContextBundler/.ai-context/EXPERT_KB.md` (consultando `Documentation/` via `00-Indice-Documentazione.md` e porzioni via `rg`/range solo dove necessario) e applicare il criterio di uscita su `expert-system.md` e `documenter.md`.
Risk: R1 · Dependencies: 6.6.2 · Doc impact: note

Target Paths:
- .turbo-ai/skills/default/expert-system.md
- .turbo-ai/skills/default/documenter.md
- Tools/ContextBundler/.ai-context/EXPERT_KB.md
- ToolsTests/UnitTests/StartupSkills/test_startup_skills.py

Actions:
1. Eseguire una verifica controllata del flusso `expert-system` su `ContextBundler` rispondendo ad almeno 3 domande tecniche concrete (es. flusso `--base64` e `TURBOAI_CONTEXTBUNDLER_OUTPUT_BASE64`, parsing dei range `:start-end`, `SessionDirectiveBuilder` vs `appsettings.json`) partendo da `Tools/ContextBundler/.ai-context/EXPERT_KB.md` e confermando solo i punti mancanti tramite letture mirate (`rg`/range).
2. Aggiornare `Tools/ContextBundler/.ai-context/EXPERT_KB.md` solo per eventuali imprecisioni emerse durante la verifica.
3. Applicare il criterio di uscita ("tenere, semplificare o togliere ciò che costa più di quanto rende") su `.turbo-ai/skills/default/expert-system.md` e `.turbo-ai/skills/default/documenter.md`, assicurando il raccordo esplicito con il documento sintetico esclusivo prodotto da `prepare-expert-system` e con i limiti su file grandi (`rg` + range).
4. Far passare `ToolsTests/UnitTests/StartupSkills/test_startup_skills.py` e l'intera suite in `ToolsTests/`.
5. Creare `.ai-context/doc-notes/ZebraVerde-6.7.md` (convenzione `<Alias>-<tid>.md`, max 15 righe).

Acceptance criteria:
- Le verifiche su `ContextBundler` confermano l'efficacia del documento sintetico esclusivo senza dump della solution.
- `expert-system.md` e `documenter.md` risultano snellite e coerenti con `prepare-expert-system.md`; `ToolsTests/` passa.
- PROPAGATE TO 6.8: riepilogo degli affinamenti applicati a `expert-system.md`, `prepare-expert-system.md` e `documenter.md` per consolidamento in Changelog e TDM `1.5.1`.

Out of scope:
- Modifiche a codice C# o upgrade `.NET 11`; compilazione/pubblicazione di `ContextBundler.exe`.

##### Extra Startup Files
- .turbo-ai/skills/default/expert-system.md
- .turbo-ai/skills/default/documenter.md
- .turbo-ai/skills/default/prepare-expert-system.md
- Tools/ContextBundler/.ai-context/EXPERT_KB.md
- Tools/ContextBundler/ContextBundler/Documentation/00-Indice-Documentazione.md
- ToolsTests/UnitTests/StartupSkills/test_startup_skills.py
</task>

### Taglio e pubblicazione TurboAI 1.5.1
<task tid="6.8">
6.8 - Taglio e pubblicazione TurboAI 1.5.1

Objective: chiudere la Tranche 1 di M6 pubblicando `TurboAI 1.5.1`: consolidare `Documentation/Changelog.md` sotto `## [1.5.1]`, aggiornare `versione-turbo-ai: 1.5.1` in `.turbo-ai/README.md`, allineare `.turbo-ai/docs/TurboAI.md` alle modifiche di `6.2`–`6.7` e archiviare in `.ai-context/doc-notes/processed/` le note consumate.
Risk: R1 · Dependencies: 6.1, 6.2, 6.3, 6.4, 6.5, 6.6, 6.6.1, 6.6.2, 6.7 · Doc impact: none

Target Paths:
- Documentation/Changelog.md
- .turbo-ai/README.md
- .turbo-ai/docs/TurboAI.md
- .ai-context/doc-notes/processed/

Actions:
1. Aggiornare `Documentation/Changelog.md`:
   - creare la sezione `## [1.5.1] - <YYYY-MM-DD>` (data odierna di rilascio) consolidando le voci `5.2.1`..`5.6.1`, fix commit singolo e i cambiamenti di `6.1`–`6.7` (struttura `documenter`, `doc-notes` `<Alias>-<tid>.md` + `processed/`, `tid: end` -> `prepare-expert-system`, `plan-apply.py --message`, `rg` + range `ContextBundler`, ingaggio `documenter` e KB sintetica esclusiva su `ContextBundler`, contenimento dei path e segnalazioni nel bundle di ContextBundler `1.6.0`);
   - preservare senza riscritture né duplicazioni l'avviso e la sezione `Deprecated` su TAIGUI così come impostati dall'utente; aprire un `## [Unreleased]` pulito pronto per la Tranche 2.
2. Aggiornare `.turbo-ai/README.md` impostando `versione-turbo-ai: 1.5.1` (rimuovendo `-alpha`) e aggiornando `updated` e le eventuali note d'uso su `plan-apply.py` / `doc-notes` se impattanti l'utente.
3. Aggiornare `.turbo-ai/docs/TurboAI.md` (sezioni §7.1 / §11 / §12) per riflettere il delta della Tranche 1 (`<Alias>-<tid>.md` + `processed/`, `tid: end` → `prepare-expert-system`, `--message` in `plan-apply.py`, `rg` + range `:start-end`, regola di ingaggio `documenter` da `prepare-expert-system` e documento sintetico esclusivo).
4. Spostare le note consumate `.ai-context/doc-notes/ZebraVerde-6.2.md`–`ZebraVerde-6.7.md` (incluse `6.6.1` e `6.6.2`) in `.ai-context/doc-notes/processed/` dopo aver verificato che tutti i punti siano stati consolidati.
5. Eseguire tutti i test Python in `ToolsTests/` prima della chiusura.

Acceptance criteria:
- `Documentation/Changelog.md` ha la sezione `## [1.5.1]` completa e `## [Unreleased]` privo delle voci già rilasciate; `.turbo-ai/README.md` riporta `versione-turbo-ai: 1.5.1`.
- `.turbo-ai/docs/TurboAI.md` è coerente con codice e skill alla `1.5.1`; `.ai-context/doc-notes/` non contiene note pendenti della Tranche 1.
- Tutti i test Python in `ToolsTests/` passano.

Out of scope:
- Taglio `1.5.2`; nuovi plug-in `documenter`; modifiche a `tail-watch.py` o `ContextBundler`.

##### Extra Startup Files
- Documentation/Changelog.md
- .turbo-ai/README.md
- .turbo-ai/docs/TurboAI.md
- .ai-context/doc-notes/ZebraVerde-6.2.md
- .ai-context/doc-notes/ZebraVerde-6.3.md
- .ai-context/doc-notes/ZebraVerde-6.4.md
- .ai-context/doc-notes/ZebraVerde-6.5.md
- .ai-context/doc-notes/ZebraVerde-6.6.md
- .ai-context/doc-notes/ZebraVerde-6.6.1.md
- .ai-context/doc-notes/ZebraVerde-6.6.2.md
- .ai-context/doc-notes/ZebraVerde-6.7.md
</task>

### Plug-in tecnici documenter: database, file-flows, architecture, security
<task tid="6.9">
6.9 - Plug-in tecnici documenter (database, file-flows, architecture, security)

Objective: completare i plug-in tecnici di `documenter` in `.turbo-ai/aux-skills/documenters/` estendendo `database.md` e creando `file-flows.md`, `architecture.md` e `security.md` con tracciabilità codice↔operazione e nomi file conformi alla struttura `nn-<Argomento>.md`, impostando `versione-turbo-ai: 1.5.2-alpha` in `.turbo-ai/README.md`.
Risk: R1 · Dependencies: 6.8 · Doc impact: note

Target Paths:
- .turbo-ai/aux-skills/documenters/database.md
- .turbo-ai/aux-skills/documenters/file-flows.md
- .turbo-ai/aux-skills/documenters/architecture.md
- .turbo-ai/aux-skills/documenters/security.md
- .turbo-ai/README.md
- ToolsTests/UnitTests/StartupSkills/test_startup_skills.py

Actions:
1. Verificare ed estendere `.turbo-ai/aux-skills/documenters/database.md` affinché produca `nn-Database.md` e richieda la tracciabilità esplicita di ogni operazione DB (`Lettura`, `Inserimento`, `Modifica`, `Cancellazione`) indicando oggetto DB / query / stored procedure e **File / Classe / Metodo** lato codice (e marcando esplicitamente "nessun layer DB" se la solution non usa database, senza inventare nulla).
2. Creare i plug-in mancanti in `.turbo-ai/aux-skills/documenters/` (ciascuno con frontmatter `description:` per l'indice dinamico di `startup-llm-session.py` e richiamo alle regole base non indebolibili di `documenter.md`):
   - `file-flows.md`: output `nn-Flussi-File.md`, tracciabilità `File / Classe / Metodo ↔ Operazione` (lettura, scrittura, trasformazione, encoding/BOM, gestione errori);
   - `architecture.md`: output `nn-Architettura.md`, moduli/progetti, confini, dipendenze, entry point e flussi principali;
   - `security.md`: output `nn-Sicurezza.md`, tracciabilità `File / Classe / Metodo ↔ Controllo/Rischio` (validazione input, path traversal, segreti/credenziali, permessi, dipendenze).
3. Verificare la discovery dinamica tramite `ToolsTests/UnitTests/StartupSkills/test_startup_skills.py` (aggiungendo copertura se necessario) e impostare `versione-turbo-ai: 1.5.2-alpha` in `.turbo-ai/README.md` per l'apertura della Tranche 2.
4. Creare `.ai-context/doc-notes/ZebraVerde-6.9.md` (convenzione `<Alias>-<tid>.md`, max 15 righe).

Acceptance criteria:
- Tutti e quattro i plug-in (`database.md`, `file-flows.md`, `architecture.md`, `security.md`) esistono in `.turbo-ai/aux-skills/documenters/`, hanno `description:` nel frontmatter e impongono la tracciabilità al codice reale e i nomi `nn-<Argomento>.md`.
- `ToolsTests/UnitTests/StartupSkills/test_startup_skills.py` passa; `.turbo-ai/README.md` riporta `versione-turbo-ai: 1.5.2-alpha`.

Out of scope:
- Plug-in per specifiche funzionali/tecniche (`6.10`); esecuzione dei plug-in su `ContextBundler` (`6.11`–`6.15`).

##### Extra Startup Files
- .turbo-ai/aux-skills/documenters/database.md
- .turbo-ai/aux-skills/documenters/bug-hunter-killer.md
- .turbo-ai/skills/default/documenter.md
- .turbo-ai/README.md
- ToolsTests/UnitTests/StartupSkills/test_startup_skills.py
</task>

### Plug-in documenter per specifiche legacy/porting
<task tid="6.10">
6.10 - Plug-in documenter per specifiche legacy e porting

Objective: creare i due plug-in separati `functional-specs.md` e `technical-specs.md` in `.turbo-ai/aux-skills/documenters/` (un solo plug-in per task) per estrarre da solution esistenti o legacy le specifiche in minimo due documenti dentro `Documentation/Specifiche/` insieme a tutti gli allegati referenziati, collegati da `00-Indice-Documentazione.md`.
Risk: R1 · Dependencies: 6.9 · Doc impact: note

Target Paths:
- .turbo-ai/aux-skills/documenters/functional-specs.md
- .turbo-ai/aux-skills/documenters/technical-specs.md
- .turbo-ai/skills/default/documenter.md
- ToolsTests/UnitTests/StartupSkills/test_startup_skills.py

Actions:
1. Creare `.turbo-ai/aux-skills/documenters/functional-specs.md` (con `description:` in frontmatter):
   - produce `Documentation/Specifiche/01-Specifiche-Funzionali.md` più eventuali allegati referenziati dentro `Documentation/Specifiche/` (es. contratti input/output, regole di dominio, codifiche/diagnostiche, tracciati);
   - estrae ciò che il sistema deve fare in modo indipendente da stack/linguaggio/librerie, così da fungere da contratto invariante in caso di porting su nuova tecnologia;
   - collega `Documentation/Specifiche/01-Specifiche-Funzionali.md` (e gli allegati) da `Documentation/00-Indice-Documentazione.md`.
2. Creare `.turbo-ai/aux-skills/documenters/technical-specs.md` (con `description:` in frontmatter):
   - produce `Documentation/Specifiche/02-Specifiche-Tecniche.md` più eventuali allegati referenziati dentro `Documentation/Specifiche/`;
   - documenta scelte implementative, runtime, formati/librerie, vincoli di piattaforma e debito tecnico distinguendo esplicitamente ciò che è **modificabile durante un porting** dai vincoli invarianti delle specifiche funzionali;
   - collega `Documentation/Specifiche/02-Specifiche-Tecniche.md` (e gli allegati) da `Documentation/00-Indice-Documentazione.md`.
3. Aggiornare `.turbo-ai/skills/default/documenter.md` riconoscendo la sottocartella standard `Documentation/Specifiche/` (minimo due documenti + allegati referenziati, tutti linkati in `00-Indice-Documentazione.md`).
4. Verificare la discovery in `ToolsTests/UnitTests/StartupSkills/test_startup_skills.py` e creare `.ai-context/doc-notes/ZebraVerde-6.10.md`.

Acceptance criteria:
- `functional-specs.md` e `technical-specs.md` esistono in `.turbo-ai/aux-skills/documenters/`, separati per rispettare un solo plug-in per task, e impongono l'output in `Documentation/Specifiche/` (minimo 2 documenti + allegati referenziati) collegato da `00-Indice-Documentazione.md`.
- `ToolsTests/UnitTests/StartupSkills/test_startup_skills.py` passa.

Out of scope:
- Applicazione pratica dei plug-in su `ContextBundler` (`6.11`–`6.15`).

##### Extra Startup Files
- .turbo-ai/skills/default/documenter.md
- .turbo-ai/aux-skills/documenters/architecture.md
- ToolsTests/UnitTests/StartupSkills/test_startup_skills.py
</task>

### Documentazione ContextBundler: Architettura
<task tid="6.11">
6.11 - Documentazione ContextBundler: Architettura

Objective: applicare sul campo il plug-in `documenter:architecture` su `Tools/ContextBundler/` (`.NET 10`) producendo `02-Architettura.md` e aggiornando `00-Indice-Documentazione.md`.
Risk: R1 · Dependencies: 6.10 · Doc impact: note
Role: documenter:architecture

Target Paths:
- Tools/ContextBundler/ContextBundler/Documentation/02-Architettura.md
- Tools/ContextBundler/ContextBundler/Documentation/00-Indice-Documentazione.md

Actions:
1. Attivare il ruolo `documenter:architecture` prima della sessione (`.\tais enter-role documenter:architecture --recover plan-executor`; nessuna doc-note pregressa da archiviare perché `ContextBundler` è codice preesistente) e usare `rg -n` + range `:start-end` per leggere i soli frammenti necessari dei sorgenti in `Tools/ContextBundler/ContextBundler/` (`Program.cs`, `Cli/`, `Constants/`, `Models/`, `Services/`).
2. Produrre `Tools/ContextBundler/ContextBundler/Documentation/02-Architettura.md` descrivendo struttura solution/progetti (`.NET 10`, `PublishAot`, `Directory.Build.props`, `ContextBundler.Tests`), moduli, dipendenze, pipeline di generazione bundle e boundary pubblici/interni.
3. Aggiornare `Tools/ContextBundler/ContextBundler/Documentation/00-Indice-Documentazione.md` aggiungendo il collegamento a `./02-Architettura.md`.
4. Creare `.ai-context/doc-notes/ZebraVerde-6.11.md` (max 15 righe), chiudere con `.\tais advance` (e `.\tais restore` oppure `.\tais enter-role documenter:file-flows --recover plan-executor` per `6.12`), quindi commit singolo.

Acceptance criteria:
- `Tools/ContextBundler/ContextBundler/Documentation/02-Architettura.md` esiste, rispetta la struttura `nn-<Argomento>.md` e non contiene riferimenti ad AI/prompt/workflow agentico; `00-Indice-Documentazione.md` lo collega.

Out of scope:
- Modifiche al codice C# di `ContextBundler`; documentare flussi file, sicurezza o specifiche (task `6.12`–`6.15`).

##### Extra Startup Files
- Tools/ContextBundler/.ai-context/EXPERT_KB.md
- Tools/ContextBundler/ContextBundler/Documentation/00-Indice-Documentazione.md
- Tools/ContextBundler/ContextBundler/Documentation/01-Guida-CLI.md
- Tools/ContextBundler/ContextBundler/ContextBundler.csproj
- Tools/ContextBundler/Directory.Build.props
</task>

### Documentazione ContextBundler: Flussi File
<task tid="6.12">
6.12 - Documentazione ContextBundler: Flussi File

Objective: applicare il plug-in `documenter:file-flows` su `Tools/ContextBundler/` producendo `03-Flussi-File.md` con tracciabilità `File / Classe / Metodo ↔ Operazione` e aggiornando `00-Indice-Documentazione.md`.
Risk: R1 · Dependencies: 6.11 · Doc impact: note
Role: documenter:file-flows

Target Paths:
- Tools/ContextBundler/ContextBundler/Documentation/03-Flussi-File.md
- Tools/ContextBundler/ContextBundler/Documentation/00-Indice-Documentazione.md

Actions:
1. Operare nel ruolo `documenter:file-flows` (`.\tais enter-role documenter:file-flows --recover plan-executor`; nessuna doc-note pregressa da archiviare) e ispezionare tramite `rg -n` + range `:start-end` i servizi I/O reali di `Tools/ContextBundler/ContextBundler/` (`SmartAssFileResolver.cs`, `EntryParser.cs`, `BundleGenerator.cs`, `BundleHeaderBuilder.cs`, `FileBlockBuilder.cs`, `EncodingDiagnostics.cs`, `FileTypeClassifier.cs`, `SessionDirectiveConfig.cs`, `Program.cs`).
2. Produrre `Tools/ContextBundler/ContextBundler/Documentation/03-Flussi-File.md` mappando ogni operazione su file/stream (ricerca manifest, parsing path/range, rilevamento BOM/encoding/newline, scrittura bundle/Base64/stdout) con la relativa colonna **File / Classe / Metodo**.
3. Aggiornare `Tools/ContextBundler/ContextBundler/Documentation/00-Indice-Documentazione.md` con il link a `./03-Flussi-File.md`.
4. Creare `.ai-context/doc-notes/ZebraVerde-6.12.md` e chiudere con `.\tais advance` + commit singolo.

Acceptance criteria:
- `03-Flussi-File.md` traccia ogni operazione I/O a `File / Classe / Metodo` verificati sul codice reale, senza riferimenti agentici, ed è collegato in `00-Indice-Documentazione.md`.

Out of scope:
- Modifiche al codice C#; sicurezza o specifiche (`6.13`–`6.15`).

##### Extra Startup Files
- Tools/ContextBundler/.ai-context/EXPERT_KB.md
- Tools/ContextBundler/ContextBundler/Documentation/00-Indice-Documentazione.md
- Tools/ContextBundler/ContextBundler/Documentation/02-Architettura.md
</task>

### Documentazione ContextBundler: Sicurezza
<task tid="6.13">
6.13 - Documentazione ContextBundler: Sicurezza

Objective: applicare il plug-in `documenter:security` su `Tools/ContextBundler/` producendo `04-Sicurezza.md` con tracciabilità al codice reale e aggiornando `00-Indice-Documentazione.md`.
Risk: R1 · Dependencies: 6.12 · Doc impact: note
Role: documenter:security

Target Paths:
- Tools/ContextBundler/ContextBundler/Documentation/04-Sicurezza.md
- Tools/ContextBundler/ContextBundler/Documentation/00-Indice-Documentazione.md

Actions:
1. Operare nel ruolo `documenter:security` (`.\tais enter-role documenter:security --recover plan-executor`; nessuna doc-note pregressa da archiviare) e ispezionare tramite `rg -n` + range `:start-end` i controlli di sicurezza in `Tools/ContextBundler/ContextBundler/` (`SecretScanner.cs`, `LiteralControlSequenceScanner.cs`, `EntryParser.cs`, `SmartAssFileResolver.cs`, `JsonValidator.cs`, `MarkdownFenceScanner.cs`, `Program.cs`).
2. Produrre `Tools/ContextBundler/ContextBundler/Documentation/04-Sicurezza.md` documentando con tracciabilità `File / Classe / Metodo`: validazione path e prevenzione traversal, scansione segreti, rilevamento sequenze di controllo letterali, integrità encoding/BOM, esecuzione processi esterni (`GitInfoProvider.cs`) e superficie dipendenze. Includere il contenimento dei path in `rootPath` (`6.6.1`), le segnalazioni nell'header senza valori segreti (`6.6.2`) e il limite noto: junction e symlink non risolti.
3. Aggiornare `Tools/ContextBundler/ContextBundler/Documentation/00-Indice-Documentazione.md` con il link a `./04-Sicurezza.md`.
4. Creare `.ai-context/doc-notes/ZebraVerde-6.13.md` e chiudere con `.\tais advance` + commit singolo.

Acceptance criteria:
- `04-Sicurezza.md` riporta solo controlli verificati con esatta tracciabilità al codice, senza riferimenti agentici, ed è collegato in `00-Indice-Documentazione.md`.

Out of scope:
- Modifiche al codice C#; estrazione specifiche (`6.14`–`6.15`).

##### Extra Startup Files
- Tools/ContextBundler/.ai-context/EXPERT_KB.md
- Tools/ContextBundler/ContextBundler/Documentation/00-Indice-Documentazione.md
- Tools/ContextBundler/ContextBundler/Documentation/02-Architettura.md
</task>

### Documentazione ContextBundler: Specifiche Funzionali
<task tid="6.14">
6.14 - Documentazione ContextBundler: Specifiche Funzionali

Objective: applicare il plug-in `documenter:functional-specs` su `Tools/ContextBundler/` producendo `Documentation/Specifiche/01-Specifiche-Funzionali.md` insieme agli allegati referenziati e aggiornando `00-Indice-Documentazione.md`.
Risk: R1 · Dependencies: 6.13 · Doc impact: note
Role: documenter:functional-specs

Target Paths:
- Tools/ContextBundler/ContextBundler/Documentation/Specifiche/01-Specifiche-Funzionali.md
- Tools/ContextBundler/ContextBundler/Documentation/00-Indice-Documentazione.md

Actions:
1. Operare nel ruolo `documenter:functional-specs` (`.\tais enter-role documenter:functional-specs --recover plan-executor`; nessuna doc-note pregressa da archiviare) e verificare tramite `rg -n` + range `:start-end` requisiti comportamentali, diagnostiche/warning e test golden (`GoldenFileBundleTests.cs`, `BundleWarnings.cs`, `BundleFormatConstants.cs`, `Program.cs`).
2. Produrre `Tools/ContextBundler/ContextBundler/Documentation/Specifiche/01-Specifiche-Funzionali.md` e gli allegati referenziati dentro `Documentation/Specifiche/` (es. allegato contratto formato `BundleFormatVersion 3` e tabella diagnostiche/warning) separando ciò che il prodotto deve garantire funzionalmente dai dettagli tecnici della piattaforma `.NET 10`. Includere nel contratto le entry escluse, gli avvisi nell'header e l'exit code introdotti da `6.6.2`.
3. Aggiornare `Tools/ContextBundler/ContextBundler/Documentation/00-Indice-Documentazione.md` collegando `Specifiche/01-Specifiche-Funzionali.md` e tutti gli allegati creati.
4. Creare `.ai-context/doc-notes/ZebraVerde-6.14.md` e chiudere con `.\tais advance` + commit singolo.

Acceptance criteria:
- `Documentation/Specifiche/01-Specifiche-Funzionali.md` e ogni allegato referenziato esistono dentro `Documentation/Specifiche/` (senza riferimenti rotti né termini agentici) e sono collegati da `00-Indice-Documentazione.md`.

Out of scope:
- Specifiche tecniche (`6.15`); modifiche al codice C#.

##### Extra Startup Files
- Tools/ContextBundler/.ai-context/EXPERT_KB.md
- Tools/ContextBundler/ContextBundler/Documentation/00-Indice-Documentazione.md
- Tools/ContextBundler/ContextBundler/Documentation/01-Guida-CLI.md
- Tools/ContextBundler/ContextBundler/Documentation/03-Flussi-File.md
</task>

### Documentazione ContextBundler: Specifiche Tecniche
<task tid="6.15">
6.15 - Documentazione ContextBundler: Specifiche Tecniche

Objective: applicare il plug-in `documenter:technical-specs` su `Tools/ContextBundler/` producendo `Documentation/Specifiche/02-Specifiche-Tecniche.md` (con eventuali allegati referenziati) e aggiornando `00-Indice-Documentazione.md`.
Risk: R1 · Dependencies: 6.14 · Doc impact: note
Role: documenter:technical-specs

Target Paths:
- Tools/ContextBundler/ContextBundler/Documentation/Specifiche/02-Specifiche-Tecniche.md
- Tools/ContextBundler/ContextBundler/Documentation/00-Indice-Documentazione.md

Actions:
1. Operare nel ruolo `documenter:technical-specs` (`.\tais enter-role documenter:technical-specs --recover plan-executor`; nessuna doc-note pregressa da archiviare) e verificare tramite `rg -n` + range `:start-end` configurazione build/publish/test (`ContextBundler.csproj`, `ContextBundler.Tests.csproj`, `Directory.Build.props`, `ContextBundler.slnx`, `appsettings.json`, `Properties/PublishProfiles/FolderProfile.pubxml`).
2. Produrre `Tools/ContextBundler/ContextBundler/Documentation/Specifiche/02-Specifiche-Tecniche.md` (+ eventuali allegati referenziati in `Documentation/Specifiche/`) documentando stack `.NET 10`, `PublishAot`, `xUnit v3` / `Microsoft.Testing.Platform`, convenzioni CRLF/LF/UTF-8 e distinguendo esplicitamente gli aspetti tecnici sostituibili in un eventuale porting rispetto alle specifiche funzionali in `01-Specifiche-Funzionali.md`.
3. Aggiornare `Tools/ContextBundler/ContextBundler/Documentation/00-Indice-Documentazione.md` collegando `Specifiche/02-Specifiche-Tecniche.md` e tutti gli allegati.
4. Creare `.ai-context/doc-notes/ZebraVerde-6.15.md`, chiudere con `.\tais advance` e rientrare in `plan-executor` con `.\tais restore` per `6.16`, poi commit singolo.

Acceptance criteria:
- `Documentation/Specifiche/` contiene almeno i due documenti (`01-Specifiche-Funzionali.md`, `02-Specifiche-Tecniche.md`) e tutti gli allegati referenziati, tutti collegati da `00-Indice-Documentazione.md`.
- Nessun riferimento agentico né modifica a file C#/csproj.

Out of scope:
- Upgrade a `.NET 11`; modifiche al codice C#.

##### Extra Startup Files
- Tools/ContextBundler/.ai-context/EXPERT_KB.md
- Tools/ContextBundler/ContextBundler/Documentation/00-Indice-Documentazione.md
- Tools/ContextBundler/ContextBundler/Documentation/02-Architettura.md
- Tools/ContextBundler/ContextBundler/Documentation/Specifiche/01-Specifiche-Funzionali.md
- Tools/ContextBundler/ContextBundler/ContextBundler.csproj
- Tools/ContextBundler/ContextBundler.Tests/ContextBundler.Tests.csproj
</task>

### Leggibilità tail-watch e compattezza ToLlm.txt
<task tid="6.16">
6.16 - Leggibilità tail-watch e compattezza ToLlm.txt

Objective: migliorare la leggibilità visiva di `.turbo-ai/artifacts/tail-watch.py` (gerarchia visiva/colori su stati, warning, errori e comandi) e ridurre la doppia stampa ridondante `[TAI-OUTCOME] ... status=OK diag=none` su `ToLlm.txt`, mantenendo la piena compatibilità con i test in `ToolsTests/`.
Risk: R2 · Dependencies: 6.15 · Doc impact: note

Target Paths:
- .turbo-ai/artifacts/tail-watch.py
- .turbo-ai/artifacts/startup-llm-session.py
- .turbo-ai/artifacts/tai-state.py
- ToolsTests/UnitTests/test-tw-writer.py
- ToolsTests/tai-state/test_tai_state.py
- ToolsTests/UnitTests/StartupSkills/test_startup_skills.py

Actions:
1. Verificare con `rg -n "TAI-OUTCOME|format_outcome|format_critical_outcome" .turbo-ai ToolsTests` tutti i punti di emissione e le eventuali asserzioni di test.
2. Migliorare `.turbo-ai/artifacts/tail-watch.py`:
   - introdurre una funzione pura di formattazione/evidenziazione ANSI per riga (es. verde per `RISULTATO: OK`, `PASS`, `OK:`; giallo per `WARNING`, `[TAI-DIAG] WARNING`, `ATTENZIONE`; rosso per `ERRORE`, `FAIL`, `[TAI-DIAG] ERROR`, `RISULTATO: FAIL`; ciano/grassetto per intestazioni `PROSSIMO PASSO:`, comandi `.\tais ...` e `git ...`), gestendo in modo sicuro eventuali chunk spezzati a metà riga sullo streaming;
   - mantenere intatti gestione `tail-watch.json`, rilevamento reset/truncation e warning di inattività.
3. Ridurre la doppia stampa ridondante `[TAI-OUTCOME] ... status=OK diag=none` in `startup-llm-session.py` e `tai-state.py` (evitando di emettere su `ToLlm.txt`/stdout la seconda riga `[TAI-OUTCOME]` identica quando la riga operativa immediata già riporta lo stesso esito `OK`, preservando invece il tracciamento diagnostico esplicito per `WARNING`/`ERROR`/`REFUSED`/codici `Sxx`/`Nxx` e ogni contratto verificato dai test in `ToolsTests/`).
4. Aggiungere test unitari per l'evidenziazione ANSI di `tail-watch.py` e verificare l'intera suite `ToolsTests/`.
5. Creare `.ai-context/doc-notes/ZebraVerde-6.16.md`.

Acceptance criteria:
- `tail-watch.py` evidenzia chiaramente stati OK, warning, errori e comandi senza corrompere righe spezzate o rilevamento reset.
- `ToLlm.txt` generato da `startup-llm-session.py` e `tai-state.py` elimina la doppia stampa ridondante `status=OK diag=none` mantenendo intatte tutte le diagnostiche `WARNING`/`ERROR`/`REFUSED`.
- Tutti i test Python in `ToolsTests/` passano.

Out of scope:
- Riscrittura di `from-llm-watcher.py` o `get-win-pos.ps1`; modifiche a `ContextBundler`.

##### Extra Startup Files
- .turbo-ai/artifacts/tail-watch.py
- .turbo-ai/artifacts/startup-llm-session.py
- .turbo-ai/artifacts/tai-state.py
- ToolsTests/UnitTests/test-tw-writer.py
- ToolsTests/tai-state/test_tai_state.py
- ToolsTests/UnitTests/StartupSkills/test_startup_skills.py
</task>

### Benchmark finale vs baseline monolitica da Git su ContextBundler
<task tid="6.17">
6.17 - Benchmark finale vs baseline monolitica da Git su ContextBundler

Objective: definire la baseline della singola skill monolitica recuperata da Git (commit `d7394ed`, TurboAI `1.2.1`) e confrontarla con il flusso multi-ruolo `1.5.2-alpha` sugli stessi task di prova su `ContextBundler` (`.NET 10`) misurando consegna al primo tentativo, prompt per chiudere il task, byte di bundle/skill e interventi manuali, applicando gli snellimenti emersi.
Risk: R2 · Dependencies: 6.16 · Doc impact: note

Target Paths:
- .ai-context/ZebraVerde/M6-benchmark-baseline-vs-ruoli.md
- .turbo-ai/skills/default/documenter.md
- .turbo-ai/skills/default/prepare-expert-system.md
- .turbo-ai/skills/default/expert-system.md
- .turbo-ai/skills/B/turbo-core.md
- .turbo-ai/skills/C/turbo-core.md

Actions:
1. Recuperare in sola lettura tramite `git show d7394ed:<path>` (senza sporcare il working tree) le skill monolitiche pre-M2 (`.turbo-ai/docs/skill-uso-tools.md`, `.turbo-ai/docs/tool-skillsets/skill-tools-use-channels-b_en.md`, `skill-tools-use-channels-c_en.md`, `skill-tools-use-channels-a-b_en.md`).
2. Misurare deterministicamente via script Python il peso in byte del contesto ricorrente di avvio (`baseline monolitica d7394ed` vs `1.5.2-alpha`: `turbo-core` + singolo ruolo/plug-in) e definire un set replicabile di task di prova su `ContextBundler` (`.NET 10`, senza upgrade `.NET 11`) per raccogliere le 4 metriche concordate:
   - consegna al primo tentativo (%);
   - numero di prompt per chiudere il task;
   - byte di bundle/skill ricorrenti;
   - interventi manuali richiesti.
3. Registrare misure deterministiche ed esiti osservati con l'utente in `.ai-context/ZebraVerde/M6-benchmark-baseline-vs-ruoli.md` (includendo criteri di confronto pronti per M7).
4. Applicare alle skill eventuali snellimenti finali giustificati dai dati del benchmark e verificare `ToolsTests/UnitTests/StartupSkills/test_startup_skills.py`.
5. Creare `.ai-context/doc-notes/ZebraVerde-6.17.md`.

Acceptance criteria:
- `.ai-context/ZebraVerde/M6-benchmark-baseline-vs-ruoli.md` documenta la baseline monolitica da `d7394ed`, la configurazione `1.5.2-alpha` e tutte e 4 le metriche sui task di prova su `ContextBundler`.
- Eventuali snellimenti applicati alle skill lasciano verde `ToolsTests/`.
- PROPAGATE TO 6.18: percorso del report di benchmark, metriche sintetiche raccolte e lista degli snellimenti applicati alle skill.

Out of scope:
- Modifiche al codice C# di `ContextBundler` o upgrade `.NET 11`; implementazione di nuove feature previste per `M7`.

##### Extra Startup Files
- Tools/ContextBundler/.ai-context/EXPERT_KB.md
- Tools/ContextBundler/ContextBundler/Documentation/00-Indice-Documentazione.md
- ToolsTests/UnitTests/StartupSkills/test_startup_skills.py
</task>

### Taglio TurboAI 1.5.2 e allineamento finale TDM
<task tid="6.18">
6.18 - Taglio TurboAI 1.5.2 e allineamento finale TDM

Objective: chiudere la Tranche 2 e l'intera milestone M6 tagliando `TurboAI 1.5.2`: aggiornare `Documentation/Changelog.md`, `.turbo-ai/README.md` (`versione-turbo-ai: 1.5.2`), allineare `.turbo-ai/docs/TurboAI.md` (ruoli, plug-in `documenter`, `Documentation/Specifiche/`, `tail-watch`, benchmark vs baseline monolitica) e archiviare le doc-notes della Tranche 2 in `.ai-context/doc-notes/processed/`.
Risk: R1 · Dependencies: 6.9, 6.10, 6.11, 6.12, 6.13, 6.14, 6.15, 6.16, 6.17 · Doc impact: none

Target Paths:
- Documentation/Changelog.md
- .turbo-ai/README.md
- .turbo-ai/docs/TurboAI.md
- .ai-context/doc-notes/processed/

Actions:
1. Consolidare `Documentation/Changelog.md` chiudendo `## [1.5.2] - <YYYY-MM-DD>` con tutte le novità della Tranche 2 (`6.9`–`6.17`: set completo plug-in `documenter`, `Documentation/Specifiche/`, documentazione completa di `ContextBundler` `.NET 10`, miglioramenti `tail-watch` e compattezza `ToLlm.txt`, benchmark vs baseline monolitica `d7394ed` e snellimenti finali).
2. Aggiornare `.turbo-ai/README.md` impostando `versione-turbo-ai: 1.5.2` e allineando `updated` e le descrizioni dei tool/plug-in aggiunti in M6.
3. Eseguire l'allineamento finale di `.turbo-ai/docs/TurboAI.md` (§8 Benchmark/Baseline, §12 Ruoli, plug-in `documenter` completi e `Documentation/Specifiche/`, `tail-watch`, esito di M6 propedeutico a `M7`).
4. Spostare `.ai-context/doc-notes/ZebraVerde-6.9.md`–`ZebraVerde-6.17.md` in `.ai-context/doc-notes/processed/` dopo aver verificato il consolidamento completo.
5. Eseguire l'intera suite `ToolsTests/` (Python) e i test di `Tools/ContextBundler/ContextBundler.slnx` (`.NET 10`, via `dotnet test Tools/ContextBundler/ContextBundler.slnx` o eseguibile `ContextBundler.Tests.exe`) per confermare la chiusura pulita di M6.

Acceptance criteria:
- `Documentation/Changelog.md` riporta `## [1.5.2]` completo; `.turbo-ai/README.md` riporta `versione-turbo-ai: 1.5.2`; `.turbo-ai/docs/TurboAI.md` è allineato alla `1.5.2`.
- `.ai-context/doc-notes/` non contiene note pendenti di M6; tutte le verifiche in `ToolsTests/` e `ContextBundler.Tests` passano.

Out of scope:
- Definizione o avvio di M7; modifiche al codice C# di `ContextBundler` o upgrade `.NET 11`.

##### Extra Startup Files
- Documentation/Changelog.md
- .turbo-ai/README.md
- .turbo-ai/docs/TurboAI.md
- .ai-context/ZebraVerde/M6-benchmark-baseline-vs-ruoli.md
- .ai-context/doc-notes/ZebraVerde-6.9.md
- .ai-context/doc-notes/ZebraVerde-6.10.md
- .ai-context/doc-notes/ZebraVerde-6.11.md
- .ai-context/doc-notes/ZebraVerde-6.12.md
- .ai-context/doc-notes/ZebraVerde-6.13.md
- .ai-context/doc-notes/ZebraVerde-6.14.md
- .ai-context/doc-notes/ZebraVerde-6.15.md
- .ai-context/doc-notes/ZebraVerde-6.16.md
- .ai-context/doc-notes/ZebraVerde-6.17.md
</task>

---

## M7 — Caso di Studio `ContextBundler` (.NET 11 Native AOT / C# 15) [DETTAGLIATA]

**Obiettivi e specifiche raccolte:**
- **Priorità:** milestone a bassa priorità (può essere posposta ulteriormente se emergono milestone più urgenti; nota: qualora milestone precedenti richiedano modifiche funzionali al `ContextBundler`, l'upgrade a `.NET 11` / `C# 15` verrà anticipato prima di tali modifiche; deroga: non vale per le correzioni di sicurezza `6.6.1` e `6.6.2`).
- **Perimetro:**
  - Upgrade puro da `.NET 10` a **.NET 11 Native AOT single-file** e **C# 15** con benchmark comparativi isolati (script Python riproducibili su dataset piccoli/medi/grandi, modalità testuale e Base64 per target come Copilot).
  - Valutazione ed eventuale refactoring verso pipeline a stadi con ordine deterministico preservato, buffer pooling (`ArrayPool<byte>` / `Span<T>`) e backpressure controllata per singoli SSD consumer.
  - Verifica byte-for-byte / decodifica Base64, tabelle comparative e aggiornamento documentazione / `Documentation/Changelog.md`.
- **Allineamento TDM:** prevedere un task finale di verifica/allineamento di `TurboAI.md` (con incremento versione se vengono introdotte nuove opzioni/vincoli metodologici nel bundling o nel benchmark).

### Definizione dei task di M7
<task tid="7.0">
7.0 - Definizione dei task di M7

Objective: produrre l'handoff `.ai-context/temp/for-plan-updater.md` che definisce i task `7.1...7.k` di M7, pronti per plan-updater (D1-D3 di `.ai-context/spec/tdm-1.4-numerazione-m0.md` e `.ai-context/spec/tdm-1.5-propagazione.md`). `7.0` non modifica codice né piano.
Risk: R1. Dependencies: 6.n (ultimo task di M6, allineamento TDM) chiuso.
Doc impact: none

Actions:
0. Vincolo di numerazione e task estemporaneo (7.1):**
Attenzione: nel piano è già presente il task **7.1** (estemporaneo e fuori perimetro M7: fix watcher per `.x-python` e verifica debito su `test-tw-writer.py`), che **non deve essere modificato, spostato né rimosso**. Definisci e aggiungi tutti i nuovi task della Milestone 7 (porting `ContextBundler` da .NET 10 a .NET 11 AOT, baseline performance ed eventuali ottimizzazioni successive, partendo dalla documentazione DocFX già allineata) **a partire da 7.2 in avanti**, mantenendo invariata la numerazione esistente.
1. Leggi la bozza di M7 in fondo a questo testo, integrale.
2. Verifica sul codice reale i fatti che la bozza dà per scontati (context-request mirate; non chiedere il piano intero).
3. Controlla le decisioni delle milestone precedenti che M7 deve rispettare e riscrivile per esteso nei task (per i valori prodotti a runtime dichiara `PROPAGATE TO <tid>: <valore>` secondo TDM 1.5).
4. Scrivi l'handoff nel layout di plan-executor sezione 5: prima riga `tid: 7.0`; Problem = "Definizione dei task di M7"; Suggested plan change = elenco completo dei task `7.1...7.k` in formato plan-common (ultimo task = allineamento TDM e changelog) e cambio dell'intestazione da `[BOZZA ...]` a `[DETTAGLIATA]`; Done = verifiche svolte; Remaining = none; Commit = no.
5. Consegna: ZIP con l'handoff e uno script che esegue `tai-state.py enter-role plan-updater --recover plan-executor`. Nessun advance, nessun commit. Poi sessione nuova.

Acceptance criteria:
- Ogni task proposto è closed-book, con tid `7.1...7.k` crescenti (terzo livello riservato agli inserimenti), `Doc impact`, Target Paths esatti o un task di discovery, `##### Extra Startup Files` come ultima sezione.
- Task di documentazione: un solo plug-in per task (`Role: documenter:<plugin>`), in sequenza dopo la parte che documentano; parti funzionalmente indipendenti in milestone distinte.
- Ogni task è eseguibile in una sessione free tier; altrimenti va spezzato.
- L'handoff comincia con la riga `tid: 7.0`.
Out of scope: scrivere il piano, modificare codice o skill.
Rollback: nessuno (solo file temporanei).

Bozza di M7 (testo integrale)
Intestazione: M7 — Caso di Studio `ContextBundler` (.NET 11 Native AOT / C# 15) [BOZZA A BASSA PRIORITÀ]

**Obiettivi e specifiche raccolte:**
- **Priorità:** milestone a bassa priorità (può essere posposta ulteriormente se emergono milestone più urgenti; nota: qualora milestone precedenti richiedano modifiche funzionali al `ContextBundler`, l'upgrade a `.NET 11` / `C# 15` verrà anticipato prima di tali modifiche; deroga: non vale per le correzioni di sicurezza `6.6.1` e `6.6.2`).
- **Perimetro:**
  - Upgrade puro da `.NET 10` a **.NET 11 Native AOT single-file** e **C# 15** con benchmark comparativi isolati (script Python riproducibili su dataset piccoli/medi/grandi, modalità testuale e Base64 per target come Copilot).
  - Valutazione ed eventuale refactoring verso pipeline a stadi con ordine deterministico preservato, buffer pooling (`ArrayPool<byte>` / `Span<T>`) e backpressure controllata per singoli SSD consumer.
  - Verifica byte-for-byte / decodifica Base64, tabelle comparative e aggiornamento documentazione / `Documentation/Changelog.md`.
- **Allineamento TDM:** prevedere un task finale di verifica/allineamento di `TurboAI.md` (con incremento versione se vengono introdotte nuove opzioni/vincoli metodologici nel bundling o nel benchmark).

##### Extra Startup Files
- .ai-context/spec/tdm-1.4-numerazione-m0.md
- .ai-context/spec/tdm-1.5-propagazione.md
</task>

### Watcher AI Studio (*.x-python) e bonifica test_tw_writer
<task tid="7.1">
7.1 - Estensione watcher AI Studio per file .x-python e bonifica test_tw_writer

Objective: estendere il watcher dei download per riconoscere ed elaborare solo i file `Generated File *.x-python` generati da AI Studio (escludendo `.octet-stream` o euristiche generiche) e allineare `ToolsTests/UnitTests/test-tw-writer.py` (rinomina in `test_tw_writer.py` o rimozione se obsoleto), preservando i 168 test esistenti.
Risk: R2. Dependencies: 7.0. Doc impact: note

Target Paths:
- .turbo-ai/artifacts/from-llm-watcher.py
- .turbo-ai/artifacts/aistudio-rename.py
- ToolsTests/UnitTests/test-tw-writer.py

Actions:
1. Verificare con `rg` e `context-request` mirate il watcher dei download e il modulo di rinomina AI Studio; aggiungere il riconoscimento esplicito per `Generated File *.x-python` senza introdurre `.octet-stream` né euristiche generiche.
2. Verificare `ToolsTests/UnitTests/test-tw-writer.py` (escluso dal discovery per i trattini nel nome): rinominarlo in `test_tw_writer.py` (con test validi) oppure rimuoverlo se obsoleto, mantenendo verdi i 168 test esistenti.
3. Scrivere `.ai-context/doc-notes/ZebraVerde-7.1.md` (max 15 righe, formato D4).

Acceptance criteria:
- Solo `Generated File *.x-python` viene riconosciuto come nuovo candidato AI Studio; `.octet-stream` e euristiche generiche restano esclusi.
- Discovery dei test unitari senza debito su `test-tw-writer.py` e 168+ test verdi.
- `.ai-context/doc-notes/ZebraVerde-7.1.md` inclusa nello ZIP di chiusura.

Out of scope: upgrade di `ContextBundler` a `.NET 11` / `C# 15`, modifica del perimetro di M7 (che resta in bozza e partirà da `7.2` in poi).
Rollback: `git restore` dei file modificati e rimozione della doc-note.

##### Extra Startup Files
- .turbo-ai/artifacts/from-llm-watcher.py
- .turbo-ai/artifacts/aistudio-rename.py
- ToolsTests/UnitTests/test-tw-writer.py
</task>

### Benchmark riproducibile e baseline net10.0 di ContextBundler
<task tid="7.2">
7.2 - Benchmark riproducibile e baseline net10.0 di ContextBundler

Objective: script di benchmark ripetibile e baseline misurata su net10.0, prima di qualsiasi upgrade.
Risk: R2. Dependencies: 7.0. Doc impact: note.
Fatti (2026-12-28): solo SDK 11.0.101 installato, runtime 10.0.16 e 11.0.1; test 44/44 verdi; publish AOT net10.0 win-x64 riuscito.
Actions:
1. Elimina `Tools/ContextBundler/artifacts/bin/ContextBundler.Tests` e `artifacts/obj/ContextBundler.Tests`, riesegui `dotnet run --project ContextBundler.Tests`. Il csproj dei test non copia `Golden/testo-italiano.txt` (`CopyToOutputDirectory=Never`): se su build pulita un test fallisce, rimuovi quel blocco `None Update`.
2. Crea `Tools/ContextBundler/Benchmarks/bench_contextbundler.py` (solo stdlib). Genera dataset deterministici (seed fisso) in una cartella temporanea fuori da repository Git: small 10 file da 10 KB; medium 50 da 20 KB; large 1000 da 16 KB. Includi CRLF e LF, un file con BOM, `.json`, `.md`, entry con range, testo accentato. Aggiungi il caso floor (1 file minimo).
3. Il publish è `dotnet publish ContextBundler/ContextBundler.csproj -c Release -r win-x64 -o <dir>`, senza `FolderProfile.pubxml`.
4. Lo script riceve il path dell'eseguibile; 1 warmup scartato, almeno 15 run per caso; modalità testo e `--base64`; riporta mediana, p95, dimensione exe, picco di memoria se ottenibile con stdlib (altrimenti dichiaralo non misurato).
5. Misura medium anche con dataset dentro un repository Git temporaneo (costo delle chiamate `git`).
6. Funzione di confronto output: decodifica Base64, ignora solo le righe header `# Generated:`, `# ContextBundler V`, blocco git; tutto il resto byte per byte.
7. Scrivi i risultati e le specifiche macchina in `Tools/ContextBundler/Benchmarks/Baseline-net10.md`.
Acceptance criteria: due esecuzioni consecutive con mediane entro il 10% (altrimenti dichiara il rumore); output identici tra due run; test verdi.
PROPAGATE TO 7.4, 7.5: path dello script e sintassi di invocazione, mediane per caso, dimensione exe, rumore osservato.
Out of scope: modifiche a `net10.0` o al codice applicativo.

##### Extra Startup Files
- Tools/ContextBundler/.ai-context/EXPERT_KB.md
- Tools/ContextBundler/ContextBundler/Program.cs
- Tools/ContextBundler/ContextBundler/ContextBundler.csproj
- Tools/ContextBundler/ContextBundler.Tests/ContextBundler.Tests.csproj
</task>

### Upgrade di ContextBundler a .NET 11 Native AOT e C# 15
<task tid="7.3">
7.3 - Upgrade di ContextBundler a .NET 11 Native AOT e C# 15

Objective: entrambi i progetti su net11.0, senza refactoring né nuovo comportamento.
Risk: R2. Dependencies: 7.2. Doc impact: note.
Actions:
1. `TargetFramework` = `net11.0` in entrambi i csproj e in `FolderProfile.pubxml` (contiene un `PublishDir` assoluto; non compare in `rg --files`: verifica con `git check-ignore -v` e non aggiungerlo a Git se ignorato).
2. Non impostare `LangVersion` (C# 15 è il default di net11.0). Non introdurre feature C# 15 senza necessità.
3. `AssemblyVersion`/`FileVersion` = `1.7.0.0`.
4. Aggiorna i pacchetti di test solo se necessario, motivandolo.
5. Aggiorna `EXPERT_KB.md` (target, versione, comando di test verificato) e aggiungi la voce in `Tools/ContextBundler/ContextBundler/Documentation/Changelog.md`.
Acceptance criteria: build senza nuovi warning (inclusi AOT/trim); tutti i test verdi; publish AOT win-x64 single-file riuscito; l'eseguibile gira su un context-request reale.
Out of scope: ottimizzazioni, refactoring.
Rollback: revert del commit del task.

##### Extra Startup Files
- Tools/ContextBundler/.ai-context/EXPERT_KB.md
- Tools/ContextBundler/ContextBundler/ContextBundler.csproj
- Tools/ContextBundler/ContextBundler.Tests/ContextBundler.Tests.csproj
- Tools/ContextBundler/Directory.Build.props
- Tools/ContextBundler/ContextBundler/Properties/PublishProfiles/FolderProfile.pubxml
- Tools/ContextBundler/ContextBundler/Documentation/Changelog.md
</task>

### Confronto net10.0 / net11.0 e decisione sull'upgrade
<task tid="7.4">
7.4 - Confronto net10.0 / net11.0 e decisione sull'upgrade

Objective: stabilire con misure se tenere net11.0.
Risk: R1. Dependencies: 7.3. Doc impact: note.
Actions:
1. Ricostruisci il binario net10.0 dal commit di 7.2 con `git worktree` in una cartella temporanea (rimuovilo alla fine).
2. Esegui `Tools/ContextBundler/Benchmarks/bench_contextbundler.py` sui due binari nella stessa sessione, alternandoli.
3. Verifica l'equivalenza degli output (testo e Base64) con la funzione di confronto.
4. Scrivi tabella e verdetto in `Tools/ContextBundler/Benchmarks/Confronto-net11.md`.
Criterio: si tiene net11.0 se output equivalenti, test verdi, nessuna mediana peggiora oltre il 5% (o oltre il rumore di 7.2, se maggiore) ed exe cresce al massimo del 10%. Altrimenti chiedi la decisione all'utente con i numeri; non fare revert autonomo. Nota: .NET 11 è STS e .NET 10 LTS, l'upgrade non estende il supporto.
PROPAGATE TO 7.5: verdetto, TFM da usare, mediane net11.0.

##### Extra Startup Files
- Tools/ContextBundler/.ai-context/EXPERT_KB.md
- Tools/ContextBundler/Benchmarks/bench_contextbundler.py
- Tools/ContextBundler/Benchmarks/Baseline-net10.md
</task>

### Profilo dei costi e go/no-go sulla pipeline a stadi
<task tid="7.5">
7.5 - Profilo dei costi e go/no-go sulla pipeline a stadi

Objective: decidere se il refactoring (pipeline a stadi, `ArrayPool<byte>`/`Span<T>`, backpressure) vale il costo.
Risk: R1. Dependencies: 7.4. Doc impact: note.
Actions:
1. Stima la quota di avvio processo (caso floor), chiamate `git` (dataset con e senza repo), elaborazione dei file (resto).
2. Analizza le copie in memoria nel codice: `ReadAllBytes` -> stringa -> `GetBytes` -> `StringBuilder` -> `ToString` -> concatenazione -> Base64.
3. Scrivi evidenze e verdetto in `Tools/ContextBundler/Benchmarks/Profilo-pipeline.md`.
Criterio: go solo se sul dataset medium il guadagno massimo raggiungibile è almeno il 20% della mediana e almeno 50 ms. Large è solo informativo (non è un uso realistico di un bundle LLM). Con no-go indica al massimo le micro-ottimizzazioni sicure, senza implementarle.
PROPAGATE TO 7.6: verdetto go/no-go, interventi ammessi, soglia da raggiungere.
Out of scope: modifiche al codice.

##### Extra Startup Files
- Tools/ContextBundler/.ai-context/EXPERT_KB.md
- Tools/ContextBundler/Benchmarks/bench_contextbundler.py
- Tools/ContextBundler/Benchmarks/Confronto-net11.md
- Tools/ContextBundler/ContextBundler/Services/BundleGenerator.cs
- Tools/ContextBundler/ContextBundler/Services/FileBlockBuilder.cs
- Tools/ContextBundler/ContextBundler/Services/BundleHeaderBuilder.cs
- Tools/ContextBundler/ContextBundler/Services/GitInfoProvider.cs
</task>

### Refactoring prestazionale condizionato al go
<task tid="7.6">
7.6 - Refactoring prestazionale condizionato al go

Objective: applicare solo gli interventi ammessi da 7.5. Con no-go: nessuna modifica, chiudi con doc-note "no-go" e motivo.
Risk: R3. Dependencies: 7.5. Doc impact: note.
Vincoli (go): contratto `BundleFormatVersion: 3` invariato; ordine di blocchi, warning e log deterministico (`BundleWarnings` usa liste non thread-safe: con parallelismo, risultati per file e merge in ordine di entry); concorrenza limitata, adatta a un SSD consumer; contenimento in rootPath verificato prima di ogni I/O; EOL originali preservati; compatibile AOT.
Acceptance criteria: test verdi; output equivalenti (testo e Base64) al binario precedente; soglia ereditata raggiunta, altrimenti non consegnare il refactoring e riporta i numeri. Aggiorna Changelog del tool e `EXPERT_KB.md`. Se cambiano i flussi file, segnalalo nella doc-note sotto "Documenti da aggiornare" e apri una deviazione per un task `documenter:file-flows`.
PROPAGATE TO 7.7: interventi applicati (o no-go e motivo), voci di debito tecnico risolte, misure finali.
Rollback: revert del commit del task.

##### Extra Startup Files
- Tools/ContextBundler/.ai-context/EXPERT_KB.md
- Tools/ContextBundler/Benchmarks/bench_contextbundler.py
- Tools/ContextBundler/Benchmarks/Profilo-pipeline.md
- Tools/ContextBundler/ContextBundler/Services/BundleGenerator.cs
- Tools/ContextBundler/ContextBundler/Services/FileBlockBuilder.cs
- Tools/ContextBundler/ContextBundler/Services/SecretScanner.cs
- Tools/ContextBundler/ContextBundler/Models/BundleWarnings.cs
- Tools/ContextBundler/ContextBundler/Models/ProcessedFile.cs
- Tools/ContextBundler/ContextBundler.Tests/GoldenFileBundleTests.cs
- Tools/ContextBundler/ContextBundler.Tests/BundleReportingTests.cs
- Tools/ContextBundler/ContextBundler/Documentation/Changelog.md
</task>

### Specifiche tecniche dopo l'upgrade
<task tid="7.7">
7.7 - Specifiche tecniche dopo l'upgrade

Role: documenter:technical-specs
Objective: specifiche tecniche allineate a stack, publish, test, benchmark e debito tecnico reali.
Risk: R1. Dependencies: 7.6. Doc impact: none.
Actions: aggiorna `02`, `02A`, `02B` (chiudi le voci risolte), inclusi tabelle comparative e verdetto sull'upgrade; sposta in `processed/` le sole doc-note lette.
Acceptance criteria: nessuna affermazione non verificata su file; nessun riferimento ad AI o workflow.

##### Extra Startup Files
- Tools/ContextBundler/ContextBundler/Documentation/Specifiche/02-Specifiche-Tecniche.md
- Tools/ContextBundler/ContextBundler/Documentation/Specifiche/02A-Stack-Build-Publish-Test.md
- Tools/ContextBundler/ContextBundler/Documentation/Specifiche/02B-Debito-Tecnico-e-Porting.md
- Tools/ContextBundler/Benchmarks/Baseline-net10.md
- Tools/ContextBundler/Benchmarks/Confronto-net11.md
- .ai-context/doc-notes/ZebraVerde-7.2.md
- .ai-context/doc-notes/ZebraVerde-7.3.md
- .ai-context/doc-notes/ZebraVerde-7.4.md
</task>

### Architettura dopo M7
<task tid="7.8">
7.8 - Architettura dopo M7

Role: documenter:architecture
Objective: `02-Architettura.md` e indice allineati al codice finale.
Risk: R1. Dependencies: 7.7. Doc impact: none.
Actions: aggiorna target, versione, eventuale pipeline e motivazione go/no-go; allinea `00-Indice-Documentazione.md`; sposta in `processed/` le sole doc-note lette.
Acceptance criteria: simboli e path verificati sul codice; nessun riferimento ad AI o workflow.

##### Extra Startup Files
- Tools/ContextBundler/ContextBundler/Documentation/02-Architettura.md
- Tools/ContextBundler/ContextBundler/Documentation/00-Indice-Documentazione.md
- Tools/ContextBundler/Benchmarks/Profilo-pipeline.md
- .ai-context/doc-notes/ZebraVerde-7.5.md
- .ai-context/doc-notes/ZebraVerde-7.6.md
</task>

### Allineamento TDM e changelog di M7
<task tid="7.9">
7.9 - Allineamento TDM e changelog di M7

Objective: chiudere M7 con metodo, versione e changelog coerenti.
Risk: R1. Dependencies: 7.8. Doc impact: none.
Actions: verifica `.turbo-ai/docs/TurboAI.md`; incrementa la versione TDM solo se M7 introduce opzioni o vincoli metodologici su bundling o benchmark; aggiorna `Documentation/Changelog.md`; allinea `versione-turbo-ai` in `.turbo-ai/README.md` secondo la governance.
Acceptance criteria: versioni coerenti; test `ToolsTests/UnitTests/StartupSkills/test_startup_skills.py` verde.

##### Extra Startup Files
- .turbo-ai/docs/TurboAI.md
- .turbo-ai/README.md
- Documentation/Changelog.md
- Tools/ContextBundler/ContextBundler/Documentation/Changelog.md
</task>

### Automazione archiviazione piano concluso in plan-definer e plan-apply.py
<task tid="7.10">
7.10 - Automazione archiviazione piano concluso in plan-definer e plan-apply.py

Objective: automatizzare con `plan-apply.py --init` (`plan-definer`) l'archiviazione in `.ai-context/PianiCompletati/` del piano concluso, dell'eventuale `.ai-context/<old-alias>/` e degli eventuali `.ai-context/propagated/<old-plan-alias>-*.md`, mantenendo `.ai-context/Piano-Multi-Task.md` come path operativo fuori da `<alias>/`.
Risk: R2. Dependencies: 7.9. Doc impact: note.

Target Paths:
- .turbo-ai/artifacts/plan-apply.py
- .turbo-ai/skills/default/plan-definer.md
- ToolsTests/UnitTests/PlanRoles/test_plan_roles.py
- .turbo-ai/docs/TurboAI.md
- .ai-context/doc-notes/ZebraVerde-7.10.md

Actions:
1. `.turbo-ai/artifacts/plan-apply.py`: aggiungere l'opzione `--archive-previous` per `--init`:
   - prima di scrivere il nuovo piano, legge da `.ai-context/SOLUTION_GOVERNANCE.md` (`## Active Plan`: `File`, `Alias`) il piano uscente e il relativo alias;
   - sposta il piano uscente in `.ai-context/PianiCompletati/Piano-Multi-Task-<old-alias>.md` (fuori dalla sottocartella, gestendo anche eventuale vecchio piano collocato dentro `.ai-context/<old-alias>/`);
   - sposta l'eventuale `.ai-context/<old-alias>/` in `.ai-context/PianiCompletati/<old-alias>/`;
   - sposta gli eventuali `.ai-context/propagated/<old-plan-alias>-*.md` (`<old-plan-alias>` = `Alias` in kebab-case) in `.ai-context/PianiCompletati/<old-alias>/propagated/`;
   - fallisce senza scrivere nulla se mancano `Alias`/piano uscente oppure se una destinazione esiste gia';
   - include tutti i path spostati/rimossi/creati nel `git add` stampato in `PROSSIMO PASSO`.
2. `.turbo-ai/skills/default/plan-definer.md`: incrementare `version` e `updated`; impostare `.ai-context/Piano-Multi-Task.md` come path predefinito; aggiornare `## Entry` e il template `--init` aggiungendo `--archive-previous`.
3. `ToolsTests/UnitTests/PlanRoles/test_plan_roles.py`: aggiungere test per `--init --archive-previous` (piano + `<old-alias>/` + `propagated/`, riutilizzo di `.ai-context/Piano-Multi-Task.md`, conflitti di destinazione, assenza di sottocartella o file propagati, elenco completo in `git add` di `PROSSIMO PASSO`).
4. `.turbo-ai/docs/TurboAI.md`: allineare la documentazione relativa a `plan-definer`, `plan-apply.py` e `.ai-context/PianiCompletati/`.
5. Creare `.ai-context/doc-notes/ZebraVerde-7.10.md` (massimo 15 righe, prima riga `tid: 7.10`, formato D4).

Acceptance criteria:
- `plan-apply.py --init --archive-previous` archivia in modo atomico/sicuro piano, eventuale cartella `<old-alias>/` ed eventuali `propagated/<old-plan-alias>-*.md` in `.ai-context/PianiCompletati/`, fallendo senza modifiche su missing/conflitti.
- `plan-definer.md` usa `.ai-context/Piano-Multi-Task.md` e `--archive-previous`; `.turbo-ai/docs/TurboAI.md` e' allineato.
- Suite `ToolsTests/UnitTests/PlanRoles/test_plan_roles.py` e suite completa `ToolsTests/` verdi.
- `.ai-context/doc-notes/ZebraVerde-7.10.md` inclusa nello ZIP di chiusura e nel `git add`.

Out of scope:
- Modifiche a `tai-state.py`, `startup-llm-session.py` o `ContextBundler`; taglio release o modifiche a `Documentation/Changelog.md` e `.turbo-ai/README.md`.

Rollback:
- `git restore` dei file modificati e ripristino di eventuali file spostati prima del commit.

##### Extra Startup Files
- .turbo-ai/skills/default/plan-definer.md
- .turbo-ai/artifacts/plan-apply.py
- .turbo-ai/artifacts/propagated.py
- ToolsTests/UnitTests/PlanRoles/test_plan_roles.py
- .turbo-ai/docs/TurboAI.md
</task>

### Migliorie expert-system, freshness KB primaria, fine-tuning EXPERT_KB e nota Channel C
<task tid="7.11">
7.11 - Migliorie expert-system, freshness KB primaria, fine-tuning EXPERT_KB e nota Channel C

Objective: aggiornare `expert-system`, `prepare-expert-system`, `startup-llm-session.py` (con helper condiviso per auto-inclusione della sola KB primaria e filtro `fresh`/`stale` anti-rumore), aggiungere la nota AI Studio con Code Execution ON in `skills/C/turbo-core.md`, completare il fine-tuning di `.ai-context/EXPERT_KB.md`, aggiornare `Documentation/Changelog.md` e coprire il nuovo comportamento con test unitari.
Risk: R2. Dependencies: 7.10. Doc impact: note.

Target Paths:
- .turbo-ai/skills/default/expert-system.md
- .turbo-ai/skills/default/prepare-expert-system.md
- .turbo-ai/skills/C/turbo-core.md
- .turbo-ai/artifacts/startup-llm-session.py
- .turbo-ai/artifacts/expert_kb.py
- .ai-context/EXPERT_KB.md
- Documentation/Changelog.md
- .turbo-ai/Readme.md
- ToolsTests/UnitTests/StartupSkills/test_startup_skills.py
- .ai-context/doc-notes/ZebraVerde-7.11.md

Actions:
1. Helper condiviso anti-rumore (nuovo modulo aciclico `.turbo-ai/artifacts/expert_kb.py`, solo stdlib, UTF-8 LF, importabile con `importlib` come gli altri helper in `.turbo-ai/artifacts/`):
   - legge il marker baseline (commit SHA) registrato in `.ai-context/EXPERT_KB.md`;
   - determina lo stato `missing` | `fresh` | `stale` confrontando i commit successivi al baseline: marca `stale` solo se esistono commit che toccano direttamente file di logica o dati, ignorando commit di solo rumore (changelog, piani, file di stato/sessione, doc minori, `EXPERT_KB.md` stessa);
   - riusato da `startup-llm-session.py` e coerente con le regole di `prepare-expert-system.md` ed `expert-system.md`.
2. `.turbo-ai/artifacts/startup-llm-session.py`:
   - seguire il pattern di `resolve_handoff` (`:819-822`) e `build_manifest_lines` (`:825-851`, dove entra `plan_rel` per `PLAN_ROLES`);
   - quando `role == "expert-system"`, auto-includere nel bundle di start-session solo la KB primaria della solution (`.ai-context/EXPERT_KB.md`), escludendo sempre le KB secondarie dei tool (es. `Tools/ContextBundler/.ai-context/EXPERT_KB.md`, attivabili avviando TurboAI dal `.turbo-ai` del tool oppure su richiesta esplicita `context-request`);
   - emettere diagnostica startup dedicata (in `info_next_task.md` / output startup) se la KB primaria e' `missing` o `stale`, utilizzando un nuovo codice diagnostico distinto da `S01`/`N01`/`N02`.
3. `.turbo-ai/skills/default/expert-system.md` (incrementare `version` e `updated`):
   - **Registro adattivo automatico** (senza richiesta esplicita): domanda generica/ampia -> risposta accessibile a non esperto (cosa fa l'utente vs cosa fa TurboAI, scenari concreti passo passo, gergo ridotto al minimo); domanda mirata/dettagliata -> dedurre utente esperto e rispondere in modo tecnico (file, simboli, linee, vincoli, edge case);
   - **Consapevolezza del canale attivo**: mostrare prioritariamente il flusso del canale attivo (`channel` in `tai-state.json`) e segnalare esplicitamente che esistono variazioni per gli altri canali (`AB`/`B`/`C` e sottocaso AI Studio);
   - **Autodiagnosi allo startup**: KB primaria `missing` -> segnalare errore e chiedere conferma per `.\tais enter-role prepare-expert-system` (generazione); KB primaria `stale` -> segnalare motivo/commit rilevanti e chiedere conferma per `.\tais enter-role prepare-expert-system` (aggiornamento); KB primaria `fresh` -> saluto diretto e sintetico: `"Verificata KB risulta aggiornata - sistema esperto pronto"`.
4. `.turbo-ai/skills/default/prepare-expert-system.md` (incrementare `version` e `updated`):
   - **Short-circuit se KB gia' `fresh`**: quando si entra in `prepare-expert-system` (es. da `tid = end`) e l'autodiagnosi con filtro rumore rileva KB primaria gia' `fresh`, proporre o eseguire la commutazione diretta a `expert-system` senza rigenerare inutilmente la KB;
   - **Marker baseline**: registrare/aggiornare in `.ai-context/EXPERT_KB.md` il riferimento baseline (commit SHA) utilizzato dal controllo `fresh`/`stale`.
5. `.turbo-ai/skills/C/turbo-core.md` §0 branch 4 (incrementare `version` e `updated`): aggiungere nota breve che AI Studio con Code Execution sandbox ON resta `Channel C - AI Studio` (§6.7), con marker di rename richiesti su ogni artefatto (sia su disco sia inline `<4 KB`), in linea con `.turbo-ai/aux-skills/aistudio-system-instructions.md` (gia' committato in `98f6566`: preservarlo senza sovrascriverlo).
6. `.ai-context/EXPERT_KB.md`:
   - esplicitare che `aistudio-rename.py` e' solo su ramo opzionale AI Studio (ramo diretto `from-llm-watcher.py -> process-from-llm.py` per Channel B e C non-AI Studio) e chiarire il ruolo di `process-from-llm.cmd` vs `genera-zip.cmd` come fallback manuale (verifica su codice);
   - aggiornare con i dati verificati: `from-llm-watcher.py` (`STABLE_SECONDS = 2.0` `:77`, `COOLDOWN_SECONDS = 15.0` `:79`, `load_aistudio_rename()` `:95-115`, `is_fromllm()` `:133-151`); `process-zip-and-scripts-from-llm.py` (`TURBOAI_TO_LLM_MANAGED = "1"` `:86`, `run_and_capture()` `:78-134`, `invoke_llm_script()` `:137-143`, `T4.1` `os.utime` per build incrementali MSBuild/dotnet, `T1.1` ZIP mantenuto in `history`, `T2.1-T2.3` `unlink()` in `finally`, flag `orchestrated`);
   - chiudere §5.5 (slice verificate fino a EOF `311-376`);
   - inserire il marker baseline `fresh`/`stale` concordato ai punti 1 e 4.
7. `Documentation/Changelog.md`: aggiungere voce `[ZebraVerde-7.11]` sotto `## [Unreleased]` (mantenendo coerenza di `versione-turbo-ai` nel front-matter di `.turbo-ai/Readme.md` secondo `.ai-context/SOLUTION_GOVERNANCE.md`).
8. Test unitari mirati (scoprire eventuali altri file test con `rg` in `ToolsTests/` senza inventare path; estendere `ToolsTests/UnitTests/StartupSkills/test_startup_skills.py` o nuovo file sotto `ToolsTests/UnitTests/`): filtro `fresh`/`stale` (rumore vs logica/dati), KB mancante, auto-inclusione della sola KB primaria ed esclusione KB secondarie; rieseguire l'intera suite `ToolsTests/` senza regressioni.
9. Creare `.ai-context/doc-notes/ZebraVerde-7.11.md` (max 15 righe, prima riga `tid: 7.11`, formato D4).

Acceptance criteria:
- `startup-llm-session.py` auto-include solo `.ai-context/EXPERT_KB.md` per `role == "expert-system"` (mai KB secondarie dei tool) ed emette il nuovo codice diagnostico su KB `missing`/`stale`.
- Filtro `fresh`/`stale` condiviso e anti-rumore verificato da unit test (commit rumore -> `fresh`, commit logica/dati -> `stale`, file assente -> `missing`).
- `expert-system.md`, `prepare-expert-system.md` e `skills/C/turbo-core.md` aggiornati con `version`/`updated` incrementati e coerenti con `.turbo-ai/aux-skills/aistudio-system-instructions.md`.
- `.ai-context/EXPERT_KB.md` aggiornata con tutti i dettagli verificati, §5.5 chiusa fino a EOF `311-376` e marker baseline presente.
- `Documentation/Changelog.md` riporta `[ZebraVerde-7.11]` sotto `[Unreleased]`; suite `ToolsTests/` verde; `.ai-context/doc-notes/ZebraVerde-7.11.md` inclusa nello ZIP di chiusura e nel `git add`.
- PROPAGATE TO 7.12: nome esatto e percorso dell'helper `fresh`/`stale`, sintassi esatta del marker baseline in `.ai-context/EXPERT_KB.md`, nuovo codice diagnostico startup introdotto e sezioni di `EXPERT_KB.md` da aggiornare dopo gli interventi su `from-llm-watcher.py` e `unbundler.py`.

Out of scope:
- Modifiche a `from-llm-watcher.py` (risoluzione `Downloads`), hardening `unbundler.py`, correzione `[ZebraVerde-7.8]` in `Documentation/Changelog.md`, root `Readme.md` e `Documentation/00-Indice-Documentazione.md` (task `7.12`); modifiche a `Tools/TAIGUI/` (`[CONGELATO - NON MANTENUTO]`).

Rollback:
- `git restore` dei file modificati e rimozione dei nuovi file (helper, eventuali test nuovi, doc-note) prima del commit.

##### Extra Startup Files
- .turbo-ai/skills/default/expert-system.md
- .turbo-ai/skills/default/prepare-expert-system.md
- .turbo-ai/skills/C/turbo-core.md
- .turbo-ai/aux-skills/aistudio-system-instructions.md
- .turbo-ai/artifacts/startup-llm-session.py
- .turbo-ai/artifacts/from-llm-watcher.py
- .turbo-ai/artifacts/process-zip-and-scripts-from-llm.py
- .ai-context/EXPERT_KB.md
- Documentation/Changelog.md
- .turbo-ai/Readme.md
- ToolsTests/UnitTests/StartupSkills/test_startup_skills.py
</task>

### Allineamento Downloads, hardening unbundler, Docs/Indice e verifica finale
<task tid="7.12">
7.12 - Allineamento Downloads, hardening unbundler, Docs/Indice e verifica finale

Objective: allineare la risoluzione `Downloads` in `from-llm-watcher.py` a `process-zip-and-scripts-from-llm.py`, mettere in sicurezza `unbundler.py` contro drive letter Windows e symlink/junction escape, sanare il path `[ZebraVerde-7.8]` nel Changelog, aggiornare root `Readme.md`, creare `Documentation/00-Indice-Documentazione.md`, co-evolvere `.ai-context/EXPERT_KB.md` e predisporre la checklist di verifica finale in nuova sessione.
Risk: R2. Dependencies: 7.11. Doc impact: note.

Target Paths:
- .turbo-ai/artifacts/from-llm-watcher.py
- .turbo-ai/artifacts/process-zip-and-scripts-from-llm.py
- .turbo-ai/artifacts/unbundler.py
- .ai-context/EXPERT_KB.md
- Documentation/Changelog.md
- Readme.md
- Documentation/00-Indice-Documentazione.md
- .ai-context/doc-notes/ZebraVerde-7.12.md

Actions:
1. Discovery test esistenti: eseguire `rg -l "unbundler|from-llm-watcher" ToolsTests` (e `context-request` mirata per eventuali test trovati) prima di scrivere i nuovi test, senza inventare path.
2. Allineare risoluzione `Downloads`:
   - oggi `.turbo-ai/artifacts/from-llm-watcher.py:58` usa `Path(os.environ["USERPROFILE"]) / "Downloads"`, mentre `.turbo-ai/artifacts/process-zip-and-scripts-from-llm.py:46-60` interroga prima il Registro Windows (`{374DE290-123F-4565-9164-39C4925E467B}`) con fallback `Path.home() / "Downloads"`;
   - allineare `from-llm-watcher.py` al medesimo comportamento (valutare un piccolo helper condiviso in `.turbo-ai/artifacts/` se pulito e aciclico).
3. Hardening `.turbo-ai/artifacts/unbundler.py` (`safe_rel_path` e `write_file`, `:140-167`, KB §5.4):
   - bloccare anche le drive letter Windows (es. `C:/...`, `C:\...`, `C:file`);
   - verificare il containment post-`resolve()` di `target` rispetto a `base.resolve()` (protezione da symlink/junction escape) prima di qualsiasi scrittura o creazione cartelle.
4. Co-evoluzione `.ai-context/EXPERT_KB.md`: aggiornare i riferimenti a `from-llm-watcher.py` (risoluzione `Downloads`), `unbundler.py` (chiusura rischio §5.4), `Documentation/00-Indice-Documentazione.md` e verificare/aggiornare il marker baseline secondo la sintassi ereditata da `7.11`.
5. Sanamento documentazione e Changelog:
   - `Documentation/Changelog.md`: correggere il path in `[ZebraVerde-7.8]` da `Tools/ContextBundler/...` a `Tools/TAIGUI/TAIGUI/Documentation/TAI-GUI-architettura-semi-agentica-e-valutazione-accordi.md` (senza toccare nulla dentro `Tools/TAIGUI/`, `[CONGELATO - NON MANTENUTO]`); aggiungere voce `[ZebraVerde-7.12]` sotto `## [Unreleased]`; verificare `versione-turbo-ai` in `.turbo-ai/Readme.md` secondo `.ai-context/SOLUTION_GOVERNANCE.md`;
   - `Readme.md` (root, oggi obsoleto `version: 1`, `2026-08-09`): aggiornare allineandolo allo stato reale di TurboAI (`1.5.3` / `[Unreleased]`);
   - creare `Documentation/00-Indice-Documentazione.md` minimale con link relativi a `Documentation/Changelog.md`, `.turbo-ai/Readme.md`, `.turbo-ai/docs/TurboAI.md` (TDM per utente) e (opzionalmente) `.ai-context/EXPERT_KB.md` e `Tools/ContextBundler/.ai-context/EXPERT_KB.md`.
6. Unit test mirati:
   - `unbundler.py`: path con drive letter (`C:/...`, `C:\...`, `C:file`), `..`, path assoluti, symlink/junction escape (simulato se senza privilegi Windows);
   - `from-llm-watcher.py`: risoluzione `Downloads` allineata (Registro Windows mockato + fallback `Path.home() / "Downloads"`);
   - rieseguire l'intera suite `ToolsTests/` senza regressioni.
7. Creare `.ai-context/doc-notes/ZebraVerde-7.12.md` (max 15 righe, prima riga `tid: 7.12`, formato D4).
8. Checklist di verifica finale post-commit in nuova sessione (da riportare nell'ESITO per l'utente):
   - `expert-system` con KB primaria `fresh` -> auto-inclusa + saluto diretto sintetico;
   - `tid = end -> .\tais enter-role prepare-expert-system` con KB gia' `fresh` -> proposta/commutazione diretta a `expert-system`;
   - caso KB `stale` (commit su file logica/dati vs commit di solo rumore) e caso KB mancante;
   - domanda generica (risposta user-friendly adattata al canale attivo + nota varianti) vs domanda tecnica mirata.

Acceptance criteria:
- `from-llm-watcher.py` e `process-zip-and-scripts-from-llm.py` risolvono `Downloads` in modo identico e testato.
- `unbundler.py` blocca drive letter Windows e symlink/junction escape con containment post-`resolve()`.
- `Documentation/Changelog.md` ha `[ZebraVerde-7.8]` corretto e `[ZebraVerde-7.12]` sotto `[Unreleased]`; `Readme.md` root aggiornato; `Documentation/00-Indice-Documentazione.md` creato con link relativi validi; `Tools/TAIGUI/` non modificato.
- `.ai-context/EXPERT_KB.md` co-evoluta; suite `ToolsTests/` verde; `.ai-context/doc-notes/ZebraVerde-7.12.md` inclusa nello ZIP di chiusura e nel `git add`.

Out of scope:
- Modifiche a `Tools/TAIGUI/` (`[CONGELATO - NON MANTENUTO]`); modifiche alle skill `expert-system`, `prepare-expert-system`, `turbo-core` o a `startup-llm-session.py` (fatte in `7.11`).

Rollback:
- `git restore` dei file modificati e rimozione di `Documentation/00-Indice-Documentazione.md`, eventuali nuovi helper/test e `.ai-context/doc-notes/ZebraVerde-7.12.md` prima del commit.

##### Extra Startup Files
- .turbo-ai/artifacts/from-llm-watcher.py
- .turbo-ai/artifacts/process-zip-and-scripts-from-llm.py
- .turbo-ai/artifacts/unbundler.py
- .ai-context/EXPERT_KB.md
- Documentation/Changelog.md
- Readme.md
- .turbo-ai/Readme.md
</task>

### Fix diagnostica N01 per ruolo e opzioni in expert-system
<task tid="7.13">
7.13 - Fix diagnostica N01 per ruolo e opzioni in expert-system

Objective: eliminare il falso `WARNING N01` nei ruoli no-task (in particolare `expert-system`) e limitare `N01` al solo `plan-executor` quando `tid == "end"`, non proporre `prepare-expert-system` da `expert-system` quando la KB primaria e' gia' `fresh` (demandando a `K01`), esporre `bug-hunter-killer` come opzione rapida sia da `expert-system` sia in `NO_TASK_ROLES` / `N01` di `plan-executor`, e aggiornare test, documentazione e KB.
Risk: R2. Dependencies: 7.12. Doc impact: none.

Target Paths:
- .turbo-ai/artifacts/startup-llm-session.py
- .turbo-ai/artifacts/tai-state.py
- .turbo-ai/skills/default/expert-system.md
- ToolsTests/UnitTests/StartupSkills/test_startup_skills.py
- ToolsTests/tai-state/test_tai_state.py
- .turbo-ai/docs/TurboAI.md
- .ai-context/EXPERT_KB.md
- Documentation/Changelog.md

Actions:
1. Recuperare `.turbo-ai/skills/default/expert-system.md` via `context-request` a runtime (non inserito in `##### Extra Startup Files` per `turbo-core` §3.2).
2. `.turbo-ai/artifacts/startup-llm-session.py` (incrementare `VERSION`, oggi `2.9`):
   - su `tid == "end"` continuare a saltare l'estrazione (evitare `E08`), ma emettere `WARNING N01` e relativo `TAI-OUTCOME` **solo** per `role == "plan-executor"` (esclusi `documenter` e tutti i ruoli no-task: `expert-system`, `prepare-expert-system`, `plan-updater`, `plan-definer`, `bug-hunter-killer`);
   - aggiornare `NO_TASK_OPTIONS` (usato da `plan-executor` su `N01` e `N02`) a `plan-updater | plan-definer | prepare-expert-system | bug-hunter-killer` e uniformare il comando suggerito a `.\tais enter-role <ruolo>`;
   - per `expert-system`, `documenter` e gli altri ruoli no-task con `tid == "end"`: nessun `N01`; scrivere il blocco `TAI-DIAGNOSTICS` in `info_next_task.md` solo se `state_diag_text + session_skills.diag_text` (inclusi `K01`, `S01`, `S02`) non e' vuoto;
   - per `role == "expert-system"`: aggiungere in `info_next_task.md` una riga informativa non-diagnostica `Ruoli disponibili da expert-system: bug-hunter-killer | plan-updater | plan-definer` (senza `prepare-expert-system`, riservato a `K01`).
3. `.turbo-ai/artifacts/tai-state.py` (incrementare `VERSION`, oggi `2.2`):
   - aggiungere `bug-hunter-killer` a `NO_TASK_ROLES` (`("plan-updater", "plan-definer", "prepare-expert-system", "bug-hunter-killer")`) per `OPTIONS:` di `advance()` e `guard_executor()`;
   - mantenere `tai-state.py` disaccoppiato da `expert_kb.py` e invariata la FSM di `advance()` (nessun cambio ruolo automatico su `tid="end"`).
4. `.turbo-ai/skills/default/expert-system.md` §2 (incrementare `version` e `updated`):
   - aggiornare la regola di saluto: insieme all'esito KB (`fresh` oppure `K01` con conferma `prepare-expert-system`), mostrare una riga compatta con i cambi ruolo rapidi (`.\tais enter-role <ruolo>: bug-hunter-killer | plan-updater | plan-definer`).
5. Test:
   - aggiornare `ToolsTests/UnitTests/StartupSkills/test_startup_skills.py` (`N01`/`N02` con `bug-hunter-killer` incluso e filtro per ruolo) coprendo:
     - `tid="end"` + `expert-system` + KB `fresh` -> nessun `N01`, nessun `E08`, nessun `TAI-DIAGNOSTICS`, riga ruoli disponibili senza `prepare-expert-system`;
     - `tid="end"` + `expert-system` + KB `stale`/`missing` -> nessun `N01`, `K01` preservato con `prepare-expert-system`;
     - `tid="end"` + `plan-executor` -> `WARNING N01` con `plan-updater | plan-definer | prepare-expert-system | bug-hunter-killer` e `.\tais enter-role <ruolo>`;
     - `tid="end"` + `documenter` e altri ruoli no-task (`plan-updater`, `plan-definer`, `bug-hunter-killer`) -> nessun `N01`, nessun `E08`;
   - aggiornare `ToolsTests/tai-state/test_tai_state.py` per la presenza di `bug-hunter-killer` in `NO_TASK_ROLES` (`advance()` `OPTIONS:` e `guard_executor()`);
   - eseguire le suite `ToolsTests` (`StartupSkills`, `tai-state`, e verifica regressioni completa).
6. Documentazione e KB:
   - `.turbo-ai/docs/TurboAI.md` (`:378`, `:668`, `:699`): documentare `N01` limitato a `plan-executor`, inclusione di `bug-hunter-killer` in `NO_TASK_ROLES`/`OPTIONS:` e riga ruoli disponibili in `expert-system`;
   - `.ai-context/EXPERT_KB.md`: allineare descrizione/righe di `task_gate`, `NO_TASK_ROLES` e verificare il marker baseline;
   - `Documentation/Changelog.md`: aggiungere voce di fix `[ZebraVerde-7.13]` sotto `## [Unreleased]`.

Acceptance criteria:
- Con `tid="end"` e `role="expert-system"` su KB `fresh`: nessun `WARNING N01`, nessun `E08`, nessun blocco `TAI-DIAGNOSTICS`, presente la riga informativa `Ruoli disponibili da expert-system: bug-hunter-killer | plan-updater | plan-definer`.
- Con `tid="end"` e `role="expert-system"` su KB `stale`/`missing`: nessun `N01`, diagnostica `K01` con `prepare-expert-system` preservata.
- Con `tid="end"` e `role="plan-executor"`: `WARNING N01` presente con opzioni `plan-updater | plan-definer | prepare-expert-system | bug-hunter-killer` e comando `.\tais enter-role <ruolo>`.
- Con `tid="end"` e `role="documenter"` o altri ruoli no-task (`prepare-expert-system`, `plan-updater`, `plan-definer`, `bug-hunter-killer`): nessun `N01` e nessun `E08`.
- `tai-state.py` include `bug-hunter-killer` in `NO_TASK_ROLES` senza importare `expert_kb.py`; `expert-system.md` §2 aggiornata con `version`/`updated` incrementati.
- `ToolsTests/` verde; `.turbo-ai/docs/TurboAI.md`, `.ai-context/EXPERT_KB.md` e `Documentation/Changelog.md` (`[Unreleased]`) allineati.

Out of scope:
- Modifiche a `.turbo-ai/artifacts/extract-next-task.py`, `.turbo-ai/artifacts/expert_kb.py` o `.turbo-ai/artifacts/plan-apply.py`.
- Indebolimento della regola `TAI-DIAGNOSTICS` in `.turbo-ai/skills/{B,C}/turbo-core.md` §3.
- Cambio ruolo automatico su `tid="end"` in `tai-state.py advance()`.

Rollback:
- `git restore` dei file modificati prima del commit.

##### Extra Startup Files
- .turbo-ai/artifacts/startup-llm-session.py
- .turbo-ai/artifacts/tai-state.py
- ToolsTests/UnitTests/StartupSkills/test_startup_skills.py
- ToolsTests/tai-state/test_tai_state.py
- .turbo-ai/docs/TurboAI.md
- .ai-context/EXPERT_KB.md
- Documentation/Changelog.md
</task>

### Transizione automatica a fine piano e ciclo plug-in documenter
<task tid="7.14">
7.14 - Transizione automatica a fine piano e ciclo plug-in documenter

Objective: automatizzare la transizione a `prepare-expert-system` (con `role-recover="expert-system"`) quando `tai-state.py advance` raggiunge `tid="end"`, allineare `plan-apply.py` e le skill (`plan-executor.md`, `documenter.md`, `prepare-expert-system.md`), esporre i plug-in `documenter` disponibili in `advance`, e aggiornare test, documentazione, `EXPERT_KB.md` e `Documentation/Changelog.md`.
Risk: R2. Dependencies: 7.13. Doc impact: none.

Target Paths:
- .turbo-ai/artifacts/tai-state.py
- .turbo-ai/artifacts/plan-apply.py
- .turbo-ai/skills/default/plan-executor.md
- .turbo-ai/skills/default/documenter.md
- .turbo-ai/skills/default/prepare-expert-system.md
- ToolsTests/tai-state/test_tai_state.py
- ToolsTests/UnitTests/PlanRoles/test_plan_roles.py
- .turbo-ai/docs/TurboAI.md
- .ai-context/EXPERT_KB.md
- Documentation/Changelog.md

Actions:
1. `.turbo-ai/artifacts/tai-state.py` (incrementare `VERSION` da `2.3` a `2.4`):
   - in `advance()`, quando `nxt == END_TID`: impostare `tid="end"`, `role="prepare-expert-system"`, `role-recover="expert-system"` (e svuotare `tid-recover` se valorizzato), senza aggiungere alcun riferimento a `expert_kb`;
   - aggiornare docstring e output su `nxt == END_TID` indicando la transizione applicata (`prepare-expert-system`, `role-recover=expert-system`);
   - quando `base_role_of(role_val) == "documenter"`, elencare i plug-in disponibili da `.turbo-ai/aux-skills/documenters/` riusando `discover_documenter_plugins` da `startup-llm-session.py` tramite `_load_startup()`.
2. `.turbo-ai/artifacts/plan-apply.py` (incrementare `VERSION` da `1.6` a `1.7`):
   - in `state_command()`, nel ramo `tid == END_TID` (non `bug-hunter-killer`), emettere `--role-recover expert-system` invece di `--role-recover=`;
   - proteggere `first_tid_after()` / `handoff_valid` quando `current == "end"` evitando chiamate a `ent.tid_key("end")`.
3. Skill (incrementare `version` e `updated` in ciascun file modificato):
   - `.turbo-ai/skills/default/plan-executor.md` (§3): aggiornare `NEXT_TID: end` per riflettere la transizione automatica a `prepare-expert-system` con `role-recover=expert-system` (`.	ais enter-role <role>` solo come override);
   - `.turbo-ai/skills/default/documenter.md` (`Modes and TID cycle`): a fine documentazione proporre la scelta esplicita tra altro plug-in da `.turbo-ai/aux-skills/documenters/` o proseguimento verso `prepare-expert-system`; documentare che su `tid=end` un eventuale secondo plug-in parte pulito ma non puo' richiamare un secondo `advance` (`S04`), chiudendo con `.	ais enter-role prepare-expert-system`;
   - `.turbo-ai/skills/default/prepare-expert-system.md` (§5): aggiornare la nota su `advance` (`plan-executor` / `documenter[:<plug-in>]`).
4. Test:
   - `ToolsTests/tai-state/test_tai_state.py`: aggiornare `ts.VERSION` e `test_sotto_livelli_e_fine_piano`; aggiungere test per `documenter:<plug-in>` su task intermedio (nessun cambio ruolo) e su ultimo task (`tid=end`, transizione a `prepare-expert-system`, `role-recover=expert-system`, elenco plug-in);
   - `ToolsTests/UnitTests/PlanRoles/test_plan_roles.py`: aggiornare `test_last_task_gives_end` a `--role-recover expert-system` e coprire la guardia su `current == "end"`;
   - eseguire la suite completa `ToolsTests/` verificando assenza di regressioni.
5. Documentazione, KB e Changelog:
   - `.turbo-ai/docs/TurboAI.md`: allineare il comportamento di `advance` a fine piano (`prepare-expert-system`, `role-recover=expert-system`) e il ciclo `documenter`;
   - `.ai-context/EXPERT_KB.md`: aggiornare riferimenti a `tai-state.py`, `plan-apply.py` e marker baseline;
   - `Documentation/Changelog.md`: aggiungere voce `[ZebraVerde-7.14]` sotto `## [Unreleased]`.

Acceptance criteria:
- `tai-state.py advance` su `nxt == END_TID` imposta `tid="end"`, `role="prepare-expert-system"`, `role-recover="expert-system"` (senza importare `expert_kb.py`) e, se `role` e' `documenter[:<plug-in>]`, elenca i plug-in disponibili da `.turbo-ai/aux-skills/documenters/`.
- `plan-apply.py` su `tid == "end"` emette `--role-recover expert-system` e gestisce `current == "end"` senza invocare `ent.tid_key("end")`.
- `plan-executor.md`, `documenter.md` e `prepare-expert-system.md` aggiornate con `version`/`updated` incrementati e coerenti sul ciclo di chiusura e `tid=end`.
- Suite `ToolsTests/` verde; `.turbo-ai/docs/TurboAI.md`, `.ai-context/EXPERT_KB.md` e `Documentation/Changelog.md` (`[Unreleased]`) allineati.

Out of scope:
- Modifiche a `startup-llm-session.py` (`WARNING N01` resta rete di sicurezza per stati manuali/legacy) o `resolve-skills.py`.

Rollback:
- `git restore` dei file modificati prima del commit.

##### Extra Startup Files
- .turbo-ai/artifacts/tai-state.py
- .turbo-ai/artifacts/plan-apply.py
- .turbo-ai/skills/default/plan-executor.md
- .turbo-ai/skills/default/documenter.md
- .turbo-ai/skills/default/prepare-expert-system.md
- ToolsTests/tai-state/test_tai_state.py
- ToolsTests/UnitTests/PlanRoles/test_plan_roles.py
</task>

### Guardia task completati con `tid=end` e path dei comandi git
<task tid="7.15">
7.15 - Guardia task completati con `tid=end` e path dei comandi git

Objective: con `tid="end"` `plan-apply.py` rifiuta la modifica o la rimozione di qualunque task esistente senza `--allow-completed-changes`, continuando ad ammettere l'aggiunta di task nuovi; i comandi `git add` proposti all'utente funzionano se lanciati da `.turbo-ai`.
Risk: R2. Dependencies: 7.14. Doc impact: none.

Contesto: `completed_problems()` in `.turbo-ai/artifacts/plan-apply.py` ritorna `[]` quando `current` non e' un tid numerico (`if not ent.TID_RE.match(current or ""): return []`), quindi a piano concluso i task chiusi non sono protetti.

Contesto git: l'utente esegue i comandi da `<TurboAiWorkingRoot>\.turbo-ai`, ma i `git add` proposti usano path relativi alla root (`.ai-context/...`) e falliscono. Forma corretta: `../.ai-context/...` (non `:/`, che presume root git uguale a TurboAiWorkingRoot).

Target Paths:
- .turbo-ai/artifacts/tai-state.py
- ToolsTests/tai-state/test_tai_state.py
- skill e tool individuati dalla discovery (azione 0)
- .turbo-ai/artifacts/plan-apply.py
- ToolsTests/UnitTests/PlanRoles/test_plan_roles.py
- .turbo-ai/docs/TurboAI.md
- .ai-context/EXPERT_KB.md
- Documentation/Changelog.md

Actions:
0. Discovery: `rg -n "git add" .turbo-ai ToolsTests` per trovare ogni punto che genera o prescrive il comando; prefissare `../` a tutti i path proposti all'utente, aggiornare i test relativi e incrementare la versione di ogni file modificato (`tai-state.py`: da `2.4` a `2.5`, solo se interessato).
1. `.turbo-ai/artifacts/plan-apply.py` (incrementare `VERSION` a `1.8`; il 7.14 dichiara `1.7` ma il banner a runtime mostra `v1.6`: verificare l'applicazione delle modifiche del 7.14 e allineare banner e `VERSION`): in `completed_problems()`, con `current == "end"` trattare come completati tutti i task del piano di partenza, senza chiamare `ent.tid_key("end")`. Gli altri valori non numerici mantengono il comportamento attuale.
2. `ToolsTests/UnitTests/PlanRoles/test_plan_roles.py`: con `tid=end` coprire modifica rifiutata, rimozione rifiutata, aggiunta ammessa e modifica ammessa con `--allow-completed-changes`; aggiornare eventuali attese sulla versione; eseguire la suite completa `ToolsTests/`.
3. `.turbo-ai/docs/TurboAI.md`, `.ai-context/EXPERT_KB.md` (incluso il marker baseline): descrivere la guardia a piano concluso.
4. `Documentation/Changelog.md`: voce `[ZebraVerde-7.15]` sotto `## [Unreleased]`.

Acceptance criteria:
- Ogni `git add` proposto all'utente, copiato ed eseguito da `.turbo-ai`, trova tutti i file.
- Con `tid=end`, modifica o rimozione di un task senza `--allow-completed-changes` termina con errore, lasciando intatti piano e handoff.
- Con `tid=end`, l'aggiunta di soli task nuovi viene applicata e riapre il piano come da 7.14.
- Suite `ToolsTests/` verde; documentazione, `EXPERT_KB.md` e Changelog allineati.

Out of scope:
- Modifiche a `tai-state.py` e alle skill diverse dai path dei comandi git.

Rollback:
- `git restore` dei file modificati prima del commit.

##### Extra Startup Files
- .turbo-ai/artifacts/plan-apply.py
- .turbo-ai/artifacts/tai-state.py
- ToolsTests/tai-state/test_tai_state.py
- ToolsTests/UnitTests/PlanRoles/test_plan_roles.py
- .turbo-ai/docs/TurboAI.md
- .ai-context/EXPERT_KB.md
- Documentation/Changelog.md
</task>
