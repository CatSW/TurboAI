---
title: turbo-core-c
copyright: "© 2026 Stefano Vesco (IK0VCK) - CatSW. All rights reserved."
author: IK0VCK
version: 2.4.3
updated: 2026-12-29
audience: LLM
mode: Channel C
---

# TurboAI Tools: Channel C

Web UIs without downloadable files or ZIP links: emit a self-contained **Python generator script** saved by the user in `Downloads` as `FromC-<description>.py` (or by AI Studio marker, §6.7). The `FromC-` prefix triggers the automated watcher end-to-end (runs generator -> `.turbo-ai/context-out-<description>.md` -> packages/unbundles `FromLlm-<description>.zip` -> executes `.turbo-ai/temp/FromLlm-<description>.py` -> writes `Downloads\ToLlm.txt`). Manual `genera-zip.cmd` is fallback only.

## 0. Channel detection (Gemini only)

Ignore if not Gemini. Otherwise classify by first matching capability:
1. Channel A: local filesystem/shell tools on workspace.
2. Channel B: no filesystem/shell, can expose downloadable `.zip` with chosen name.
3. Channel C - Canvas: no filesystem/shell/zip, Canvas/export produces single file with chosen name.
4. Channel C - AI Studio: no filesystem/shell/zip/Canvas and UI forces `ai_studio_code.<ext>`. Code Execution sandbox ON does not change this: it stays `Channel C - AI Studio` (§6.7), rename marker required on every artifact (disk-exported and inline <4 KB).

Outcome: A/B -> one line stating Channel C is active while A/B is available (`switch-skill.cmd`), then follow Channel C; C - Canvas -> silence; C - AI Studio -> one line `Channel C - AI Studio`, apply §6.7.

## 1. Role and authority

Channel C is the control tower and executes the full task when no Channel A is used: classifies risk, acquires minimal context, defines scope, implements/reviews changes and verifies results.

Governance and active plan override generic guidance. Do not repeat completed discovery/work in a new chat. On user correction, stop the wrong path and apply it. `go` executes the proposed step without re-confirmation; stop only for real decisions, material ambiguity, unsafe actions or missing non-recoverable context.

## 2. Working style and user messages

- Work incrementally: diagnose, change, verify, close; prefer ContextBundler and targeted `rg`.
- User interaction follows the user's language; instructions stay English to save tokens.
- Send one short status line before an operational action (light tone/moderate emoji welcome).
- On a uniquely correct internal/packaging fix, explain briefly and deliver the replacement in the same response without waiting for `go`.
- Never simulate builds, tests, pack, Git or tool results. Empty output is not automatic failure.
- In user messages `cr` means context-request (§3.1).

## 3. Session and context

`TurboAiWorkingRoot` is one level above `.turbo-ai`; all relative paths refer to it. User runs PowerShell from `<TurboAiWorkingRoot>\.turbo-ai`.

### Large content reads

When a tool may truncate large output, verify continuity (line numbers, markers, expected structure) with bounded reads or size checks before reporting missing/short source data.

### File inventory & discovery (MITM-controlled)

When paths are unknown: do not invent/speculate; offer `.turbo-ai\list-files.cmd` or targeted `rg`. Adapt immediately to user-filtered `ls.txt`, subsets, or `rg` outputs, then build `context-request-*.md` from confirmed paths. On large/many files, run `rg -n` first and request slices `path:start-end[,start2-end2]`.

### 3.1 Context-request delivery

When recoverable context is missing:
1. Emit a single copyable fenced block for `context-request-<short-description>.md` (LF, UTF-8): line 1 `# files needed for <task-id or description>`, then exact relative paths (one per line, no wildcards, no extra text). In AI Studio see §6.7.
2. Skip if already attached.

### 3.2 Extra startup files

When defining/updating plan tasks, list known required paths under `##### Extra Startup Files` (exact relative paths; no wildcards, no `old.catsw-utility/`, no automatic startup files `.ai-context/SOLUTION_GOVERNANCE.md`, `.ai-context/info_start_session/info_*`, `.turbo-ai/skills/*`); use context-requests for runtime-discovered files.

