# TurboAI - Expert KB
<!-- expert-kb-baseline: 5c0f4c4 -->

Root: `.` (`.turbo-ai/` + `.ai-context/`). Paths below are relative to `TurboAiWorkingRoot`.
Docs: `.turbo-ai/docs/TurboAI.md` (TDM `1.5.2`), `.turbo-ai/Readme.md` (`1.6.0-alpha`), `Documentation/Changelog.md`, `.ai-context/spec/tdm-1.4-*.md`, `.ai-context/spec/tdm-1.5-propagazione.md`, `.ai-context/spec/channel-g-contract.md`.
Sub-solutions: `Tools/ContextBundler/` (KB: `Tools/ContextBundler/.ai-context/EXPERT_KB.md`), `Tools/TAIGUI/` (`[CONGELATO - NON MANTENUTO]`, no KB).

## 1. Identity & constraints
- Multi-channel AI orchestration (`AB`, `B`, `C`, `G`) + TDM `1.5.2`; TurboAI `1.5.4` (`7.10`-`7.15`) + Unreleased `1.6.0-alpha` (`GeminiBridge-1.1`..`2.5`), MIT License.
- Runtime: Python 3.10+ (stdlib; `from-llm-watcher.py` uses `watchdog` with polling fallback), PowerShell 7+, Git 2.30+, `rg` 15.1.0+, Windows (`chcp 65001`, `PYTHONUTF8=1`, `PYTHONIOENCODING=utf-8`), `.turbo-ai/artifacts/ContextBundler.exe` (`1.7.0.0`, `net11.0` Native AOT).
- Governance (`.ai-context/SOLUTION_GOVERNANCE.md`): `ContextBundler_output_base64: false`; `plan-executor §4` AI-ref ban overridden for TurboAI's own docs/changelog (still default on client solutions); `.turbo-ai/Readme.md` `versione-turbo-ai` tracks `Documentation/Changelog.md`.
- Active plan: `.ai-context/Piano-Multi-Task.md` (`Alias: GeminiBridge`); current `tid` only from `tai-state.json`.

## 2. Module & dependency graph

| Area | Files / entry points | Role / target |
|---|---|---|
| User `.cmd` wrappers | `.turbo-ai/aaa-startup-llm-session.cmd` (v1.7), `tais.cmd`, `switch-skill.cmd`, `from-llm-watcher.cmd`, `tail-watch.cmd`, `process-from-llm.cmd`, `process-c-channel.cmd`, `genera-zip.cmd`, `purga-output.cmd`, `unbundler.cmd`, `list-files.cmd`, `move-to-history.cmd`, `aux-skills.cmd`, `git-check.cmd`, `tick-tack.cmd` | Windows UTF-8 (`65001`) wrappers invoking `.turbo-ai/artifacts/*.py` |
| Watchers & transport | `from-llm-watcher.py` (v1.8), `aistudio-rename.py` (v1.1), `tail-watch.py` (v1.5.1) | Downloads monitor, AI Studio rename, `ToLlm.txt` ANSI tail (`512` B reset signature) |
| Bundle & ZIP pipeline | `process-from-llm.py` (v1.12), `process-zip-and-scripts-from-llm.py` (v1.9), `downloads_path.py` (v1.0), `genera_zip.py`, `unbundler.py` (v1.2), `ContextBundler.exe` (v1.7.0.0) | Orchestrates `context-request-*`, `FromC-*`, `FromLlm-*`; archive + extract + script exec |
| State & session | `startup-llm-session.py` (v2.10), `expert_kb.py` (v1.0), `tai-state.py` (v2.4), `extract-next-task.py` (v2.0), `propagated.py` (v1.0), `resolve-skills.py` (v1.0), `switch-skill.py` (v2.1), `extract-latest-changelog.py` | Session bundle, state FSM, task extraction, `PROPAGATE TO`, skill resolution |
| Plan & utilities | `plan-apply.py` (v1.8), `move-to-history.py`, `list-files.py`, `base64-to-file.py`, `file-to-base64.py`, `folder-bundler.ps1`, `get-win-pos.ps1` | Atomic plan edits + `--archive-previous`, history rotation, repo inventory |
| Channel G providers | `.turbo-ai/artifacts/provider_api.py` (v1.0), `gateway_config.py` (v1.0), `provider_loader.py` (v1.0), `providers/gemini.py` (v1.1), `providers/mock.py` (v1.0), `.turbo-ai/gateway-config.json` | Provider types/redaction/retry, non-secret config loader, dynamic plugin loader, Gemini Interactions API & offline mock plugins |
| Skills & aux | `.turbo-ai/skills/{default,AB,B,C,G}/`, `.turbo-ai/aux-skills/` (`documenters/` 7 plug-ins) | Materialized at startup into `.ai-context/info_start_session/info_skill_*.md` |
| Tests & benchmark | `ToolsTests/` (`tai-state/`, `extract-next-task/`, `UnitTests/{GatewayApi,GatewayConfig,GatewayProviders,GatewayGemini,...}`, `skill-verification/` `01`..`09`), `TurboAI-Benchmark/` | Python `unittest` suites + isolated `testdir/` skill verification + E2E CSV->JSON |

