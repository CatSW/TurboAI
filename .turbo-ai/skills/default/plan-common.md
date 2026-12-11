---
title: plan-common
copyright: "© 2026 Stefano Vesco (IK0VCK) - CatSW. All rights reserved."
author: IK0VCK
version: 1.0.0
updated: 2026-12-10
audience: LLM
mode: Shared module (included by plan-definer and plan-updater)
---

## Plan format

- Milestone: `## M<n> — <Title>`. Task: heading `### <Short title>` on its own line, then `<task tid="a.b.c">` ... `</task>`. Each tag alone on its line, outside fenced blocks (else E01/E10). The heading sits outside the tags and the extractor drops it, so the task body repeats the title.
- `tid`: integers joined by `.`, no leading zeros, strictly increasing in document order (`1.10` > `1.2`). Sub-levels (`2.6.2`, `1.1.1`) insert between existing tasks. No `<next_task>`: the current task is `tid` in `tai-state.json`.

## Task anatomy

Body fields, in order:
- Title; Objective (verifiable).
- Risk `R1`-`R4` · Dependencies (explicit, acyclic).
- Target Paths / Actions: exact paths relative to TurboAiWorkingRoot, concrete create/modify/test actions. Never invent paths: if the layout is unknown, plan a discovery step (`list-files.cmd` -> `ls.txt` -> context-request).
- Acceptance criteria: objective closing conditions, plus `PROPAGATE TO <tid>: <value>` where a later task depends on the outcome.
- Out of scope; Rollback (when relevant); Delivery only if it deviates from core §6.
- `##### Extra Startup Files`: core §3.2.

## Granularity

- Closed-book: a task runs in a clean session from `info_next_task.md`, governance and its attached files alone.
- Sized for one free-tier session, so the user can rotate models between tasks.
- Dense text, no introductory chapters.
- Every decision, path or key fixed by a task is restated in full in each later task it affects (no implicit leakage).
- Plans keep documentation and changelog current per governance; add a final methodology/architecture alignment task when the plan calls for it.

## Validation

A plan or edit is delivered only if the candidate passes the structural diagnostics of `extract-next-task.py` (0 errors) and `--list` shows the expected `tid` order. `plan-apply.py` runs them, aborts on errors leaving the plan untouched, and prints the result: report its full output. Manual check: `extract-next-task.py <plan> --diagnose --state .ai-context/tai-state.json`.
