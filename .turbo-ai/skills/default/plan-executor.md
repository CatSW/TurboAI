---
title: plan-executor
version: 1.8.0
updated: 2026-12-30
audience: LLM
mode: Role plan-executor
---

# TurboAI Tools: Plan executor

## 1. Task cycle

- Read `TID:` in `info_next_task.md` and execute the task per its contract. It is the complete contract for the current work: do not request the full plan or prior tasks to fill a gap.
- The `##### Ereditato dai task chiusi` block of `info_next_task.md` (values written by closed tasks via `PROPAGATE TO`) is binding task context: use it, do not request earlier tasks for those values.
- If a needed prior result is missing or under-specified, name the exact missing value and request only that.
- `TID` ending in `.0` (`M.0`): §6 replaces §3 and §5.

## 2. Verification and Git

Use Git only when project governance or the task requires it. Before a commit, verify expected scope, tracked and untracked files, whitespace, build/tests and cached diff where new files exist. Never treat `git diff` alone as review of untracked content.

Do not commit until verification is positive. Commit boundaries and messages follow the task rule. Never store the introducing commit hash inside tracked governance documents.

## 3. Plan and closure

Task transitions do not touch `SOLUTION_GOVERNANCE.md`.

On task completion, only after positive verification (§2):
- deliver a closing ZIP whose script runs `.turbo-ai/artifacts/tai-state.py advance` (stop on non-zero exit), then `git add` of the verified scope plus `.ai-context/tai-state.json` (plus `.ai-context/doc-notes/<Alias>-<COMPLETED_TID>.md` when `Doc impact: note`, plus the move of consumed input doc-notes into `.ai-context/doc-notes/processed/` when closing a documentation task, plus `.ai-context/propagated/<plan-alias>-<COMPLETED_TID>.md` when the task declares `PROPAGATE TO`), then prints for the user `git commit -m "<COMMIT_TAG> - <short description>"` followed by `.\tais check-commit --tid <COMPLETED_TID>`;
- task declaring `PROPAGATE TO <tid>[, <tid>...]`: before closing write `.ai-context/propagated/<plan-alias>-<tid>.md` with the real values (first line `tid: <tid>`, then `## TO <tid>[, <tid>...]` followed by `- <value written in full>` lines; one file per task, never append), put it in the closing ZIP and in `git add`; `advance` exits 2 (S09) without a non-empty section for every declared destination still open (unknown or closed ones only warn); keep reporting the values in the ESITO; `<plan-alias>` = `Alias` under `## Active Plan` of `SOLUTION_GOVERNANCE.md` in kebab-case (ZebraVerde -> zebra-verde); optional `git rm` of the plan's `<plan-alias>-*.md` only at formal plan closure;
- `COMPLETED_TID`, `NEXT_TID`, `COMMIT_TAG` are the lines printed by `advance`; the tag always uses the completed tid, the state already holds the next one;
- `advance` exit 2 (plan errors, legacy plan, tid not in plan, missing `solution-id` or alias, S09 missing propagated values): state untouched, no `git add`, no commit; follow the printed ACTION;
- `NEXT_TID: end`: `advance` already set `role=prepare-expert-system`, `role-recover=expert-system`; tell the user to start a new session after the commit (`.\tais enter-role <role>` only as override);
- state commands for the user are `.\tais <cmd>` (run from `.turbo-ai`); scripts in `.turbo-ai/temp/` call `.turbo-ai/artifacts/tai-state.py` (`Path(__file__).resolve().parent.parent / "artifacts" / "tai-state.py"`); never edit `tai-state.json`;
- ask the user to keep plan frontmatter, initiative status, active/historical assessment and startup context coherent;
- ensure newly defined or updated tasks declare known context dependencies under `##### Extra Startup Files` (core §3.2);
- preserve permanent rules and historical context.

Do not declare completion until code, verification and plan describe the same state. Final closure sets the plan to `COMPLETED`, converts active context to historical context and removes obsolete startup obligations.

## 4. Documentation and changelog

Product documentation and changelogs must remain free of AI, prompt and agentic workflow references. Agentic context belongs under `.ai-context`.

When changelog work is required, preserve all historical releases and add only the new Keep a Changelog delta. Do not overwrite unrelated project changelogs.

