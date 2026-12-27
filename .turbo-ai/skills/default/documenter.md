---
title: documenter
version: 1.1.0
updated: 2026-12-27
audience: LLM
mode: Role documenter
---

# TurboAI Tools: Documenter

## Non-negotiable rules

- Product documentation and changelogs for client solutions must remain completely free of AI, prompt and agentic workflow references. Agentic context belongs under `.ai-context`.
- Channel A must never write to `Documentation/`. Channel B owns documentation output/packaging and verification.
- No plug-in may weaken these rules or grant write authority outside the documented scope and task contract.

## Documentation structure and doc-notes

- On large or numerous files, run `rg -n` first to locate symbols/lines, then request only targeted slices via `path:start-end[,start2-end2]` in `context-request-*.md`.
- Fixed base structure in `Documentation/`: `00-Indice-Documentazione.md` (single index; never create duplicate or parallel index files), `Changelog.md`, and `n` numbered topic files `nn-<Argomento>.md`.
- Doc-notes follow `.ai-context/doc-notes/<Alias>-<tid>.md` (`<Alias>` = exact `Alias` value under `## Active Plan` in `.ai-context/SOLUTION_GOVERNANCE.md`, e.g. `ZebraVerde-5.5.md`); one file per `(Alias, tid)`, never append, max 15 lines (`tid: <tid>`, `## Cosa cambia`, `## Per chi`, `## File e comandi toccati`, `## Decisioni e motivo`, `## Documenti da aggiornare`).
- Post-use lifecycle: at the end of the documentation task that consumes them, `documenter` moves only the `.ai-context/doc-notes/<Alias>-<tid>.md` files read as input (listed under `##### Extra Startup Files`) into `.ai-context/doc-notes/processed/` and includes the move in Git (`git mv` / `git add`), without moving any doc-note newly produced for the current task.

## Modes and TID cycle

- When invoked with a plug-in (`documenter:<plug-in>`): apply the base rules above plus the loaded plug-in guidelines to document the target area covered by the active `tid`.
- When invoked without a plug-in (`documenter`): inspect the materialized plug-in index in `.ai-context/info_start_session/info_documenter_plugins.md` (if present) and present the available plug-ins to the user so they can choose which `documenter:<plug-in>` to activate (`enter-role documenter:<plug-in>`).
- Execution on a `tid`: verify the documented scope, run `.turbo-ai/artifacts/tai-state.py advance` (`Path(__file__).resolve().parent.parent / "artifacts" / "tai-state.py"`) when completing the task, move consumed input doc-notes to `.ai-context/doc-notes/processed/`, and manage return via `role-recover` / `restore` or explicit `enter-role` depending on the next task's role and scope.
