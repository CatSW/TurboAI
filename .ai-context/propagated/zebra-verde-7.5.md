tid: 7.5
## TO 7.6
- Verdetto 7.5: NO-GO sulla pipeline a stadi, ArrayPool/Span e backpressure (guadagno massimo su medium circa 15,3 ms, 17,6%).
- Interventi ammessi, solo micro-ottimizzazioni: (1) git log e status in parallelo, drenando stderr in GitInfoProvider.RunGit; (2) un solo parse JSON per file .json senza range; (3) con session directive, trim finale su fileBlocks senza ToString().TrimEnd().
- Soglia: per riaprire la pipeline serve su medium un guadagno raggiungibile di almeno 50 ms e almeno il 20%; per le micro-ottimizzazioni non è fissata una soglia di guadagno, l'output deve restare identico.
- Dettagli: Tools/ContextBundler/Benchmarks/Profilo-pipeline.md