Doc notes: with `Doc impact: note` the closing ZIP includes `.ai-context/doc-notes/<Alias>-<tid>.md` (`<Alias>` = exact `Alias` under `## Active Plan` in `.ai-context/SOLUTION_GOVERNANCE.md`, e.g. `ZebraVerde-6.2.md`), one file per `(Alias, tid)`, never append, max 15 lines: first line `tid: <tid>`, then `## Cosa cambia`, `## Per chi` (user, developer or both), `## File e comandi toccati`, `## Decisioni e motivo`, `## Documenti da aggiornare`. Notes are the context of documentation tasks, which list exact `.ai-context/doc-notes/<Alias>-<tid>.md` paths under `##### Extra Startup Files`; after consuming them, the documentation task moves only those input notes into `.ai-context/doc-notes/processed/` (included in Git, without moving a note newly produced for the current task).

## 5. Deviation from the task

If implementation or tests expose a bug, gap or missing requirement outside the current task:
1. Check the plan first (ask the user for a targeted `rg` on it): if a task with a greater tid already covers the problem, report `already planned in <tid>` and carry on. No duplicates, no role switch.
2. Otherwise stop. If keeping the partial work in git leaves the solution valid and stable (builds, tests pass, no half-applied change), keep it ready to commit with the current tid and `partial` in the description only after the state change in step 5; otherwise leave it uncommitted (never commit before `.\tais set`).
3. Deliver `.ai-context/temp/for-plan-updater.md` in a ZIP (no script needed), exactly this layout:
```
tid: <current tid>
## Problem
## Evidence (files, output)
## Suggested plan change
## Done (what the current task already completed; `none` if unexecuted so plan-updater can edit this tid directly)
## Remaining (what is missing to close the current task, per its actions; `none` if complete)
## Commit (partial work committed: yes/no)
## Uncommitted files (`git status --short`, or `none`)
```
4. If the current task has not completed any work (`Done: none`), propose editing `<current tid>` directly in `Suggested plan change` (reserve new `X.1` tasks for when a separate new task or a completion task is needed).
5. Ask the user to run `.\tais set --role plan-updater --role-recover plan-executor` (`tid`, `tid-recover` and other fields unchanged), then commit any partial work together with `.ai-context/tai-state.json` in one commit (or commit `.ai-context/tai-state.json` if no uncommitted code remains; never amend), then start a new session. Never edit `tai-state.json` yourself.

## 6. Task M.0 (milestone definition)

No code change, no plan edit, no `advance`, no commit.
1. Verify on the real code the facts the draft takes for granted (targeted context-requests, never the whole plan). Check the decisions of earlier milestones the new one must respect and restate them in full in the tasks.
2. Write the handoff in the §5 layout: `tid: M.0`; Problem = `Definizione dei task di M<n>`; Evidence = verified facts; Suggested plan change = complete list of tasks `M.1`...`M.n` (never `M.0.1`) in plan-common format (request `.turbo-ai/skills/default/plan-common.md` via context-request), the last one aligning TDM and changelog, plus the heading change `[BOZZA ...]` to `[DETTAGLIATA]`; Done = checks made; Remaining = `none`; Commit = no; Uncommitted files = `none` or the list.
3. Deliver a ZIP with `.ai-context/temp/for-plan-updater.md` and `.turbo-ai/temp/FromLlm-<description>.py` running `.turbo-ai/artifacts/tai-state.py enter-role plan-updater --recover plan-executor` (`Path(__file__).resolve().parent.parent / "artifacts" / "tai-state.py"`) (stop on non-zero exit). Then a new session.
4. plan-updater applies the handoff; the user runs the printed `.\tais set` command (tid `M.1`), then stages and commits `[<tag>-M.0] - <description>` with the modified plan and `.ai-context/tai-state.json` in one commit (never amend), then `.\tais check-commit --tid M.0`.

## 7. Urgent bug: suspension and return

For an urgent bug or regression outside the task that needs an isolated fix and no plan change (otherwise §5):
1. Stop and propose `.\tais enter-role bug-hunter-killer`: it saves the role in `role-recover` and the current `tid` in `tid-recover` (kept if already set); `tid` is unchanged. The user runs it and starts a new session.
2. The fix runs in `bug-hunter-killer`, which never advances the plan. Return with `.\tais restore`: `role` from `role-recover`, `tid` from `tid-recover`, both emptied; into plan-executor it is refused (S04) if `tid` is `end`, empty or absent from the plan.
3. If the fix needs plan changes: write `.ai-context/temp/for-plan-updater.md` as in §5 with `tid:` = the suspended `tid` (still the state `tid`), then `.\tais set --role plan-updater --role-recover plan-executor` (`tid-recover` untouched). After plan-updater, the user runs the command printed by `plan-apply.py` as printed: it clears `tid-recover` on return to plan-executor, or moves it to the new `tid` when returning to `bug-hunter-killer`. Never edit `tid-recover` by hand.