Python sibling loading (`importlib.util.spec_from_file_location`, acyclic):
- `from-llm-watcher.py`, `process-from-llm.py`, `process-zip-and-scripts-from-llm.py` import `downloads_path.py` (plain import, own dir on `sys.path`): single `Downloads` resolution (registry, fallback `~/Downloads`).
- Direct branch (`B`, `C` non-AI Studio): `from-llm-watcher.py` -> `process-from-llm.cmd` -> `process-from-llm.py`.
- AI Studio only (optional branch): `from-llm-watcher.py` -> `aistudio-rename.py` -> then the direct branch.
- `process-from-llm.cmd` is the watcher's single entry point (`PROCESS_CMD:64`, `get_target_cmd:274`); `genera-zip.cmd` is the manual Channel C fallback when the watcher is inactive (skill `C/turbo-core` §6.5).
- `process-from-llm.py` -> `ContextBundler.exe` OR `process-zip-and-scripts-from-llm.py` -> (on `FromC-*` exit 0) `process-c-channel.cmd` + `move-to-history.cmd`.
- `startup-llm-session.py` -> `tai-state.py`, `resolve-skills.py`, `extract-next-task.py`, `propagated.py`, `expert_kb.py` (role `expert-system`), `ContextBundler.exe`.
- `tai-state.py` -> `extract-next-task.py`, `propagated.py`, `startup-llm-session.py` (lazy).
- `plan-apply.py` -> `extract-next-task.py`, `tai-state.py`, `propagated.py` (optional); `switch-skill.py` -> `resolve-skills.py`, `tai-state.py`.
- `gateway_config.py` -> `provider_api.py`; `provider_loader.py` -> `gateway_config.py`, `provider_api.py` -> dynamically loads `providers/<provider>.py` (`tai_provider_<provider>` in `sys.modules`; `gemini.py`, `mock.py` -> `provider_api.py`).

Forbidden boundaries:
- LLM never edits `.ai-context/tai-state.json`, runs `tai-state.py advance` outside `plan-executor`/`documenter`, or edits `SOLUTION_GOVERNANCE.md` / `Piano-Multi-Task.md` (plan edits via `plan-definer`/`plan-updater` + `plan-apply.py` only).
- `process-zip-and-scripts-from-llm.py` (`validate_zip_members`) and `unbundler.py` (`safe_rel_path`) reject absolute and `..` traversal paths and verify post-`resolve()` containment (`unbundler.py` `safe_target` validates every entry before writing); max 1 script under `.turbo-ai/temp/FromLlm-*.{py|ps1}` (`find_zip_declared_script:209`).

## 3. Data flow & lifecycle

