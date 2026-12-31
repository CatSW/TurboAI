tid: 4.5
## TO 4.6
- Modello effettivamente usato: `gemini-helium` (tutte le risposte `finish=completed`; `GEMINI_API_KEY` presente solo in env locale, `k_set=True`, mai in chat/repo).
- Esiti ed exit code per scenario (tutti con `--system-file skills\G\turbo-core.md` e copia locale ignorata `.ai-context/temp/smoke/gateway-config.json`):
  - S1 (`TEXT_ONLY_STOP`): PASS, exit `0`, risposta `OK-SCENARIO-1` (usage `2766/7/2841`), chiusura `I`.
  - S2 (`CONTEXT_REQUEST_AUTO`): PASS, exit `0`, `context-request-turn-1.md` -> `context-bundle-turn-1.md` -> `OK-SCENARIO-2 gateway-bridge.py` (T1 `2807/27/3499`, T2 `3879/12/4132`), chiusura `I`.
  - S3 (`ZIP_DELIVERY_MITM` + `[A]`): PASS, exit `0`, Bundle V3 senza `bytes=`/`sha256=` -> `FromLlm-turn-1.zip` -> `.ai-context/temp/smoke/out.txt` (`SMOKE-OK-4.5`, T1 `2800/51/3578`).
  - S4 (`ZIP_DELIVERY_MITM` + `[R:]` inline): PASS, exit `0`, `out-reject.txt` (`BOZZA-1`) rifiutato con `R: Non scrivere il file, rispondi solo con OK-RIFIUTO-4.5` -> T2 `OK-RIFIUTO-4.5` (`out-reject.exists=False`, T1 `2798/43/3244`, T2 `3290/10/3377`).
  - S5 (`USER_QUESTION_STOP` + replica utente): PASS, exit `0`, domanda lingua -> `italiano` -> saluto italiano (T1 `2773/19/3018`, T2 `3033/13/3128`), chiusura `I`.
- Limiti/note osservate: nessun difetto codice emerso; in S1 digitare `I` prima della comparsa del prompt ha prodotto normale typeahead console (`Iii`), non riprodotto in S2-S5.
- Conferma sicurezza/pulizia: `run-1..run-5/ToLlm.txt` verificati con `leak=False` (774, 1565, 1728, 1524, 1221 byte); `.turbo-ai/gateway-config.json` versionato invariato (`repo.ack=False`); `git status --short` vuoto.
