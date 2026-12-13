tid: 4.4
## Cosa cambia
`plan-apply.py` v1.2: il comando `.\tais set` stampato tiene conto di `tid-recover`: lo azzera al rientro in plan-executor, oppure lo sposta sul nuovo tid se si rientra in `bug-hunter-killer` (con `role-recover` plan-executor).
## Per chi
both
## File e comandi toccati
.turbo-ai/artifacts/plan-apply.py; .ai-context/doc-notes/4.4.md
## Decisioni e motivo
Un `tid-recover` rimasto dopo l'applicazione del piano farebbe ripristinare un task ormai chiuso al `restore` successivo; protezione dei task completati e rimozione dell'handoff dopo la scrittura atomica invariate.
## Documenti da aggiornare
.ai-context/doc-notes/4.4.md; contesto per task 4.5 e task 4.7
