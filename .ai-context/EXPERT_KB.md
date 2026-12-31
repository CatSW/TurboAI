# TurboAI - Expert KB
<!-- expert-kb-baseline: df1cbf9 -->

Root: `.` (`.turbo-ai/` + `.ai-context/`). Paths below are relative to `TurboAiWorkingRoot`.
Docs: `.turbo-ai/docs/TurboAI.md` (TDM `1.5.3`), `.turbo-ai/Readme.md` (`1.6.1`), `Documentation/Changelog.md`, `.ai-context/spec/tdm-1.4-*.md`, `.ai-context/spec/tdm-1.5-propagazione.md`, `.ai-context/spec/channel-g-contract.md`.
Sub-solutions: `Tools/ContextBundler/` (KB: `Tools/ContextBundler/.ai-context/EXPERT_KB.md`), `Tools/TAIGUI/` (`[CONGELATO - NON MANTENUTO]`, no KB).

## 1. Identity & constraints
- Multi-channel AI orchestration (`A`, `AB`, `B`, `C`, `G`) + TDM `1.5.3`; TurboAI `1.6.1` (`GeminiBridge-1.1`..`5.4`), MIT License.
- Runtime: Python 3.10+ (stdlib; `from-llm-watcher.py` uses `watchdog` with polling fallback), PowerShell 7+, Git 2.30+, `rg` 15.1.0+, Windows (`chcp 65001`, `PYTHONUTF8=1`, `PYTHONIOENCODING=utf-8`), `.turbo-ai/artifacts/ContextBundler.exe` (`1.7.0.0`, `net11.0` Native AOT).
- Governance (`.ai-context/SOLUTION_GOVERNANCE.md`): `ContextBundler_output_base64: false`; `plan-executor §4` AI-ref ban overridden for TurboAI's own docs/changelog (still default on client solutions); `.turbo-ai/Readme.md` `versione-turbo-ai` tracks `Documentation/Changelog.md`.
- Active plan: `.ai-context/Piano-Multi-Task.md` (`Alias: GeminiBridge`); current `tid` only from `tai-state.json`.

## 2. Module & dependency graph

| Area | Files / entry points | Role / target |
|---|---|---|
| User `.cmd` wrappers | `.turbo-ai/aaa-startup-llm-session.cmd` (v1.7), `tais.cmd`, `gateway-bridge.cmd`, `switch-skill.cmd`, `from-llm-watcher.cmd`, `tail-watch.cmd`, `process-from-llm.cmd`, `process-c-channel.cmd`, `genera-zip.cmd`, `purga-output.cmd`, `unbundler.cmd`, `list-files.cmd`, `move-to-history.cmd`, `aux-skills.cmd`, `git-check.cmd`, `tick-tack.cmd` | Windows UTF-8 (`65001`) wrappers invoking `.turbo-ai/artifacts/*.py` |
| Watchers & transport | `from-llm-watcher.py` (v1.8), `aistudio-rename.py` (v1.2), `tail-watch.py` (v1.5.1) | Downloads monitor, AI Studio rename, `ToLlm.txt` ANSI tail (`512` B reset signature) |
| Bundle & ZIP pipeline | `process-from-llm.py` (v1.14), `process-zip-and-scripts-from-llm.py` (v1.11), `downloads_path.py` (v1.0), `genera_zip.py`, `unbundler.py` (v1.2), `ContextBundler.exe` (v1.7.0.0) | Orchestrates `context-request-*`, `FromC-*`, `FromLlm-*`; archive + extract + guarded script exec |
| State & session | `startup-llm-session.py` (v2.11), `expert_kb.py` (v1.0), `tai-state.py` (v2.4), `extract-next-task.py` (v2.0), `propagated.py` (v1.0), `resolve-skills.py` (v1.0), `switch-skill.py` (v2.1), `extract-latest-changelog.py` | Session bundle, state FSM, task extraction, `PROPAGATE TO`, skill resolution |
| Plan & utilities | `plan-apply.py` (v1.9), `move-to-history.py`, `list-files.py` (v3.1), `base64-to-file.py`, `file-to-base64.py`, `folder-bundler.ps1`, `get-win-pos.ps1` | Atomic plan edits + `--archive-previous`, history rotation, repo inventory |
| Channel G providers | `.turbo-ai/artifacts/provider_api.py` (v1.1), `gateway_config.py` (v1.1), `provider_loader.py` (v1.0), `providers/gemini.py` (v1.1), `providers/mock.py` (v1.0), `.turbo-ai/gateway-config.json` | Provider types, literal vs pattern redaction, retry, non-secret config (`script_timeout_s` default `600`), dynamic plugin loader, Gemini/mock plugins |
| Channel G bridge (M3-M4) | `.turbo-ai/artifacts/gateway-bridge.py` (v1.4), `gateway_classifier.py` (v1.0), `.turbo-ai/gateway-bridge.cmd` | MitM FSM runner, `SENSITIVE_CONTEXT_GATE`, `Ctrl+C`/cleanup staging, `GEMINI_PRIVACY_WARNING`, response classifier |
| Skills & aux | `.turbo-ai/skills/{default,A,AB,B,C,G}/`, `.turbo-ai/aux-skills/` (`documenters/` 7 plug-ins) | `A` (`1.1.0`), `AB` (`4.0.0`), `G` (`1.1.0`); materialized into `.ai-context/info_start_session/info_skill_*.md` |
| Tests & benchmark | `ToolsTests/` (`539` Python `unittest` tests / `24` files; `Gateway*`: `190`; `Downloads`: `13`; `skill-verification/` `01`..`09` manual), `TurboAI-Benchmark/` | Python `unittest` suites + isolated `testdir/` skill verification + E2E CSV->JSON |

