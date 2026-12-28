---
description: Documentazione dell'architettura (moduli, confini, dipendenze, entry point e flussi principali)
---

# Documenter Plug-in: Architecture

## Base rules

`documenter` rules apply unchanged and cannot be weakened. This plug-in adds content guidelines only and grants no extra write authority.

## Output

- `Documentation/nn-Architettura.md`: reuse the existing file for this topic, otherwise take the next free `nn`; keep its entry in `00-Indice-Documentazione.md`.
- Write in the language of the existing product documentation.

## Scope

Solution structure as built, not as intended.

## Contents

- Modules / projects: responsibility, type, target runtime, path of the project file or root folder.
- Boundaries: layers, process and network boundaries, external systems, public contracts.
- Dependencies: internal references and relevant third-party packages with versions taken from the manifests; report cycles and boundary violations.
- Entry points: executables, services, jobs, endpoints, CLI commands, with `File / Classe / Metodo`.
- Main flows: per flow, trigger and ordered steps, each with `File / Classe / Metodo` and the operation performed.
- Mermaid diagrams only for verified relations.

## Rules

- Every row is verified on the real code (`rg -n`, then targeted slices). Never invent; mark unverified items as `Da verificare`.
- Paths relative to the solution root; no line numbers, no commit hashes.
- State what was not inspected: a missing finding is not proof of absence.
- Design reasons are reported only when found in the project sources; never reconstruct intent.
