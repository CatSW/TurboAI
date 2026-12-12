# Guida provvisoria TDM 1.4 (finché il metodo non è rodato)

Ultimo aggiornamento: 2026-12-12. Va corretta man mano che i task 2.11-2.13 cambiano i comandi.

## 0. Dove si lancia cosa

- Terminale: PowerShell 7, sempre in `C:\Repo\CatSW\TurboAI\.turbo-ai`.
  `Set-Location C:\Repo\CatSW\TurboAI\.turbo-ai`
- Comando di stato, oggi: `python artifacts\tai-state.py <comando>`.
  Dopo il task 2.12: `.\tais <comando>`, con gli stessi argomenti. Qui sotto `TAIS` vale uno dei due.
- Gli ZIP e gli script di chiusura li esegue il watcher: tu non li lanci a mano.
- `.ai-context\tai-state.json` non si modifica mai a mano.

## 1. Comandi, completi (da `.turbo-ai`)

| Cosa vuoi | Comando completo (oggi) | Scrive lo stato? |
|---|---|---|
| Vedere ruolo e tid | `python artifacts\tai-state.py show` | no |
| Controllare lo stato | `python artifacts\tai-state.py validate` | no |
| Vedere dove andrebbe il tid | `python artifacts\tai-state.py advance --dry-run` | no |
| Passare a plan-updater, con ritorno | `python artifacts\tai-state.py enter-role plan-updater --recover plan-executor` | sì |
| Tornare al ruolo salvato | `python artifacts\tai-state.py restore` | sì |
| Forzare ruolo/tid (solo se stampato da un tool) | `python artifacts\tai-state.py set --role plan-executor --role-recover= --tid 3.1` | sì |
| Vedere il tag di commit atteso | `python artifacts\tai-state.py tag --tid 2.10` | no |
| Verificare l'ultimo commit | `python artifacts\tai-state.py check-commit --tid 2.10` | no |

L'`advance` vero non lo lanci tu: lo esegue lo ZIP di chiusura.

## 2. Ciclo normale di un task

1. Avvio sessione con `aaa-startup-llm-session.cmd`, poi allega il context-out di avvio alla chat.
2. L'LLM esegue il task e ti dà ZIP e script. Allega `ToLlm.txt` quando te lo chiede.
3. A verifica positiva l'LLM consegna lo ZIP di chiusura. Quando gira scrive in `ToLlm.txt` i comandi da eseguire.
4. Tu li esegui nell'ordine: `git commit -m "<tag> - <descrizione>"`, poi `check-commit --tid <tid completato>`.
5. Sessione nuova per il task successivo.

Se `check-commit` dà FAIL (S08), l'oggetto del commit non comincia col tag atteso: correggi il messaggio con `git commit --amend`.

## 3. Task M.0 (definizione di una milestone)

1. Sessione sul task `M.0`: l'executor verifica i fatti e scrive l'handoff.
2. Lo script dello ZIP porta da solo il ruolo a `plan-updater` (con `role-recover` = `plan-executor`). Niente commit, niente avanzamento.
3. Sessione nuova: ora il ruolo è plan-updater. Allega il context-out di avvio. L'LLM consegna ZIP con le modifiche al piano e lo script che chiama `plan-apply.py`.
4. `plan-apply.py` stampa in `ToLlm.txt` "PROSSIMO PASSO": esegui quel comando così com'è. Porta ruolo a `plan-executor` e tid al primo task nuovo (`M.1`).
5. Commit della modifica al piano con il tag del tid `M.0`, poi `check-commit --tid M.0`.

## 4. Deviazione durante un task

1. L'executor si ferma e consegna `.ai-context\temp\for-plan-updater.md`.
2. Esegui il comando che ti indica: `python artifacts\tai-state.py set --role plan-updater --role-recover plan-executor`.
3. Sessione nuova con plan-updater, stessa procedura del punto 3 e 4 di M.0.
4. Se il task X era incompleto, plan-updater aggiunge in fondo ai nuovi task un task che lo completa.

## 5. Fine piano (`tid` = end)

L'avvio non estrae task e mostra `TID: end` con le opzioni di cambio ruolo: `plan-updater`, `plan-definer`, `expert-system`. Scegli con `enter-role <ruolo>`. Il ruolo `expert-system` oggi è solo uno stub (M3).

## 6. Quando qualcosa non torna

| Segnale | Cosa fare |
|---|---|
| Blocco `TAI-DIAGNOSTICS` in `info_next_task.md` | Segui la riga `ACTION`. Non cambiare tid a mano. |
| `N01`: tid = end | Il piano è finito: vedi sezione 5. |
| `N02`: tid non risolvibile | Il tid nello stato non è nel piano: `python artifacts\tai-state.py show`, poi decidi con l'LLM. |
| `advance` rifiutato (exit 2), stato intatto | Leggi il messaggio: piano con errori, piano legacy, tid assente. Nessun `git add`, nessun commit. |
| "handoff obsoleto" in `plan-apply` | Il tid dell'handoff non coincide con lo stato: non forzare. Rifai l'handoff dal task giusto. |
| Chiusura rifiutata per "file fuori scope" | Hai file modificati che il task non dichiara: committali a parte o ripristinali, poi rilancia. |

## 7. Regole d'oro

- Lo stato lo cambiano solo i comandi `tai-state` (o `tais`), mai a mano.
- Il piano lo modifichi tu oppure plan-updater tramite `plan-apply.py`: l'executor mai.
- Prima commit, poi `check-commit`: sempre in quest'ordine.
- Cambio ruolo: `enter-role <ruolo> --recover plan-executor`, poi sessione nuova.
- Un comando stampato da un tool si esegue così com'è. In dubbio, `show` o `--dry-run` prima.
