---
description: Estrazione delle specifiche tecniche per porting (scelte implementative, runtime, vincoli e debito tecnico)
---

# Documenter Plug-in: Technical Specs

## Base rules

`documenter` rules apply unchanged and cannot be weakened. This plug-in adds content guidelines only and grants no extra write authority.

## Output

- `Documentation/Specifiche/02-Specifiche-Tecniche.md`: create or update this file as the primary technical specification; place any detailed referenced attachments (e.g. dependency tables, platform constraints, technical debt register) inside `Documentation/Specifiche/`.
- Link `Documentation/Specifiche/02-Specifiche-Tecniche.md` and every attachment inside `Documentation/Specifiche/` from `Documentation/00-Indice-Documentazione.md` (single index; never create parallel index files).
- One plug-in per task: if functional specifications are also needed, run `documenter:functional-specs` in a separate task.
- Write in the language of the existing product documentation (Italian if no product documentation exists yet).

## Scope

Implementation choices, runtime environment, formats, third-party dependencies, platform constraints, and technical debt of the existing or legacy solution, with explicit classification of what can change during a porting versus what is fixed by functional or external contracts.

## Contents

- Runtime and toolchain: language versions, target frameworks, build/packaging tools, execution model, and deployment layout.
- Libraries, formats, and protocols: internal modules, external packages (exact versions from manifests), serialization formats, encodings, and line-ending conventions.
- Platform and environment constraints: OS assumptions, filesystem/path handling, permissions, concurrency, IPC/network, and external tool dependencies (`File / Classe / Metodo`).
- Implementation choices and architecture mapping: key components, state management, configuration precedence, error handling, and logging mechanisms.
- Porting classification (mandatory): explicitly distinguish what is **modificabile durante un porting** (replaceable libraries, internal patterns, language idioms, runtime hosting) from **vincoli invarianti** inherited from `Documentation/Specifiche/01-Specifiche-Funzionali.md` or external compatibility contracts.
- Technical debt and known risks: fragile coupling, workarounds, missing validation, undocumented assumptions, and areas requiring attention before or during porting.

## Rules

- Verify every technical fact on the real code and manifests (`rg -n`, then targeted slices). Never invent; mark unverified items as `Da verificare`.
- Paths relative to the solution root; no line numbers, no commit hashes.
- State what was not inspected: a missing finding is not proof of absence.
- Keep the boundary with `01-Specifiche-Funzionali.md` explicit: never silently turn an implementation habit into an invariant functional requirement.
- Design reasons are reported only when found in project sources; never reconstruct intent.