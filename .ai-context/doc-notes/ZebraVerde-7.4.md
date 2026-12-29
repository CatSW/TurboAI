tid: 7.4
## Cosa cambia
Confermato ContextBundler su net11.0: output identici a net10.0, test verdi, nessuna regressione oltre soglia.
## Per chi
developer
## File e comandi toccati
`Tools/ContextBundler/Benchmarks/Confronto-net11.md`; `bench_contextbundler.py` (invariato).
## Decisioni e motivo
Si tiene net11.0: large -29/-30%, medium -6/-8%, casi minimi +0,3/+1,7% (entro il rumore di 2,7%), exe +0,7%.
.NET 11 è STS, .NET 10 LTS: l'upgrade non estende il supporto.
## Documenti da aggiornare
Specifiche tecniche di ContextBundler (`02`, `02A`, `02B`), dove citano .NET 10; changelog.
