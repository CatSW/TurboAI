**Rapporto tecnico di revisione critica — Task 2.7 (`plan-definer` / `plan-updater` + `plan-common`)**

Destinatario: Claude Sonnet (sessione successiva, insieme a `task_2_7_skill_plan_definer_e_plan_updater_aggiornato.md`).  
Revisore: Senior Software & Systems Architect.  
Data: 2026-12-10.

---

### 1. Esito sintetico

La specifica del Task 2.7 è **sostanzialmente solida e pronta per l’implementazione** dopo un numero limitato di affinamenti.  

Punti forti già consolidati e allineati con l’AS-IS reale e le decisioni successive a Gemini:

- Anatomia self-contained del task (Closed-Book, Target Paths esatti, PROPAGATE TO, Extra Startup Files, R1-R4) recuperata correttamente da `TurboAI.md` §7 e raffinata.
- Granularità atomica per sessioni free-tier + densità token-efficiente esplicitata.
- Handoff strutturato `plan-executor` → `.ai-context/temp/for-plan-updater.md` → `plan-updater` → ripristino `role-recover` + avanzamento `tid` è il meccanismo giusto e coerente con lo stato attuale di `tai-state.json`.
- Uso di `<include path="default/plan-common.md" />` è la scelta DRY corretta e rispetta i vincoli del resolver già implementato in 2.4/2.5 (path relativo a `.turbo-ai/skills/`, riga propria, nessun fallback automatico su `default/` oltre a quello già definito).
- Separazione chiara tra ciò che fa 2.7 e ciò che resta a 2.9 (`tai-state.py` advance/enter-role/restore) e 2.10 (aggiornamento `TurboAI.md`).
- Gate di revisione critica obbligatorio prima della generazione è presente e ben formulato.

Non ci sono regressioni gravi rispetto a `skill-uso-tools.md` o a `TurboAI.md` §7/§11. L’impianto non è over-engineered: la fattorizzazione comune è giustificata dalla necessità di mantenere le skill snelle per free-tier.

---

### 2. Criticità, incoerenze, rischi e alternative concrete

1. **Cancellazione di `for-plan-updater.md` (punto 3 della specifica)**  
   La specifica dice “eliminare via script nel ZIP di consegna”.  
   **Rischio:** se l’utente non esegue immediatamente lo ZIP, o se c’è un crash a metà, il file resta e al restart successivo `plan-updater` lo rilegge come specifica prioritaria (doppio intervento o confusione).  
   **Alternativa preferibile:**  
   - `plan-updater` deve **sempre** tentare la cancellazione come prima azione dopo aver letto e applicato il contenuto (anche se fallisce, logga WARNING in ToLlm).  
   - Il ZIP di chiusura deve contenere uno script che fa `os.remove` in modo idempotente + verifica assenza.  
   - Aggiungere in `plan-common.md` (o solo in `plan-updater.md`) la regola esplicita: “Se `for-plan-updater.md` esiste ancora dopo l’applicazione, trattarlo come residuo sporco e segnalarlo”.

2. **`role-recover` vuoto o assente (punto 3)**  
   La specifica assume che `role-recover` contenga il ruolo precedente.  
   **Edge case:** se per qualunque motivo è `""` o manca, il ripristino default a `plan-executor` è corretto, ma non è scritto esplicitamente.  
   **Alternativa:**  
   ```text
   role = state.get("role-recover") or "plan-executor"
   state["role"] = role
   state["role-recover"] = ""
   ```
   e documentarlo in `plan-updater.md`.

3. **Avanzamento `tid` dopo aggiornamento (punto 3)**  
   “impostare `tid` al prossimo `tid` valido successivo a quello corrente”.  
   **Ambiguità:** “corrente” è il `tid` che era in `tai-state.json` al momento dell’handoff (es. 2.6.1) o l’ultimo task toccato dall’aggiornamento?  
   **Alternativa concreta e robusta:**  
   - Il prossimo `tid` si calcola sempre rispetto al `tid` presente in `tai-state.json` al momento dell’ingresso in `plan-updater` (quello che era in esecuzione).  
   - Se l’updater ha inserito sotto-task intermedi (es. 2.6.1.1), il “prossimo” rimane il primo `tid` maggiore di quello originale non ancora completato.  
   - Non ricalcolare in base all’ultimo task modificato (rischio di saltare task).  
   Documentare questa regola in `plan-common.md` o in `plan-updater.md`.

4. **Preservazione di tutti i campi di `tai-state.json` (richiesta esplicita utente)**  
   La specifica dice “senza alterare gli altri campi”, ma non obbliga a un aggiornamento atomico/read-modify-write.  
   **Rischio:** scrittura parziale o race con futuri tool di 2.9.  
   **Alternativa:**  
   - In `plan-updater.md` (e nella sentinella di `plan-executor.md`) imporre: leggere intero JSON → modificare solo `role`, `role-recover`, `tid` → riscrivere.  
   - Nessun campo extra (channel, solution-id, eventuali futuri) deve essere perso.

