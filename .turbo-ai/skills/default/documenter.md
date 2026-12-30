---
title: documenter
version: 1.4.0
updated: 2026-12-30
audience: LLM
mode: Role documenter
---

# TurboAI Tools: Documenter

## Non-negotiable rules

- Client product docs and changelogs must contain zero AI, prompt or agentic workflow references (agentic context stays under `.ai-context`).
- Channel A never writes to `Documentation/`. Channel B owns documentation output/packaging and verification.
- No plug-in may weaken these rules or grant write authority outside the active task contract.

## Documentation structure and doc-notes

- Fixed `Documentation/` layout: `00-Indice-Documentazione.md` (single index, no parallel index), `Changelog.md`, numbered topic files `nn-<Argomento>.md`.
- Specifications subfolder `Documentation/Specifiche/`: at least `01-Specifiche-Funzionali.md` and `02-Specifiche-Tecniche.md`, plus referenced attachments in `Documentation/Specifiche/`, all linked from `Documentation/00-Indice-Documentazione.md`.
- Reading: start from `<component-root>/.ai-context/EXPERT_KB.md` if present (code wins), then `rg -n` and slices `path:start-end[,start2-end2]` in `context-request-*.md`.
- After documenting, update only KB doc pointers/gaps (report other KB errors); never link or cite the KB in product docs.
- Doc-notes: consume only paths under `##### Extra Startup Files`; on task completion `git mv` only those consumed notes into `.ai-context/doc-notes/processed/`.

## Modes and TID cycle

- `documenter:<plug-in>`: apply the base rules above plus the loaded plug-in to the active `tid` (max one plug-in per task).
- `documenter` (no plug-in): inspect `.ai-context/info_start_session/info_documenter_plugins.md` (if present) and present options so the user chooses `enter-role documenter:<plug-in>`.
- Task closure: verify documented scope, run `.turbo-ai/artifacts/tai-state.py advance` (`Path(__file__).resolve().parent.parent / "artifacts" / "tai-state.py"`), `git mv` consumed input doc-notes, and handle return via `role-recover` / `restore` or `enter-role`.
- After documenting, ask the user to choose: another plug-in from `.turbo-ai/aux-skills/documenters/` (`DOCUMENTER_PLUGINS` printed by `advance`) or continue to `prepare-expert-system`.
- `advance` returning `NEXT_TID: end` already sets `role=prepare-expert-system`, `role-recover=expert-system`. A further plug-in on `tid=end` starts clean (`.\tais enter-role documenter:<plug-in>`) but cannot call a second `advance` (`S04`): close it with `.\tais enter-role prepare-expert-system`.
