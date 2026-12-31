tid: 1.3
## Cosa cambia
Aggiunta la skill di canale `.turbo-ai/skills/G/turbo-core.md` (`1.0.0`, vendor-neutral) e verificata la risoluzione e materializzazione del canale `G` con fallback automatico dei 7 ruoli base su `default/`.
## Per chi
both
## File e comandi toccati
- `.turbo-ai/skills/G/turbo-core.md`
- `.ai-context/EXPERT_KB.md`
## Decisioni e motivo
Nessuna duplicazione dei file ruolo in `skills/G/`: tutti i 7 ruoli in `default/` risolvono e materializzano senza diagnostica `S02`/`S03`.
## Documenti da aggiornare
- `.turbo-ai/docs/TurboAI.md`