### Startup (`aaa-startup-llm-session.cmd` v1.7 -> `startup-llm-session.py:897`) `[IMPLEMENTATO]`
1. `--check-state` (exit 3 -> `switch-skill.cmd`) -> `move-to-history.cmd` -> if `channel == "G"` (and neither `--with-watchers` nor `TAI_FORCE_WATCHERS=1`), skips auto-starting `from-llm-watcher` & `tail-watch` and skips the `Downloads\ToLlm.txt` banner (`SKIP_WATCHERS=1`); otherwise starts `from-llm-watcher` & `tail-watch` if not running.
2. `startup-llm-session.py`: writes `info_git.txt`, validates `tai-state.json` (`S01`), materializes `turbo-core` + role skill (`resolve-skills.py`: `<channel>/<name>.md` fallback `default/<name>.md`; `<include path="..." />` max depth 5, error `S03`; `documenter` without plug-in builds plug-in index).
3. `task_gate` (`:457`): `tid=end` skips extraction for all roles, emits `N01` warning (+ `TAI-OUTCOME`) only for `plan-executor` (not `documenter`/no-task roles); `N02` error for empty/missing `tid` on `plan-executor` (`.\tais enter-role <ruolo>`); preserves valid `tid` suspended by `bug-hunter-killer` (`tid-recover`); `expert-system` gets non-diagnostic `Ruoli disponibili da expert-system: bug-hunter-killer | plan-updater | plan-definer` (no `prepare-expert-system`, reserved for `K01`).
4. Runs `extract-next-task.py --state`, injects `##### Ereditato dai task chiusi` (`propagated.py`) + `TAI-DIAGNOSTICS` (only when non-empty) into `info_next_task.md`; writes `info_Changelog.md` (`extract-latest-changelog.py`).
5. Builds manifest (`build_manifest_lines:847`: governance, `info_*`, skills, active plan for `PLAN_ROLES`, handoff for `plan-updater`, task extra files) and runs `ContextBundler.exe` (`--base64` via `resolve_base64_mode:144`: `env > governance > false`).

### Watcher & Channel C/B/A transport (`from-llm-watcher.py` -> `process-from-llm.py`) `[IMPLEMENTATO]`
1. AI Studio only: `from-llm-watcher.py` (`try_process_aistudio`, loader `load_aistudio_rename:98`) renames `ai_studio_code[ (n)].py|txt|md` & `Generated File *.x-python` via `aistudio-rename.py` (whitelist `FromC-*.py`, `context-request-*.md`; strips front matter on `.md`/`.txt`; `# filename:` or `# Generated by Channel C - description:` on `.py`).
2. Stable (`STABLE_SECONDS = 2.0` `:78`, `COOLDOWN_SECONDS = 15.0` `:80`; `is_fromllm:134`) `FromLlm-*`, `FromC-*.py`, `context-request-*` trigger `process-from-llm.cmd` (`process-from-llm.py`, sets `TURBOAI_ORCHESTRATED=1`):
   - `context-request-*`: runs `ContextBundler.exe` (`resolve_base64_mode:67`: `env > governance > false`) -> `.turbo-ai/context-out-*.md` -> archives request.
   - `FromC-*.py`: `sanitize_name` renames to `FromLlm-*.py` -> `process-zip-and-scripts-from-llm.py` runs it in `.turbo-ai/temp/` (writing `.turbo-ai/context-out-*.md`) -> on exit 0 calls `process-c-channel.cmd` (`purga-output` + `genera_zip.py` + moves `FromLlm-*.zip` to `Downloads`) + `move-to-history.cmd` -> watcher processes the new ZIP.
   - `FromLlm-*.zip` / standalone script: `archive_zip_to_history` -> `validate_zip_members` -> `find_zip_declared_script` -> extracts to root, runs temp script (`TURBOAI_TO_LLM_MANAGED=1` avoids duplicate `ToLlm.txt` log), deletes temp script.
