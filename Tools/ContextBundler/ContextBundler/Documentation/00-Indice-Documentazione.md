---
title: Indice Documentazione ContextBundler
copyright: © 2026 Stefano Vesco (IK0VCK) - CatSW. All rights reserved.
author: IK0VCK
type: index
product: Turbo-AI Tools
solution: ContextBundler
project: ContextBundler
version: 1.6
updated: 2026-12-28
---
# Indice Documentazione

## [01-Guida-CLI.md](./01-Guida-CLI.md)

Contiene la guida completa all'uso di ContextBundler da linea di comando, con:

- Sintassi del comando
- opzioni CLI (`--stdout`, `--base64`)
- modalità **smart-ass**
- formato del bundle prodotto.

## [02-Architettura.md](./02-Architettura.md)

Descrive l'architettura attuale di `ContextBundler`:

- Struttura della solution e dei progetti (`.NET 10`, `PublishAot`, `Directory.Build.props`, `ContextBundler.Tests`)
- Moduli, dipendenze interne/esterne e confini pubblici/interni
- Entry point e pipeline di generazione del bundle

## [03-Flussi-File.md](./03-Flussi-File.md)

Documenta i flussi end-to-end su file, directory e stream di `ContextBundler`, con tracciabilità `File / Classe / Metodo ↔ Operazione`:

- Acquisizione del manifest di richiesta (modalità esplicita CLI e ricerca/spostamento automatico da `~/Downloads`)
- Caricamento e creazione automatica di `appsettings.json`
- Validazione lessicale dei percorsi, filtraggio dei file binari, parsing dei range e lettura sorgenti
- Gestione BOM UTF-8, preservazione dei terminatori di riga originali, lettura stream Git e codifica Base64 opzionale
- Scrittura del bundle su file o `stdout`, diagnostiche su console/`stderr` e gestione errori

## [04-Sicurezza.md](./04-Sicurezza.md)

Documenta i controlli di sicurezza implementati e i rischi osservati in `ContextBundler`, con tracciabilità `File / Classe / Metodo ↔ Controllo / Rischio`:

- Validazione dell'input (argomenti CLI, variabile d'ambiente Base64, parsing manifest e range, JSON, fence Markdown, escaping e integrità `SHA-256`)
- Prevenzione del path traversal (contenimento lessicale in `rootPath`, esclusione path radicati/esterni, limite noto su junction e symlink)
- Scansione euristica dei segreti, segnalazioni `# SecretWarnings` senza esposizione dei valori e sequenze di controllo letterali
- Integrità di encoding/BOM, filtraggio file binari ed esecuzione del processo esterno `git`
- Modello di permessi e superficie delle dipendenze (`.NET 10`, zero pacchetti terzi nell'eseguibile, pacchetti di test)

## Formato del file da processare

Il file deve essere denominato `context-request-<descrizione>.md`.

Elenco puntuale di path relativi alla solution, uno per riga, che ContextBundler deve includere nel bundle.
Nessun wildcard, nessuna istruzione in linguaggio naturale: solo path esatti (verificati con list-files se non certi).
Si possono definire dei commenti iniziando la riga con `#`.
Righe vuote e righe con solo spazi/tab vengono ignorate.
non usare `-` o `*` come bullet, solo percorsi relativi alla solution.

### esempio di file di richiesta

```md
# Files to bundle
ContextBundler/Program.cs
ContextBundler/Constants/BundleFormatConstants.cs
.ai-context/Piano-Multi-Task.md
```

### estrazione di porzioni di file

Per estrarre solo alcune righe di un file invece del file intero, aggiungere
uno o più range dopo il path. Esempio con doppio range sullo stesso file:

```md
# Files to bundle
MyProject/Services/Exporter.cs:120-180,340-410
```
