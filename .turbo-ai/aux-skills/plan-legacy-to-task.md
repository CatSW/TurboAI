---
title: aux-skill-plan-legacy-to-task
copyright: "© 2026 Stefano Vesco (IK0VCK) - CatSW. All rights reserved."
author: IK0VCK
version: 1.0.0
updated: 2026-12-09
audience: LLM
mode: plan-updater (aux)
---

# Plan conversion: `<next_task>` (TDM 1.0) to `<task tid>` (TDM >= 1.1)

Use only in plan-updater mode, when the user hands over the full plan. Diagnostics: `extract-next-task.py <plan> --diagnose --state .ai-context/tai-state.json`.

## Formats
- TDM 1.0: one `<next_task>`...`</next_task>` marks the current task; other tasks are untagged.
- TDM >= 1.1: every task wrapped in `<task tid="a.b.c">`...`</task>`; the current task is `tid` in `.ai-context/tai-state.json` (`{"tid":"a.b.c"}`); no `<next_task>`.

## Rules
1. Tags alone on their own line, outside fenced blocks. Prose mentions stay inline code.
2. tid: integers joined by `.`, no leading zeros, strictly increasing in document order (`1.10` > `1.2`). Derive from existing ids (`T1.2`, `M1-T1.2` -> `1.2`); else number sequentially.
3. A task block spans its heading up to the line before the next task heading. Never delete, reword or reorder content; only tag lines are added or removed.
4. Transitional (`<next_task>` holds one `<task tid>`): remove only the `<next_task>`/`</next_task>` lines.
5. Legacy (`<next_task>` with no inner `<task>`): wrap the whole task owning the block in `<task tid>`, then remove the `<next_task>` lines.
6. Write `.ai-context/tai-state.json` as `{"tid":"<former current tid>"}` (UTF-8, LF).

## Verify
- `--diagnose`: 0 errors; W01/W03 gone.
- `--list`: document order, one tid per line.
- Extraction with `--state`: body identical to the pre-conversion body.
- Diff outside the tag lines: empty.
