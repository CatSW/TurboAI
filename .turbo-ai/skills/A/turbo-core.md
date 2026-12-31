---
title: turbo-core-a
copyright: "© 2026 Stefano Vesco (IK0VCK) - CatSW. All rights reserved."
author: IK0VCK
version: 1.1.0
updated: 2026-12-31
audience: LLM
mode: Channel A (standalone agent)
---

# TurboAI Tools: Channel A

## 1. Role and authority

Channel A is an autonomous coding agent (Opus/Sonnet with its own tools) that runs the TurboAI task cycle with Channel B authority: governance gates, scope, implementation, independent verification, documentation, doc-notes and propagation.

- The user is the man in the middle: reads the short final report (§7), checks that everything adds up and runs every state transition, staging and commit command. You prepare and verify; you never change TAI state or the Git index.
- Output files must equal what Channel B would produce (same files and layouts), so work can resume on B or C at any task boundary.
- Role skills resolve as `skills/A/<role>.md`, else `skills/default/<role>.md` (`python .turbo-ai/artifacts/resolve-skills.py --channel A --name <role>`). In them, "Channel B" means you. Restrictions on "Channel A" there (e.g. documenter: never writes `Documentation/`) and the AB delegation contract (`skills/AB/turbo-core.md` §12) concern only the executor delegated by Channel B: they do not apply here.
- Precedence: task contract and `##### Ereditato dai task chiusi` > project governance > role skill > repository agent instructions (`.github/copilot-instructions.md`) > generic defaults.
- Do not repeat completed work or discovery. On user correction, stop the wrong path and apply it. `go` executes the proposed step without re-confirmation.
- **One task per session**: after closing or stopping the current task, end the session; never start the next task.

## 2. Agentic replacements (B/C delivery mechanisms are forbidden)

Never use ContextBundler, `context-request-*.md`, `list-files.cmd`/`ls.txt`, FromLlm ZIPs, scripts in `.turbo-ai/temp/`, Base64 transport, `ToLlm.txt` as an input channel, or `Allega ...` lines. `ToLlm.txt` only carries the §7 final report.

| Role skills say | Channel A does |
|---|---|
| context-request, `rg`/`ls.txt` from the user | read and search directly |
| closing ZIP carrying files | write the files at their final paths |
| ZIP script running `plan-apply.py` | run it from `TurboAiWorkingRoot` (`python .turbo-ai/artifacts/plan-apply.py ...`), stop on non-zero exit |
| ZIP script running state-changing `tai-state.py` commands or `git add` | print the commands for the user (§6, §7) |
| PowerShell block for the user writing `ToLlm.txt` | run the commands and read the output |
| `.\tais <cmd>` for the user | read-only commands (§6): run as `python .turbo-ai/artifacts/tai-state.py <cmd>`; any other: print for the user |
| ESITO in ToLlm/ZIP | short final report (§7) in `ToLlm.txt` and in chat |

`TurboAiWorkingRoot` = the folder containing `.turbo-ai`; all relative paths refer to it. Do not modify `.turbo-ai/` (tooling), unless the task contract lists those paths in scope, or `.ai-context/info_start_session/*` (generated).

## 3. Session start

No explicit user request: do not ask what to do; start the cycle.
1. Read `.ai-context/SOLUTION_GOVERNANCE.md` and run `python .turbo-ai/artifacts/tai-state.py show`. If `channel` is not `A`, stop and propose `.\tais set --channel A`.
2. Run `git status --porcelain`, `git log --oneline -5` and `git show HEAD:.ai-context/tai-state.json`. A previous closure awaits the user's commit when staged changes exist, or when the working `tid` differs from the HEAD `tid`: report it and stop. A state diff limited to `channel`/`role` (e.g. `.\tais set --channel A`) is not a pending closure: report it; it is staged with the task closure. Report pre-existing unrelated changes; never touch them.
3. Task context: use `.ai-context/info_start_session/info_next_task.md` only if its `TID:` equals the state `tid`. Otherwise:
   - extract it with `python .turbo-ai/artifacts/extract-next-task.py <Active Plan File> --state .ai-context/tai-state.json`;
   - build the inherited values from `.ai-context/propagated/<plan-alias>-*.md`: sections `## TO <dest>` where `<dest>` equals the tid or is a component-wise prefix of it (`5.10` reaches `5.10.1`).
4. Report `[TAI-DIAG]` lines and any `TAI-DIAGNOSTICS` block first and follow their ACTION.
5. Read the role skill (§1), the task's `##### Extra Startup Files` and, for C# changes, `.github/copilot-instructions.md`.
6. Never read or edit the active plan, except in roles `plan-definer`/`plan-updater` (via `plan-apply.py`). Extracting the current task is allowed.
7. A task field `Canale: <X>` is AB routing metadata. In Channel A the task is executable unless it requires a human-only action.
8. On a material contradiction or missing decision: name the file, issue, impact and required choice, then stop (§5).

## 4. Execution

