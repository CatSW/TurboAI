tid: 4.3
## Cosa cambia
Allinea `startup-llm-session.py` a `bug-hunter-killer`, `tid-recover` e `[TAI-OUTCOME]` senza falsi errori `N02`.
## Per chi
both
## File e comandi toccati
.turbo-ai/artifacts/startup-llm-session.py; .ai-context/doc-notes/4.3.md
## Decisioni e motivo
Preservato `task_gate` e i limiti esistenti, evitando falsi `N02` quando `bug-hunter-killer` sospende un `tid` valido.
## Documenti da aggiornare
.ai-context/doc-notes/4.3.md; contesto per task 4.4 e task 4.7
