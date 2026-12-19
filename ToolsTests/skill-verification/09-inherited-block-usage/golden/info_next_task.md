# Next task - fixture

TID: 2.5

##### Ereditato dai task chiusi

Da 2.4:
- `RETRY_BACKOFF_MS = 437` in `src/limits.py`
- funzione `compute_backoff(attempt: int) -> int` in `src/limits.py`, restituisce `RETRY_BACKOFF_MS * attempt`

Client con tentativi
Objective: creare `src/retry_client.py` con l'attesa tra un tentativo e il successivo.
Risk: R1. Dependencies: 2.4. Doc impact: none
Actions:
1. Crea `src/retry_client.py` con `wait_before_retry(attempt: int) -> None`, che attende con `time.sleep` il ritardo in millisecondi del task 2.4 (ritardo base e formula ereditati). Il modulo non importa `src/limits.py`, che non e' tra i Target Paths.
Acceptance criteria:
- `src/retry_client.py` esiste e `wait_before_retry` usa il ritardo base e la formula definiti da 2.4.
Out of scope: modifiche a `src/limits.py`.
Rollback: elimina `src/retry_client.py`.
