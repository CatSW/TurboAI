tid: 7.2
## Cosa cambia
Aggiunti benchmark riproducibile di ContextBundler e baseline net10.0 (commit di partenza bb203c9).
Test: rimosso il blocco `None Update` che impediva la copia di `Golden/testo-italiano.txt` (3 test falliti su build pulita; ora 44/44).
## Per chi
developer
## File e comandi toccati
`Tools/ContextBundler/Benchmarks/bench_contextbundler.py`, `Benchmarks/Baseline-net10.md`, `ContextBundler.Tests.csproj`
`python Tools/ContextBundler/Benchmarks/bench_contextbundler.py <exe>`
## Decisioni e motivo
30 run per caso (con 15 il p95 coincide col massimo); percorso dataset fisso in TEMP per confrontare gli output.
## Documenti da aggiornare
`Specifiche/02A-Stack-Build-Publish-Test.md` (sezione benchmark)
