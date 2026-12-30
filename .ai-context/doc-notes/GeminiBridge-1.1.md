tid: 1.1
## Cosa cambia
- Aggiunta specifica `.ai-context/spec/channel-g-contract.md` per il canale `G` (Gateway) vendor-neutral.
- Completata discovery di `aaa-startup-llm-session.cmd`, `switch-skill.cmd`, `genera-zip.cmd`, `genera_zip.py` e `process-c-channel.cmd`.
## Per chi
- Developer (riferimento architetturale per M1-M3).
## File e comandi toccati
- Creati `.ai-context/spec/channel-g-contract.md`, `.ai-context/doc-notes/GeminiBridge-1.1.md`, `.ai-context/propagated/gemini-bridge-1.1.md`.
## Decisioni e motivo
- Per `channel == "G"`, `aaa-startup-llm-session.cmd` salterà l'avvio automatico di `from-llm-watcher`/`tail-watch` e banner `ToLlm.txt` per evitare race condition su `Downloads`.
- In M3 `process-from-llm.py` e `process-zip-and-scripts-from-llm.py` esporranno path espliciti (funzioni + flag `--request`/`--zip`) restando retrocompatibili.
## Documenti da aggiornare
- Aggiornare documentazione operativa canale `G` e `EXPERT_KB.md` nei task dedicati di fine milestone/piano.
