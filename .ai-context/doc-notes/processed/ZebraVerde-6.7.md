tid: 6.7
## Cosa cambia
expert-system consuma EXPERT_KB.md invece di ricostruire la mappa; documenter la usa come mappa del codice.
## Per chi
developer
## File e comandi toccati
skills/default: expert-system 1.3.0, documenter 1.2.0, prepare-expert-system 1.3.1; ContextBundler EXPERT_KB.md
## Decisioni e motivo
La KB la produce solo prepare-expert-system: niente doppioni, meno token.
## Documenti da aggiornare
Documentation/Changelog.md, TDM 1.5.1 (ruoli expert-system e documenter)
