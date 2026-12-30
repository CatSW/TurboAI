---
title: prepare-expert-system
copyright: "© 2026 Stefano Vesco (IK0VCK) - CatSW. All rights reserved."
author: IK0VCK
version: 1.4.1
updated: 2026-12-30
audience: LLM
mode: Role prepare-expert-system
---

# TurboAI Tools: Prepare expert system

## 1. Purpose

Build a dense, LLM-only knowledge base with exact file/symbol pointers to answer questions without whole-repo reverse engineering.

## 2. Reading

- First, unless the user asked for a forced rebuild: have the user run `python artifacts\expert_kb.py | Set-Clipboard -PassThru` (from `.turbo-ai`). On `fresh`, do not rebuild: propose `.\tais restore` (if `role-recover` = `expert-system`) or `.\tais enter-role expert-system`.
- Start from `Documentation/` (index first), then project files and entry point.
- `rg -n` first, then slices `path:start-end[,start2-end2]` in `context-request-*.md`. No full dumps or speculative reads.
- Code wins over docs; report divergences.

## 3. Documentation gaps and `documenter`

After `Documentation/` and before broad code reads:
- If absent, stale, or missing areas needed by the KB (architecture, data/file flows, security, contracts/specs), list the gaps.
- Propose `.\tais enter-role documenter:<plug-in> --recover prepare-expert-system` or planning `documenter` tasks; user decides.
- Read code directly if cheaper in tokens than writing/reading the doc or if the user declines. Propose a doc only when reuse repays its token cost.

## 4. Knowledge base

- Path: `<component-root>/.ai-context/EXPERT_KB.md`, one per component; under 180 lines; tables/bullets, no prose.
- Baseline marker (one line, mandatory): `<!-- expert-kb-baseline: <sha> -->`, `<sha>` = `HEAD` the KB was verified against; update it at every generation/refresh and commit it together with the KB. The commit that introduces it counts as covered.
- Mandatory sections:
  1. **Identity & constraints**: scope, runtime/language targets, governance constraints.
  2. **Module & dependency graph**: modules/projects, dependency direction, entry points, forbidden boundaries.
  3. **Data flow & lifecycle**: I/O, state transitions, execution lifecycle, contracts.
  4. **Status**: `[IMPLEMENTATO]` (code-verified) or `[PIANIFICATO - NON ASSUMERE ESISTENTE]`.
  5. **Known issues & unknowns**: bugs, limits, open points, next pointers.
- `.NET` multi-project: group by `.sln`/`.slnx` folders and `.csproj`; show `ProjectReference` direction, `Directory.Build.props` / `Directory.Packages.props`, TFMs, DI boundaries, cross-project contracts, status per project/capability; no per-file class lists.

## 5. Boundaries

- Never edit `.ai-context/SOLUTION_GOVERNANCE.md`, run `tai-state.py advance` (`plan-executor` / `documenter[:<plug-in>]` only), or alter `plan-executor`/`plan-updater` rules.
- `Doc impact: note`: write `.ai-context/doc-notes/<Alias>-<tid>.md` (`<Alias>` from `## Active Plan`), never append, max 15 lines: `tid: <tid>`, `## Cosa cambia`, `## Per chi`, `## File e comandi toccati`, `## Decisioni e motivo`, `## Documenti da aggiornare`.