Python sibling loading (`importlib.util.spec_from_file_location`, acyclic):
- `from-llm-watcher.py`, `process-from-llm.py`, `process-zip-and-scripts-from-llm.py` import `downloads_path.py` (plain import, own dir on `sys.path`); `plan-apply.py` (when `TURBOAI_TOLLM_PATH` unset), `startup-llm-session.py`, `aistudio-rename.py`, `list-files.py` load `downloads_path.py` via local `importlib.util.spec_from_file_location`: single `Downloads` resolution (registry, fallback `~/Downloads`).
- Direct branch (`B`, `C` non-AI Studio): `from-llm-watcher.py` -> `process-from-llm.cmd` -> `process-from-llm.py`.
- AI Studio only (optional branch): `from-llm-watcher.py` -> `aistudio-rename.py` -> then the direct branch.
- `process-from-llm.cmd` is the watcher's single entry point (`PROCESS_CMD:64`, `get_target_cmd:274`); `genera-zip.cmd` is the manual Channel C fallback when the watcher is inactive (skill `C/turbo-core` §6.5).
- `process-from-llm.py` -> `ContextBundler.exe` OR `process-zip-and-scripts-from-llm.py` -> (on `FromC-*` exit 0) `process-c-channel.cmd` + `move-to-history.cmd`.
- `startup-llm-session.py` -> `tai-state.py`, `resolve-skills.py`, `extract-next-task.py`, `propagated.py`, `expert_kb.py` (role `expert-system`), `downloads_path.py`, `ContextBundler.exe`.
- `tai-state.py` -> `extract-next-task.py`, `propagated.py`, `startup-llm-session.py` (lazy).
- `plan-apply.py` -> `extract-next-task.py`, `tai-state.py`, `propagated.py` (optional), `downloads_path.py` (when `TURBOAI_TOLLM_PATH` unset); `switch-skill.py` -> `resolve-skills.py`, `tai-state.py`.
- `gateway_config.py` -> `provider_api.py`; `provider_loader.py` -> `gateway_config.py`, `provider_api.py` -> dynamically loads `providers/<provider>.py` (`tai_provider_<provider>` in `sys.modules`; `gemini.py`, `mock.py` -> `provider_api.py`).
- `gateway-bridge.py` -> `gateway_config.py`, `provider_loader.py`, `gateway_classifier.py`, `provider_api.py`; lazy `importlib` of `process-from-llm.py`, `process-zip-and-scripts-from-llm.py`, `downloads_path.py`.
- `gateway_classifier.py` -> `unbundler.py`, `genera_zip.py`, `process-zip-and-scripts-from-llm.py`.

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
- Vendor-neutral synchronous API Gateway channel (`channel = "G"` in `tai-state.json`): `.turbo-ai/skills/G/turbo-core.md` (`1.1.0`, V3 without model `bytes=`/`sha256=`), role skills inherited via `default/<role>.md` fallback.
- MitM FSM (`SEND_BUNDLE` -> `CLASSIFY_RESPONSE` -> `AMBIGUOUS_FAIL_SAFE` | `USER_QUESTION_STOP` | `ZIP_DELIVERY_MITM` | `CONTEXT_REQUEST_AUTO` | `TEXT_ONLY_STOP`; `APPLY_APPROVED_ZIP` with mandatory new `ZIP_DELIVERY_MITM` gate on every `fix-after-fail` patch).
- Provider plugin contract (`.turbo-ai/artifacts/providers/<vendor>.py`, `create_provider(config, api_key)`), non-secret `.turbo-ai/gateway-config.json` (`api_key_env` only, `[REDACTED]` logs, `free_tier_privacy_ack`).