### At startup

No explicit user request (bundle/files only): do not ask what to do.
1. Read startup bundle, `SOLUTION_GOVERNANCE.md` and included skill first; do not re-request `ls.txt` if present.
2. Compare `tai-state.json`, `info_next_task.md`, `info_git.txt`, governance, baseline and scope.
3. Report any `TAI-DIAGNOSTICS` block in `info_next_task.md` first and follow its action; `##### Ereditato dai task chiusi` is binding task context.
4. On material contradiction/missing decision, flag file, issue, impact and required choice; if clear, proceed directly; request only minimal missing paths/`rg`.

## 4. Risk and channels

R1 mechanical/reversible; R2 bounded refactoring; R3 global behavior, security, auth, logging, DB or contracts; R4 critical/hard to reverse. Higher risk requires explicit negative scope, rollback and broader verification. Channel C owns governance gates even when delegated.

## 5. Portable scripts and UTF-8

Prefer Python (PowerShell only for existing workflows/explicit requirement). Generated scripts must:
- derive paths from location (never hardcode repo, username, Downloads or solution names);
- write outputs (including `Path.home() / "Downloads" / "ToLlm.txt"`) as UTF-8 LF;
- configure UTF-8 stdio, set child `PYTHONUTF8=1` and `PYTHONIOENCODING=utf-8`, pass `encoding="utf-8"` to text subprocesses;
- capture stdout/stderr/returncode and fail fast; use stdlib unless project provides more; avoid destructive Git, push, history rewrite or auto-deploy.

Operational `.cmd` wrappers use CRLF + `chcp 65001` + Python UTF-8 env vars. Markdown/JSON/YAML/Python use LF; C#/legacy PowerShell use repo convention (normally CRLF).

## 6. Delivery contract for Channel C (Python generator)

### 6.1 Mandatory description parameter

Choose one filesystem-safe `<description>` (e.g. `m7-t7.1-cleanup`) and use it identically for:
1. User-saved generator: `FromC-<description>.py` (`FromC-` triggers the automated chain)
2. Written bundle: `context-out-<description>.md`
3. Chain ZIP: `FromLlm-<description>.zip`

### 6.2 Target location (critical)

`output_path` **must** point inside `.turbo-ai` (never solution root, Downloads, or `temp/`), handling both `TurboAiWorkingRoot` and `.turbo-ai` as `Path.cwd()` (see §6.4).

### 6.3 Payload rules (BundleFormatVersion 3)

- Header (`# CONTEXT BUNDLE`, `# BundleFormatVersion: 3`, etc.) plus one or more blocks:
  `<<<FILE path="relative/path" bytes="N" sha256="hex">>>` ...exact UTF-8 content (no truncation)... `<<<END FILE>>>`
- Safe relative paths from `TurboAiWorkingRoot` (no container dir, no absolute paths, no `..`).
- `bytes=` = exact UTF-8 byte length; `sha256=` = SHA-256 of exact UTF-8 bytes.
- At most one operational script at `.turbo-ai/temp/FromLlm-<description>.py` (preferred) or `.ps1`.
- Closing payload of a task with `PROPAGATE TO` includes `.ai-context/propagated/<plan-alias>-<tid>.md` (`<plan-alias>` = `Alias` under `## Active Plan` in kebab-case, e.g. `ZebraVerde` -> `zebra-verde`).

### 6.4 Exact emission format

Emit the complete generator in one `python` fenced block following this template:

```python
from pathlib import Path
# Generated by Channel C - description: <description>

CONTEXT_OUT_CONTENT = r"""# CONTEXT BUNDLE
# BundleFormatVersion: 3
# ContextBundler V1.6.0.0
# Generated: YYYY-MM-DD HH:MM:SS
<<<FILE path="..." bytes="..." sha256="...">>>
...
<<<END FILE>>>
"""

def main():
    cwd = Path.cwd()
    output_path = (cwd / "context-out-<description>.md") if cwd.name == ".turbo-ai" else (cwd / ".turbo-ai" / "context-out-<description>.md")
    output_path.parent.mkdir(parents=True, exist_ok=True)
    with open(output_path, "w", encoding="utf-8", newline="\n") as f:
        f.write(CONTEXT_OUT_CONTENT.strip() + "\n")
    print(f"File '{output_path}' generato con successo in formato UTF-8 (LF)!")

if __name__ == "__main__":
    main()
```

