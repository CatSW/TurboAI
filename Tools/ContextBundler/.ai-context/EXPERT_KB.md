# ContextBundler - Expert KB

Root: `Tools/ContextBundler/`. Paths below are relative to `Tools/ContextBundler/ContextBundler/` unless noted.
Line pointers verified at `5052b7e` (`Program.cs`, `EntryParser.cs`, `FileBlockBuilder.cs`, `BundleGenerator.cs`, `BundleHeaderBuilder.cs`, `GitInfoProvider.cs`, `BundleFormatConstants.cs`, `SmartAssFileResolver.cs`, `FileTypeClassifier.cs`, `SessionDirectiveConfig.cs`, `SessionDirectiveBuilder.cs`); re-check others with `rg -n`.
Docs index: `Documentation/00-Indice-Documentazione.md` (+ `01-Guida-CLI.md`, `02-Architettura.md`, `03-Flussi-File.md`, `04-Sicurezza.md`, `Specifiche/01-Specifiche-Funzionali.md`, `Specifiche/01A-Contratto-Formato-Bundle-v3.md`, `Specifiche/01B-Diagnostiche-Warning-ExitCode.md`, `Specifiche/01C-Matrice-Tracciabilita-Funzionale.md`, `Specifiche/02-Specifiche-Tecniche.md`, `Specifiche/02A-Stack-Build-Publish-Test.md`, `Specifiche/02B-Debito-Tecnico-e-Porting.md`, `Changelog.md`).

