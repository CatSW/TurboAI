tid: 6.3
## Cosa cambia
A fine piano (tid end / N01 N02) le opzioni proposte passano da expert-system a prepare-expert-system. expert-system resta raggiungibile via enter-role prepare-expert-system (role-recover) + restore o enter-role diretto.
## Per chi
developer
## File e comandi toccati
.turbo-ai/artifacts/tai-state.py (NO_TASK_ROLES/OPTIONS), startup-llm-session.py (NO_TASK_OPTIONS), skill default (allineamento transizioni), ToolsTests/tai-state e StartupSkills
## Decisioni e motivo
prepare-expert-system è il ruolo di preparazione della knowledge base a chiusura piano; expert-system resta il ruolo operativo di reverse-engineering. Evita di proporre direttamente expert-system senza mappa preparata.
## Documenti da aggiornare
TDM / TurboAI.md se menziona le OPTIONS a end; Changelog Unreleased
