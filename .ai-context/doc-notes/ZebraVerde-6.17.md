tid: 6.17
## Cosa cambia
Definita la baseline monolitica da `d7394ed` (`1.2.1`), eseguito il benchmark vs `1.5.2-alpha` su `ContextBundler` (`.NET 10`) in `.ai-context/ZebraVerde/M6-benchmark-baseline-vs-ruoli.md` e applicati gli snellimenti alle 5 skill target (`C/turbo-core.md` `-35,0%`, `B/turbo-core.md` `-28,8%`, `documenter.md` `-21,7%`, `prepare-expert-system.md` `-10,8%`, `expert-system.md` `-5,1%`).
## Per chi
developer (manutentori TurboAI e sessioni LLM su canali B/AB/C).
## File e comandi toccati
- `.ai-context/ZebraVerde/M6-benchmark-baseline-vs-ruoli.md`, `.turbo-ai/skills/{B,C}/turbo-core.md`, `.turbo-ai/skills/default/{documenter,prepare-expert-system,expert-system}.md`, `.ai-context/doc-notes/ZebraVerde-6.17.md`, `.ai-context/propagated/zebra-verde-6.17.md`.
- Verifica con `python -m unittest discover -s ToolsTests/UnitTests -p "test_*.py" -v`.
## Decisioni e motivo
Rimossa la duplicazione di §6/§11 in `C/turbo-core.md` e di `Delivering generated files` in `B/turbo-core.md` preservando `§1..§11` per l'include di `AB/turbo-core.md` e tutti i marker AI Studio/test; nessuna simulazione di metriche empiriche di sessione non osservate.
## Documenti da aggiornare
`.turbo-ai/docs/TurboAI.md` (eventuale allineamento versioni skill/benchmark M6 nel task 6.18).
