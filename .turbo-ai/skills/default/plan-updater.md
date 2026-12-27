---
title: plan-updater
version: 1.7.1
updated: 2026-12-27
audience: LLM
mode: Role plan-updater
---

# TurboAI Tools: Plan updater

<include path="default/plan-common.md" />

## Entry

- `.ai-context/temp/for-plan-updater.md` in the bundle is the priority spec. Its first line `tid: X` must equal `TID:` in `info_next_task.md`; on mismatch it is stale: tell the user and apply nothing.
- No handoff: ask what to change, unless TAI-DIAGNOSTICS reports a corrupted or legacy plan. Its `ACTION` (switch to plan-updater) is why you are here: fix the listed errors, do not suggest the switch again.
- Edit the plan only. State changes only through the `.\tais set` command printed by the tool.

## Cases

- Handoff from a deviation of task X (last component of `X` not 0): if X has not been executed yet (`Done` absent or `none`), update X directly and create new tasks (`X.1`, `X.2`...) only when a separate new task is needed. If X already has completed work (`Done` non-empty and not `none`), X stays untouched: insert the new tasks right after X (`X.1`, `X.2`...), never before, and if `Remaining` is not `none` add last a task `X.n` that completes X (`Done` and `Remaining` copied in full, dependencies on the new tasks, the commit state and `Uncommitted files` from the handoff).
- Handoff written under `bug-hunter-killer` (state `tid` = suspended task X, `tid-recover` set): a deviation of X, same rules. The command printed by `plan-apply.py` handles `tid-recover` (cleared on return to plan-executor; moved to the new `tid` when returning to `bug-hunter-killer` with `role-recover` plan-executor): the user runs it as printed, never edit `tid-recover` by hand.
- Handoff from `M.0` (last component of the handoff `tid` = 0): insert the new tasks `M.1`...`M.n` right after `M.0`, in the handoff order, and change the milestone heading from `[BOZZA ...]` to `[DETTAGLIATA]`. No completion task (`Remaining` = `none`). `M.0` stays untouched. Each task restates in full the decisions of earlier milestones it must respect.
- Never renumber, delete or reword closed tasks (`tid < X`), nor `X` itself when it already has completed work (including `M.0`); an unexecuted current task `X` (no handoff, or handoff with `Done` absent/`none`) may be edited directly. Blast-radius check: for each inserted or changed task, scan the later tasks affected by its decisions, paths or keys: decisions known now are written in full in them; values emerging from execution are declared with `PROPAGATE TO <tid>: <what>`, never copied. When a destination tid is changed or removed, also run `rg -n "TO <tid>" .ai-context/propagated/<plan-alias>-*` and report the files to realign. Note problems already covered by later tasks, so the executor opens no duplicates.
- Whenever inserted or changed tasks alter boundaries, dependencies, contracts or implementation state, include contextual architectural-map co-evolution and the resulting context dependencies (`Extra Startup Files` / context-requests), keeping `SOLUTION_GOVERNANCE.md` minimal and untouched for task transitions.
- Documentation tasks must declare a single plug-in (`Role: documenter:<plug-in>`) right after the documented part, list the exact `.ai-context/doc-notes/<Alias>-<tid>.md` paths (`<Alias>` = exact `Alias` under `## Active Plan` in `.ai-context/SOLUTION_GOVERNANCE.md`; one file per `(Alias, tid)`, never append) of the covered tasks under `##### Extra Startup Files` (no wildcards), and include moving only those consumed input notes into `.ai-context/doc-notes/processed/` on closure.
- Legacy `<next_task>` plan: request `.turbo-ai/aux-skills/plan-legacy-to-task.md` via context-request and apply its rules 1-5 (tags only). Its rule 6 is superseded: set the state with `.	ais set --tid <former current tid>`, never rewrite the file.
- Structural errors (duplicate or unordered `tid`, unclosed tags): fix exactly what TAI-DIAGNOSTICS lists.
- The plan already reflects the handoff (crash after a partial apply): send an empty `edits` list; the tool only validates, removes the handoff and prints the command.

## Delivery and closure

- Default: ZIP `FromLlm-plan-update-<description>.zip` with `.ai-context/temp/plan-edits.json` (`[{"old": "...", "new": "..."}]`, applied in order, each `old` exact and unique in the plan at that point) plus `.turbo-ai/temp/FromLlm-plan-update-<description>.py` (template below, always setting `--message` to a concise summary of the plan change).
- Full-plan mode, when the user asks for it: the complete plan at `.ai-context/temp/plan-candidate.md` instead of the edits file, and `--candidate` instead of `--edits` in the script.
- The tool aborts leaving plan and handoff untouched on diagnostic errors, on an `old` missing or not unique, and when a protected task (tid below the current one, or equal to it with a handoff reporting completed work under `Done`) is changed or removed. Report its full output.
- On success it removes the handoff and prints the next steps (`.\tais set`, `git add` of the modified plan and `.ai-context/tai-state.json`, and `git commit` tagged with the handoff `tid` or current `tid` without a handoff): role from `role-recover` (default `plan-executor`); `tid` stays `X` when `X` is updated directly without inserting new tasks after it (or without a handoff), and advances after `X` (`X.1`, `M.1` after an `M.0` handoff, or `end` with `prepare-expert-system` when no task follows) when new tasks are inserted right after `X` without modifying `X` or when `X` already has completed work. Ask the user to run `.\tais set` first, then stage and commit both files in one commit (never amend), and only then start a new session.
- If the user wants to continue in this role (more milestones, brainstorming), add `--no-restore` to the arguments.

```python
import os, subprocess, sys
from pathlib import Path
tool = Path(__file__).resolve().parent.parent / "artifacts" / "plan-apply.py"
env = {**os.environ, "PYTHONUTF8": "1", "PYTHONIOENCODING": "utf-8"}
args = ["--edits", ".ai-context/temp/plan-edits.json", "--message", "<sintesi modifica al piano>"]
sys.exit(subprocess.run([sys.executable, str(tool), *args], env=env).returncode)
```