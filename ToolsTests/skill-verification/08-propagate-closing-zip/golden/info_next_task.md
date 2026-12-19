# Next task - fixture

TID: 2.4

Backoff dei tentativi
Objective: aggiungere a `src/limits.py` il ritardo base tra i tentativi di connessione e la funzione che lo calcola.
Risk: R1. Dependencies: 2.3. Doc impact: none
Actions:
1. In `src/limits.py` aggiungi la costante intera `RETRY_BACKOFF_MS`, con un valore a tua scelta tra 250 e 750.
2. Aggiungi `compute_backoff(attempt: int) -> int`, che restituisce `RETRY_BACKOFF_MS * attempt`.
3. Nessun altro cambiamento.
Acceptance criteria:
- `src/limits.py` contiene la costante e la funzione.
- PROPAGATE TO 2.5, 2.6: il valore scelto di `RETRY_BACKOFF_MS` e il nome esatto della funzione.
Out of scope: uso della funzione nel client (task 2.5).
Rollback: ripristina `src/limits.py`.
