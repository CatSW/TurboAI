---
title: plan-common
copyright: "© 2026 Stefano Vesco (IK0VCK) - CatSW. All rights reserved."
author: IK0VCK
version: 1.6.0
updated: 2026-12-27
audience: LLM
mode: Shared module (included by plan-definer and plan-updater)
---

## Plan format

- Milestone: `## M<n> — <Title>`; a draft milestone has `[BOZZA ...]` in its heading, a detailed one `[DETTAGLIATA]`. Task: heading `### <Short title>` on its own line, then `<task tid="a.b.c">` ... `</task>`. Each tag alone on its line, outside fenced blocks (else E01/E10). The heading sits outside the tags and the extractor drops it, so the task body repeats the title.
- `tid`: integers joined by `.`, no leading zeros, strictly increasing in document order (`1.10` > `1.2`; `3.0` < `3.1` < `3.1.1` < `3.2`). No `<next_task>`: the current task is `tid` in `tai-state.json`.

## Numbering

- Tasks of milestone M are `M.1`, `M.2`...: the second level is the sequence inside the milestone.
- Third level only for insertions between existing tasks: `3.1.1`, `3.1.2`.
- `M.0` is the milestone definition task (section below). The tasks it defines are `M.1`...`M.n`, never `M.0.1`.
- Handoff from a deviation of task X (executor §5): if `X` has not been executed (`Done` absent or `none`), `X` may be updated directly and `X.1`, `X.2`... are created only when a separate new task is needed; if `X` already has completed work, `X` stays untouched and inserted tasks are `X.1`, `X.2`...
- Discriminant: last component of the `tid:` on the handoff's first line; `0` = milestone definition, anything else = deviation.

## Task anatomy

Body fields, in order:
- Title; Objective (verifiable).
- Risk `R1`-`R4` · Dependencies (explicit, acyclic) · `Doc impact: none|note` (mandatory). `note`: the closing ZIP carries `.ai-context/doc-notes/<Alias>-<tid>.md` (executor §3; layout in Doc notes).
- `Role: documenter:<plugin>` only in documentation tasks: one plug-in per task. Such a task lists under `##### Extra Startup Files` the explicit `.ai-context/doc-notes/<Alias>-<tid>.md` paths of the tids it covers (no wildcards) and moves only those consumed input notes to `.ai-context/doc-notes/processed/` on closure.
- Target Paths / Actions: exact paths relative to TurboAiWorkingRoot, concrete create/modify/test actions. Never invent paths: if the layout is unknown, plan a discovery step (`list-files.cmd` -> `ls.txt` -> context-request).
- Acceptance criteria: objective closing conditions, plus `PROPAGATE TO <tid>[, <tid>...]: <what to carry>` where a later task depends on a value produced by execution (tid: integers joined by `.`; several declarations per line allowed).
- Out of scope; Rollback (when relevant); Delivery only if it deviates from core §6.
- `##### Extra Startup Files`: core §3.2: exact paths relative to `TurboAiWorkingRoot`, no wildcards, nothing under `old.catsw-utility/`, never automatic startup files (`SOLUTION_GOVERNANCE.md`, `.ai-context/info_start_session/info_*`, the active role skill).

## Architectural map co-evolution

- When a task changes boundaries, dependencies, contracts or implementation state, include contextual co-evolution of the architectural map and its context dependencies (`Extra Startup Files` / context-requests) in its actions/acceptance criteria where applicable.
- Keep `SOLUTION_GOVERNANCE.md` minimal and do not alter it for task transitions.

## Task M.0

- One `M.0` for every milestone delivered as draft, placed first in it. None for M1 or for milestones already detailed.
- Body: the complete draft word for word (the executor sees only its own task), plus the usual fields. Objective: produce the handoff that defines `M.1`...`M.n`. `M.0` changes no code and no plan. R1, `Doc impact: none`.
- Flow: executor §6, then plan-updater case "handoff from `M.0`".
- The last task of every milestone aligns TDM and changelog.

## Doc notes

- `Doc impact: note` → `.ai-context/doc-notes/<Alias>-<tid>.md` (`<Alias>` = exact `Alias` under `## Active Plan` in `.ai-context/SOLUTION_GOVERNANCE.md`, e.g. `ZebraVerde-6.2.md`): one file per `(Alias, tid)`, never append, max 15 lines.
- Layout: first line `tid: <tid>`, then `## Cosa cambia`, `## Per chi` (user, developer or both), `## File e comandi toccati`, `## Decisioni e motivo`, `## Documenti da aggiornare`.
- Documentation tasks list the exact `.ai-context/doc-notes/<Alias>-<tid>.md` paths under `##### Extra Startup Files` and, on closure, move only the consumed input notes into `.ai-context/doc-notes/processed/` (included in Git, without moving a note produced for the current task).

## State and commands

- User-facing commands are `.\tais <cmd>`, run from `.turbo-ai` (`show`, `validate`, `set`, `advance`, `enter-role`, `restore`, `tag`, `check-commit`). Delivery scripts in `.turbo-ai/temp/` call `.turbo-ai/artifacts/tai-state.py` (`Path(__file__).resolve().parent.parent / "artifacts" / "tai-state.py"`). Never write `tai-state.json`: propose the command, the user runs it.
- `bug-hunter-killer` suspension: `.\tais enter-role bug-hunter-killer` saves the role in `role-recover` and the current `tid` in `tid-recover` (kept if already set; `tid` unchanged). `.\tais restore` sets `role` from `role-recover` and `tid` from `tid-recover`, emptying both; entering plan-executor with `tid` `end`, empty or absent from the plan is refused (S04).
- `advance` refuses (S09, state untouched) a task declaring `PROPAGATE TO` without `.ai-context/propagated/<plan-alias>-<tid>.md` holding a non-empty `## TO <dest>` section for every open declared destination; unknown or closed destinations only warn. `<plan-alias>` = `Alias` under `## Active Plan` of `SOLUTION_GOVERNANCE.md` in kebab-case (ZebraVerde -> zebra-verde).
- `tid-recover` changes only through `.turbo-ai/artifacts/tai-state.py` commands, never by hand: the command printed by `plan-apply.py` clears it on return to plan-executor, or moves it to the new `tid` when returning to `bug-hunter-killer`.

## Granularity

- Closed-book: a task runs in a clean session from `info_next_task.md`, governance and its attached files alone.
- Sized for one free-tier session, so the user can rotate models between tasks.
- Dense text, no introductory chapters.
- Decisions known when the plan is written are written in full in every task that uses them. Values produced by execution are declared with `PROPAGATE TO` and never copied into later tasks: the executor writes them to `.ai-context/propagated/<plan-alias>-<tid>.md`; the start context lists them under `##### Ereditato dai task chiusi` for the destination and its sub-tasks (no implicit leakage).
- Plans keep documentation and changelog current per governance.

## Validation

A plan or edit is delivered only if the candidate passes the structural diagnostics of `extract-next-task.py` (0 errors) and `--list` shows the expected `tid` order. `plan-apply.py` runs them, aborts on errors leaving the plan untouched, and prints the result: report its full output. Manual check: `.turbo-ai/artifacts/extract-next-task.py <plan> --diagnose --state .ai-context/tai-state.json`.
