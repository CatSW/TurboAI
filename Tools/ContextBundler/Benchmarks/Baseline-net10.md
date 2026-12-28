# ContextBundler - Baseline benchmark

- Data: 2026-12-28 23:50
- Macchina: AMD Ryzen 9 5900X 12-Core Processor; 24 thread; RAM 63.9 GB
- OS: Windows-11-10.0.26300-SP0; SDK: 11.0.101; Python 3.15.3
- Exe: 2825216 byte
- Run per caso: 30 + 1 warmup; passate: 2; seed 20261228
- Invocazione: `python Tools/ContextBundler/Benchmarks/bench_contextbundler.py <exe> [--runs N] [--passes N] [--report F] [--outputs DIR] [--reference DIR]`
- I casi non git pagano comunque il tentativo fallito di chiamare git.
- Picco memoria: working set del solo exe, figli git esclusi.

| Caso | Mediana P1 ms | p95 P1 ms | Mediana P2 ms | p95 P2 ms | Scarto mediane | Picco MiB |
|---|---:|---:|---:|---:|---:|---:|
| floor | 70.7 | 72.3 | 70.3 | 73.3 | 0.5% | 12.6 |
| floor-b64 | 70.4 | 71.9 | 70.4 | 72.3 | 0.1% | 12.6 |
| small | 73.7 | 74.7 | 73.8 | 75.2 | 0.2% | 14.2 |
| small-b64 | 74.1 | 75.3 | 74.1 | 74.6 | 0.1% | 14.5 |
| medium | 94.0 | 94.7 | 94.2 | 95.9 | 0.2% | 26.3 |
| medium-b64 | 95.9 | 96.6 | 95.8 | 96.9 | 0.1% | 29.1 |
| medium-git | 102.2 | 104.3 | 102.0 | 103.3 | 0.2% | 26.3 |
| medium-git-b64 | 103.5 | 104.4 | 103.6 | 105.8 | 0.2% | 29.1 |
| large | 417.3 | 420.2 | 418.9 | 422.7 | 0.4% | 111.3 |
| large-b64 | 438.8 | 441.8 | 439.0 | 443.6 | 0.1% | 164.8 |

- Rumore oltre il 10%: nessuno
- Confronto output: identici
