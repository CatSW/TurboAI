---
title: plan-executor
version: 1.3.0
updated: 2026-12-12
audience: LLM
mode: Role plan-executor
---

# TurboAI Tools: Plan executor

## 1. Task cycle

- Read `TID:` in `info_next_task.md` and execute the task per its contract. It is the complete contract for the current work: do not request the full plan or prior tasks to fill a gap.
- If a needed prior result is missing or under-specified, name the exact missing value and request only that.
- `TID` ending in `.0` (`M.0`): §6 replaces §3 and §5.

## 2. Verification and Git

Use Git only when project governance or the task requires it. Before a commit, verify expected scope, tracked and untracked files, whitespace, build/tests and cached diff where new files exist. Never treat `git diff` alone as review of untracked content.

Do not commit until verification is positive. Commit boundaries and messages follow the task rule. Never store the introducing commit hash inside tracked governance documents.

## 3. Plan and closure

Task transitions do not touch `SOLUTION_GOVERNANCE.md`.

On task completion, only after positive verification (§2):
- deliver a closing ZIP whose script runs `tai-state.py advance` (stop on non-zero exit), then `git add` of the verified scope plus `.ai-context/tai-state.json` (plus `.ai-context/doc-notes/<COMPLETED_TID>.md` when `Doc impact: note`), then prints for the user `git commit -m "<COMMIT_TAG> - <short description>"` followed by `tai-state.py check-commit --tid <COMPLETED_TID>`;
- `COMPLETED_TID`, `NEXT_TID`, `COMMIT_TAG` are the lines printed by `advance`; the tag always uses the completed tid, the state already holds the next one;
- `advance` exit 2 (plan errors, legacy plan, tid not in plan, missing `solution-id` or alias): state untouched, no `git add`, no commit; follow the printed ACTION;
- `NEXT_TID: end`: propose a role change among the printed options; the user runs `tai-state.py enter-role <role>`;
- ask the user to keep plan frontmatter, initiative status, active/historical assessment and startup context coherent;
- ensure newly defined or updated tasks declare known context dependencies under `##### Extra Startup Files` (core §3.2);
- preserve permanent rules and historical context.

Do not declare completion until code, verification and plan describe the same state. Final closure sets the plan to `COMPLETED`, converts active context to historical context and removes obsolete startup obligations.

## 4. Documentation and changelog

Product documentation and changelogs must remain free of AI, prompt and agentic workflow references. Agentic context belongs under `.ai-context`.

When changelog work is required, preserve all historical releases and add only the new Keep a Changelog delta. Do not overwrite unrelated project changelogs.

Doc notes: with `Doc impact: note` the closing ZIP includes `.ai-context/doc-notes/<tid>.md`, one file per tid, never append, max 15 lines: first line `tid: <tid>`, then `## Cosa cambia`, `## Per chi` (user, developer or both), `## File e comandi toccati`, `## Decisioni e motivo`, `## Documenti da aggiornare`. Notes are the context of documentation tasks, which list them under Extra Startup Files.

## 5. Deviation from the task

If implementation or tests expose a bug, gap or missing requirement outside the current task:
1. Check the plan first (ask the user for a targeted `rg` on it): if a task with a greater tid already covers the problem, report `already planned in <tid>` and carry on. No duplicates, no role switch.
2. Otherwise stop. If committing the partial work keeps the solution valid and stable (builds, tests pass, no half-applied change), commit it with the current tid and `partial` in the description; otherwise leave it uncommitted.
3. Deliver `.ai-context/temp/for-plan-updater.md` in a ZIP (no script needed), exactly this layout:
```
tid: <current tid>
## Problem
## Evidence (files, output)
## Suggested plan change
## Done (what the current task already completed)
## Remaining (what is missing to close the current task, per its actions; `none` if complete)
## Commit (partial work committed: yes/no)
## Uncommitted files (`git status --short`, or `none`)
```
4. Ask the user to run `tai-state.py set --role plan-updater --role-recover plan-executor` (tid and other fields unchanged), then start a new session. Never edit `tai-state.json` yourself.

## 6. Task M.0 (milestone definition)

No code change, no plan edit, no `advance`, no commit.
1. Verify on the real code the facts the draft takes for granted (targeted context-requests, never the whole plan). Check the decisions of earlier milestones the new one must respect and restate them in full in the tasks.
2. Write the handoff in the §5 layout: `tid: M.0`; Problem = `Definizione dei task di M<n>`; Evidence = verified facts; Suggested plan change = complete list of tasks `M.1`...`M.n` in plan-common format, the last one aligning TDM and changelog, plus the heading change `[BOZZA ...]` to `[DETTAGLIATA]`; Done = checks made; Remaining = `none`; Commit = no; Uncommitted files = `none` or the list.
3. Deliver a ZIP with `.ai-context/temp/for-plan-updater.md` and `.turbo-ai/temp/FromLlm-<description>.py` running `tai-state.py enter-role plan-updater --recover plan-executor` (stop on non-zero exit). Then a new session.
4. plan-updater applies the handoff; the user runs the printed command (tid `M.1`) and commits `[<tag>-M.0] - <description>` with the modified plan, then `tai-state.py check-commit --tid M.0`.
