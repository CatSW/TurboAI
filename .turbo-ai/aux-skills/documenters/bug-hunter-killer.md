---
title: documenter-bug-hunter-killer
description: Technical documentation of the bug-hunter-killer role - urgent-bug suspension, tid-recover, restore and return through plan-apply
version: 1.1.0
updated: 2026-12-27
audience: LLM
mode: Documenter plug-in
---

# Documenter plug-in: bug-hunter-killer

Base rules of `documenter` apply unchanged. This plug-in adds content guidelines only and grants no extra write authority. SOLUTION_GOVERNANCE overrides apply only to the solution that declares them.

## Scope

Document only what the active `tid` covers. Verify every fact on the real files and on the `.ai-context/doc-notes/<Alias>-<tid>.md` notes listed under `##### Extra Startup Files`; never document from memory.

## Topics

- Role: isolated fix of an urgent bug or regression outside the current task; never advances the plan; skill `.turbo-ai/skills/default/bug-hunter-killer.md`, resolved by fallback for channels B, C and AB.
- Suspension: `.\tais enter-role bug-hunter-killer` saves `role-recover` and `tid-recover` (kept if already set); `tid` unchanged.
- Return: `.\tais restore` restores `role` and `tid` and empties both recover keys; into plan-executor it is refused (S04) if `tid` is `end`, empty or absent from the plan.
- Plan change during the fix: handoff `.ai-context/temp/for-plan-updater.md` with the suspended `tid`, then `.\tais set --role plan-updater --role-recover plan-executor`; the command printed by `plan-apply.py` clears `tid-recover` (return to plan-executor) or moves it to the new `tid` (return to bug-hunter-killer). `tid-recover` is never edited by hand.
- Startup: `startup-llm-session.py` accepts the suspended `tid` without false `N02`; outcomes traced as `[TAI-OUTCOME]`.

## Style

- Split by audience (`user`, `developer`, `both`); user commands as `.\tais <cmd>`, run from `.turbo-ai`; always backslash followed by `t`, never a TAB character.
- Short and factual; no AI, prompt or agentic references in client-solution docs; no commit hashes.
- One plug-in per documentation task; doc-notes follow plan-executor §4 (`.ai-context/doc-notes/<Alias>-<tid>.md`, one file per `(Alias, tid)`, never append, max 15 lines), and consumed input notes are moved to `.ai-context/doc-notes/processed/` on closure (without moving a note produced for the current task).
