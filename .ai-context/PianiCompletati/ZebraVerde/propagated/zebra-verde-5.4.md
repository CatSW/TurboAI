tid: 5.4
plan: zebra-verde
## TO 5.9, 5.10, 5.11, 5.12
- Variante CDP funzionante: `nodeId` (`DOM.getDocument`, `DOM.querySelector`, poi `DOM.setFileInputFiles` con `files` e `nodeId`), senza `DOM.enable`. `--selftest upload` la verifica su file fino a 25 MiB.
- `DOM.enable` non serve. Resta nel fallback di `Uploader`, che prova in ordine `nodeId`, `nodeId+DOM.enable`, `objectId`, `objectId+DOM.enable` e si ferma alla prima variante che popola davvero l'input; una volta chiamato, `DOM.enable` resta attivo per la sessione CDP.
- `Uploader.UploadAsync(string cssSelector, string absolutePath)` (shell, `internal`) restituisce `UploadResult(bool Success, string? Variant, IReadOnlyList<string> Attempts)`. Il percorso deve essere assoluto e il file esistere (`ArgumentException`, `FileNotFoundException`); dopo la chiamata verifica dal DOM `files.length == 1` e il nome del primo file.
- Limite di dimensione osservato: nessuno fino a 25 MiB (`ShellOptions.MaxArtifactBytes`), il valore usato dalla prova informativa `LIMIT-PROBE` del selftest.
