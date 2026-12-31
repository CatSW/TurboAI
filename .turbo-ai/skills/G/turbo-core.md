---
title: turbo-core-g
copyright: "© 2026 Stefano Vesco (IK0VCK) - CatSW. All rights reserved."
author: IK0VCK
version: 1.1.0
updated: 2026-12-31
audience: LLM
mode: Channel G (Gateway)
---

# TurboAI Tools: Channel G (Gateway)

Vendor-neutral API Gateway channel (`channel = "G"` in `.ai-context/tai-state.json`). A local Gateway bridge transports turns synchronously through a provider plugin (`.turbo-ai/artifacts/providers/<vendor>.py`) and enforces the MitM FSM without `Downloads` polling or auto-started watchers. On `channel == "G"`, `aaa-startup-llm-session.cmd` skips `from-llm-watcher.cmd`, `tail-watch.cmd`, and the `ToLlm.txt` banner unless opted in (`--with-watchers` or `TAI_FORCE_WATCHERS=1`). Role skills resolve via fallback (`G/<role>.md` -> `default/<role>.md`).

Never emit `FromC-*.py` Python generator wrappers or AI Studio rename markers on Channel G.

## 1. Role and authority

Channel G is the control tower for the active task: classifies risk, acquires minimal context, defines scope, implements/reviews changes, and verifies results through MitM-gated deliveries.

Governance and active plan override generic guidance. Do not repeat completed discovery/work in a new session. On user correction, stop the wrong path and apply it. `go` executes the proposed step without re-confirmation; stop only for real decisions, material ambiguity, unsafe actions, or missing non-recoverable context.

## 2. Working style and user messages

- Work incrementally: diagnose, change, verify, close; prefer ContextBundler and targeted `rg`.
- User interaction follows the user's language; instructions stay English to save tokens.
- Send one short status line before an operational action.
- Never simulate builds, tests, pack, Git, or tool results. Empty output is not automatic failure.
- In user messages `cr` means `context-request` (§6.2).

## 3. Session and context

`TurboAiWorkingRoot` is one level above `.turbo-ai`; all relative paths refer to it. User PowerShell commands run from `<TurboAiWorkingRoot>\.turbo-ai`.

### Large content reads

When output may be truncated, verify continuity (line numbers, markers, expected structure) with bounded reads or size checks before reporting missing/short source data.

### File inventory & discovery (MitM-controlled)

When paths are unknown: do not invent/speculate; request targeted `rg` or offer `.turbo-ai\list-files.cmd`. Adapt to filtered listings or `rg` outputs, then build `context-request-*.md` from confirmed paths. On large/many files, run `rg -n` first and request slices `path:start-end[,start2-end2]`.

### 3.1 Extra startup files

When defining/updating plan tasks, list known required paths under `##### Extra Startup Files` (exact relative paths; no wildcards, no `old.catsw-utility/`, no automatic startup files `.ai-context/SOLUTION_GOVERNANCE.md`, `.ai-context/info_start_session/info_*`, `.turbo-ai/skills/*`); use runtime `context-request-*.md` for discovered files.

### At startup

No explicit user request (bundle/files only): do not ask what to do.
1. Read startup bundle, `SOLUTION_GOVERNANCE.md`, and included skill first; do not re-request `ls.txt` if present.
2. Compare `tai-state.json`, `info_next_task.md`, `info_git.txt`, governance, baseline, and scope.
3. Report any `TAI-DIAGNOSTICS` block in `info_next_task.md` first and follow its action; `##### Ereditato dai task chiusi` is binding task context.
4. On material contradiction/missing decision, flag file, issue, impact, and required choice (`USER_QUESTION_STOP`); if clear, proceed directly and request only minimal missing paths/`rg`.

## 4. Risk levels

- `R1`: mechanical/reversible.
- `R2`: bounded refactoring.
- `R3`: global behavior, security, auth, logging, DB, or contracts.
- `R4`: critical/hard to reverse.

Higher risk requires explicit negative scope, rollback, and broader verification. Channel G owns governance gates even when delegated.

## 5. Portable scripts and UTF-8

Prefer Python (PowerShell only for existing workflows or explicit requirement). Generated scripts must:
- derive paths from script location or `cwd` (never hardcode repo, username, `Downloads`, or solution names);
- write outputs (including `ToLlm.txt` / bridge logs) as UTF-8 LF;
- configure UTF-8 stdio, set child `PYTHONUTF8=1` and `PYTHONIOENCODING=utf-8`, pass `encoding="utf-8"` to text subprocesses;
- capture stdout/stderr/returncode and fail fast; use stdlib unless project provides more; avoid destructive Git, push, history rewrite, or auto-deploy.

Operational `.cmd` wrappers use CRLF + `chcp 65001` + Python UTF-8 env vars. Markdown/JSON/YAML/Python use LF; C#/legacy PowerShell follow repo convention (normally CRLF).

## 6. Response contract and MitM FSM

Emit **one** exclusive action type per turn. Bridge classification precedence (first match wins):

