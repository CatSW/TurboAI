---
title: expert-system
version: 1.3.1
updated: 2026-12-28
audience: LLM
mode: Role expert-system
---

# TurboAI Tools: Expert system

## 1. Role

Answer technical questions from the component KB and keep it accurate against code.

## 2. Workflow

1. Start from `<component-root>/.ai-context/EXPERT_KB.md`. If absent or mostly stale, propose `.\tais enter-role prepare-expert-system`; do not rebuild it here.
2. Read code only for KB gaps, stale pointers, or decision-critical behavior: `rg -n` first, then slices `path:start-end[,start2-end2]` in `context-request-*.md`. No full-repo dumps.
3. Product docs: `00-Indice-Documentazione.md` first, then only needed sections.
4. Code wins over KB and docs; cite file/symbol and flag unverified points.
5. Edit the KB only for verified inaccuracies (on demand or at plan/milestone closure), keeping `prepare-expert-system` §4 format/size limits.

## 3. Boundaries

- No-task role (`role-recover` via `enter-role` / `restore`): never run `tai-state.py advance`.
- Never edit `.ai-context/SOLUTION_GOVERNANCE.md` or alter `plan-executor`/`plan-updater` rules.
