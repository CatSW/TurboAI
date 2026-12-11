# Note differite da TID 2.7

Punti emersi durante 2.7 e volutamente non risolti lì. Da assegnare a task successivi.

- **`tid: "end"` e E08.** `extract-next-task.py` non conosce `end`: a ogni avvio con stato finale emette E08 (ERROR) con ACTION "passare a plan-updater". Va trattato come stato valido senza task. Candidato: 2.9 o task dedicato.
- **`plan-legacy-to-task.md`, regola 6.** Scrive `{"tid": ...}` sovrascrivendo tutto `tai-state.json` (si perdono `channel`, `role`, `role-recover`, `solution-id`). Non toccata in 2.7; `plan-updater.md` dichiara la regola superata (usare `tai-state.py set --tid`). Allineare la microskill.
- **2.9: `restore` / `enter-role`.** Sostituiscono il comando `tai-state.py set ...` stampato da `plan-apply.py` e quello indicato all'executor per entrare in plan-updater. Il valore vuoto di `--role-recover` è passato come `--role-recover=` perché PowerShell 5.1 tende a scartare gli argomenti stringa vuoti (non verificato).
- **ContextBundler su path inesistente.** Comportamento non verificato. `startup-llm-session.py` v2.5 aggiunge `for-plan-updater.md` al manifest solo se il file esiste.
- **Guard dei task completati.** `plan-apply.py` considera completati i tid minori del corrente (uguale incluso, con handoff valido) assumendo che l'ordine nel documento sia l'ordine di esecuzione.
- **Changelog / Readme.** Non toccati in 2.7 (nessuna sezione Unreleased). Allineare a fine M2 / 2.10.
- **Costo per sessione.** `plan-executor.md` cresce di 1.179 B (sezione Deviation) e `turbo-core` di 55 B (riga `cr`): rivalutare se pesa.
