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
