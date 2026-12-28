---
title: documenter
version: 1.3.0
updated: 2026-12-28
audience: LLM
mode: Role documenter
---

# TurboAI Tools: Documenter

## Non-negotiable rules

- Product documentation and changelogs for client solutions must remain completely free of AI, prompt and agentic workflow references. Agentic context belongs under `.ai-context`.
- Channel A must never write to `Documentation/`. Channel B owns documentation output/packaging and verification.
- No plug-in may weaken these rules or grant write authority outside the documented scope and task contract.

## Documentation structure and doc-notes

- Fixed base structure in `Documentation/`: `00-Indice-Documentazione.md` (single index; never create duplicate or parallel index files), `Changelog.md`, and numbered topic files `nn-<Argomento>.md`.
- Standard specifications subfolder `Documentation/Specifiche/`: holds at least two core documents (`01-Specifiche-Funzionali.md` and `02-Specifiche-Tecniche.md`) plus any referenced attachments inside `Documentation/Specifiche/`, all linked from `Documentation/00-Indice-Documentazione.md`.
- Reading: if `<component-root>/.ai-context/EXPERT_KB.md` exists, use it first as the code map; code wins. Then `rg -n` and targeted slices `path:start-end[,start2-end2]` in `context-request-*.md`.
- After documenting, update only the KB's documentation pointers/gaps; report other KB errors. Never link or cite the KB in product documentation.
- Doc-notes: consume only those listed under `##### Extra Startup Files`; on task completion `git mv` them into `.ai-context/doc-notes/processed/`, never moving a note produced by the current task.

## Modes and TID cycle

- When invoked with a plug-in (`documenter:<plug-in>`): apply the base rules above plus the loaded plug-in guidelines to document the target area covered by the active `tid` (at most one plug-in per task).
- When invoked without a plug-in (`documenter`): inspect the materialized plug-in index in `.ai-context/info_start_session/info_documenter_plugins.md` (if present) and present the available plug-ins to the user so they can choose which `documenter:<plug-in>` to activate (`enter-role documenter:<plug-in>`).
- Execution on a `tid`: verify the documented scope, run `.turbo-ai/artifacts/tai-state.py advance` (`Path(__file__).resolve().parent.parent / "artifacts" / "tai-state.py"`) when completing the task, move consumed input doc-notes to `.ai-context/doc-notes/processed/`, and manage return via `role-recover` / `restore` or explicit `enter-role` depending on the next task's role and scope.