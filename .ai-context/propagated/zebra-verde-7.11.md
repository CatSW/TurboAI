tid: 7.11
## TO 7.12
- Helper freschezza KB: `.turbo-ai/artifacts/expert_kb.py` (`kb_status(root)`, `is_noise(rel)`, `diag_text(status)`, `KB_REL`; CLI `python artifacts\expert_kb.py` da `.turbo-ai`)
- Marker baseline in `.ai-context/EXPERT_KB.md`, riga a sé: `<!-- expert-kb-baseline: <sha 7-40 hex> -->`; il commit che lo introduce è coperto
- Nuovo codice diagnostico startup: `K01` (ERROR = KB primaria missing, WARNING = stale), solo ruolo `expert-system`
- Dopo interventi su `from-llm-watcher.py` e `unbundler.py` aggiornare in `.ai-context/EXPERT_KB.md`: §2 (tabella moduli, catena di caricamento, forbidden boundaries), §3 "Watcher & Channel C/B/A transport", §5 punto 4; poi aggiornare il marker baseline
