tid: 1.2
## Cosa cambia
Supporto startup per il canale `G`: `aaa-startup-llm-session.cmd` (`1.7`) salta l'avvio automatico di `from-llm-watcher.cmd`, `tail-watch.cmd` e il banner `ToLlm.txt` quando `channel == "G"` (opt-in: `--with-watchers` o `TAI_FORCE_WATCHERS=1`); `AB`, `B`, `C` invariati.
## Per chi
Entrambi (utenti e sviluppatori del bridge canale G).
## File e comandi toccati
- `.turbo-ai/aaa-startup-llm-session.cmd` (`1.7`), `ToolsTests/UnitTests/StartupSkills/test_startup_skills.py` (`1.4`), `ToolsTests/tai-state/test_tai_state.py`.
- Control plane Python invariato (già compatibile con `G`): `resolve-skills.py` (`1.0`), `switch-skill.py` (`2.1`), `tai-state.py` (`2.4`), `startup-llm-session.py` (`2.10`).
## Decisioni e motivo
Nessuna modifica superflua ai moduli Python; lettura del canale delegata a `tai-state.py show` con exit code `10` (niente parsing JSON duplicato né fragilità `for /f` in `.cmd`).
## Documenti da aggiornare
- `.turbo-ai/docs/TurboAI.md`: annotare `--with-watchers` / `TAI_FORCE_WATCHERS=1` e avvio senza watcher per canale `G`.
