tid: 6.6.2
## Cosa cambia
Header del bundle con entry escluse e avvisi segreti; exit code 2 con entry escluse; newline originali nei range.
## Per chi
both
## File e comandi toccati
ContextBundler: BundleHeaderBuilder, FileBlockBuilder, SecretScanner, BundleWarnings, Program, BundleReportingTests.
## Decisioni e motivo
Exit 2: nessun chiamante legge l'exit code. BundleFormatVersion resta 3: righe additive.
## Documenti da aggiornare
01-Guida-CLI.md già aggiornata; specifica del formato bundle e TDM se citano header o exit code.
