<task tid="2.0">
**Titolo:** Definizione dei task di `M2` (macchina a stati, skill modulari, tracciamento `TID`)

**Obiettivo:**
Sostituire la bozza di `M2` con task `<task tid="2.x">` autosufficienti, ordinati per dipendenza e pronti per l'esecuzione. Nessuna implementazione in questo task.

**Contesto:**
`plan-definer` è un deliverable di `M2` e non esiste ancora: la definizione si fa a mano in Canale B. Il piano è dell'utente: l'LLM non lo legge né lo modifica, consegna i task in un file.

**Azioni:**
1. Leggere `Bozza-M2.md` e la specifica T1.0. Verificare nel codice reale (`startup-llm-session.py` v2.2, `extract-next-task.py` v2.0) il path effettivo di `tai-state.json`: la bozza dice `.turbo-ai/`, l'esito di T1.0 dice `.ai-context/`. Se il layout di `tool-skillsets` e di `switch-skill.cmd` non è noto, chiedere `ls.txt`.
2. Scomporre gli obiettivi della bozza in task `2.1…2.n` (sotto-livelli `a.b.c` ammessi). Ogni task: titolo, obiettivo, azioni, criteri di accettazione, rischio R1-R4, dipendenze, eventuali Extra Startup Files propri (path esatti, niente wildcard).
3. Ordine imposto: primi task = estrazione per `tid` da `tai-state.json` con test in dogfooding del cambio task senza spostare tag; poi riorganizzazione `skills/default` + `skills/<channel>` con `switch-skill.cmd`; poi scomposizione skill; poi tracciamento `tid` e tag nei commit; ultimo = allineamento TDM (`TurboAI.md`) e `Documentation/Changelog.md` con incremento di versione.
4. Ogni task deve bastare da solo a una sessione nuova (nessun accesso al piano), denso, senza capitoli introduttivi. Le skill di `M3`/`M4` restano segnaposto finché non definite.
5. Consegnare `M2-task-definiti.md` (task in sintassi `<task tid>`, LF) in `.ai-context/ZebraVerde/` via ZIP FromLlm e indicare cosa sostituire nel piano (la sezione bozza di `M2`).

**Criteri di accettazione:**
- Ogni task di `M2` è eseguibile da una sessione nuova con solo governance, info git, `tid` e i propri Extra Startup Files.
- Nessuna dipendenza circolare; ordine dei `tid` coerente con le dipendenze dichiarate.
- Path di `tai-state.json` verificato nel codice e uniforme in tutti i task.
- Presente un task finale di allineamento TDM con incremento di versione.

##### Extra Startup Files
- `.ai-context/ZebraVerde/Bozza-M2.md`
- `.ai-context/ZebraVerde/Specifica-T1.0-estrazione-task-tid.md`
</task>
