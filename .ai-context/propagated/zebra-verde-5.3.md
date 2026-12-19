tid: 5.3
plan: zebra-verde
## TO 5.7, 5.9
- Schema v1 dei profili provider (`ProviderProfileParser`), chiuso: una chiave sconosciuta è un errore, ogni novità richiede `schemaVersion` 2. Chiavi radice: `schemaVersion`, `providerName`, `chatUrl`, `allowedHosts`, `downloadDetection`, `uploadMechanism`, `promptControls`, `autoSendText`, `timeouts`. Obbligatorie: `schemaVersion`, `providerName`, `chatUrl`; tutte le altre hanno un default.
- `allowedHosts`: lista non vuota di host, portati in minuscolo e senza duplicati; se manca vale l'host di `chatUrl`. Il confronto in `ApprovalPolicy.IsHostAllowed` è esatto e senza distinzione di maiuscole.
- `autoSendText`: testo inviato con l'allegato, default `Allegato.`.
- `timeouts` (millisecondi, interi maggiori di zero): `stepMs` 8000, `streamEndDebounceMs` 1200, `artifactGraceMs` 4000.
- Altri default: `uploadMechanism.fileInputSelector` = `input[type="file"]`, `promptControls.inputSelector` = `textarea`, `promptControls.sendSelector` = `button[type="submit"]`. Opzionali (null se assenti): `uploadMechanism.openUploadSelector`, `promptControls.streamingIndicatorSelector`, `promptControls.completedIndicatorSelector`. I selettori CSS sono solo controllati come stringhe non vuote; le regex di `downloadDetection.attributePatterns` sono validate con Regex .NET. I default dei selettori generici vanno raffinati in 5.9.
- Cartelle: `providers` accanto all'eseguibile e `%LOCALAPPDATA%\TAIGUI\providers`; a parità di nome file vince la seconda, ma se è invalida resta la bundled e l'errore è riportato. Un file il cui nome inizia con `_` è un template (`IsTemplate`): caricato, non selezionabile. Ricarica a caldo con debounce di 500 ms ed evento `ProfilesChanged`; un file rotto non blocca gli altri.