5. **Sentinella di uscita in `plan-executor.md` (punto 4)**  
   È corretta, ma manca l’obbligo di **non creare task duplicati** se il problema è già coperto da un task futuro.  
   La specifica lo dice, ma in forma debole.  
   **Alternativa:** rafforzare:  
   “Prima di scrivere `for-plan-updater.md`, eseguire `rg` (o lettura mirata) sul piano per verificare che il problema non sia già coperto da un task con `tid` maggiore. Se è coperto, segnalare solo ‘già previsto in <tid>’ e non commutare.”

6. **Validazione obbligatoria con `--diagnose` (punto 1 e 3)**  
   Buona, ma manca l’indicazione di cosa fare se `--diagnose` restituisce exit 2.  
   **Alternativa:**  
   - `plan-definer` e `plan-updater` devono **rifiutare la chiusura** e restare in modalità aggiornamento finché `--diagnose` non restituisce 0.  
   - L’ESITO deve riportare l’output completo di `--diagnose` e `--list`.

7. **Anatomia del task vs AS-IS §7.1.2**  
   La specifica ha aggiunto `Fuori scope` e `Rollback` (utili) e ha reso `Target Paths / Azioni` più flessibile.  
   Non c’è regressione, ma `Delivery Artifacts` dell’AS-IS originale è stato assorbito in modo implicito.  
   **Raccomandazione:** mantenere esplicito in `plan-common.md` il campo `Delivery Artifacts` (ZIP FromLlm, script, report) per non perdere il contratto di consegna.

8. **`<include>` e path**  
   `path="default/plan-common.md"` è corretto rispetto al resolver attuale (relativo a `.turbo-ai/skills/`).  
   Nessun rischio di over-engineering: tre file piccoli + include è la soluzione più manutenibile.  
   Unico vincolo da ribadire: l’include deve stare su riga propria e fuori da blocchi fenced.

9. **Coerenza con `Piano-Multi-Task.md` e stato corrente (2.12.6.1 → 2.7 → 2.9)**  
   La specifica si inserisce correttamente: 2.7 produce le skill; 2.9 automatizzerà `advance`/`enter-role`/`restore`.  
   Non ci sono dipendenze circolari.  
   L’unico punto da tenere d’occhio è che durante 2.7 i test di handoff devono essere fatti ancora in modo manuale (o con script temporanei) perché `tai-state.py` non esiste ancora.

10. **Aux-skills e legacy**  
    La specifica richiama correttamente `plan-legacy-to-task.md` senza toccarla (coerente con l’istruzione utente “non occupartene”).  
    Buona la dichiarazione di ESITO su se resta utile come standalone.

---

### 3. Checklist di domande/decisioni aperte per Sonnet (da sottoporre all’utente prima di generare i file)

Sonnet deve fermarsi e chiedere all’utente:

1. **Cancellazione di `for-plan-updater.md`:** preferisci (A) cancellazione immediata da parte di `plan-updater` + script di safety nel ZIP, oppure (B) solo script nel ZIP di chiusura?

2. **Calcolo del “prossimo tid” dopo aggiornamento:** conferma che si calcola sempre rispetto al `tid` che era in `tai-state.json` al momento dell’ingresso in `plan-updater` (anche se sono stati inseriti sotto-task intermedi)?

3. **Campo `Delivery Artifacts`:** lo manteniamo esplicito nell’anatomia standard di `plan-common.md` (come nell’AS-IS §7.1.2) oppure lo lasciamo implicito nelle Azioni?

4. **Default di `role-recover` vuoto:** se `role-recover` è assente o `""`, default a `"plan-executor"` è accettabile senza ulteriore conferma?

5. **Test di handoff durante 2.7:** poiché `tai-state.py` (2.9) non esiste ancora, i test di commutazione devono essere eseguiti con editing manuale di `tai-state.json` + restart sessione, oppure preferisci uno script di test temporaneo da includere nel ZIP di 2.7?

6. **Misura token/byte:** oltre al confronto con la skill monolitica originale, vuoi anche un confronto “prima/dopo include” (byte di `plan-common` + `plan-definer` + `plan-updater` vs somma delle due skill senza include)?

---

**Conclusione operativa per Sonnet**

Dopo aver ottenuto risposte alle 6 domande sopra, la specifica è implementabile senza ulteriori blocchi.  
Priorità di scrittura:

1. `plan-common.md` (base condivisa)  
2. `plan-definer.md`  
3. `plan-updater.md`  
4. Aggiornamento minimo della sentinella in `plan-executor.md`  
5. Fixture di test + ESITO con misure byte e verifica `--diagnose`.

Non generare ancora i file skill finché le decisioni 1-6 non sono chiuse.
