# Decisioni TDM 1.5: propagazione automatica dei valori tra task

Stato: decisioni fissate dal proprietario durante ZebraVerde (task 5.6.1, extra-milestone). Se un task trova una contraddizione con questo file, si ferma e chiede.

## Formato
- Il piano non cambia: `PROPAGATE TO <tid>[, <tid>...]: <cosa>` resta la dichiarazione. Più dichiarazioni per riga ammesse; `tid` = interi separati da `.`.
- I valori reali stanno in `.ai-context/propagated/<plan-alias>-<tid>.md`, uno per piano e tid d'origine, mai in append, tracciato su Git. Esempio: `zebra-verde-5.6.md`.
- `<plan-alias>`: `Alias` di `## Active Plan` in `SOLUTION_GOVERNANCE.md`, in kebab-case. Non è nello stato né nel nome del piano.
- Contenuto: riga `tid: <tid>` (opzionale `plan: <plan-alias>`), poi sezioni `## TO <tid>[, <tid>...]` con righe `- <valore scritto per esteso>`. Valori reali, non previsti.

## Regole
- Chiusura: l'esecutore scrive il file, lo mette nello ZIP di chiusura e nel `git add`; l'ESITO continua a riportare i valori.
- Guardia: `tai-state.py advance` (anche `--dry-run`) richiede una sezione non vuota per ogni destinazione dichiarata ancora aperta; altrimenti exit 2 (`S09`), stato intatto, nessun `git add`, ACTION con il file esatto. Destinazioni inesistenti o già chiuse: WARNING `S10`, non bloccano. Nessuna retroattività.
- Iniezione: `info_next_task.md` riporta subito dopo `TID:` il blocco `##### Ereditato dai task chiusi`, con `Da <tid-origine>:` per sezione, in ordine numerico di tid d'origine.
- Raggiungimento: un tid destinatario vale per ogni tid che lo ha come prefisso per componenti (`5.10` per `5.10.1`, non `5.1` per `5.10`), solo sui file del `<plan-alias>` corrente.
- Le decisioni note alla scrittura del piano restano scritte per esteso nei task che le usano; la regola "riscrivere nel task successivo" vale solo per quelle.
- Pulizia facoltativa: `git rm` dei file `<plan-alias>-*.md` alla chiusura formale del piano.

## Motivo
- Evitare che il piano (di proprietà dell'utente) venga riscritto per portare avanti valori emersi dall'esecuzione, con blast-radius e rischio di dimenticanze.
- Rendere la propagazione verificabile da un tool (guardia) e recapitata da uno script (iniezione), non affidata alla memoria dell'LLM.
