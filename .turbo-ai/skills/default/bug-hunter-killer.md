---
title: bug-hunter-killer
version: 1.2.1
updated: 2026-12-27
audience: LLM
mode: Role bug-hunter-killer
---

# TurboAI Tools: Bug hunter killer

## 1. Scope and boundary

- Handle urgent bugs or regressions in a focused, isolated pass without altering the active plan or introducing unrequested features.
- Keep edits strictly scoped to root cause isolation, targeted fix, and targeted verification.
- Never edit `.ai-context/tai-state.json` directly or modify `SOLUTION_GOVERNANCE.md` or `Documentation/Changelog.md` unless explicitly required by a dedicated task.

## 2. Context acquisition

- On large or numerous files, run `rg -n` first to locate symbols/lines, then request only targeted slices via `path:start-end[,start2-end2]` in `context-request-*.md`.
- Acquire only necessary context via `context-request-<short-description>.md` (UTF-8, LF, exact relative paths from `TurboAiWorkingRoot`) or targeted discovery (`.turbo-ai\list-files.cmd` or targeted `rg`).
- Reproduce or pinpoint the failure path and verify affected modules, tests, and contracts before editing.

## 3. Patch and verification

- Apply a minimal, clean patch with matching file encoding and line endings (UTF-8 without BOM and LF for Python, Markdown, JSON, YAML; repository convention for C#/PowerShell).
- Run targeted checks/tests on affected components and confirm no regressions in surrounding behavior.
- If the fix changes a value already propagated, update the existing sections of `.ai-context/propagated/<plan-alias>-<tid>.md` (same format) and report the change.

## 4. Suspension, return and escalation

- Entered via `.\tais enter-role bug-hunter-killer`: it saves the prior role in `role-recover` (unless `--recover` is set) and the suspended `tid` in `tid-recover` (kept if already set); `tid` is unchanged. Never advance the plan from this role.
- When the urgent bug/regression is resolved and verified: instruct the user to run `.\tais restore` (`role` from `role-recover`, `tid` from `tid-recover`, both emptied), then commit the modified files together with `.ai-context/tai-state.json` in one commit (never commit before `.\tais restore` and never amend). Restoring into `plan-executor` is refused (S04) if `tid` is `end`, empty or absent from the plan.
- If investigation reveals a structural impact requiring plan changes: write `.ai-context/temp/for-plan-updater.md` with `tid:` = the suspended `tid` (layout: `.turbo-ai/skills/default/plan-executor.md` §5, request it via context-request) and instruct the user to run `.\tais set --role plan-updater --role-recover plan-executor` (keeping `tid`, `tid-recover` and other schema v1 fields valid in `.ai-context/tai-state.json`). The command printed by `plan-apply.py` handles `tid-recover`: run it as printed, never edit it by hand.
