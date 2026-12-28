tid: 6.16
## Cosa cambia
- `tail-watch.py` v1.5: evidenziazione ANSI per stati OK/PASS, warning, errori/FAIL, intestazioni `PROSSIMO PASSO:` e comandi `.\tais`/`git`, con buffering a riga per chunk spezzati e UTF-8 incrementale.
- `startup-llm-session.py` v2.8 e `tai-state.py` v2.2: rimossa la seconda riga ridondante `[TAI-OUTCOME] ... status=OK diag=none` mantenendo il tracciamento esplicito per `WARNING`/`ERROR`/`REFUSED`/`INVALID` e codici `Sxx`/`Nxx`.
## Per chi
user e developer
## File e comandi toccati
- `.turbo-ai/artifacts/tail-watch.py`, `startup-llm-session.py`, `tai-state.py`, `ToolsTests/UnitTests/TailWatch/test_tail_watch.py`
## Decisioni e motivo
Formattazione a riga completa su streaming per evitare troncature ANSI/UTF-8.
## Documenti da aggiornare
- `.turbo-ai/docs/TurboAI.md` (§12.4) e `Documentation/Changelog.md`
