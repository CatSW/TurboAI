tid: 5.1
## Cosa cambia
- `plan-apply.py` (1.9) e `startup-llm-session.py` (2.11) risolvono `ToLlm.txt` con `downloads_path.get_downloads_path()` caricato via `_load_sibling` dopo le helper.
- `plan-apply.py` preserva la precedenza di `TURBOAI_TOLLM_PATH`; `startup-llm-session.py` crea `TO_LLM_PATH.parent` in `main()` prima della scrittura.
- `ToolsTests/UnitTests/PlanRoles/test_plan_roles.py` (1.4) include `downloads_path.py` in `TOOLS` per le copie temporanee isolate.
## Per chi
Sviluppatori e utenti Windows con cartella `Downloads` rediretta (es. OneDrive).
## File e comandi toccati
- `.turbo-ai/artifacts/plan-apply.py` (1.8 -> 1.9), `.turbo-ai/artifacts/startup-llm-session.py` (2.10 -> 2.11), `ToolsTests/UnitTests/PlanRoles/test_plan_roles.py` (1.3 -> 1.4).
## Decisioni e motivo
- In `plan-apply.py` il carico di `downloads_path.py` avviene solo quando `TURBOAI_TOLLM_PATH` non è valorizzata, mantenendo la precedenza env e `TO_LLM_PATH` patchabile.
- In `startup-llm-session.py` non introdotta alcuna variabile env non richiesta; aggiunto `downloads_path.py` a `TOOLS` in `PlanRoles` perché `plan-apply.py` importa il fratello `startup-llm-session.py` nelle copie isolate.
## Documenti da aggiornare
- Aggiornare versioni/esito test in changelog e note di rilascio in chiusura M5 (task 5.4).