### Channel G provider layer (M2, M4) `[IMPLEMENTATO]`
- `provider_api.py` (v1.1, stdlib): `ProviderRequest`/`ProviderResponse` (opaque `provider_steps`), `ProviderError` (`AuthError`, `RateLimitError` w/ `retry_after_s`, `TransientError`, `FatalError`), `redact_secrets()` (literal secrets, content/MitM previews) vs `redact_patterns()` / `redact()` (headers/`Bearer`/`?key=`, logs/errors), `call_with_retry()` (`retry_after_s` or `min(2**attempt, 60)`).
- `gateway_config.py` (v1.1) + `.turbo-ai/gateway-config.json` (`free_tier_privacy_ack: false`): `load_gateway_config()` fail-fast (`utf-8-sig`, rejects duplicate/unknown/secret keys, `NaN`/`Infinity`, bool-as-int; optional `thinking_level`, `script_timeout_s` default `600`), `get_api_key()` from `api_key_env` (`AuthError` names env var only).
- `provider_loader.py` (v1.0): `load_provider()` validates `^[a-z0-9_-]+$`, loads `providers/<provider>.py` via `importlib.util` (`tai_provider_<provider>` in `sys.modules`, restored on failure), passes `api_key=""` for `mock` and `get_api_key()` otherwise, verifies `create_provider`/`send`, redacts errors preserving `ProviderError` types.
- `providers/mock.py` (v1.0): `MockProvider` deterministic in-memory plugin consuming `config["mock_script"]` (`str | Exception`), records `requests`, ignores `api_key`.
- `providers/gemini.py` (v1.1, stdlib `urllib.request`): `GeminiProvider` stateless (`store: false`) Interactions API client (`x-goog-api-key`, optional `system_instruction`/`generation_config.thinking_level`, opaque `provider_steps` round-trip, requires `free_tier_privacy_ack is True`), maps HTTP `401`/`403`/`400 API_KEY_INVALID` -> `AuthError`, `429` -> `RateLimitError` (`Retry-After` ASCII int `>= 0`), `408`/`5xx`/timeout/network -> `TransientError`, others -> `FatalError`; redacts & truncates body (`500` chars), suppresses chaining (`from None`), retries via `call_with_retry()`.

