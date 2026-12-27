---
title: Changelog TAIGUI
copyright: "© 2026 Stefano Vesco (IK0VCK) - CatSW. All rights reserved."
author: IK0VCK
type: changelog
product: Turbo-AI Tools
solution: TAIGUI
project: TAIGUI
license: MIT
updated: 2026-12-27
---
# Changelog TAIGUI

Redatto seguendo le convenzioni di [Keep a Changelog](https://keepachangelog.com/it-IT/1.1.0/)

## [Unreleased]

> ATTENZIONE: TAIGUI e relativa milestone M5 sono stati sospesi e congelati perchè potrebbero violare i contratti con possibile ban profilo! Tali limiti sono pensati contro crawler ed usi intensivi non contro questo tool che sarebbe utile solo sul free-tier dove i limiti di token non consentirebbero un abuso reale. Però per come sono state scritte le regole si potrebbe incorrere nel ban.

### Fixed

- Verifica dell'upload basata sull'evento `change`: riconosciuto il successo anche quando la pagina azzera l'input, niente più allegati duplicati

### Changed

- [5.8] L'avvio normale con `--root` non valida mostra un messaggio ed esce con codice 2

### Added

- [5.8] Pannello laterale della shell (320 px accanto al browser): selettore del provider con ricarica a caldo dei profili ed errori di validazione nel log, riga di stato di TurboAI (canale, ruolo, task) letta in sola lettura da `tai-state.json`, indicatore del watcher aggiornato ogni 15 secondi, interruttore 1-Click / Full Autopilot (quest'ultimo disabilitato)
- [5.8] Sezione "In attesa di approvazione" con nome, tipo, dimensione e voci dello ZIP, e pulsanti "Approva ed Esegui" e "Rifiuta"
- [5.8] Log scorrevole degli ultimi 500 eventi con orario e fonte
- [5.8] Allerta "In attesa di risposta utente": suono, cornice ambra di 6 px con banda testuale e lampeggio nella barra delle applicazioni
- Macchina a stati del turno di chat (`TurnStateMachine`): stati `Idle`, `Streaming`, `AwaitingUserDecision` e `AutomationDegraded`. Conferma la fine della risposta con debounce, attende gli artefatti per un periodo di tolleranza e, se non ne arrivano, passa in attesa della decisione dell'utente.
- `DomBridge`: script iniettato nella pagina del provider che segnala inizio e fine dello streaming e l'invio dell'utente; accetta messaggi solo dagli host consentiti del profilo.
- `PromptDriver`: scrive e invia il prompt tramite i selettori del profilo, con timeout per passo e segnalazione dello stato degradato.

- `ContextOutWatcher` e `ToLlmWatcher` (Core): eventi `ContextOutReady` e `ToLlmUpdated` dopo la stabilità del file (2 s, come `from-llm-watcher.py`); `ToLlmResult` (`Unknown`, `Ok`, `Failed`) dalla riga `RISULTATO:` di `plan-apply.py` (5.6).
- `IWatcherProbe` (Core) e `WmiWatcherProbe` (shell, WMI con ripiego su PowerShell) per sapere se `from-llm-watcher.py` è in esecuzione (5.6).
- Gate dei download: la shell intercetta i download della chat, classifica gli artefatti e li instrada (context-request in automatico, ZIP e script in attesa di conferma, tetto 25 MB, solo host del profilo attivo).
- Nuovo selftest: `--selftest download --downloads <cartella temporanea>`.
- Upload di file locali in un `<input type="file">` tramite `DOM.setFileInputFiles` (`Uploader`): sequenza `nodeId`, con fallback a `DOM.enable` e a `objectId`, e verifica dal DOM.
- Selftest `--selftest upload` con pagina `selftest/upload-test.html`: variante `nodeId` verificata su file fino a 25 MiB.
- Profili provider in formato JSON (schema v1): caricamento da `providers` accanto all'eseguibile e da `%LOCALAPPDATA%\TAIGUI\providers` (la seconda prevale a parità di nome file), validazione per file e chiave senza bloccare gli altri profili, ricarica a caldo senza ricompilare né ripubblicare
- `providers/_template.json`: profilo di esempio con selettori segnaposto
- Scaffold iniziale della solution `TAIGUI.slnx` (.NET 11, C# 15) con `Directory.Build.props` (`artifacts/`), `TAIGUI.Core`, shell desktop WPF `TAIGUI` (`Microsoft.Web.WebView2` 1.0.4370.26, `--root`, `--selftest-start`, user data in `%LOCALAPPDATA%\TAIGUI\WebView2`) e `TAIGUI.Tests` (xUnit v3).
- Launcher di sviluppo `.turbo-ai/taigui.cmd` (v1.0).
- `ShellOptions` in `TAIGUI.Core` per parsing di `--root`, `--downloads` e `--selftest`, risoluzione della cartella `Downloads` e calcolo dei percorsi derivati.
- `ArtifactClassifier` in `TAIGUI.Core` (con relativi test in `TAIGUI.Tests`) per la classificazione case-insensitive degli artefatti (`ContextRequest`, `FromLlmZip`, `FromLlmScript`, `FromCScript`, `Unknown`) e la normalizzazione dei nomi adornati.

---  

[@IK0VCK]: https://github.com/IK0VCK

### Deprecated

- **Sviluppo di TAIGUI interrotto**: annullato il resto della milestone M5. I termini consumer di Anthropic vietano l'accesso automatizzato a claude.ai (salvo API key o permesso esplicito); i termini Google vietano l'accesso automatizzato contrario al robots.txt, che per AI Studio esclude `/app` e `/prompts/`. Senza automazione il valore residuo non giustifica altro sviluppo. Il codice resta in `Tools/TAIGUI/` non mantenuto: non usare upload, compilazione, invio o lettura DOM automatici sulle chat web.