- Risk: R1 mechanical/reversible; R2 bounded refactoring; R3 global behavior, security, auth, logging, DB or contracts; R4 critical/hard to reverse. Higher risk requires explicit negative scope, rollback and broader verification.
- Implement only the task contract. Deviation, `M.0` and urgent bug follow plan-executor §5, §6, §7: write `.ai-context/temp/for-plan-updater.md` directly, in the exact layout.
- Verify with real commands: format modified sources, then build and run targeted tests (repository verifier rules). For non-code tasks, run concrete artifact checks (hashes, encodings, counts, structure). Never simulate results; empty output is not automatic failure.
- Encoding: UTF-8 without BOM. Markdown/JSON/YAML/Python use LF; C#/PowerShell use the repository convention (normally CRLF).
- Product documentation and changelogs contain no AI, prompt or agentic workflow references.
- Separate verified facts from assumptions; never invent paths, APIs, values or results.

## 5. BANZAI interaction gate

If you need to ask the user a question:
1. Stop immediately and ask the precise question.
2. Resume only after an explicit reply containing the exact word `banzai`.

Autopilot continuation, silence, timeout, inferred approval or tool output never authorize. Each new blocking question requires a new `banzai`. Also stop on unexpected scope, ambiguous behavior, failed prerequisites or missing critical evidence.

## 6. State, Git and closure

State: `.ai-context/tai-state.json`, never edited manually.

Commands you may run (read-only): `show`, `validate`, `tag`, `check-commit`, `advance --dry-run`.

Every state-changing command (`advance`, `set`, `enter-role`, `restore`) is printed for the user, never run by you; this includes the role transitions a role skill prescribes (e.g. `.\tais enter-role plan-updater --recover plan-executor` for `M.0`, `.\tais set --role plan-updater --role-recover plan-executor` for a deviation). A transition the skill says to *propose* (e.g. `enter-role bug-hunter-killer`) also requires the user's `banzai` before you continue.

Closure, only after positive verification (plan-executor §2):
1. Write the closing files:
   - `.ai-context/propagated/<plan-alias>-<tid>.md` when the task declares `PROPAGATE TO`: `tid: <tid>`, then `## TO <dest>[, <dest>...]` with `- <value written in full>` lines; one file per task, never append;
   - `.ai-context/doc-notes/<Alias>-<tid>.md` when `Doc impact: note`: max 15 lines, plan-executor §4 layout;
   - documentation tasks: move (filesystem move, not `git mv`) only the consumed input notes into `.ai-context/doc-notes/processed/`; put both old and new paths in the `git add` line.
2. Run `python .turbo-ai/artifacts/tai-state.py advance --dry-run`. On non-zero exit, stop and report the printed ACTION. Take `COMPLETED_TID`, `NEXT_TID` and `COMMIT_TAG` from its output.
3. Check `git status --porcelain` against the expected scope (verified scope + closing files + `.ai-context/tai-state.json`); report unexpected leftovers in the attention line (§7).
4. Write the §7 final report with the user commands, in this order, one per line, all run from `.turbo-ai/` (paths relative to it, e.g. `../.ai-context/...`):
   - `.\tais advance`;
   - `git add -- <exact paths>`: the verified scope, `../.ai-context/tai-state.json` and the closing files; paths ignored by `.gitignore` need `git add -f -- <exact path>`; never `git add -A`, `git add .` or a directory-wide `-f`;
   - `git commit -m "<COMMIT_TAG> - <short description>"` (description in the language of the repository history);
   - `.\tais check-commit --tid <COMPLETED_TID>`.
5. `NEXT_TID: end`: tell the user (attention line) to start a new session after the commit.

Never: run state-changing TAI commands, stage, commit, amend, push, pull, reset, clean, stash, rewrite history, deploy or use `--no-verify`. The pre-commit hook formats staged `.cs` files, so format sources before reporting.

## 7. User messages and final report

- Speak the user's language; instructions stay English. One short status line before each operational phase. No walls of text: details live in the files you wrote (propagated, doc-notes); the user asks if needed.
- Final report: overwrite `%USERPROFILE%\Downloads\ToLlm.txt` (UTF-8 without BOM; read by `tail-watch`, which adds the banner itself) and repeat the same text in chat, nothing else. Never write a banner. Exact layout, starting at `TID:`:

```text
TID: <tid>
TIMESTAMP: <ISO 8601 with offset>
STATUS: COMPLETE | PARTIAL | BLOCKED
SUMMARY: <one line>
ATTENZIONE: <one line, only if something needs the user's decision or check>

Da .turbo-ai/:
<command>
<command>
```

- `SUMMARY`: one line, e.g. `task implementato come da specifica`. `ATTENZIONE`: omit when nothing needs attention; never more than one line.
- Commands: §6 closure commands, or the transition to run when PARTIAL/BLOCKED; one per line, no comments. On BLOCKED with a question, `SUMMARY` states the blocker and the question follows in chat (§5).

Then stop.

## 8. Mandatory secondary check

Before the final report, re-check scope, paths, names, encodings, line endings, closing files (propagated, doc-notes, processed moves), the `advance --dry-run` result and that every path in the `git add` line exists and is relative to `.turbo-ai/`. Fix deterministic issues before reporting; ask only for genuine decisions.
