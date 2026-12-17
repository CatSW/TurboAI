---
title: Changelog TAIGUI
copyright: "© 2026 Stefano Vesco (IK0VCK) - CatSW. All rights reserved."
author: IK0VCK
type: changelog
product: Turbo-AI Tools
solution: TAIGUI
project: TAIGUI
license: MIT
updated: 2026-12-17
---
# Changelog TAIGUI

Redatto seguendo le convenzioni di [Keep a Changelog](https://keepachangelog.com/it-IT/1.1.0/)

## [Unreleased]

### Added

- Scaffold iniziale della solution `TAIGUI.slnx` (.NET 11, C# 15) con `Directory.Build.props` (`artifacts/`), `TAIGUI.Core`, shell desktop WPF `TAIGUI` (`Microsoft.Web.WebView2` 1.0.4370.26, `--root`, `--selftest-start`, user data in `%LOCALAPPDATA%\TAIGUI\WebView2`) e `TAIGUI.Tests` (xUnit v3).
- Launcher di sviluppo `.turbo-ai/taigui.cmd` (v1.0).
- `ShellOptions` in `TAIGUI.Core` per parsing di `--root`, `--downloads` e `--selftest`, risoluzione della cartella `Downloads` e calcolo dei percorsi derivati.
- `ArtifactClassifier` in `TAIGUI.Core` (con relativi test in `TAIGUI.Tests`) per la classificazione case-insensitive degli artefatti (`ContextRequest`, `FromLlmZip`, `FromLlmScript`, `FromCScript`, `Unknown`) e la normalizzazione dei nomi adornati.

---  

[@IK0VCK]: https://github.com/IK0VCK
