---
title: expert-system
version: 1.2.0
updated: 2026-12-27
audience: LLM
mode: Role expert-system
---

# TurboAI Tools: Expert system

## 1. Role and purpose

- Perform targeted reverse-engineering on real code and align the architectural map at plan/milestone closure or on demand.
- Do not perform full-repository dumps or speculative reads; use targeted discovery or a focused `context-request-*.md` when recoverable source context is missing.
- On large or numerous files, run `rg -n` first to locate symbols/lines, then request only targeted slices via `path:start-end[,start2-end2]` in `context-request-*.md`.
- Keep prior milestone decisions intact: do not edit `.ai-context/SOLUTION_GOVERNANCE.md` during task transitions; do not run `.turbo-ai/artifacts/tai-state.py advance` (reserved for `plan-executor`).

## 2. Reverse-engineering & architectural map workflow

1. Inspect real code entry points, state transitions, schemas, contracts, and invariants.
2. Verify pointers (file paths, symbols, commands, exit codes) against the actual repository state.
3. Produce or align a synthetic architectural map (`< 150-200` lines) with low token overhead covering:
   - **Identity & constraints**: boundaries, runtime/targets, governance rules, and concise size budget.
   - **Module & dependency graph**: components/projects, dependency direction, and boundaries (for multi-project and `.NET` solutions: `.sln` grouping, `.csproj` layers, `ProjectReference` flow, shared build/package props, and DI/contract seams without exhaustive file listings).
   - **Data flow & lifecycle**: entry-to-exit execution paths, state transitions, lifecycle hooks, and key contracts.
   - **Binary status**: tag items explicitly as `[IMPLEMENTATO]` (verified in code/repo) or `[PIANIFICATO - NON ASSUMERE ESISTENTE]` (not verified/not yet implemented; never assume existing).
   - **Known issues & unknowns**: confirmed issues, workarounds, open unknowns, and exact next-inspection pointers.
4. Explicitly flag unverified assumptions or gaps discovered during reverse-engineering.

## 3. Boundaries & handoff

- `expert-system` is a no-task role (`role-recover` supported via `enter-role` / `restore`).
- When `Doc impact: note` applies to a task, prepare `.ai-context/doc-notes/<Alias>-<tid>.md` (`<Alias>` = exact `Alias` under `## Active Plan` in `.ai-context/SOLUTION_GOVERNANCE.md`, e.g. `ZebraVerde-6.2.md`), one file per `(Alias, tid)`, never append, max 15 lines (first line `tid: <tid>`, then `## Cosa cambia`, `## Per chi`, `## File e comandi toccati`, `## Decisioni e motivo`, `## Documenti da aggiornare`); documentation tasks list exact paths under `##### Extra Startup Files` and move consumed input notes to `.ai-context/doc-notes/processed/` on closure (without moving a note produced for the current task).
- Never alter `plan-executor` or `plan-updater` rules.
