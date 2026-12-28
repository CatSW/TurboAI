---
description: Documentazione dei flussi su file (lettura, scrittura, trasformazione, encoding/BOM, gestione errori)
---

# Documenter Plug-in: File flows

## Base rules

`documenter` rules apply unchanged and cannot be weakened. This plug-in adds content guidelines only and grants no extra write authority.

## Output

- `Documentation/nn-Flussi-File.md`: reuse the existing file for this topic, otherwise take the next free `nn`; keep its entry in `00-Indice-Documentazione.md`.
- Write in the language of the existing product documentation.

## Scope

Files and directories the software reads, writes, transforms, moves or deletes: configuration, input, output, logs, temporary files, imports and exports.

## Traceability

| File / Classe / Metodo | Operazione | File o pattern trattato | Encoding / BOM | Gestione errori |

- `Operazione`: `Lettura`, `Scrittura`, `Trasformazione`, `Spostamento`, `Cancellazione`.
- Encoding and BOM: state what the code sets; if it relies on a runtime default, say so and name the default only if verified for the target runtime. Line endings when relevant.
- Error handling: missing file, locks, partial writes, atomic replace, retries, cleanup; write "nessuna" when none exists.
- Describe each end-to-end flow (source, transformations, destination), with a Mermaid diagram only if it adds clarity.
- If there is no file I/O, state it explicitly and list what was searched.

## Rules

- Every row is verified on the real code (`rg -n`, then targeted slices). Never invent; mark unverified items as `Da verificare`.
- Paths relative to the solution root; no line numbers, no commit hashes.
- State what was not inspected: a missing finding is not proof of absence.