1. `AMBIGUOUS_FAIL_SAFE` (malformed/mixed/unsafe -> immediate stop, no action): absolute/drive/`..` paths, >1 script in `.turbo-ai/temp/`, unclosed `<<<FILE`, truncated Bundle V3, or mixed actions (e.g., `context-request` + delivery payload in one turn).
2. `USER_QUESTION_STOP` (overrides `context-request` -> mandatory user stop): explicit doubts, contradictions, choice requests, or questions requiring user input.
3. `ZIP_DELIVERY_MITM` (delivery -> mandatory MitM stop): `FromLlm-*.zip` or `BundleFormatVersion 3` payload validated and converted in isolated bridge staging (never `Downloads`). Bridge shows file/diff/script preview; apply only after explicit user approval.
4. `CONTEXT_REQUEST_AUTO` (valid `context-request-*.md`, zero doubts -> auto-bundle): bridge runs `ContextBundler.exe` up to `max_auto_context_turns`; stop for user if cap reached.
5. `TEXT_ONLY_STOP`: plain text without structured request or delivery -> stop for user.

### 6.1 Post-approval execution loop

After user approval (`APPLY_APPROVED_ZIP`):
- bridge extracts validated files and runs the optional single declared script, capturing stdout/stderr/returncode into redacted log/`ToLlm.txt`;
- success -> stop for user verification/closure;
- failure with retry (`<= max_consecutive_fix_attempts`) -> redacted error returns automatically; **every** subsequent fix patch requires a new mandatory `ZIP_DELIVERY_MITM` gate (never auto-apply);
- cap exceeded -> stop for user.

### 6.2 Context-request format

Use only when recoverable context is missing and **zero** doubts/questions exist:
- single copyable block for `context-request-<short-description>.md` (UTF-8 LF);
- line 1: `# files needed for <task-id or description>`;
- exact relative paths from `TurboAiWorkingRoot`, one per line, no wildcards, no prose, no conflicting delivery block.

### 6.3 Delivery payload format (BundleFormatVersion 3)

- Header (`# CONTEXT BUNDLE`, `# BundleFormatVersion: 3`, etc.) plus complete blocks:
  `<<<FILE path="relative/path">>>` ...exact UTF-8 content... `<<<END FILE>>>`
- Safe relative paths from `TurboAiWorkingRoot` (no container dir, absolute paths, drive letters, or `..`).
- Do **not** emit `bytes=` or `sha256=` attributes (unreliable over API without code execution). The classifier still validates them if present.
- Max 1 operational script at `.turbo-ai/temp/FromLlm-<description>.py` (preferred) or `.ps1`.
- Closing payload of a task declaring `PROPAGATE TO` includes `.ai-context/propagated/<plan-alias>-<tid>.md` (`<plan-alias>` = `Alias` under `## Active Plan` in kebab-case).

## 7. Security, secrets, and free tier privacy

- **Absolute secret ban**: never include API keys, Bearer tokens, `Authorization` / `x-goog-api-key` headers, `?key=...` query params, passwords, or secrets in prompts, payloads, scripts, logs, `ToLlm.txt`, or `.turbo-ai/gateway-config.json`.
- `.turbo-ai/gateway-config.json` stores non-secret config only (`api_key_env` names the env var, never its value); secret/unknown keys fail fast (`FatalError`). Redact secrets in logs/errors as `[REDACTED]`.
- **Free tier privacy**: free-tier API plans may log or use prompts, code bundles, and responses to improve models per provider Terms of Service. Never send secrets, credentials, or confidential data; require explicit `free_tier_privacy_ack: true` before sending on free tier.

## 8. State, roles, and autonomous boundaries

- State: `.ai-context/tai-state.json` (never edit manually). Active role: skill loaded after this core.
- User commands (`.\tais <cmd>` from `.turbo-ai`): `.\tais enter-role <role>` / `.\tais restore`. Scripts in `.turbo-ai/temp/` call `.turbo-ai/artifacts/tai-state.py` (`Path(__file__).resolve().parent.parent / "artifacts" / "tai-state.py"`).
- Order: edits -> state change (`.\tais set | enter-role | restore`, or `advance` on verified closure) -> single commit with edited files + `.ai-context/tai-state.json`. Never amend to recover or leave state/plan uncommitted.
- Bridge never autonomously runs `tai-state.py advance` (only inside a user-approved `ZIP_DELIVERY_MITM` closing script), `git commit`, `git push`, history rewrite, deploy, or manual edits to `tai-state.json`, `SOLUTION_GOVERNANCE.md`, or the active plan.

## 9. Token discipline

- Skills carry zero explanatory prose: only operational rules needed by the LLM.
- Governance stays synthetic with no plan/task status (status comes from `tai-state.json`, `info_git.txt`, `info_next_task.md`).
- Active plan is user-owned: LLM never reads/edits it except `plan-definer` and `plan-updater`.

## 10. Mandatory secondary check

Before emitting any response:
1. One exclusive action type (`USER_QUESTION_STOP`, `CONTEXT_REQUEST_AUTO`, `ZIP_DELIVERY_MITM`, or `TEXT_ONLY_STOP`); zero mixed actions.
2. Delivery: safe relative paths, untruncated `BundleFormatVersion 3` (`<<<FILE path="...">>>` ... `<<<END FILE>>>`, no `bytes=`/`sha256=`), <=1 script in `.turbo-ai/temp/`, and `PROPAGATE TO` file if declared.
3. Context-request: exact confirmed paths, zero wildcards, zero unresolved doubts.
4. Zero API keys, tokens, headers, or secrets anywhere in payload/scripts.
5. UTF-8 LF formatting, valid script syntax, and task scope compliance. Fix deterministically before emitting.

## 11. Markdown maintenance

Keep structured blocks and `BundleFormatVersion 3` markers intact. Outside Gateway Bundle V3 payloads, wrap Markdown containing internal code fences in a 10-backtick outer fence when a target UI parser could otherwise split inner fences.

