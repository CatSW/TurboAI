---
description: Estrazione delle specifiche funzionali da solution esistenti o legacy (contratto invariante per porting)
---

# Documenter Plug-in: Functional Specs

## Base rules

`documenter` rules apply unchanged and cannot be weakened. This plug-in adds content guidelines only and grants no extra write authority.

## Output

- `Documentation/Specifiche/01-Specifiche-Funzionali.md`: create or update this file as the primary functional contract; place any detailed referenced attachments (e.g. input/output contracts, domain rules, encodings/diagnostics, record layouts) inside `Documentation/Specifiche/`.
- Link `Documentation/Specifiche/01-Specifiche-Funzionali.md` and every attachment inside `Documentation/Specifiche/` from `Documentation/00-Indice-Documentazione.md` (single index; never create parallel index files).
- One plug-in per task: if technical specifications are also needed, run `documenter:technical-specs` in a separate task.
- Write in the language of the existing product documentation (Italian if no product documentation exists yet).

## Scope

Observable system behavior, business rules, and input/output contracts extracted from the existing or legacy solution, expressed independently of stack, language, frameworks, or libraries so the specification serves as an invariant contract during a porting.

## Contents

- System purpose and boundaries: actors, responsibilities, and what is inside or outside scope.
- Functional capabilities and use cases: triggers, preconditions, main behavior, alternative paths, and postconditions.
- Input and output contracts: data structures, formats, validation rules, side effects, and guarantees (use dedicated attachments in `Documentation/Specifiche/` for large schemas or record layouts).
- Domain rules and invariants: calculations, constraints, state transitions, and ordering rules that any reimplementation must preserve.
- Encodings, diagnostics, and error semantics: externally visible error classes, exit/status semantics, and recovery expectations.
- Traceability matrix (separate section or attachment): map each functional requirement to verified source evidence (`File / Classe / Metodo` or `File / Funzione`) without letting implementation details dictate the functional wording.

## Rules

- Express every requirement in stack-agnostic, technology-independent terms so it remains valid across a porting to a different runtime or language.
- Verify every requirement on the real code (`rg -n`, then targeted slices). Never invent behavior; mark unverified or ambiguous behavior as `Da verificare`.
- Source references in traceability use paths relative to the solution root; no line numbers, no commit hashes.
- State what was not inspected: a missing finding is not proof of absence.
- Design or business reasons are reported only when found in project sources or existing docs; never reconstruct intent.