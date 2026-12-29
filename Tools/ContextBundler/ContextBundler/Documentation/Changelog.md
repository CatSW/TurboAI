---
title: Changelog ContextBundler
copyright: "© 2026 Stefano Vesco (IK0VCK) - CatSW. All rights reserved."
author: IK0VCK
type: changelog
product: Turbo-AI Tools
solution: ContextBundler
project: ContextBundler
license: MIT
updated: 2026-12-29
---
# Changelog ContextBundler

Redatto seguendo le convenzioni di [Keep a Changelog](https://keepachangelog.com/it-IT/1.1.0/)

## [Unreleased]

### Changed

- `git log` e `git status` vengono eseguiti in parallelo
- ridotte le elaborazioni ripetute: un solo parse per i file `.json` inclusi per intero e meno copie in memoria con la session directive

### Fixed

- lo stderr di `git` viene letto, evitando un possibile blocco con output molto lungo

## [1.7.0] - 2026-12-29

### Changed

- aggiornamento a .NET 11 (`net11.0`, C# 15) con pubblicazione Native AOT

## [1.6.0] - 2026-12-27

### Security

- le entry della context-request con path assoluti, radicati o che escono da `rootPath` (`..`) vengono rifiutate con un avviso in console e il file non viene aperto

### Added

- l'header del bundle elenca le entry escluse (`# ExcludedEntries`) e gli avvisi sui possibili segreti (`# SecretWarnings`: path, tipo, riga), senza riportarne il valore

### Changed

- exit code `2` quando almeno una entry è esclusa; il bundle viene scritto comunque
- gli avvisi sui segreti in console indicano la riga, una segnalazione per ogni riga interessata

### Fixed

- gli estratti a range conservano i terminatori di riga originali (CRLF, LF, CR, misti)

## [1.5.0] - 2026-12-10

- aggiornamento pacchetti nuget
- supporto alle tag <item> al posto delle tag <next_task> in riferimento a `.ai-context/Piano-Multi-Task.md`

## [1.4.0] - 2026-08-21

- T8.1_Estemporaneo - ContextBundler: session directive block + appsettings.json

## [1.3.0] - 2026-08-19

- scrive anche TurboAiWorkingRoot
- Configurable ContextBundler output mode

## [1.2.0] - 2026-08-12

### Added

- T2.3: test per l’opzione `--base64` (flag false/true, validità base64, round-trip decode). Rimosso warning xUnit2020 (`Assert.Fail`).
- T2.2: conversione reale dell’output in base64 quando è presente `--base64` (UTF-8 → `Convert.ToBase64String` standard senza line-break). Compatibile con `--stdout`.
- T2.1: gestione opzione CLI `--base64` (parsing, passaggio fino a `BundleResult.ToBase64`). Conversione reale dell’output in base64 demandata a T2.2.

### Changed

- version 1.2
- aggiornata Documentation
- aggiornato pacchetto nuget in progetto di test
- T1.2 Rimosso l'escaping di `<`/`>` in `[LT]`/`[GT]` introdotto in v1.1 (T1.2): il contenuto dei file torna a essere inserito nel bundle senza alterazioni. Aggiornato di conseguenza il test golden sul CDATA XML e rimossa la nota ormai obsoleta in `00-Indice-Documentazione.md`.
- T1.1 Ripristinati i delimitatori di fence dei blocchi file nel bundle da `[[[FILE ...]]]`/`[[[END FILE]]]` a `<<<FILE ...>>>`/`<<<END FILE>>>` (T1.1). L'escaping di `<`/`>` nel contenuto (`[LT]`/`[GT]`) resta invariato per ora, verrà ripristinato in T1.2.

## [1.1.0] - 2026-08-11

### Changed

- escaping dei caratteri < e > in [LT] e [GT] nei file XML
- fence dei file con [[[ e ]]] per evitare che il parser di alcuni chat tools li interpreti come tag XML

## [1.0.0] - 2026-08-09

### Added
- primo rilascio pubblico del tool

---  

[@IK0VCK]: https://github.com/IK0VCK