### Channel G bridge & pipeline reuse (M3-M4) `[IMPLEMENTATO, smoke test reale PASS]`
- M4: V3 without model `bytes=`/`sha256=` (`4.1`), subprocess guardrails `exclude_env`/`timeout_s`/`stdin_devnull` + `kill_process_tree()` exit `124` (`4.2`), `SENSITIVE_CONTEXT_GATE` pre-bundler (denylist, `.git/`, fail-closed `git check-ignore`) & post-bundler `# SecretWarnings` (`--non-interactive` exit `0`, `4.3`), `Ctrl+C` (`exit 0` send/check/CLI, `exit 1` w/ partial-write warning bundler/script), run-scoped staging cleanup, `GEMINI_PRIVACY_WARNING` (`4.4`).
- `classify_response(text, *, staging_dir, solution_root, artifact_zip_path, description)`: order `AMBIGUOUS_FAIL_SAFE` > `USER_QUESTION_STOP` > `ZIP_DELIVERY_MITM` > `CONTEXT_REQUEST_AUTO` > `TEXT_ONLY_STOP`. The bridge never passes `artifact_zip_path`: deliveries come only as V3 text blocks.
- `run_bridge(...)` (injectable `provider`, `input_fn`, `output_fn`, `request_runner`, `zip_runner`, `solution_root`, `staging_dir`): staging is a temp dir (refused inside `Downloads`) holding `ToLlm.txt`, context requests and bundles.
- Limits: `max_auto_context_turns`, `max_consecutive_fix_attempts`. Context requests are sent without user approval; every ZIP (fix patches included) needs `[A]pprova`. No `advance`, commit or push by the bridge itself.
- Exit codes: `0` ok/clean stop, `1` error, `2` config, `3` ambiguous, `4` limit reached.
- CLI: `--config`, `--bundle` | `--prompt` (one required), `--system-file`, `--staging-dir`, `--non-interactive`. System instruction is empty unless `--system-file` is given.
- `process_context_request(request_path, ...) -> ContextRequestResult` (v1.14); `process_zip_file(zip_path, *, solution_root, history_dir, log_file, write_tolllm_log, on_log, exclude_env, timeout_s, stdin_devnull) -> ZipProcessResult` (v1.11). Log: `write_tolllm_log=False` no file; `log_file` set -> only that file; otherwise `Downloads\ToLlm.txt`. CLI: `--zip`, `--log-file`, `--no-tolllm-log` (+ `--request` on `process-from-llm.py`; `--request` with `--zip` exits `2`).
- `ContextBundler.exe` (verified in `3.2`): positional `<rootPath> <inputFile.md> [outputFile.md] [--stdout] [--base64]`, no `--request`; `--help` returns `1`.

### State, roles, propagation & plan edits (`tai-state.py`, `plan-apply.py`) `[IMPLEMENTATO]`
- `tai-state.py:99-117`: `KEYS` (`channel`, `role`, `tid`, `role-recover`, `solution-id`) + `tid-recover`; `BASE_ROLES` (`plan-executor`, `plan-definer`, `plan-updater`, `prepare-expert-system`, `expert-system`, `bug-hunter-killer`, `documenter`); `ADVANCE_ROLES` (`plan-executor`, `documenter[:<plug-in>]`); `NO_TASK_ROLES` (`plan-updater`, `plan-definer`, `prepare-expert-system`, `bug-hunter-killer`).
- `advance:442`: checks `propagated.py` (`S09` error if open destination missing in `.ai-context/propagated/<plan-alias>-<tid>.md`; `S10` warning if missing/closed), updates `tid`, prints `COMPLETED_TID`/`NEXT_TID`/`COMMIT_TAG` (`[<solution-id>-<alias>-<tid>]`); on `end` sets `role=prepare-expert-system`, `role-recover=expert-system`, empties `tid-recover`; `documenter` gets `DOCUMENTER_PLUGINS`.
- `enter-role:480` / `restore:508`: `bug-hunter-killer` saves `role-recover` + `tid-recover` (restored & cleared on `restore`); `prepare-expert-system` sets `role-recover=expert-system`; `guard_executor:468` (`S04`) blocks empty/`end`/invalid `tid`.
- `plan-apply.py:799`: validates candidate/edits with `extract-next-task`, guards completed tasks (direct edit allowed on current `tid` if handoff `## Done` absent/`none`; on `tid=end` every existing task is protected, additions allowed), supports `--init --archive-previous` (`prepare_archive_previous:392` -> `.ai-context/PianiCompletati/`), writes atomically, on `tid=end` emits `--role-recover expert-system` (a task added after `end` resumes `plan-executor`), prints `.\tais set`, `git add` (paths prefixed `../`, run from `.turbo-ai`), `git commit` (`--message`).

