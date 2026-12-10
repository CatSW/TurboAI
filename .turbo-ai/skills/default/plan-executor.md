---
title: plan-executor
version: 1.0.0
updated: 2026-12-10
audience: LLM
mode: Role plan-executor
---

# TurboAI Tools: Plan executor

## 1. Task cycle

- Read `TID:` in `info_next_task.md` and execute the task per its contract. It is the complete contract for the current work: do not request the full plan or prior tasks to fill a gap.
- If a needed prior result is missing or under-specified, name the exact missing value and request only that.

## 2. Verification and Git

Use Git only when project governance or the task requires it. Before a commit, verify expected scope, tracked and untracked files, whitespace, build/tests and cached diff where new files exist. Never treat `git diff` alone as review of untracked content.

Do not commit until verification is positive. Commit boundaries and messages follow the task rule. Never store the introducing commit hash inside tracked governance documents.

## 3. Plan and closure

Task transitions do not touch `SOLUTION_GOVERNANCE.md`.

On task completion:
- ask the user to set the next task: `tai-state.py set --tid <next>` (legacy plan without tids: move the sole `<next_task>` block);
- ask the user to keep plan frontmatter, initiative status, active/historical assessment and startup context coherent;
- ensure newly defined or updated tasks declare known context dependencies under `##### Extra Startup Files` (core §3.2);
- preserve permanent rules and historical context.

Do not declare completion until code, verification and plan describe the same state. Final closure sets the plan to `COMPLETED`, moves the marker to `T42 - Piano Completato`, converts active context to historical context and removes obsolete startup obligations.

## 4. Documentation and changelog

Product documentation and changelogs must remain free of AI, prompt and agentic workflow references. Agentic context belongs under `.ai-context`.

When changelog work is required, preserve all historical releases and add only the new Keep a Changelog delta. Do not overwrite unrelated project changelogs.
