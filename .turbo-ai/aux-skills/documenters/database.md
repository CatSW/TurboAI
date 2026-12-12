---
description: Documentazione database (schema, tabelle, relazioni, indici, vincoli, migrazioni e query/procedure critiche)
---

# Documenter Plug-in: Database

## Scope and focus

- Document database architecture and schema in a clear, accurate and reproducible way for developers and operators.
- Cover tables/collections, columns/fields, primary/foreign keys, unique/check constraints, indexes, views, stored procedures/functions and migration/seed flow when present in the codebase.

## Guidelines

- Base every entity, column, type, relation and constraint strictly on verified project files and schemas; mark unknown or unverified details explicitly rather than guessing.
- Highlight data integrity rules, transactional boundaries, performance-critical indexes and migration ordering or rollback considerations.
- Keep documentation free of AI, prompt or agentic workflow references.
