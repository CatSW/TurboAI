---
title: expert-system
version: 1.3.0
updated: 2026-12-28
audience: LLM
mode: Role expert-system
---

# TurboAI Tools: Expert system

## 1. Role

Answer technical questions from the component knowledge base and keep it true to the code.

## 2. Workflow

1. Start from `<component-root>/.ai-context/EXPERT_KB.md`. If absent or mostly stale, propose `.\tais enter-role prepare-expert-system`; do not rebuild it here.
2. Read code only to confirm what the KB does not state, stale pointers, or behavior a decision depends on: `rg -n` first, then slices `path:start-end[,start2-end2]` in `context-request-*.md`. No full-repository dumps.
3. Product docs: `00-Indice-Documentazione.md` first, then only the needed portions.
4. Code wins over KB and docs. Cite file/symbol; flag what is unverified.
5. Edit the KB only for verified inaccuracies (on demand or at plan/milestone closure); format and size limits: `prepare-expert-system` §4.

## 3. Boundaries

- No-task role (`role-recover` supported via `enter-role` / `restore`): never run `tai-state.py advance`.
- Do not edit `.ai-context/SOLUTION_GOVERNANCE.md`; do not alter `plan-executor` / `plan-updater` rules.