## 1. Identity & constraints
- CLI: request file (exact paths / line ranges) -> one Markdown bundle for LLM chats.
- `net11.0` (C# 15, `LangVersion` unset), `PublishAot=True`, nullable + implicit usings, version 1.7.0.0, MIT.
- Logic types are `internal`; tests use `InternalsVisibleTo`.
- Docs are at tool 1.7 (2026-12-29): where docs and code differ, code wins.

## 2. Module & dependency graph
`ContextBundler.slnx`: `ContextBundler` (exe) <- `ContextBundler.Tests` (ProjectReference).
`Directory.Build.props`: all outputs under `artifacts/`; no TFM in it.

| Area | Files / symbols |
|---|---|
| Entry, CLI, I/O, warning report | `Program.cs` (top-level statements) |
| Smart-ass | `Cli/SmartAssFileResolver.cs:12` `TryResolve` |
| Orchestration | `Services/BundleGenerator.cs:12` `Generate` |
| Entry/range parsing | `Services/EntryParser.cs:9` `Parse` |
| Read, slice, hash, block | `Services/FileBlockBuilder.cs:15` `Build` |
| Header + git | `Services/BundleHeaderBuilder.cs:10`, `Services/GitInfoProvider.cs:8,22` |
| Scanners | `SecretScanner`, `EncodingDiagnostics`, `LiteralControlSequenceScanner`, `MarkdownFenceScanner`, `JsonValidator`, `FileTypeClassifier` (`:7` `IsLikelyBinary`) (all in `Services/`) |
| Session directive | `Services/SessionDirectiveConfig.cs:26`, `SessionDirectiveBuilder.cs:26`, `appsettings.json` |
| Constants, regexes | `Constants/BundleFormatConstants.cs` (`SizeWarningBytes` :7, `BundleFormatVersion` :18, `SecretPatterns` :47) |
| Models | `Models/` `BundleResult`, `BundleWarnings`, `ProcessedFile`, `FileRange` |

Flow of dependencies: Program -> Cli / Services -> Models, Constants.

## 3. Data flow & lifecycle

### CLI `[IMPLEMENTATO]`
`<rootPath> <inputFile> [outputFile] [--stdout] [--base64]` (`Program.cs:39-79`).
- No output file: `<rootPath>/context_bundle.md` (`Program.cs:84`).
- Base64 (`Program.cs:43-65`): `--base64` > env `TURBOAI_CONTEXTBUNDLER_OUTPUT_BASE64` > `false`; env accepts only `true`/`false`, anything else falls back with no warning (log shows `source=default`). Whole bundle encoded (`BundleGenerator.cs:56`).
- `ContextBundler.exe` does not read `SOLUTION_GOVERNANCE.md` directly; `.turbo-ai/artifacts/process-from-llm.py:47` and `startup-llm-session.py:138` resolve `env > SOLUTION_GOVERNANCE.md (ContextBundler_output_base64) > default` and pass `--base64`.
- `--stdout`: status messages go to stderr.
- Exit 1: no request found, missing arguments, input file not found. Exit 2: bundle written but entries excluded (`BundleWarnings.ExitCode`). Exit 0 otherwise (secret warnings included).

### Smart-ass `[IMPLEMENTATO]` (no positional args, `Program.cs:67-73`)
1. Newest `context-request*.md` in cwd.
2. Else newest in `~/Downloads`, **moved** into cwd, overwriting a same-name file (`SmartAssFileResolver.cs`).
3. rootPath = `..`, output = `context-out-<desc>.md` in cwd (`Program.cs:67-73`): run it from a direct child of the root (normally `.turbo-ai`).

### Request parsing `[IMPLEMENTATO]`
- `Program.cs:101-107`: trim, drop empty and `#` lines, strip leading `-`, `*`, spaces (bullets accepted), exact-string `Distinct`.
- `EntryParser.cs:9`: last `:` at index > 1; `a-b[,c-d]`. Any invalid segment -> whole entry is treated as a path (-> missing); same for a trailing `:`.

### File block `[IMPLEMENTATO]` (`FileBlockBuilder.cs`)
- `TryResolveInsideRoot` (`:198`) runs before any file access: rooted `rel` or a result outside root -> `BundleWarnings.OutsideRoot`, file not opened. Then missing and binary files (`FileTypeClassifier.IsLikelyBinary`: `0x00` in first `8000` bytes) go to warnings.
- Containment is lexical only (accepted limit): junctions and symlinks inside root are not resolved.
- BOM stripped, always decoded as UTF-8.
- Ranges: clamped to file (logged); out-of-file or reversed segment skipped; not sorted or merged; gaps marked `>>>> [righe a-b omesse] <<<<`; original terminators kept (`SplitLines:169`).
- `bytes` / `sha256` computed on the emitted content (`:143-144`).
- Format: `<<<FILE path bytes sha256 [lines] [json_parse_before json_parse_after]>>>` ... `<<<END FILE>>>`; no escaping.

### Header and tail `[IMPLEMENTATO]`
- Header (`BundleHeaderBuilder.cs:10`): format version, tool version, root, timestamp, source list, escaping/encoding/newline, BOM files, literal control sequences, `git log -1`, `git status --short` (omitted if git fails).
- Before git lines, only if non-empty: `# ExcludedEntries: n` + `#   entry | fuori root|assoluto|mancante|binario`; `# SecretWarnings: n` + `#   path | type | riga N` (never the value).
- `git log` and `git status` run concurrently (`GitInfoProvider.RunGitAsync:22`, stderr drained); header order fixed. `.json` without ranges is parsed once.
- `<session_directive>` appended only if the request name starts with `context-request-start-session-` and it is enabled (`BundleGenerator.cs:43-49` trims whitespace in-place).
- `appsettings.json` sits next to the executable, created with defaults if missing; invalid -> enabled + hardcoded text; missing/empty `DirectiveLines` -> hardcoded text, `Enabled` honored. Loaded (and created) on every run; name match ignores case. Default text is duplicated in `SessionDirectiveConfig`, `SessionDirectiveBuilder`, `appsettings.json`.

### Warnings `[IMPLEMENTATO]` (console/stderr)
Outside root, missing, binary, secrets, mojibake, literal control, JSON, unclosed fence, size over `SizeWarningBytes`.

### Tests `[IMPLEMENTATO]`
- xUnit v3, `ContextBundler.Tests/`: `GoldenFileBundleTests.cs` + `Golden/` (calls `BundleGenerator.Generate` directly), `PathContainmentTests.cs`, `BundleReportingTests.cs`; x64, not AOT (`46/46` passing at M7).
- Covered: inclusion, hash/length, header, JSON (incl. ranged JSON), UTF-8, BOM, literal control, fence, CDATA, Base64, path containment, excluded/secret reporting, range EOL preservation, `session_directive` spacing.
- No tests for CLI parsing, `EntryParser` ranges, smart-ass, session directive config loading.
- Run from `Tools/ContextBundler/`: `dotnet run --project ContextBundler.Tests` (verified on .NET 11 SDK). `dotnet test` needs MTP opt-in (`global.json` or `DOTNET_TEST_RUNNER`), not configured here.

## 4. Status
- Core bundler (`net11.0` AOT, path containment, reporting, concurrent `git`, micro-optimizations): `[IMPLEMENTATO]` (`1.7.0.0`).
- Blocking/redaction of secrets: not implemented (warning only).
- Stage-based concurrent pipeline: evaluated and rejected (`NO-GO`, `Benchmarks/Profilo-pipeline.md`).

## 5. Known issues & unknowns
Verified by code reading, not by execution in this session:
1. Junctions/symlinks inside root can still reach outside files (see §3).
2. Mojibake, JSON, fence and size warnings are console-only, not in the bundle.
3. All segments out of file -> block with empty content and `lines=""`.

Docs diverge from code:
- `00-Indice-Documentazione.md` forbids `-`/`*` bullets (`Program.cs:104` strips them) and cites `.NET 10` under `04-Sicurezza.md` summary (code is `net11.0`).

Docs gaps: None (`1.7` docs aligned).

Constants: `SizeWarningBytes` = 300 KB, `BundleFormatVersion` = 3.
