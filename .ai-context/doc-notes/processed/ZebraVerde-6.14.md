# Doc-Note: ZebraVerde-6.14 (ContextBundler — Specifiche Funzionali)

- **Ruolo**: `documenter:functional-specs`
- **Data**: 2026-12-28

## Artefatti prodotti / aggiornati

- Creato `Tools/ContextBundler/ContextBundler/Documentation/Specifiche/01-Specifiche-Funzionali.md` (contratto funzionale invariante stack-agnostic: scopo/confini, casi d'uso `CU-01`..`CU-09`, invarianti `RI-01`..`RI-12`, riepilogo contratti e diagnostiche).
- Creato `Tools/ContextBundler/ContextBundler/Documentation/Specifiche/01A-Contratto-Formato-Bundle-v3.md` (manifest, normalizzazione, `appsettings.json`, `TURBOAI_CONTEXTBUNDLER_OUTPUT_BASE64`, header completo `BundleFormatVersion 3` incluse `# ExcludedEntries` e `# SecretWarnings`, blocchi `<<<FILE ...>>>`, marcatore di omissione, `<session_directive>`, Base64).
- Creato `Tools/ContextBundler/ContextBundler/Documentation/Specifiche/01B-Diagnostiche-Warning-ExitCode.md` (exit code `0`/`1`/`2`, stream `stdout`/`stderr`, esclusioni `assoluto`/`fuori root`/`mancante`/`binario`, 6 pattern segreti senza esposizione del valore, diagnostiche euristiche e classificazione estensioni).
- Creato `Tools/ContextBundler/ContextBundler/Documentation/Specifiche/01C-Matrice-Tracciabilita-Funzionale.md` (matrice `RF-01`..`RF-18` verso codice e test senza numeri di riga né commit hash, più ambito non ispezionato).
- Aggiornato `Tools/ContextBundler/ContextBundler/Documentation/00-Indice-Documentazione.md` collegando `Specifiche/01-Specifiche-Funzionali.md` e tutti e tre gli allegati.
- Aggiornati i puntatori/gap documentali in `Tools/ContextBundler/.ai-context/EXPERT_KB.md`.

## Note per `6.15` (`documenter:technical-specs`)

- Dettagli tecnici intenzionalmente separati e lasciati a `02-Specifiche-Tecniche.md`: runtime `.NET 10`, `PublishAot=True`, `JsonNode` / `JsonDocument`, `[GeneratedRegex]`, `AppContext.BaseDirectory`, `ProcessStartInfo` per `git`, `Environment.NewLine` vs `\n` nell'assemblaggio EOL misto, semantica path Windows di `TryResolveInsideRoot`, e assenza di `try/catch` su alcune operazioni I/O (`SmartAssFileResolver`, lettura/scrittura file in `Program.cs`/`FileBlockBuilder.cs`).
- Discrepanze pregresse osservate in `Tools/ContextBundler/.ai-context/EXPERT_KB.md` (da segnalare all'utente, non modificate direttamente per vincolo di ruolo): la riga `Docs are at tool 1.2 (2026-08-12)` e la voce `Unknown (inspect next): FileTypeClassifier.IsLikelyBinary criteria.` risultano superate dallo stato reale di codice e documentazione 1.6.
