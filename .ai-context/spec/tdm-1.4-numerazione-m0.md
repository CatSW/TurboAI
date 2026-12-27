# Decisioni TDM 1.4: numerazione dei tid, task M.0, handoff di milestone, note di documentazione, comando tais

Stato: decisioni fissate dal proprietario il 2026-12-12 durante ZebraVerde. Valgono per i task 2.11, 2.12, 2.13 e per le milestone M3-M6. Se un task trova una contraddizione con questo file, si ferma e chiede.

## D1 Numerazione dei tid

- I task di una milestone partono da `M.1`: il secondo livello è la sequenza della milestone (`3.1`, `3.2`, ...).
- Il terzo livello è riservato agli inserimenti: un task che manca fra `3.1` e `3.2` si chiama `3.1.1`, poi `3.1.2`.
- `M.0` è il task di definizione della milestone (D2). I task che definisce si chiamano `M.1`, `M.2`, ..., mai `M.0.1`.
- Handoff da deviazione del task X (executor, sezione 5): i task inseriti sono `X.1`, `X.2`, ... come oggi.
- Il discriminante è l'ultimo componente del tid scritto nella prima riga dell'handoff: `0` = definizione di milestone, altro = deviazione.
- Il parser accetta `M.0` e lo ordina prima di `M.1` (verificato: `3.0 < 3.1 < 3.1.1 < 3.2`). `plan-apply.py` non cambia: dopo un handoff valido porta il tid al primo task che segue quello corrente nel piano nuovo (`first_tid_after`), quindi `3.1`.

## D2 Task M.0

- Il plan-definer crea un task `M.0` per ogni milestone consegnata come bozza. Non per M1 e non per le milestone già dettagliate.
- Il corpo di `M.0` contiene la bozza completa, parola per parola: l'executor vede solo il testo del proprio task.
- Obiettivo di `M.0`: produrre l'handoff che definisce i task `M.1...M.n`. `M.0` non modifica codice né piano.

## D3 Flusso di M.0

1. Executor (ruolo `plan-executor`, tid `M.0`): verifica sul codice reale i fatti che la bozza dà per scontati (context-request mirate, mai il piano intero), controlla le decisioni delle milestone precedenti che la milestone deve rispettare e le riscrive per esteso nei task, scrive l'handoff.
2. Layout dell'handoff: invariato (executor, sezione 5). Mappatura: `tid: M.0`; Problem = "Definizione dei task di M<n>"; Evidence = fatti verificati; Suggested plan change = elenco completo dei task `M.1...M.n` in formato plan-common, con l'ultimo task di allineamento TDM e changelog, e il cambio dell'intestazione da `[BOZZA ...]` a `[DETTAGLIATA]`; Done = verifiche svolte; Remaining = `none`; Commit = no; Uncommitted files = `none` o elenco.
3. Consegna: ZIP con `.ai-context/temp/for-plan-updater.md` e uno script che esegue `tai-state.py enter-role plan-updater --recover plan-executor`. Nessun `advance`, nessun commit. Sessione nuova.
4. plan-updater: applica con `plan-apply.py`. Con handoff valido (prima riga `tid:` uguale al tid dello stato) i task fino a `M.0` compreso sono protetti e il tool stampa il comando che porta il tid a `M.1` e il ruolo a `role-recover`.
5. Utente: esegue il comando stampato, poi `git commit -m "[<tag>-M.0] - ..."` con il piano modificato e `tai-state.py check-commit --tid M.0`.

## D4 Note di documentazione

- Ogni task dichiara nel corpo `Doc impact: none` oppure `Doc impact: note`.
- Con `note`, lo ZIP di chiusura del task include `.ai-context/doc-notes/<Alias>-<tid>.md` (dove `<Alias>` è il valore esatto di `Alias` sotto `## Active Plan` in `.ai-context/SOLUTION_GOVERNANCE.md`, es. `ZebraVerde-6.2.md`), un file per coppia `(Alias, tid)` (mai append), e il `git add` lo comprende.
- Formato, massimo 15 righe:
  - prima riga `tid: <tid>`
  - `## Cosa cambia`
  - `## Per chi` (utente, sviluppatore o entrambi)
  - `## File e comandi toccati`
  - `## Decisioni e motivo`
  - `## Documenti da aggiornare`
- Le note sono il contesto dei task di documentazione: quel task elenca i path esatti `.ai-context/doc-notes/<Alias>-<tid>.md` dei tid che copre sotto `##### Extra Startup Files` (niente wildcard).
- Ciclo post-uso: al termine del task di documentazione che le consuma, il ruolo `documenter` sposta i soli file `<Alias>-<tid>.md` letti come input in `.ai-context/doc-notes/processed/` (includendo lo spostamento in Git, senza spostare un'eventuale nota appena prodotta per il task corrente).

## D5 Comando tais (task 2.12)

- `.turbo-ai/tais.cmd` esegue `python "%~dp0artifacts\tai-state.py" %*`, propaga l'exit code, usa UTF-8 come gli altri .cmd. Senza argomenti stampa l'uso ed esce con 1.
- Convenzione: i comandi per l'utente si lanciano da PowerShell nella cartella `.turbo-ai` come `.\tais <comando>`.
- `plan-apply.py` stampa `.\tais set ...` invece di `python artifacts/tai-state.py set ...`. La skill plan-executor fa stampare `.\tais check-commit --tid <tid>`. I messaggi `ACTION` di tai-state e startup restano generici.

## D6 Piano (regole generali)

- Il piano è del proprietario. Il rework aggiorna in "Regole Generali" tre punti: approccio incrementale con task `M.0`, versione TDM attuale (1.4), regola di numerazione.