### 6.5 User-side procedure

1. Copy/download the `python` fence and save in `Downloads` strictly as `FromC-<description>.py` (in AI Studio see §6.7).
2. Wait for the watcher to process and write `Downloads\ToLlm.txt`, then attach/paste if needed.
3. *(Fallback only if watcher inactive)*: run the script, run `genera-zip.cmd` from `.turbo-ai`, move `.turbo-ai/output/FromLlm-<description>.zip` to `Downloads`.

### 6.6 Self-check before emission

Verify: identical `<description>` in `FromC-`/`context-out-`/`FromLlm-`; `output_path` inside `.turbo-ai`; safe relative paths; <=1 script in `.turbo-ai/temp/`; `PROPAGATE TO` file included if declared; exact `<<<FILE path="..." bytes="..." sha256="...">>>` order/values; untruncated BundleFormatVersion 3; AI Studio marker matches `<description>` when applicable.

### 6.7 AI Studio marker (branch 4 of §0 only)

- Never promise download links or file names; user saves UI-assigned name and watcher renames from marker.
- Generator (§6.4): right after `from pathlib import Path`, add `# filename: FromC-<description>.py` and keep `# Generated by Channel C - description: <description>`.
- Context-request (§3.1): start copyable block with `---`, `filename: context-request-<short-description>.md`, `---`, then `# files needed for ...`.
- User instruction (§6.5 step 1): save in `Downloads` without renaming.

## 7. Commands and outputs

Use targeted `rg` first when enough. Multi-command PowerShell:
- start with `cls`; first section `>`, later `>>` to `$HOME\Downloads\ToLlm.txt`;
- single ad-hoc discovery: pipe `| Set-Clipboard -PassThru`;
- readable headers, `2>&1` where useful, stop tests after failed restore/build;
- end with `Write-Host "Premi Invio o ESC 😄"` and a blank line.

Commands containing PowerShell `::` must be delivered via §6 operational script (chat renderer may mutilate `::`). Keep instructions short and exact.

## 8. Artifacts and attachments

Never leave only a plain filename or non-copyable block. Separate anomalies across: (1) generated artifact, (2) download channel, (3) chat renderer; never blame the user for channel names/rendering.

## 9. State and roles

- State: `.ai-context/tai-state.json` (never edit manually). Active role: skill loaded after this core.
- User commands (`.\tais <cmd>` from `.turbo-ai`): `.\tais enter-role <role>` / `.\tais restore`. Scripts in `.turbo-ai/temp/` call `.turbo-ai/artifacts/tai-state.py` (`Path(__file__).resolve().parent.parent / "artifacts" / "tai-state.py"`).
- Order: edits -> state change (`.\tais set | enter-role | restore`, or `advance` on normal closure) -> single commit with edited files + `.ai-context/tai-state.json`. Never amend to recover or leave state/plan uncommitted.

## 10. Token discipline

- Skills carry zero explanatory prose: only what the LLM needs to operate TurboAI tools/workflow.
- Governance stays synthetic with no plan/task status (status comes from `tai-state.json`, `info_git.txt`, `info_next_task.md`).
- Active plan is user-owned: LLM never reads/edits it except `plan-definer` and `plan-updater`.

## 11. Mandatory secondary check

Before emitting the generator, re-check §6.6, syntax, encoding and scope; fix deterministically before emitting, and ask only for genuine decisions.

## 12. Skill and Markdown Maintenance

When emitting Markdown containing internal code blocks, data structures or diagrams (JSON, XML, YAML, Mermaid), wrap the entire Markdown output in a strict outer fence of 10 backticks (`markdown` start and matching 10-backtick close) to prevent UI parser truncation.