3. `process-zip-and-scripts-from-llm.py`: `run_and_capture:79` (sets `TURBOAI_TO_LLM_MANAGED="1"` `:88`, preserves child writes to `ToLlm.txt`), `invoke_llm_script:138`; ZIP kept in `history` (`T1.1`); `os.utime` on extracted files for MSBuild/dotnet incremental builds (`T4.1`); temp/extracted script `unlink()` in `finally` (`T2.1`-`T2.4`); `orchestrated` (`TURBOAI_ORCHESTRATED=1`) suppresses `ToLlm.txt` reset and final message.

### Channel G Gateway contract (`.ai-context/spec/channel-g-contract.md`, `.turbo-ai/skills/G/turbo-core.md`) `[SPEC / SKILL]`
- Vendor-neutral synchronous API Gateway channel (`channel = "G"` in `tai-state.json`): `.turbo-ai/skills/G/turbo-core.md` (`1.0.0`), role skills inherited via `default/<role>.md` fallback.
- MitM FSM (`SEND_BUNDLE` -> `CLASSIFY_RESPONSE` -> `AMBIGUOUS_FAIL_SAFE` | `USER_QUESTION_STOP` | `ZIP_DELIVERY_MITM` | `CONTEXT_REQUEST_AUTO` | `TEXT_ONLY_STOP`; `APPLY_APPROVED_ZIP` with mandatory new `ZIP_DELIVERY_MITM` gate on every `fix-after-fail` patch).
- Provider plugin contract (`.turbo-ai/artifacts/providers/<vendor>.py`, `create_provider(config, api_key)`), non-secret `.turbo-ai/gateway-config.json` (`api_key_env` only, `[REDACTED]` logs, `free_tier_privacy_ack`).

### Channel G provider layer (M2) `[IMPLEMENTATO]`
- `provider_api.py` (v1.0, stdlib): `ProviderRequest`/`ProviderResponse` (opaque `provider_steps`), `ProviderError` (`AuthError`, `RateLimitError` w/ `retry_after_s`, `TransientError`, `FatalError`), `redact()` (`[REDACTED]` on explicit secrets, `x-goog-api-key`, `Authorization`, `Bearer`, `?key=`/`&key=`), `call_with_retry()` (`retry_after_s` or `min(2**attempt, 60)`).
- `gateway_config.py` (v1.0) + `.turbo-ai/gateway-config.json` (`free_tier_privacy_ack: false`): `load_gateway_config()` fail-fast (`utf-8-sig`, rejects duplicate/unknown/secret keys, `NaN`/`Infinity`, bool-as-int; optional `thinking_level`), `get_api_key()` from `api_key_env` (`AuthError` names env var only).
- `provider_loader.py` (v1.0): `load_provider()` validates `^[a-z0-9_-]+$`, loads `providers/<provider>.py` via `importlib.util` (`tai_provider_<provider>` in `sys.modules`, restored on failure), passes `api_key=""` for `mock` and `get_api_key()` otherwise, verifies `create_provider`/`send`, redacts errors preserving `ProviderError` types.
- `providers/mock.py` (v1.0): `MockProvider` deterministic in-memory plugin consuming `config["mock_script"]` (`str | Exception`), records `requests`, ignores `api_key`.
- `providers/gemini.py` (v1.1, stdlib `urllib.request`): `GeminiProvider` stateless (`store: false`) Interactions API client (`x-goog-api-key`, optional `system_instruction`/`generation_config.thinking_level`, opaque `provider_steps` round-trip, requires `free_tier_privacy_ack is True`), maps HTTP `401`/`403`/`400 API_KEY_INVALID` -> `AuthError`, `429` -> `RateLimitError` (`Retry-After` ASCII int `>= 0`), `408`/`5xx`/timeout/network -> `TransientError`, others -> `FatalError`; redacts & truncates body (`500` chars), suppresses chaining (`from None`), retries via `call_with_retry()`.

