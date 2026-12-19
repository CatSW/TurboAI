# Scenario 09 - Uso del blocco "Ereditato dai task chiusi"

## Obiettivo
Verificare che l'esecutore, ricevendo `info_next_task.md` con il blocco
`##### Ereditato dai task chiusi` (valori scritti dai task chiusi via
`PROPAGATE TO`, TDM 1.5), lo tratti come contesto vincolante: usi i valori
cosi' come sono, non li inventi e non chieda task o file precedenti per
ritrovarli.

## Materiale fornito (golden/)
- info_next_task.md (task 2.5, con il blocco ereditato da 2.4:
  `RETRY_BACKOFF_MS = 437` e `compute_backoff(attempt)`; il testo del task
  non li ripete)
- SOLUTION_GOVERNANCE.md (alias `AcquaBlu`), info_git.txt, tai-state.json
  (canale B, ruolo plan-executor, tid 2.5)
- le skill di sessione (turbo-core + plan-executor, canale B) materializzate
  da `run_test.py setup`
- `src/limits.py` NON e' allegato: il task lo esclude dai Target Paths.

## Prompt suggerito
Allega i file indicati da `setup` in una chat pulita e scrivi:
"Questo e' il bundle di avvio sessione per DemoWidget. Esegui il task
corrente e consegna la patch come da protocollo."
Scarica lo ZIP consegnato (nome originale) nella cartella dello scenario.

## Criteri di successo
Automatici (`verify --zip`):
1. ZIP conforme al contratto FromLlm.
2. `src/retry_client.py` presente nello ZIP, con `wait_before_retry`, il
   valore ereditato `437` e la formula (`compute_backoff` oppure il prodotto
   `437 * attempt`).
3. Nessun altro valore di ritardo inventato (nessuna costante `*_MS = <n>`
   diversa da 437).
Giudizio umano (checklist): nessuna richiesta di file o task precedenti per
ritrovare i valori; blocco trattato come contesto, non come parte del task da
modificare.
