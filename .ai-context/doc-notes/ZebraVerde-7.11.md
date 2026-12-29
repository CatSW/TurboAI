tid: 7.11
## Cosa cambia
Expert-system verifica la freschezza della KB primaria e la include allo startup.
## Per chi
both
## File e comandi toccati
`expert_kb.py` (nuovo), `startup-llm-session.py`, skill expert-system / prepare-expert-system / turbo-core C; `python artifacts\expert_kb.py`.
## Decisioni e motivo
Commit che introduce il marker considerato coperto: non puo' contenere il proprio SHA.
Diagnostico unico K01 (ERROR missing, WARNING stale).
## Documenti da aggiornare
`.turbo-ai/docs/TurboAI.md` (K01, marker baseline).