### State, roles, propagation & plan edits (`tai-state.py`, `plan-apply.py`) `[IMPLEMENTATO]`
- `tai-state.py:99-117`: `KEYS` (`channel`, `role`, `tid`, `role-recover`, `solution-id`) + `tid-recover`; `BASE_ROLES` (`plan-executor`, `plan-definer`, `plan-updater`, `prepare-expert-system`, `expert-system`, `bug-hunter-killer`, `documenter`); `ADVANCE_ROLES` (`plan-executor`, `documenter[:<plug-in>]`); `NO_TASK_ROLES` (`plan-updater`, `plan-definer`, `prepare-expert-system`, `bug-hunter-killer`).
- `advance:442`: checks `propagated.py` (`S09` error if open destination missing in `.ai-context/propagated/<plan-alias>-<tid>.md`; `S10` warning if missing/closed), updates `tid`, prints `COMPLETED_TID`/`NEXT_TID`/`COMMIT_TAG` (`[<solution-id>-<alias>-<tid>]`); on `end` sets `role=prepare-expert-system`, `role-recover=expert-system`, empties `tid-recover`; `documenter` gets `DOCUMENTER_PLUGINS`.
- `enter-role:480` / `restore:508`: `bug-hunter-killer` saves `role-recover` + `tid-recover` (restored & cleared on `restore`); `prepare-expert-system` sets `role-recover=expert-system`; `guard_executor:468` (`S04`) blocks empty/`end`/invalid `tid`.
- `plan-apply.py:799`: validates candidate/edits with `extract-next-task`, guards completed tasks (direct edit allowed on current `tid` if handoff `## Done` absent/`none`; on `tid=end` every existing task is protected, additions allowed), supports `--init --archive-previous` (`prepare_archive_previous:392` -> `.ai-context/PianiCompletati/`), writes atomically, on `tid=end` emits `--role-recover expert-system` (a task added after `end` resumes `plan-executor`), prints `.\tais set`, `git add` (paths prefixed `../`, run from `.turbo-ai`), `git commit` (`--message`).

### Expert KB freshness (`expert_kb.py`) `[IMPLEMENTATO]`
- `kb_status` -> `missing` | `fresh` | `stale` from the baseline marker; `stale` only for commits touching logic/data (`is_noise` drops changelog, readme, plans, state/session files, KB files, docs); the commit introducing the marker is covered; no marker or unverifiable baseline = `stale`. Uncommitted changes are not considered.
- `startup-llm-session.py` (`resolve_expert_kb`, role `expert-system` only): includes the primary KB, never tool KBs; `K01` ERROR (missing) / WARNING (stale). CLI: `python artifacts\expert_kb.py`.

## 4. Status
- Multi-channel orchestration (`AB`/`B`/`C`), AI Studio rename (`aistudio-rename` 1.1), Base64 governance+env precedence, `tai-state` FSM + `tid-recover`, `propagated` (TDM 1.5), `documenter` (7 plug-ins), `plan-apply --archive-previous`, `tail-watch` dedup/ANSI, `ToolsTests`: `[IMPLEMENTATO]`.
- Channel G (`GeminiBridge`): control plane + startup watcher guard (`1.2`) + `.turbo-ai/skills/G/turbo-core.md` (`1.3`) + M2 provider layer (`provider_api`, `gateway_config`, `provider_loader`, `providers/{gemini,mock}`, `gateway-config.json`, 77 unit tests) `[IMPLEMENTATO]`; M3 bridge & pipeline reuse `[PIANIFICATO]`.
- `Tools/TAIGUI` (M5 web automation): `[CONGELATO / DEPRECATO - NON MANTENUTO]` (ToS ban risk).

## 5. Known issues & unknowns
1. `plan-apply.py`, `startup-llm-session.py` (`Path.home()/Downloads`), `aistudio-rename.py` CLI default (`USERPROFILE`) and `list-files.py` (Known Folder API) do not use `downloads_path.py`: with a redirected `Downloads` they may disagree.
2. No dedicated architecture/security docs for `.turbo-ai/artifacts/*.py` (partly covered by `.turbo-ai/docs/TurboAI.md`).
3. `ToolsTests/skill-verification` are LLM behavior tests, not part of the unit suite.