---
title: prepare-expert-system
copyright: "© 2026 Stefano Vesco (IK0VCK) - CatSW. All rights reserved."
author: IK0VCK
version: 1.3.1
updated: 2026-12-28
audience: LLM
mode: Role prepare-expert-system
---

# TurboAI Tools: Prepare expert system

## 1. Purpose

Produce a dense, LLM-only knowledge base with exact file/symbol pointers, so questions are answered without reverse engineering the whole solution.

## 2. Reading

- Start from `Documentation/` (index first), then project files and entry point.
- `rg -n` first, then slices `path:start-end[,start2-end2]` in `context-request-*.md`. No full dumps, no speculative reads.
- Code wins over docs; report divergences.

## 3. Documentation gaps and `documenter`

After reading `Documentation/`, before any broad code reading:
- If it is absent or does not cover an area needed by the KB (architecture, data/file flows, security, contracts/specs, or stale versus the code), list the specific gaps.
- Propose `.\tais enter-role documenter:<plug-in> --recover prepare-expert-system`, or planning the missing `documenter` tasks. The user decides.
- Read code directly instead when that is cheaper in tokens than writing and reading the document, or the user declines.
- Propose a document only if its expected reuse repays its token cost.

## 4. Knowledge base

- Path: `<component-root>/.ai-context/EXPERT_KB.md`, one per component; consumed by `expert-system` and `documenter`.
- Under 180 lines; tables/bullets, no narrative. Keep only what pays for its tokens.
- Mandatory sections:
  1. **Identity & constraints**: scope, runtime/language targets, governance constraints.
  2. **Module & dependency graph**: modules/projects, dependency direction, entry points, forbidden boundaries.
  3. **Data flow & lifecycle**: inputs/outputs, state transitions, execution lifecycle, contracts.
  4. **Status**: every feature is `[IMPLEMENTATO]` (verified in code) or `[PIANIFICATO - NON ASSUMERE ESISTENTE]`.
  5. **Known issues & unknowns**: bugs, limits, open points, pointers to inspect next.
- `.NET` multi-project: group by `.sln`/`.slnx` folders and `.csproj`; show `ProjectReference` direction, `Directory.Build.props` / `Directory.Packages.props`, target frameworks, DI boundaries, cross-project contracts; no per-file class lists. Apply status tags per project/capability.

## 5. Boundaries

- Do not edit `.ai-context/SOLUTION_GOVERNANCE.md`; do not run `tai-state.py advance` (`plan-executor` only); do not alter `plan-executor` / `plan-updater` rules.
- `Doc impact: note`: write `.ai-context/doc-notes/<Alias>-<tid>.md` (`<Alias>` from `## Active Plan`), never append, max 15 lines: `tid: <tid>`, `## Cosa cambia`, `## Per chi`, `## File e comandi toccati`, `## Decisioni e motivo`, `## Documenti da aggiornare`.
