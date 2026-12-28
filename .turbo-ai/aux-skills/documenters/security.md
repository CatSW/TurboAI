---
description: Documentazione di sicurezza (validazione input, path traversal, segreti, permessi, dipendenze)
---

# Documenter Plug-in: Security

## Base rules

`documenter` rules apply unchanged and cannot be weakened. This plug-in adds content guidelines only and grants no extra write authority.

## Output

- `Documentation/nn-Sicurezza.md`: reuse the existing file for this topic, otherwise take the next free `nn`; keep its entry in `00-Indice-Documentazione.md`.
- Write in the language of the existing product documentation.

## Scope

Security controls present in the code and risks observed. This is documentation, not a security audit or certification; say so in the document.

## Traceability

| File / Classe / Metodo | Controllo / Rischio | Tipo (`Controllo` o `Rischio`) | Area | Evidenza / Nota |

Areas, each one covered or explicitly marked as not applicable / not inspected:

- Input validation (including injection and deserialization).
- Path traversal (user or external data used in paths, archive extraction).
- Secrets and credentials (storage, loading, logging).
- Permissions, authentication and authorization.
- Dependencies (versions from manifests; a vulnerability is stated only with a verified advisory or scanner output).

## Rules

- Every row is verified on the real code (`rg -n`, then targeted slices). Never invent; mark unverified items as `Da verificare`.
- Paths relative to the solution root; no line numbers, no commit hashes.
- State what was not inspected: a missing finding is not proof of absence.
- Never copy secret values, tokens or connection string passwords: cite only location and type.
- No exploit steps. Do not fix code: report risks to the user.