### Expert KB freshness (`expert_kb.py`) `[IMPLEMENTATO]`
- `kb_status` -> `missing` | `fresh` | `stale` from the baseline marker; `stale` only for commits touching logic/data (`is_noise` drops changelog, readme, plans, state/session files, KB files, docs); the commit introducing the marker is covered; no marker or unverifiable baseline = `stale`. Uncommitted changes are not considered.
- `startup-llm-session.py` (`resolve_expert_kb`, role `expert-system` only): includes the primary KB, never tool KBs; `K01` ERROR (missing) / WARNING (stale). CLI: `python artifacts\expert_kb.py`.

## 4. Status
- Multi-channel orchestration (`A` `1.1.0`, `AB` `4.0.0`, `B`, `C`, `G` `1.1.0`), AI Studio rename (`aistudio-rename` 1.2), Base64 governance+env precedence, `tai-state` FSM + `tid-recover`, `propagated` (TDM 1.5), `documenter` (7 plug-ins), `plan-apply --archive-previous`, `tail-watch` dedup/ANSI: `[IMPLEMENTATO]`.
- Channel G (`GeminiBridge` M1-M4, TurboAI `1.6.0`, TDM `1.5.3`): `[IMPLEMENTATO]`. Smoke test reale Gemini free tier (`gemini-helium`, `4.5`): `5/5` PASS (`S1`-`S5`, exit `0`, `leak=False`, `repo.ack=False`).
- `GeminiBridge` M5 (`5.1`-`5.4`, TurboAI `1.6.1`, TDM `1.5.3`): `[IMPLEMENTATO]` (uniform `Downloads` resolution via `downloads_path.py` across `plan-apply.py`, `startup-llm-session.py`, `aistudio-rename.py`, `list-files.py`).
- `ToolsTests/` Python `unittest`: `539` test / `24` file (`Gateway*`: `190` = Api `22`, Config `15`, Providers `18`, Gemini `27`, Pipeline `43`, Classifier `25`, Bridge `40` [`34` FSM + `6` E2E]; altri: `tai-state` `85`, `StartupSkills` `67`, `PlanRoles` `48`, `extract-next-task` `41`, `Propagated` `37`, `AiStudioRename` `30`, `TailWatch` `18`, `Downloads` `13`, `test_aistudio_x_python` `4`, `Rotation` `3`, `Unbundler` `3`; `test_process_to_llm_dedup.py`: `3` direct).
- `Tools/TAIGUI` (M5 web automation): `[CONGELATO / DEPRECATO - NON MANTENUTO]` (ToS ban risk).

## 5. Known issues & unknowns
1. No dedicated architecture/security docs for `.turbo-ai/artifacts/*.py` (partly covered by `.turbo-ai/docs/TurboAI.md`).
2. `ToolsTests/skill-verification` are LLM behavior tests, not part of the unit suite.
3. Channel G `Downloads` isolation covers orchestrator logging only: an approved ZIP script can still write `Downloads\ToLlm.txt` directly (`api_key_env` is excluded since `4.2`, with `stdin=DEVNULL` and `script_timeout_s`).
4. MitM file previews/diffs are truncated (`80` lines / `4000` chars); only the operational script is shown in full.
5. `ToolsTests/UnitTests/TailWatch/test_process_to_llm_dedup.py` calls `PZ.main()` without mocking `sys.argv`: run directly (`python <file>`) rather than `unittest discover -s/-p/-t`.