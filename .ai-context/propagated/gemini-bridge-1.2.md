tid: 1.2
## TO 1.3, 1.4
- File modificati: `.turbo-ai/aaa-startup-llm-session.cmd` (`1.7`), `ToolsTests/UnitTests/StartupSkills/test_startup_skills.py` (`1.4`), `ToolsTests/tai-state/test_tai_state.py` (test `channel` `AB`/`B`/`C`/`G` aggiunti, senza `# Version` nel file).
- Nuovi artifact di chiusura: `.ai-context/doc-notes/GeminiBridge-1.2.md`, `.ai-context/propagated/gemini-bridge-1.2.md`.
- File control plane verificati e lasciati invariati (gia' compatibili con `channel == "G"`): `.turbo-ai/artifacts/resolve-skills.py` (`1.0`), `.turbo-ai/artifacts/switch-skill.py` (`2.1`), `.turbo-ai/artifacts/tai-state.py` (`2.4`), `.turbo-ai/artifacts/startup-llm-session.py` (`2.10`).
- Nuove flag/env var startup per canale `G` in `.turbo-ai/aaa-startup-llm-session.cmd`: `--with-watchers` (flag CLI opt-in) e `TAI_FORCE_WATCHERS=1` (env var opt-in) per riattivare l'avvio automatico di `from-llm-watcher.cmd`, `tail-watch.cmd` e del banner `ToLlm.txt`; variabile interna `SKIP_WATCHERS` valorizzata a `1` quando `channel == "G"` (via `tai-state.py show`, exit code `10`).
- Nota per `1.3`/`1.4`: `.turbo-ai/skills/G/turbo-core.md` deve esistere affinche' `startup-llm-session.py --check-state` e `switch-skill.py` risolvano il canale `G`; `startup-llm-session.py` (`2.10`) continua a scrivere il proprio log operativo in `Downloads/ToLlm.txt`.
