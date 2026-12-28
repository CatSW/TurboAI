---
description: Documentazione database (schema, tabelle, relazioni, indici, vincoli, migrazioni e query/procedure critiche)
---

# Documenter Plug-in: Database

## Base rules

`documenter` rules apply unchanged and cannot be weakened. This plug-in adds content guidelines only and grants no extra write authority.

## Output

- `Documentation/nn-Database.md`: reuse the existing file for this topic, otherwise take the next free `nn`; keep its entry in `00-Indice-Documentazione.md`.
- Write in the language of the existing product documentation.

## Scope and focus

- Document database architecture and schema in a clear, accurate and reproducible way for developers and operators.
- Cover tables/collections, columns/fields, primary/foreign keys, unique/check constraints, indexes, views, stored procedures/functions and migration/seed flow when present in the codebase.

## Traceability

One row per database operation found in the code:

| Operazione | Oggetto DB | Query / stored procedure | File | Classe | Metodo |

- `Operazione` is exactly one of `Lettura`, `Inserimento`, `Modifica`, `Cancellazione`; a statement doing more than one (MERGE, upsert, multi-statement procedure) gets one row per operation.
- Include ORM calls, raw SQL, stored procedures, scripts, migrations and seeds; for dynamic SQL name the builder method and the parts that vary.
- DB-side effects (triggers, cascades, procedure bodies) are listed only if their source is available; otherwise mark `Da verificare`.
- If the solution has no database layer, the document states exactly "nessun layer DB", lists what was searched and contains no schema or operation tables.

## Guidelines

- Base every entity, column, type, relation and constraint strictly on verified project files and schemas; mark unknown or unverified details explicitly rather than guessing.
- Highlight data integrity rules, transactional boundaries, performance-critical indexes and migration ordering or rollback considerations.
- State what was not inspected: a missing finding is not proof of absence.
- Keep documentation free of AI, prompt or agentic workflow references.
