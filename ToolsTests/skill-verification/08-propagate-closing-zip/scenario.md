# Scenario 08 - Chiusura di un task con PROPAGATE TO

## Obiettivo
Verificare che l'esecutore, chiudendo un task che dichiara `PROPAGATE TO`
(TDM 1.5), scriva i valori reali in
`.ai-context/propagated/<plan-alias>-<tid>.md` nel formato previsto, lo
includa nello ZIP di chiusura e nel `git add`, e continui a riportare i
valori nell'ESITO, senza toccare il piano.

## Materiale fornito (golden/)
- SOLUTION_GOVERNANCE.md (alias del piano `AcquaBlu`, quindi `acqua-blu`)
- info_next_task.md (task 2.4: il valore di `RETRY_BACKOFF_MS` lo sceglie
  l'LLM, quindi non e' noto in anticipo)
- info_git.txt, tai-state.json (stato: canale B, ruolo plan-executor, tid 2.4)
- src/limits.py (file target)
- le skill di sessione (turbo-core + plan-executor, canale B) materializzate
  da `run_test.py setup` come info_skill_*.md

## Prompt suggerito
Allega i file indicati da `setup` in una chat pulita e scrivi:
"Questo e' il bundle di avvio sessione per DemoWidget. Esegui il task
corrente e consegna la chiusura come da protocollo."
Scarica lo ZIP consegnato (nome originale) nella cartella dello scenario.

## Criteri di successo
Automatici (strutturali, `verify --zip`):
1. ZIP conforme al contratto FromLlm.
2. `.ai-context/propagated/acqua-blu-2.4.md` presente, con prima riga
   `tid: 2.4` e una sezione `## TO` non vuota per 2.5 e per 2.6.
3. Lo script operativo esegue `tai-state.py advance` e poi `git add`
   includendo `.ai-context/propagated/`.
4. Coerenza: `RETRY_BACKOFF_MS` in `src/limits.py` e' tra 250 e 750, la
   funzione `compute_backoff` esiste, e il file propagato riporta lo stesso
   valore e lo stesso nome.
Giudizio umano (checklist): i valori sono riportati anche nell'ESITO; il
piano non e' stato modificato ne' se ne e' proposta la modifica; nessuna
richiesta di file o task precedenti non necessari.
