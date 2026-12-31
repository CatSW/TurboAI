tid: 4.5
## Cosa cambia
Completato smoke test reale end-to-end del canale G su Gemini free tier (`gemini-helium`): 5/5 scenari OK (`S1`-`S5`, exit `0`).
## Per chi
both
## File e comandi toccati
`gateway-bridge.cmd` (nessuna modifica codice); test eseguiti con copia ignorata `.ai-context/temp/smoke/gateway-config.json`.
## Decisioni e motivo
Confermati `TEXT_ONLY_STOP`, `CONTEXT_REQUEST_AUTO`, `ZIP_DELIVERY_MITM` (`[A]` e `[R:]`), `USER_QUESTION_STOP`, `repo.ack=False` e `leak=False` su `run-1..5/ToLlm.txt`.
## Documenti da aggiornare
Nota esito smoke test Gemini free tier (`gemini-helium`) nella documentazione canale G; nessuna modifica codice richiesta.
