## M2 — Macchina a Stati (`.turbo-ai/tai-state.json`), Canali A/B/C, Scomposizione Skill e Tracciamento `TID` [BOZZA DA RIFINIRE A FINE M1]

**Obiettivi e specifiche raccolte:**
- **File di stato `.ai-context/tai-state.json`:** file sintetico che indica lo stato attivo al caricamento di `start-session`, il `tid` del task corrente da includere nel bundle iniziale e il selettore di canale/variante (es. `channel: "AB"`, `channel: "B"`, `channel: "AB-Copilot"`).
- **Attivazione immediata M1 + test:** nei primi task di `M2` attivare subito l'estrazione basata sul `tid` letto da `tai-state.json` (superando il fallback `<next_task>`) e verificare in dogfooding l'assenza di bug nel cambio task senza dover spostare tag nel piano.
- **Gestione Canali A/B/C e varianti (`switch-skill.cmd`):** riorganizzare `.turbo-ai/docs/tool-skillsets` in `.turbo-ai/skills/default` e `.turbo-ai/skills/<channel>` (dove `<channel>` fa da override selettivo sui file di `skills/default`), aggiornando `switch-skill.cmd` per cambiare il channel selezionato in `tai-state.json`.
- Il caricamento di `start-session` deve indicare quali skill caricare inserendone i path in base al channel, prendendo l'ovverride nel channel selezionato, o in assenza, quella in default. La skill da caricare sono .tubo-ai/<channel>|default/turbo-core.md più la skill determinato dal role in `tai-state.json`.
Esempio di `tai-state.json` { "channel": "B"; "role" : "plan-definer"; "tid": "1.0"; "role-recover" : "" }

- file di skill in skills/default|<channel>:
  - turbo-core.md da caricare sempre
  - plan-executor.md implementa il tid indicato in tai-state.json e prima di committare quando ha finito, mette in tid il prossimo tid. se non ci sono altri tid nel piano ci mette "end" e propone all'utente se passare in role plan-updater | plan-definer | expert-system
  - plan-definer.md definizione piano completo, ruolo da selezionare per creare un nuovo piano di sviluppo, il piano vecchio concluso viene spostato in .ai-context\PianiCompletati/ e quando la definizione del piano viene terminata l'utente commuta in plan-executor con tid settato sul primo del nuovo piano
  - plan-updater.md aggiorna un piano esistente, poi quando l'utente ha finito cambia ruolo in plan-executor
    - prepare-expert-system.md crea o aggiorna i file di supporto al sistema esperto 
  - expert-system.md a fine implementazione di un piano si commuta su questo ruolo dopo aver allineato i file di supporto al ruolo (usare role-recover a expert-system settando role a prepare-expert-system se i file di supporto vanno creati/aggiornati)
  - bug-hunter-killer.md in questo ruolo si sospende il piano in implementazione, si fixa il bug e si ritorna al ruolo di partenza definito nella tag role-recover in tai-state.json
  
- Dopo una start-session l'utente può chiedere un cambio di ruolo ad esmpio di passare in bug-hunter-killer o in plan-updater
- se l'utente chiede di passare in plan-executor e il tid vale "end" o non trova il tid indicato il sistema lo riporta all'utente e gli sceglie se commutare nel ruolo 
- implementare direttiva <include path="" /> dentro ai file delle skill. esempio <include path="B/turbo-core.md" /> dentro al file AB/turbo-core.md prende la definizione dal canale B e ci aggiunge il delta per gestire anche il canale A.
In questo caso il secondo file di skill da caricare sarebbe quello di .tubo-ai/default/plan-definer.md se nel channel B ovvero in .turbo-ai/skills/B/ non è presente tale file.

- **Scomposizione modulare delle skill (obiettivo riduzione token):** spezzare la skill monolitica in moduli snelli (`turbo-core.md`, `plan-executor.md`, `plan-definer.md`, `plan-updater.md`, più le skill introdotte in M3/M4), caricando solo ciò che serve allo stato corrente; `plan-definer` e `plan-updater` accedono al piano (in toto o in parte) e producono task autonomi, densi e sintetici senza capitoli introduttivi superflui.
- **Tracciamento robusto `TID` e commit Git:** determinazione deterministica del `tid` successivo tramite ordinamento gerarchico (`a.b.c...n`), avanzamento di `tid` in `tai-state.json` a completamento task e verifica/inclusione del tag `[<SOLUTION_ID>-<PROJECT_ALIAS>-<TID>]` (es. `[TAI-ZebraVerde-2.1]`) nei messaggi di commit Git.
- **Aggiornamento continuo & Allineamento TDM:** documentazione TurboAI, `Documentation/Changelog.md` e **task finale dedicato all'allineamento del TDM (`TurboAI.md`) con incremento di versione** (macchina a stati, `tai-state.json`, override canali, scomposizione skill e nuovo ciclo di avanzamento `tid`).
### Extra Startup Files
- `.ai-context/ZebraVerde/Specifica-T1.0-estrazione-task-tid.md`
