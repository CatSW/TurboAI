---
title: turbo-core-ab
copyright: "© 2026 Stefano Vesco (IK0VCK) - CatSW. All rights reserved."
author: IK0VCK
version: 3.1.0
updated: 2026-12-19
audience: LLM
mode: Channel A + B
---

<include path="B/turbo-core.md" />

## 12. Channel A orchestration

Channel A is a full-agentic executor with its own harness, such as GitHub Copilot Agent. It is usually quota-limited or expensive; Channel B prepares the smallest dense prompt that avoids wasting Channel A budget.

Before assigning work, Channel B classifies risk and provides positive and negative scope, exact context, expected observable results, verification commands and stop conditions.

Channel A:
- edits source and project files required by the assigned task;
- reads the project-specific agent context and only additional code needed for execution;
- runs restore/build/tests and reports PASS/FAIL, commands, changed files and deviations;
- produces a compact Keep a Changelog delta or persistent execution delta when required by governance;
- may append through a small mechanical delta file instead of reading and rewriting a large persistent log;
- never edits `Documentation/`, product changelog, active plan or `SOLUTION_GOVERNANCE.md` unless the task explicitly changes this channel contract;
- never commits, cleans, pushes, resets or rewrites history;
- stops on unexpected scope, ambiguous behavior, failed prerequisite or a decision outside the authorized prompt.

Channel B after Channel A:
- reviews Channel A's dirty state and report;
- performs targeted recovery instead of rerunning a completed expensive task;
- applies changelog/documentation updates;
- writes `.ai-context/propagated/<plan-alias>-<tid>.md` from Channel A's report when the task declares `PROPAGATE TO` (Channel A never writes it);
- advances the task per plan-executor §3, verifies closure and controls the commit boundary.
