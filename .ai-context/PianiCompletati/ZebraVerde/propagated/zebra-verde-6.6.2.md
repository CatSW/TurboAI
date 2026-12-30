tid: 6.6.2
## TO 6.13, 6.14
- Header, solo se ci sono entry escluse, prima delle righe git: `# ExcludedEntries: <n>` seguita da una riga `#   <entry come nella richiesta> | <motivo>` per entry
- Motivi di esclusione: `fuori root`, `assoluto`, `mancante`, `binario`
- Header, solo se ci sono avvisi: `# SecretWarnings: <n>` seguita da una riga `#   <path> | <tipo> | riga <numero>` (mai il valore)
- Exit code: 0 ok (anche con soli avvisi segreti), 1 errore d'uso o input mancante, 2 bundle scritto con entry escluse
- BundleFormatVersion resta 3
- Limite: contenimento solo lessicale, junction e symlink interni alla root non vengono risolti
