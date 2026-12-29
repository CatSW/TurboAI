# ContextBundler - Confronto net10.0 / net11.0

- Data: 2026-12-29 09:03
- net10.0: commit 084e4df; net11.0: HEAD
- Ordine: net10, net11, net11, net10 (30 run per caso e passata)
- Exe: 2825216 -> 2845696 byte (+0.7%, soglia +10%)
- Rumore massimo fra passate in questa sessione: 2.7%
- Test net11.0: verdi
- Output (testo e Base64): identici

| Caso | net10 ms P1 / P2 | net11 ms P1 / P2 | Delta mediana | net10 MiB | net11 MiB |
|---|---:|---:|---:|---:|---:|
| floor | 70.0 / 71.3 | 72.2 / 71.4 | +1.6% | 12.6 | 12.7 |
| floor-b64 | 70.0 / 71.2 | 72.3 / 71.3 | +1.7% | 12.6 | 12.7 |
| small | 73.4 / 74.9 | 75.9 / 73.9 | +1.0% | 14.2 | 14.2 |
| small-b64 | 73.8 / 75.0 | 74.9 / 74.3 | +0.3% | 14.5 | 14.6 |
| medium | 93.7 / 95.1 | 86.7 / 87.5 | -7.7% | 26.3 | 26.4 |
| medium-b64 | 95.6 / 97.0 | 88.0 / 88.8 | -8.2% | 29.1 | 29.2 |
| medium-git | 101.6 / 102.8 | 96.0 / 95.4 | -6.4% | 26.3 | 26.4 |
| medium-git-b64 | 103.3 / 104.4 | 96.7 / 96.4 | -7.0% | 29.1 | 29.2 |
| large | 416.7 / 421.1 | 296.0 / 296.0 | -29.3% | 111.4 | 111.5 |
| large-b64 | 441.5 / 442.6 | 309.5 / 310.0 | -29.9% | 164.8 | 164.9 |

## Verdetto

Si tiene net11.0.

.NET 11 è STS e .NET 10 è LTS: l'upgrade non estende il supporto.
