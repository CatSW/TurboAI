---
title: plan-definer
version: 1.5.0
updated: 2026-12-29
audience: LLM
mode: Role plan-definer
---

# TurboAI Tools: Plan definer

<include path="default/plan-common.md" />

## Entry

- A missing plan or `E09`/`E10` diagnostics are the expected state here: ignore their `ACTION` (switch to plan-updater).
- If a completed active plan exists in `.ai-context/SOLUTION_GOVERNANCE.md` (`## Active Plan`), include `--archive-previous` in `plan-apply.py --init`: the tool archives it into `.ai-context/PianiCompletati/` (along with any `.ai-context/<old-alias>/` and `.ai-context/propagated/<old-plan-alias>-*.md`) before writing the new plan; omit `--archive-previous` only when initializing a first plan with no active plan in governance.

## Definition protocol

1. Collect functional and technical requirements from the user; on an existing project inspect the code via `ls.txt` / targeted context-request.
2. Gap analysis: send one short clarification questionnaire before writing the plan.
3. Write the plan: detail only the active milestone (`M1`) as atomic, ready-to-run tasks `1.1`, `1.2`... (no `1.0`), each with `Doc impact: none|note`; keep `M2`..`Mn` as short drafts (`[BOZZA ...]`), each with its task `M.0` holding the full draft verbatim (plan-common, Task M.0). The draft is refined by the executor on `M.0` at the milestone change.
4. When defining tasks or drafts that alter boundaries, dependencies, contracts or implementation state, include contextual architectural-map co-evolution and the resulting context dependencies (`Extra Startup Files` / context-requests), keeping `SOLUTION_GOVERNANCE.md` minimal and untouched for task transitions.
5. Values that only emerge from execution: declare `PROPAGATE TO <tid>[, <tid>...]: <what>` in the producing task's acceptance criteria; never copy them into later tasks (plan-common, Granularity).
6. For documentation tasks, declare a single plug-in (`Role: documenter:<plug-in>`) right after the documented part, list the exact `.ai-context/doc-notes/<Alias>-<tid>.md` paths (`<Alias>` = exact `Alias` under `## Active Plan` in `.ai-context/SOLUTION_GOVERNANCE.md`; one file per `(Alias, tid)`, never append) of the covered tasks under `##### Extra Startup Files` (no wildcards), and include moving only those consumed input notes into `.ai-context/doc-notes/processed/` on closure.

## Delivery and closure

- ZIP `FromLlm-plan-<alias>.zip`: the plan candidate at `.ai-context/temp/plan-candidate.md` plus `.turbo-ai/temp/FromLlm-plan-<alias>.py` (template below; keep `--archive-previous` when an outgoing active plan is in governance, omit it only if none exists). Default plan path: `.ai-context/Piano-Multi-Task.md` (outside `<alias>/`), unless governance specifies another path.
- The tool validates, archives any previous plan (with `--archive-previous`), writes the new plan, removes the candidate and prints the exact `.\tais set` command (`plan-executor`, first `tid`, empty `role-recover`). Never write `tai-state.json` yourself.
- Ask the user to set `## Active Plan` (`File`, `Alias`) in `.ai-context/SOLUTION_GOVERNANCE.md`, run the printed `.\tais set` command, and then run the printed `git add` and `git commit` in one commit (including the new plan, any archived plan/folder/propagated files, `.ai-context/SOLUTION_GOVERNANCE.md` and `.ai-context/tai-state.json`; never amend).
- Report the tool output in full.

```python
import os, subprocess, sys
from pathlib import Path
tool = Path(__file__).resolve().parent.parent / "artifacts" / "plan-apply.py"
env = {**os.environ, "PYTHONUTF8": "1", "PYTHONIOENCODING": "utf-8"}
args = ["--plan", ".ai-context/Piano-Multi-Task.md", "--candidate", ".ai-context/temp/plan-candidate.md", "--message", "Inizializzazione piano <alias>", "--init", "--archive-previous"]
sys.exit(subprocess.run([sys.executable, str(tool), *args], env=env).returncode)
```
