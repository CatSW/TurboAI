---
title: Indice Documentazione ContextBundler
copyright: © 2026 Stefano Vesco (IK0VCK) - CatSW. All rights reserved.
author: IK0VCK
type: index
product: Turbo-AI Tools
solution: ContextBundler
project: ContextBundler
version: 1.7
updated: 2026-12-29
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

- Struttura della solution e dei progetti (`.NET 11`, `PublishAot`, versione `1.7.0.0`, `Directory.Build.props`, `ContextBundler.Tests`)
- Moduli, dipendenze interne/esterne e confini pubblici/interni (contenimento lessicale dei percorsi e avvio parallelo di `git`)
- Entry point, flusso di generazione del bundle e motivazione della scelta sequenziale (no-go sulla pipeline a stadi e micro-ottimizzazioni adottate)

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

## Specifiche

### [Specifiche/01-Specifiche-Funzionali.md](./Specifiche/01-Specifiche-Funzionali.md)

Contratto funzionale invariante (indipendente dalla tecnologia) di `ContextBundler`:

- Scopo, attori e confini del sistema (`In scope` / `Out of scope`)
- Capacità funzionali e casi d'uso (`CU-01` .. `CU-09`)
- Regole di dominio e invarianti (`RI-01` .. `RI-12`)
- Allegati di dettaglio:
  - [Specifiche/01A-Contratto-Formato-Bundle-v3.md](./Specifiche/01A-Contratto-Formato-Bundle-v3.md) — Manifest, configurazione `appsettings.json`, variabile d'ambiente Base64, header `BundleFormatVersion 3`, blocchi `<<<FILE ...>>>`, marcatore di omissione, `<session_directive>` e modalità Base64
  - [Specifiche/01B-Diagnostiche-Warning-ExitCode.md](./Specifiche/01B-Diagnostiche-Warning-ExitCode.md) — Exit code (`0`, `1`, `2`), instradamento `stdout`/`stderr`, esclusioni (`assoluto`, `fuori root`, `mancante`, `binario`), scansione segreti, diagnostiche euristiche e classificazione `LangMap`
  - [Specifiche/01C-Matrice-Tracciabilita-Funzionale.md](./Specifiche/01C-Matrice-Tracciabilita-Funzionale.md) — Matrice di tracciabilità `RF-01` .. `RF-18` verso sorgenti/test e dichiarazione dell'ambito non ispezionato

### [Specifiche/02-Specifiche-Tecniche.md](./Specifiche/02-Specifiche-Tecniche.md)

Specifiche tecniche implementative di `ContextBundler` per porting e manutenzione:

- Runtime `.NET 11` (`net11.0`, STS), compilazione `PublishAot`, suite `xUnit v3` / `Microsoft.Testing.Platform`, benchmark comparativo (`net10.0` vs `net11.0` e post-ottimizzazioni) e verdetto sull'upgrade
- Librerie BCL/NuGet, compatibilità Native AOT (`JsonNode`, `[GeneratedRegex]`) e convenzioni CRLF/LF/UTF-8
- Vincoli di piattaforma/ambiente, scelte architetturali e classificazione esplicita tra vincoli invarianti e aspetti modificabili nel porting
- Allegati di dettaglio:
  - [Specifiche/02A-Stack-Build-Publish-Test.md](./Specifiche/02A-Stack-Build-Publish-Test.md) — Configurazione `.slnx`, `Directory.Build.props`, `.csproj`, `FolderProfile.pubxml`, `appsettings.json`, dipendenze, verifica CRLF/LF/UTF-8 su disco e suite di benchmark (`Benchmarks/bench_contextbundler.py`)
  - [Specifiche/02B-Debito-Tecnico-e-Porting.md](./Specifiche/02B-Debito-Tecnico-e-Porting.md) — Matrice di classificazione porting (`Invariante` vs `Modificabile`) e registro puntuale del debito tecnico (`DT-01` .. `DT-14`, voci aperte, parziali e chiuse)

## Formato del file da processare

Il file deve essere denominato `context-request-<descrizione>.md`.

Elenco puntuale di path relativi alla solution, uno per riga, che ContextBundler deve includere nel bundle.
Nessun wildcard, nessuna istruzione in linguaggio naturale: solo path esatti (verificati con list-files se non certi).
Si possono definire dei commenti iniziando la riga con `#`.
Righe vuote e righe con solo spazi/tab vengono ignorate.
Non usare `-` o `*` come bullet (eventuali prefissi `-` o `*` vengono comunque rimossi in fase di lettura dal parser), solo percorsi relativi alla solution.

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
