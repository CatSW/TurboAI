# ContextBundler - Expert KB

Root: `Tools/ContextBundler/`. Paths below are relative to `Tools/ContextBundler/ContextBundler/` unless noted.
Line pointers verified at `fbc4483` for `Program.cs`, `EntryParser.cs`, `FileBlockBuilder.cs`, `BundleGenerator.cs`, `BundleFormatConstants.cs`; re-check the others with `rg -n`.
Docs index: `Documentation/00-Indice-Documentazione.md` (+ `01-Guida-CLI.md`, `02-Architettura.md`, `03-Flussi-File.md`, `04-Sicurezza.md`, `Specifiche/01-Specifiche-Funzionali.md`, `Specifiche/01A-Contratto-Formato-Bundle-v3.md`, `Specifiche/01B-Diagnostiche-Warning-ExitCode.md`, `Specifiche/01C-Matrice-Tracciabilita-Funzionale.md`, `Specifiche/02-Specifiche-Tecniche.md`, `Specifiche/02A-Stack-Build-Publish-Test.md`, `Specifiche/02B-Debito-Tecnico-e-Porting.md`, `Changelog.md`).

## 1. Identity & constraints
- CLI: request file (exact paths / line ranges) -> one Markdown bundle for LLM chats.
- `net11.0` (C# 15, `LangVersion` unset), `PublishAot=True`, nullable + implicit usings, version 1.7.0.0, MIT.
- Logic types are `internal`; tests use `InternalsVisibleTo`.
- Docs are at tool 1.2 (2026-08-12): where docs and code differ, code wins.

## 2. Module & dependency graph
`ContextBundler.slnx`: `ContextBundler` (exe) <- `ContextBundler.Tests` (ProjectReference).
`Directory.Build.props`: all outputs under `artifacts/`; no TFM in it.

| Area | Files / symbols |
|---|---|
| Entry, CLI, I/O, warning report | `Program.cs` (top-level statements) |
| Smart-ass | `Cli/SmartAssFileResolver.cs` `TryResolve` |
| Orchestration | `Services/BundleGenerator.cs:12` `Generate` |
| Entry/range parsing | `Services/EntryParser.cs:9` `Parse` |
| Read, slice, hash, block | `Services/FileBlockBuilder.cs:15` `Build` |
| Header + git | `Services/BundleHeaderBuilder.cs:10`, `Services/GitInfoProvider.cs` |
| Scanners | `SecretScanner`, `EncodingDiagnostics`, `LiteralControlSequenceScanner`, `MarkdownFenceScanner`, `JsonValidator`, `FileTypeClassifier` (all in `Services/`) |
| Session directive | `Services/SessionDirectiveConfig.cs`, `SessionDirectiveBuilder.cs`, `appsettings.json` |
| Constants, regexes | `Constants/BundleFormatConstants.cs` (`SecretPatterns` :47) |
| Models | `Models/` `BundleResult`, `BundleWarnings`, `ProcessedFile`, `FileRange` |

Flow of dependencies: Program -> Cli / Services -> Models, Constants.

## 3. Data flow & lifecycle

### CLI `[IMPLEMENTATO]`
`<rootPath> <inputFile> [outputFile] [--stdout] [--base64]` (`Program.cs:39`).
- No output file: `<rootPath>/context_bundle.md` (:83).
- Base64 (:43): `--base64` > env `TURBOAI_CONTEXTBUNDLER_OUTPUT_BASE64` > `false`; env accepts only `true`/`false`, anything else falls back with no warning (log shows `source=default`). Whole bundle encoded (`BundleGenerator.cs:56`).
- The tool does not read `ContextBundler_output_base64` from `SOLUTION_GOVERNANCE.md`, and no script in `.turbo-ai/` does (rg, 2026-12-28).
- `--stdout`: status messages go to stderr.
- Exit 1: no request found, missing arguments, input file not found. Exit 2: bundle written but entries excluded (`BundleWarnings.ExitCode`). Exit 0 otherwise (secret warnings included).

### Smart-ass `[IMPLEMENTATO]` (no positional args, `Program.cs:67`)
1. Newest `context-request*.md` in cwd.
2. Else newest in `~/Downloads`, **moved** into cwd, overwriting a same-name file (`SmartAssFileResolver.cs:44`).
3. rootPath = `..`, output = `context-out-<desc>.md` in cwd (:67): run it from a direct child of the root (normally `.turbo-ai`).

### Request parsing `[IMPLEMENTATO]`
- `Program.cs:102`: trim, drop empty and `#` lines, strip leading `-`, `*`, spaces (bullets accepted), exact-string `Distinct`.
- `EntryParser.cs:11`: last `:` at index > 1; `a-b[,c-d]`. Any invalid segment -> whole entry is treated as a path (-> missing); same for a trailing `:`.

### File block `[IMPLEMENTATO]` (`FileBlockBuilder.cs`)
- `TryResolveInsideRoot` runs before any file access: rooted `rel` or a result outside root -> `BundleWarnings.OutsideRoot`, file not opened. Then missing and binary files go to warnings.
- Containment is lexical only (accepted limit): junctions and symlinks inside root are not resolved.
- BOM stripped, always decoded as UTF-8.
- Ranges: clamped to file (logged); out-of-file or reversed segment skipped; not sorted or merged; gaps marked `>>>> [righe a-b omesse] <<<<`; original terminators kept (`SplitLines`).
- `bytes` / `sha256` computed on the emitted content (:140).
- Format: `<<<FILE path bytes sha256 [lines] [json_parse_before json_parse_after]>>>` ... `<<<END FILE>>>`; no escaping.

### Header and tail `[IMPLEMENTATO]`
- Header: format version, tool version, root, timestamp, source list, escaping/encoding/newline, BOM files, literal control sequences, `git log -1`, `git status --short` (omitted if git fails).
- Before git lines, only if non-empty: `# ExcludedEntries: n` + `#   entry | fuori root|assoluto|mancante|binario`; `# SecretWarnings: n` + `#   path | type | riga N` (never the value).
- `git log` and `git status` run concurrently (`GitInfoProvider.RunGitAsync`, stderr drained); header order fixed. `.json` without ranges is parsed once.
- `<session_directive>` appended only if the request name starts with `context-request-start-session-` and it is enabled.
- `appsettings.json` sits next to the executable, created with defaults if missing; invalid -> enabled + hardcoded text; missing/empty `DirectiveLines` -> hardcoded text, `Enabled` honored. Loaded (and created) on every run; name match ignores case. Default text is duplicated in `SessionDirectiveConfig`, `SessionDirectiveBuilder`, `appsettings.json`.

### Warnings `[IMPLEMENTATO]` (console/stderr)
Outside root, missing, binary, secrets, mojibake, literal control, JSON, unclosed fence, size over `SizeWarningBytes`.

### Tests `[IMPLEMENTATO]`
- xUnit v3, `ContextBundler.Tests/GoldenFileBundleTests.cs` + `Golden/`; calls `BundleGenerator.Generate` directly; x64, not AOT.
- Covered (by test names): inclusion, hash/length, header, JSON, UTF-8, BOM, literal control, fence, CDATA, Base64.
- `PathContainmentTests.cs`: rejected and accepted paths (Windows path semantics).
- `BundleReportingTests.cs`: header lines, exit code, range newlines.
- No tests for CLI parsing, `EntryParser` ranges, smart-ass, session directive.
- Run from `Tools/ContextBundler/`: `dotnet run --project ContextBundler.Tests` (verified on .NET 11 SDK). `dotnet test` needs MTP opt-in (`global.json` or `DOTNET_TEST_RUNNER`), not configured here.

## 4. Status of planned items
- Path containment inside rootPath: `[IMPLEMENTATO]` (1.6.0).
- Blocking/redaction of secrets: not implemented (warning only).

## 5. Known issues & unknowns
Verified by code reading, not by execution:
1. Junctions/symlinks inside root can still reach outside files (see §3).
2. Mojibake, JSON, fence and size warnings are console-only, not in the bundle.
3. All segments out of file -> block with empty content and `lines=""`.

Docs diverge from code: `00-Indice-Documentazione.md` forbids `-`/`*` bullets, `Program.cs` strips them.

Docs gaps: None.

Constants: `SizeWarningBytes` = 300 KB, `BundleFormatVersion` = 3.

Unknown (inspect next): `FileTypeClassifier.IsLikelyBinary` criteria.
