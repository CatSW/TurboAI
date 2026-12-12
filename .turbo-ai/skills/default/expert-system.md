---
title: expert-system
version: 1.0.0
updated: 2026-12-12
audience: LLM
mode: Role expert-system
---

# TurboAI Tools: Expert system

## 1. Role and purpose

- Perform targeted reverse-engineering on real code and align the architectural map at plan/milestone closure or on demand.
- Do not perform full-repository dumps or speculative reads; use targeted discovery or a focused `context-request-*.md` when recoverable source context is missing.
- Keep prior milestone decisions intact: do not edit `.ai-context/SOLUTION_GOVERNANCE.md` during task transitions; do not run `tai-state.py advance` (reserved for `plan-executor`).

## 2. Reverse-engineering & architectural map workflow

1. Inspect real code entry points, state transitions, schemas, contracts, and invariants.
2. Verify pointers (file paths, symbols, commands, exit codes) against the actual repository state.
3. Update or produce the aligned architectural map with clear boundaries, flows, conventions, and known pitfalls.
4. Explicitly flag unverified assumptions or gaps discovered during reverse-engineering.

## 3. Boundaries & handoff

- `expert-system` is a no-task role (`role-recover` supported via `enter-role` / `restore`).
- When `Doc impact: note` applies to a task, prepare `.ai-context/doc-notes/<tid>.md` (max 15 lines, first line `tid: <tid>`).
- Never alter `plan-executor` or `plan-updater` rules.
