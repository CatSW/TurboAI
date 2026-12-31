---
title: Changelog TurboAI
copyright: "© 2026 Stefano Vesco (IK0VCK) - CatSW. All rights reserved."
author: IK0VCK
type: changelog
product: Turbo-AI Tools
license: MIT
updated: 2026-12-31
---
# Changelog TurboAI

Redatto seguendo le convenzioni di [Keep a Changelog](https://keepachangelog.com/it-IT/1.1.0/)

## [1.6.1] - 2026-12-31

### Added

- [GeminiBridge-5.3] Unit test per la risoluzione di `Downloads` reindirizzata e regressione completa `ToolsTests/`: `24` file, `539` test totali (`Downloads`: `13`, `Gateway*`: `190`), `0` fallimenti, `0` errori; `test_process_to_llm_dedup.py` verificato direttamente (`rc=0`, `3` test PASS)

### Changed

- [GeminiBridge-5.1] `.turbo-ai/artifacts/plan-apply.py` (`1.9`) e `.turbo-ai/artifacts/startup-llm-session.py` (`2.11`) adottano `downloads_path.get_downloads_path()` (caricato via `_load_sibling`) per risolvere `ToLlm.txt` con supporto alle redirezioni di `Downloads` su Windows; `plan-apply.py` preserva la precedenza di `TURBOAI_TOLLM_PATH` (caricando `downloads_path.py` solo se assente) e `startup-llm-session.py` crea `TO_LLM_PATH.parent` in `main()` prima della scrittura; aggiornato `ToolsTests/UnitTests/PlanRoles/test_plan_roles.py` (`1.4`, `downloads_path.py` in `TOOLS`); verifiche `PlanRoles` (`48` test, PASS) e `StartupSkills` (`58` test, PASS)
- [GeminiBridge-5.2] `.turbo-ai/artifacts/aistudio-rename.py` (`1.2`: `default_downloads()`) e `.turbo-ai/artifacts/list-files.py` (`3.1`: `get_downloads_dir()`, rimosso `ctypes`/`SHGetKnownFolderPath`, preservati ritorno `str` e `RuntimeError` se assente) delegano a `downloads_path.get_downloads_path()` tramite loader locale `importlib.util.spec_from_file_location` con riuso di `sys.modules["downloads_path"]`; verifica `ToolsTests/UnitTests/AiStudioRename/test_aistudio_rename.py` (`30` test, PASS)
- [GeminiBridge-5.4] Chiusura milestone M5 e taglio release `TurboAI 1.6.1`: rimosso il debito §5.1 in `.ai-context/EXPERT_KB.md` e allineate versioni reali, dipendenze verso `downloads_path.py`, baseline (`df1cbf9`) e conteggi di `ToolsTests/`; allineato `.turbo-ai/Readme.md` (`versione-turbo-ai: 1.6.1`); verificata la coerenza di `.turbo-ai/docs/TurboAI.md` (`TDM-version: 1.5.3` invariata, nessun riferimento obsoleto alla risoluzione di `Downloads`); archiviate `.ai-context/doc-notes/GeminiBridge-5.1.md` e `.ai-context/doc-notes/GeminiBridge-5.2.md` in `.ai-context/doc-notes/processed/`

## [1.6.0] - 2026-12-31

### Added

- [GeminiBridge-1.1] Specifica del canale `G` (`.ai-context/spec/channel-g-contract.md`): FSM MitM del Gateway, classificazione delle risposte, contratto dei plugin provider, `gateway-config.json` senza segreti e confini di sicurezza
- [GeminiBridge-1.3] Skill di canale `.turbo-ai/skills/G/turbo-core.md` (`1.0.0`, vendor-neutral), con ruoli base ereditati da `skills/default/`
- [GeminiBridge-2.1] `.turbo-ai/artifacts/provider_api.py` (`1.0`, solo stdlib): dataclass `ProviderRequest` e `ProviderResponse` (con `provider_steps`), eccezioni tipizzate (`ProviderError`, `AuthError`, `RateLimitError` con `retry_after_s`, `TransientError`, `FatalError`), `redact()` (`[REDACTED]` su segreti espliciti, `x-goog-api-key`, `Authorization`, `Bearer`, `?key=`/`&key=`) e `call_with_retry()` (backoff `min(2**attempt, 60)` o `retry_after_s`); suite `ToolsTests/UnitTests/GatewayApi` (`19` test)
- [GeminiBridge-2.2] `.turbo-ai/artifacts/gateway_config.py` (`1.0`) e `.turbo-ai/gateway-config.json` (non segreto, `free_tier_privacy_ack: false`): `load_gateway_config()` fail-fast (UTF-8 BOM, no chiavi duplicate/`NaN`/`Infinity`/sconosciute/segreti, validazione tipi e limiti senza esporre valori) e `get_api_key()` da variabile ambiente `api_key_env`; suite `ToolsTests/UnitTests/GatewayConfig` (`13` test)
- [GeminiBridge-2.3] `.turbo-ai/artifacts/provider_loader.py` (`1.0`) e `.turbo-ai/artifacts/providers/mock.py` (`1.0`): caricamento dinamico via `importlib.util` (`tai_provider_<provider>` in `sys.modules`, ripristino su errore, redazione eccezioni) con `api_key=""` per `mock` e `get_api_key()` per gli altri provider; `MockProvider` in memoria basato su `config["mock_script"]`; suite `ToolsTests/UnitTests/GatewayProviders` (`18` test)
- [GeminiBridge-2.4] `.turbo-ai/artifacts/providers/gemini.py` (solo stdlib, `urllib.request`): `GeminiProvider` e `create_provider()` per Gemini Interactions API stateless (`store: false`, header `x-goog-api-key`, `system_instruction` e `generation_config.thinking_level` opzionali, round-trip opaco `provider_steps`, obbligo `free_tier_privacy_ack: true`, parsing `status == "completed"`, `model_output` text e `usage`); test in `ToolsTests/UnitTests/GatewayGemini/test_gemini_payload.py`
- [GeminiBridge-3.3] `.turbo-ai/artifacts/gateway_classifier.py` (`1.0`): classificazione deterministica delle risposte nei `5` esiti del canale `G`, parsing rigoroso del bundle V3 e conversione in ZIP di staging, anteprime dei file; suite `ToolsTests/UnitTests/GatewayClassifier` (`25` test)
- [GeminiBridge-3.4] `.turbo-ai/artifacts/gateway-bridge.py` (`1.0`): runner MitM a FSM esplicita con approvazione obbligatoria di ogni ZIP, context-request automatiche e fix-after-fail limitati, staging e log isolati, redazione dei segreti; opzioni `--config`, `--bundle`/`--prompt`, `--system-file`, `--staging-dir`, `--non-interactive`; suite `ToolsTests/UnitTests/GatewayBridge` (`19` test FSM)
- [GeminiBridge-3.5] Wrapper `.turbo-ai/gateway-bridge.cmd` (UTF-8) e `4` test end-to-end offline (`GatewayBridge`: `23` test totali; suite `Gateway*`: `156` test)
- [GeminiBridge-4.5] Smoke test reale end-to-end del canale `G` su Gemini free tier (`gemini-helium`): `5/5` scenari PASS (`S1` `TEXT_ONLY_STOP`, `S2` `CONTEXT_REQUEST_AUTO`, `S3` `ZIP_DELIVERY_MITM` `[A]`, `S4` `ZIP_DELIVERY_MITM` `[R:]`, `S5` `USER_QUESTION_STOP`; exit `0`, `leak=False`, `.turbo-ai/gateway-config.json` con `free_tier_privacy_ack: false`)
- [Fuori piano] Skill di canale `.turbo-ai/skills/A/turbo-core.md` (`1.1.0`): agente autonomo che esegue il ciclo dei task TurboAI, con transizioni di stato, staging e commit riservati all'utente

### Changed

- [GeminiBridge-1.2] `aaa-startup-llm-session.cmd` (`1.7`): sul canale `G` non avvia `from-llm-watcher`, `tail-watch` né il banner `ToLlm.txt` (riattivabili con `--with-watchers` o `TAI_FORCE_WATCHERS=1`); test `StartupSkills` e `tai-state` estesi
- [GeminiBridge-2.1] Emendato `.ai-context/spec/channel-g-contract.md`: aggiunti `provider_steps` in `ProviderRequest`/`ProviderResponse`, `retry_after_s` in `RateLimitError`, `thinking_level` opzionale e vincoli plugin `gemini` (`store: false`, `free_tier_privacy_ack: true`)
- [GeminiBridge-2.5] `.turbo-ai/artifacts/providers/gemini.py` (`1.1`): mappatura errori HTTP (`401`/`403` e `400` con `API_KEY_INVALID` -> `AuthError`, `429` -> `RateLimitError` con `Retry-After` intero ASCII >= 0, `408`/`5xx`/timeout/rete -> `TransientError`, altri -> `FatalError`), redazione e troncamento body a `500` caratteri, soppressione chaining (`from None`) e retry via `call_with_retry()` con `sleep` iniettabile; suite `ToolsTests/UnitTests/GatewayGemini` (`27` test totali)
- [GeminiBridge-3.1] `process-zip-and-scripts-from-llm.py` (`1.10`): API importabile `process_zip_file()` con esito strutturato `ZipProcessResult`, flag `--zip`, `--log-file`, `--no-tolllm-log` e validazione ZIP rafforzata; senza flag invariato il flusso su `Downloads`; suite `ToolsTests/UnitTests/GatewayPipeline/test_process_zip_api.py` (`16` test)
- [GeminiBridge-3.2] `process-from-llm.py` (`1.13`): API importabile `process_context_request()` con esito strutturato `ContextRequestResult`, flag `--request`, `--zip`, `--log-file`, `--no-tolllm-log` e delega ZIP con path esplicito; suite `ToolsTests/UnitTests/GatewayPipeline/test_process_from_llm_api.py` (`15` test)
- [GeminiBridge-4.1] Delivery V3 del canale `G` senza `bytes=`/`sha256=` lato modello (`.turbo-ai/skills/G/turbo-core.md` `1.1.0`, `.ai-context/spec/channel-g-contract.md` §3; verifica mantenuta se presenti) e separazione tra redazione letterale (`redact_secrets`) e a pattern (`redact_patterns`, `redact` retrocompatibile) in `provider_api.py` (`1.1`) e `gateway-bridge.py` (`1.1`) per non corrompere codice/anteprime MitM (`GatewayApi`: `22` test)
- [GeminiBridge-4.2] Guardrail opzionali sottoprocessi (`exclude_env`, `timeout_s`, `stdin_devnull`, `kill_process_tree()`, timeout `exit 124`) in `process-zip-and-scripts-from-llm.py` (`1.11`) e `process-from-llm.py` (`1.14`); chiave opzionale `script_timeout_s` (default `600`) in `gateway_config.py` (`1.1`); il bridge `G` esclude `api_key_env`, imposta `stdin=DEVNULL` e applica `script_timeout_s` (`GatewayConfig`: `15`, `GatewayPipeline`: `43`)
- [GeminiBridge-4.4] `gateway-bridge.py` (`1.4`): gestione `Ctrl+C` (`exit 0` su `provider.send`/verifica sensibile/CLI, `exit 1` con terminazione albero processi e avviso di possibile modifica parziale su `ContextBundler`/script), cleanup staging dei soli file creati dalla run (conservati `ToLlm.txt` redatto, ZIP non applicato in `--non-interactive` e file preesistenti) e avviso privacy `GEMINI_PRIVACY_WARNING` con `provider == "gemini"` (`GatewayBridge`: `34` test FSM + `6` E2E = `40`)
- [GeminiBridge-4.6] Avanzamento `TDM-version` a `1.5.3` e taglio release `TurboAI 1.6.0`: allineati `.turbo-ai/docs/TurboAI.md`, `.turbo-ai/Readme.md` (`versione-turbo-ai: 1.6.0`) e `.ai-context/EXPERT_KB.md` (canali `A`, `AB`, `B`, `C`, `G`, smoke test `4.5`, conteggi test reali), archiviate le `8` doc-notes `GeminiBridge` (`1.1`–`1.3`, `4.1`–`4.5`) in `.ai-context/doc-notes/processed/` e verificata la regressione `ToolsTests/` (`529` test su `24` file, `Gateway*`: `190` test)
- [Fuori piano] `.turbo-ai/skills/AB/turbo-core.md` (`4.0.0`): routing dell'esecutore `A`/`B`/automatico, regole di costruzione del prompt delegato, contratto di esecuzione e handoff, revisione e chiusura sul canale `B`

### Security

- [GeminiBridge-4.3] Gate MitM `SENSITIVE_CONTEXT_GATE` (`[A]pprova / [I]nterrompi`) in `gateway-bridge.py` (`1.3`) pre-bundler (denylist `.env`, `.env.*`, `secrets.json`, `appsettings*.json`, `*.pfx`, `*.pem`, `*.key`, `.git/`, `git check-ignore --stdin -z` fail-closed) e post-bundler su `# SecretWarnings` (solo path e avvisi redatti, mai valori); uscita pulita `exit 0` con `--non-interactive`; aggiornato `.ai-context/spec/channel-g-contract.md` (§2, §3, §7)

## [1.5.4] - 2026-12-30

### Added

- [ZebraVerde-7.11] Controllo di freschezza della KB primaria (`.turbo-ai/artifacts/expert_kb.py`, filtro anti-rumore, marker baseline), auto-inclusione della sola KB primaria per `expert-system` e diagnostica `K01` in `startup-llm-session.py` (`2.9`); skill `expert-system` (`1.4.0`: registro adattivo, canale attivo, autodiagnosi), `prepare-expert-system` (`1.4.0`: nessuna rigenerazione se `fresh`) e `turbo-core` Channel C (`2.4.3`: AI Studio con Code Execution ON)
- [ZebraVerde-7.10] Supporto `--archive-previous` in `plan-apply.py --init` per archiviare in `.ai-context/PianiCompletati/` il piano uscente (`Piano-Multi-Task-<old-alias>.md`), l'eventuale cartella `.ai-context/<old-alias>/` e i relativi file `.ai-context/propagated/<old-plan-alias>-*.md` (con validazione preventiva contro missing/conflitti e inclusione nel `git add` di `PROSSIMO PASSO`), aggiornamento di `plan-definer.md` (path operativo `.ai-context/Piano-Multi-Task.md`), test in `ToolsTests/UnitTests/PlanRoles/test_plan_roles.py` e documentazione in `.turbo-ai/docs/TurboAI.md`

### Changed

- [ZebraVerde-7.14] A fine piano `tai-state.py advance` (`2.4`) passa automaticamente a `prepare-expert-system` con `role-recover=expert-system` ed elenca i plug-in per `documenter`; `plan-apply.py` (`1.7`) allinea il comando di stato su `tid=end` e riapre il piano su `plan-executor` quando vengono aggiunti task; skill `plan-executor` (`1.8.0`), `documenter` (`1.4.0`), `prepare-expert-system` (`1.4.1`), test, `.turbo-ai/docs/TurboAI.md` ed `EXPERT_KB.md` aggiornati
- [ZebraVerde-7.12] Risoluzione unica della cartella `Downloads` (`.turbo-ai/artifacts/downloads_path.py`: Registro Windows con fallback) per `from-llm-watcher.py` (`1.8`), `process-from-llm.py` (`1.12`) e `process-zip-and-scripts-from-llm.py` (`1.9`); aggiornato il `Readme.md` di root e creato `Documentation/00-Indice-Documentazione.md`

### Fixed

- [ZebraVerde-7.15] `plan-apply.py` (`1.8`): a piano concluso (`tid=end`) la modifica o rimozione di task esistenti richiede `--allow-completed-changes`; i path del `git add` proposto hanno il prefisso `../` e funzionano da `.turbo-ai`; banner allineato alla versione
- [ZebraVerde-7.13] `startup-llm-session.py` (`2.10`) emette `WARNING N01` e relativo `[TAI-OUTCOME]` su `tid=end` solo per `plan-executor` (esclusi `documenter` e ruoli no-task), scrive `TAI-DIAGNOSTICS` solo se non vuoto (preservando `K01`/`S01`/`S02`), aggiunge in `info_next_task.md` la riga informativa `Ruoli disponibili da expert-system: bug-hunter-killer | plan-updater | plan-definer` (senza `prepare-expert-system`, riservato a `K01`) e uniforma i comandi suggeriti a `.\tais enter-role <ruolo>`; `tai-state.py` (`2.3`) aggiunge `bug-hunter-killer` a `NO_TASK_ROLES` (`NO_TASK_OPTIONS`, `advance()`, `guard_executor()`); aggiornata `expert-system.md` (`1.4.1`, §2), test (`StartupSkills`, `tai-state`), `.turbo-ai/docs/TurboAI.md` e `.ai-context/EXPERT_KB.md`

### Security

- [ZebraVerde-7.12] `unbundler.py` (`1.2`) rifiuta drive letter e `:` nei path, verifica il contenimento dopo `resolve()` (symlink/junction) e valida tutte le entry prima di scrivere

## [1.5.3] - 2026-12-29

### Added

- [ZebraVerde-7.1] Supporto in `aistudio-rename.py` (`1.1`) e `from-llm-watcher.py` (`1.7`) per i download AI Studio `Generated File *.x-python` rinominati in `FromC-*.py` (con marker, esclusi `.octet-stream` ed euristiche) e relativi test unitari in `ToolsTests/UnitTests/test_aistudio_x_python.py`
- [ZebraVerde-7.2] Suite di benchmark riproducibile per `ContextBundler` (`Tools/ContextBundler/Benchmarks/bench_contextbundler.py`) e baseline `net10.0` (`Tools/ContextBundler/Benchmarks/Baseline-net10.md`)
- [ZebraVerde-7.4] Benchmark comparativo `net10.0` vs `net11.0` (`Tools/ContextBundler/Benchmarks/Confronto-net11.md`) con conferma di `net11.0` (`-6,4%`/`-8,2%` su `medium`, `-29,3%`/`-29,9%` su `large`)
- [ZebraVerde-7.5] Profilo dei costi di `ContextBundler` (`Tools/ContextBundler/Benchmarks/Profilo-pipeline.md`) con verdetto NO-GO sulla pipeline a stadi (guadagno massimo stimato sotto soglia)
- [ZebraVerde-7.8] Nuovo documento sull'architettura semi-agentica e valutazione accordi (`Tools/TAIGUI/TAIGUI/Documentation/TAI-GUI-architettura-semi-agentica-e-valutazione-accordi.md`)

### Changed

- [ZebraVerde-7.2] Rimossa l'esclusione `None Update` su `Golden/testo-italiano.txt` in `ContextBundler.Tests.csproj` (`44/44` test verdi su build pulita)
- [ZebraVerde-7.3] Upgrade di `ContextBundler` (`1.7.0`) e `ContextBundler.Tests` da `net10.0` a `net11.0` (C# 15, `PublishAot=True`) con aggiornamento di `Tools/ContextBundler/.ai-context/EXPERT_KB.md` e `Tools/ContextBundler/ContextBundler/Documentation/Changelog.md`
- [ZebraVerde-7.6] Micro-ottimizzazioni di `ContextBundler` (`GitInfoProvider.cs`, `BundleHeaderBuilder.cs`, `FileBlockBuilder.cs`, `BundleGenerator.cs`): esecuzione parallela di `git log` e `git status` con drenaggio `stderr`, parse unico per `.json` interi e trim in-place per `session_directive` (`-21,8`/`-26,2` ms sui casi misurati), con test in `BundleReportingTests.cs` (`46/46` verdi)
- [ZebraVerde-7.7] Allineamento delle specifiche tecniche di `ContextBundler` (`02-Specifiche-Tecniche.md`, `02A-Stack-Build-Publish-Test.md`, `02B-Debito-Tecnico-e-Porting.md`) post-upgrade a `.NET 11`, con archiviazione delle doc-notes `ZebraVerde-7.2.md`–`7.4.md` in `.ai-context/doc-notes/processed/`
- [ZebraVerde-7.8] Allineamento di `00-Indice-Documentazione.md` e `02-Architettura.md` di `ContextBundler` dopo M7, con archiviazione delle doc-notes `ZebraVerde-7.5.md`–`7.6.md` in `.ai-context/doc-notes/processed/`
- [ZebraVerde-7.9] Taglio release `TurboAI 1.5.3` a chiusura di M7: aggiornato `.turbo-ai/artifacts/ContextBundler.exe` (`1.7.0`, `.NET 11` Native AOT), allineati `.turbo-ai/README.md` (`versione-turbo-ai: 1.5.3`) e `.turbo-ai/docs/TurboAI.md` (`TDM-version: 1.5.2` confermata invariata, riferimenti watcher AI Studio e riepilogo M7), e archiviata `.ai-context/doc-notes/ZebraVerde-7.1.md` in `processed/`

### Fixed

- [ZebraVerde-7.9] Eliminata la duplicazione dei messaggi in `ToLlm.txt` e `tail-watch`: `process-zip-and-scripts-from-llm.py` (`v1.8`, con `TURBOAI_TO_LLM_MANAGED=1`) previene il doppio accodamento quando uno script interno sovrascrive direttamente `ToLlm.txt`, `process-from-llm.py` (`v1.11`, con `TURBOAI_ORCHESTRATED=1`) evita doppio reset e doppia riga `==> Esecuzione completata.`, e `tail-watch.py` (`v1.5.1`) estende la firma di reset da `64` a `512` byte (test in `test_tail_watch.py` e `test_process_to_llm_dedup.py`)

### Removed

- [ZebraVerde-7.1] Rimosso lo script manuale obsoleto `ToolsTests/UnitTests/test-tw-writer.py`

## [1.5.2] - 2026-12-28

### Added

- [ZebraVerde-6.9] Nuovi plug-in tecnici per `documenter` in `.turbo-ai/aux-skills/documenters/`: `architecture.md`, `file-flows.md` e `security.md`, con tracciabilità esplicita al codice e dichiarazione delle parti non ispezionate; aggiornati `.turbo-ai/README.md` (`1.5.2-alpha`) e `ToolsTests/UnitTests/StartupSkills/test_startup_skills.py`
- [ZebraVerde-6.10] Plug-in di specifica per `documenter` in `.turbo-ai/aux-skills/documenters/`: `functional-specs.md` (specifiche funzionali invarianti e stack-agnostic) e `technical-specs.md` (specifiche tecniche dipendenti dallo stack, build/publish e debito per porting), con riconoscimento di `Documentation/Specifiche/` in `.turbo-ai/skills/default/documenter.md` e test in `test_startup_skills.py`
- [ZebraVerde-6.11] Documentazione architetturale completa di ContextBundler (`Tools/ContextBundler/ContextBundler/Documentation/02-Architettura.md`), allineamento di `00-Indice-Documentazione.md` e puntatori in `Tools/ContextBundler/.ai-context/EXPERT_KB.md`
- [ZebraVerde-6.12] Documentazione dei flussi file di ContextBundler (`Tools/ContextBundler/ContextBundler/Documentation/03-Flussi-File.md`) con mappatura I/O, gestione encoding/BOM/EOL, `SmartAssFileResolver` e criteri binari (`8000` byte / `0x00`), allineamento di `00-Indice-Documentazione.md` e puntatori in `EXPERT_KB.md`
- [ZebraVerde-6.13] Documentazione di sicurezza di ContextBundler (`Tools/ContextBundler/ContextBundler/Documentation/04-Sicurezza.md`) su validazione input, path traversal (`TryResolveInsideRoot` e limite junction/symlink), euristica `SecretScanner`, esecuzione `git` e superficie dipendenze, con aggiornamento di `00-Indice-Documentazione.md` e puntatori in `EXPERT_KB.md`
- [ZebraVerde-6.14] Specifiche funzionali di ContextBundler in `Tools/ContextBundler/ContextBundler/Documentation/Specifiche/`: `01-Specifiche-Funzionali.md`, `01A-Contratto-Formato-Bundle-v3.md`, `01B-Diagnostiche-Warning-ExitCode.md` e `01C-Matrice-Tracciabilita-Funzionale.md`, con aggiornamento di `00-Indice-Documentazione.md` e puntatori in `EXPERT_KB.md`
- [ZebraVerde-6.15] Specifiche tecniche di ContextBundler in `Tools/ContextBundler/ContextBundler/Documentation/Specifiche/`: `02-Specifiche-Tecniche.md`, `02A-Stack-Build-Publish-Test.md` e `02B-Debito-Tecnico-e-Porting.md` su `.NET 10`, `PublishAot=True`, build/publish e debito tecnico di porting, con aggiornamento di `00-Indice-Documentazione.md` e puntatori in `EXPERT_KB.md`
- [ZebraVerde-6.17] Report di benchmark M6 (`.ai-context/ZebraVerde/M6-benchmark-baseline-vs-ruoli.md`) tra baseline monolitica (`d7394ed`, TurboAI `1.2.1`) e flusso multi-ruolo su `ContextBundler` `.NET 10`, con set replicabile `CB-T1`..`CB-T4` e criteri di confronto per M7

### Changed

- [ZebraVerde-6.9] Esteso il plug-in `.turbo-ai/aux-skills/documenters/database.md` con tracciabilità al codice, output `nn-<Argomento>.md` e dichiarazione esplicita dell'ambito non ispezionato
- [ZebraVerde-6.16] `tail-watch.py` v1.5 con evidenziazione ANSI a riga completa (`OK`/`PASS`, warning, errori/`FAIL`, `PROSSIMO PASSO:`, comandi `.\tais`/`git`), buffering su chunk spezzati e decodifica UTF-8 incrementale (`ToolsTests/UnitTests/TailWatch/test_tail_watch.py`); `startup-llm-session.py` v2.8 e `tai-state.py` v2.2 rimuovono la riga ridondante `[TAI-OUTCOME] ... status=OK diag=none` mantenendo espliciti `WARNING`/`ERROR`/`REFUSED`/`INVALID` e codici `Sxx`/`Nxx`
- [ZebraVerde-6.17] Snellimento delle skill operative senza perdita di contratti: `C/turbo-core.md` (`2.4.1` -> `2.4.2`, `-35,0%`), `B/turbo-core.md` (`3.1.1` -> `3.1.2`, `-28,8%`), `documenter.md` (`1.3.0` -> `1.3.1`, `-21,7%`), `prepare-expert-system.md` (`1.3.1` -> `1.3.2`, `-10,8%`) ed `expert-system.md` (`1.3.0` -> `1.3.1`, `-5,1%`)
- [ZebraVerde-6.18] Taglio release `TurboAI 1.5.2` a chiusura di M6: allineati `.turbo-ai/README.md` (`versione-turbo-ai: 1.5.2`), `.turbo-ai/docs/TurboAI.md` (`TDM-version: 1.5.2`, §8.5, §12) e archiviate le doc-notes della Tranche 2 (`ZebraVerde-6.9.md`–`ZebraVerde-6.17.md`) in `.ai-context/doc-notes/processed/`

## [1.5.1] - 2026-12-28

> ATTENZIONE: TAIGUI e relativa milestone ZebraVerde-M5 sono stati sospesi e congelati perchè potrebbero violare i contratti con possibile ban profilo! Tali limiti sono pensati contro crawler ed usi intensivi non contro questo tool che sarebbe utile solo sul free-tier dove i limiti di token non consentirebbero un abuso reale. Però per come sono state scritte le regole si potrebbe incorrere nel ban.

### Added

- [ZebraVerde-6.4] `plan-apply.py` v1.5: opzione `--message` / `-m` per la descrizione del `git commit` stampato in `PROSSIMO PASSO`, con escape di backslash e virgolette e fallback su `<descrizione>` se omessa o vuota; allineati i template di `plan-updater` e `plan-definer`
- [ZebraVerde-6.6] Documento sintetico esclusivo del sistema esperto per ContextBundler (`Tools/ContextBundler/.ai-context/EXPERT_KB.md`)

### Changed

- [ZebraVerde-6.2] `documenter`: struttura fissa di `Documentation/` (`00-Indice-Documentazione.md`, `Changelog.md`, documenti `nn-<Argomento>.md`), doc-note rinominate `.ai-context/doc-notes/<Alias>-<tid>.md` e spostate in `processed/` dopo il consumo; allineate le skill di piano, `expert-system`, `prepare-expert-system` e il plug-in `bug-hunter-killer`
- [ZebraVerde-6.3] A fine piano (`tid: end`, N01/N02) le opzioni proposte includono `prepare-expert-system` al posto di `expert-system` (`tai-state.py`, `startup-llm-session.py`, skill default)
- [ZebraVerde-6.5] Skill `turbo-core` C, `documenter`, `prepare-expert-system`, `expert-system` e `bug-hunter-killer`: `rg -n` prima dei context-request con range `path:start-end[,start2-end2]`
- [ZebraVerde-6.6] `prepare-expert-system` 1.3.0: `documenter` proposto quando `Documentation/` è assente, incompleta o stantia, solo se il riuso ripaga il costo in token
- [ZebraVerde-6.7] `expert-system` 1.3.0 parte da `<component-root>/.ai-context/EXPERT_KB.md` e legge il codice solo per confermare; `documenter` 1.2.0 la usa come mappa del codice; `prepare-expert-system` 1.3.1 ne fissa il path
- [ZebraVerde-6.6.2] ContextBundler 1.6.0: entry escluse e avvisi sui segreti nell'header del bundle, exit code 2 con entry escluse, newline originali nei range
- [ZebraVerde-5.6.1] Propagazione automatica dei valori tra task (TDM 1.5): `PROPAGATE TO` resta dichiarazione nel piano e i valori reali stanno in `.ai-context/propagated/<plan-alias>-<tid>.md`; `tai-state.py` v2.1 rifiuta `advance` (S09) senza i valori, `startup-llm-session.py` v2.7 li inserisce in `info_next_task.md` sotto `##### Ereditato dai task chiusi`; nuova libreria `propagated.py` v1.0 e test `ToolsTests/UnitTests/Propagated/test_propagated.py`; allineate le skill di piano e `turbo-core` B, AB e C e il TDM (`.turbo-ai/docs/TurboAI.md`, `.ai-context/spec/tdm-1.5-propagazione.md`)
- [ZebraVerde-5.6.1] Percorsi espliciti `.turbo-ai/artifacts/tai-state.py` e `.turbo-ai/artifacts/extract-next-task.py` nelle skill dei canali `B`, `AB`, `C` e `default` (`plan-executor`, `plan-common`, `documenter`, `expert-system`, `prepare-expert-system`): gli script in `.turbo-ai/temp/` cercavano `tai-state.py` nella root di `.turbo-ai/`
- [ZebraVerde-5.5.2] Skill Canale C (`turbo-core.md` v2.3.0): rilevamento del canale per capacità (§0, solo Gemini) con avviso se la sessione potrebbe operare come Canale A o B, e marker `filename` per AI Studio (§6.7) negli artefatti: generatore, context-request e istruzione utente
- [ZebraVerde-5.5.1] Auto-rename dei download di AI Studio: `aistudio-rename.py` (CLI `--downloads`, `--dry-run`) e `from-llm-watcher.py` v1.6 rinominano `ai_studio_code[ (n)].py|txt|md` dal marker indicato dal modello (`filename:` nel front matter per txt/md rimosso in rinomina, `# filename:` entro 5 righe o fallback `# Generated by Channel C - description:` per py; whitelist `FromC-*.py` e `context-request-*.md`, basename piatto max 120 caratteri; in caso di duplicati vince il più recente) e avviano il flusso esistente; test in `ToolsTests/UnitTests/AiStudioRename/`
- [fatto tramite google aistudio] **Skill Canale C (`turbo-core-c.md` v2.2.0)**:
  - Allineate introduzione, § 6.1, § 6.2 e § 6.5 al comportamento reale della catena automatica end-to-end attivata da `FromC-<description>.py` in `Downloads` fino a `Downloads\ToLlm.txt`, eliminando le istruzioni obsolete sull'esecuzione manuale di `genera-zip.cmd` (ora indicato solo come fallback).
  - Reso standard nel template § 6.2 / § 6.4 il rilevamento dinamico della directory corrente (`cwd.name == ".turbo-ai"`) per scrivere sempre `context-out-<description>.md` dentro `.turbo-ai`.
- [5.2.2] Modificabilità diretta del `tid` corrente non ancora eseguito da parte di `plan-updater` e `plan-apply.py` v1.3 (anche con handoff se `Done` è assente/`none`), mantenendo `--tid X` al rientro senza nuovi task dopo `X`; allineate le skill di piano (`plan-updater` v1.4.0, `plan-executor` v1.5.0, `plan-common` v1.4.0), i test unitari (`ToolsTests/UnitTests/PlanRoles/test_plan_roles.py`) e il TDM (`.turbo-ai/docs/TurboAI.md`)
- [ZebraVerde-5.2.1] Rettifica formato `<<<FILE path="..." bytes="..." sha256="...">>>` in `.turbo-ai/skills/C/turbo-core.md` (v2.1.0) per compatibilità con `ContextBundler` e `GeneraZip`, e allineamento delle regole comuni rispetto al Canale B

### Fixed

- Ordine modifiche -> cambio di stato (`.\tais set` / `enter-role` / `restore`) -> commit singolo con i file modificati e `.ai-context/tai-state.json` (senza `git commit --amend`): `plan-apply.py` v1.4 stampa in `PROSSIMO PASSO` il comando di stato seguito da `git add` dei file esatti e `git commit` con tag sul `tid` dell'handoff (o `tid` corrente senza handoff), senza eseguire `git`; allineate `turbo-core` (`B` v3.1.1, `C` v2.4.1, inclusa da `AB`), `plan-updater` v1.6.0, `plan-executor` v1.6.1 (§5 deviazione e §6 M.0; chiusura normale con `advance` invariata), `bug-hunter-killer` v1.2.1, `plan-definer` v1.3.1 e `ToolsTests/UnitTests/PlanRoles/test_plan_roles.py`

### Security

- [ZebraVerde-6.6.1] ContextBundler 1.6.0 rifiuta le entry con path radicati o esterni a `rootPath` (avviso in console, file non aperto); junction e symlink non vengono risolti (limite noto)

### Deprecated

- **Sviluppo di TAIGUI interrotto**: annullato il resto della milestone M5. I termini consumer di Anthropic vietano l'accesso automatizzato a claude.ai (salvo API key o permesso esplicito); i termini Google vietano l'accesso automatizzato contrario al robots.txt, che per AI Studio esclude `/app` e `/prompts/`. Senza automazione il valore residuo non giustifica altro sviluppo. Il codice resta in `Tools/TAIGUI/` non mantenuto: non usare upload, compilazione, invio o lettura DOM automatici sulle chat web.

## [1.5.0] - 2026-12-12

- Milestone M4: ruolo bug-hunter-killer operativo con sospensione e rientro sul tid sospeso, allineamento di avvio sessione e skill di piano, documentazione tramite plug-in documenter
- Skill bug-hunter-killer v1.1.0 in skills/default (fallback per i canali B, C e AB, senza duplicare il testo base); resolve-skills.py allineato
- tai-state.py: chiave extra `tid-recover` salvata all'ingresso in bug-hunter-killer (mantenuta se già valorizzata) e ripristinata con `restore` insieme al `tid`, con svuotamento di entrambi i campi di recupero
- startup-llm-session.py: allineamento a bug-hunter-killer, `tid-recover` e [TAI-OUTCOME], senza falsi N02 quando bug-hunter-killer sospende un tid valido; gate sul task e limiti esistenti invariati
- plan-apply.py v1.2: il comando `.\tais set` stampato tiene conto di `tid-recover` (lo azzera al rientro in plan-executor, lo sposta sul nuovo tid al rientro in bug-hunter-killer con role-recover plan-executor)
- Skill di piano: plan-common v1.3.0, plan-executor v1.4.0, plan-definer v1.2.2, plan-updater v1.3.0; documentano sospensione e rientro con bug-hunter-killer, usano `.\tais` nei comandi per l'utente e riportano per esteso numerazione dei tid, M.0, Doc impact e doc-notes (TDM 1.4 D1-D4)
- Plug-in documenter:bug-hunter-killer v1.0.0 in .turbo-ai/aux-skills/documenters/ per documentare ruolo, sospensione con `tid-recover`, `restore` e rientro tramite plan-apply.py
- Allineamento TDM (.turbo-ai/docs/TurboAI.md v1.6: schema di stato con `tid-recover`, ruolo bug-hunter-killer, rientro sul tid sospeso, comandi `.\tais` con backslash), .turbo-ai/Readme.md (versione-turbo-ai: 1.5.0) e Changelog per la chiusura di M4

## [1.4.0] - 2026-12-12

- Milestone M3: analisi architetturale con prepare-expert-system ed expert-system, mappa architetturale e co-evoluzione, tracciamento [TAI-OUTCOME], aux-skills.cmd, ruolo documenter con plug-in e allineamento documentale
- Skill prepare-expert-system: preparazione di basi di conoscenza e mappe architetturali sintetiche tramite lettura mirata on-demand con role-recover predefinito su expert-system
- Skill expert-system: reverse-engineering mirato sul codice reale e allinea la mappa architetturale a chiusura piano/milestone o on-demand, mantenuto senza task (NO_TASK_ROLES)
- Formato di mappa architetturale sintetica (< 150-200 righe) con adattamento multi-project e .NET, sezioni obbligatorie e stato esplicito ([IMPLEMENTATO] vs [PIANIFICATO - NON ASSUMERE ESISTENTE])
- Regola di co-evoluzione della mappa architetturale e delle dipendenze di contesto nelle skill di piano (plan-common, plan-definer, plan-updater)
- Tracciamento deterministico [TAI-OUTCOME] dell'esito delle operazioni critiche in tai-state.py e startup-llm-session.py verso ToLlm.txt
- Comando .turbo-ai/aux-skills.cmd con menu dinamico sui soli file .md diretti in .turbo-ai/aux-skills/ (escluse le sottocartelle come documenters/), copia in Downloads e codifica UTF-8
- Ruolo base documenter, supporto parametrico documenter:<plug-in>, discovery dinamica in .turbo-ai/aux-skills/documenters/, plug-in iniziale database.md, indice plug-in su invocazione senza plug-in, advance abilitato senza cambio ruolo implicito e vincolo a un solo plug-in per task documentale con relative doc-notes
- Allineamento TDM (.turbo-ai/docs/TurboAI.md v1.5), .turbo-ai/Readme.md (versione-turbo-ai: 1.4.0) e Changelog per la chiusura di M3

## [1.3.0] - 2026-12-12

- Milestone M2: macchina a stati del lavoro, skill modulari per canale e ruolo, ciclo del tid
- tai-state.py v2.0: stato in .ai-context/tai-state.json (channel, role, tid, role-recover, solution-id); comandi show, validate, set, advance, enter-role, restore, tag, check-commit; exit 2 con diagnostica `[TAI-DIAG] ERROR Sxx` e riga ACTION
- Ruoli: plan-executor, plan-definer e plan-updater operativi; expert-system, prepare-expert-system e bug-hunter-killer come stub dichiarati (M3/M4); ritorno al ruolo precedente con role-recover e restore
- Skill in skills/default con override per canale in skills/<channel> (AB, B, C); turbo-core per canale più skill di ruolo; modulo plan-common incluso con `<include path="..." />`
- resolve-skills.py v1.0: risoluzione di skills/<channel>/<nome>.md con fallback su skills/default
- startup-llm-session.py v2.6: skill di canale e ruolo materializzate in info_start_session/info_skill_*.md con include espansi (profondità massima 5, errore S03); manifest con piano attivo per plan-definer e plan-updater e handoff per plan-updater; gate su tid end (N01) e tid non risolvibile (N02)
- switch-skill.py v2.1 e aaa-startup-llm-session.cmd v1.6: la scelta del canale è scritta nello stato; l'avvio richiama switch-skill.cmd se stato o canale mancano
- plan-apply.py: validazione e applicazione del piano candidato o delle modifiche per plan-definer e plan-updater; handoff .ai-context/temp/for-plan-updater.md
- Tag di commit [<solution-id>-<alias>-<tid>] con verifica `tais check-commit`
- Skill: turbo-core v3.0.2 (canale B), plan-executor v1.3.1, plan-definer v1.1.0, plan-updater v1.1.0, plan-common v1.1.0
- Rimosse la copia di skill sotto docs/ e la cartella dei set di skill, sostituite da skills/; micro-skill Gemini spostata in aux-skills/
- TurboAI.md v1.4: nuova sezione 12 (stato, ruoli, skill, ciclo del tid, tag di commit, accesso al piano, governance); allineati §1, §3, §5, §6, §7 e §11
- README.md v1.6: versione allineata, link al TDM corretto, titolo duplicato rimosso, riepilogo di tai-state.json aggiornato, skills/ nel layout
- Regola .gitignore per la copia di skill rimossa
- Debito noto: la direttiva di sessione generata da ContextBundler (SessionDirectiveBuilder.cs, SessionDirectiveConfig.cs) è ancora al singolare ("the attached skill"); l'allineamento a core e ruolo richiede il rebuild di ContextBundler.exe ed è rimandato
- Numerazione tid (TDM 1.4): task di milestone da M.1, terzo livello solo per inserimenti, M.0 per definizione milestone in bozza
- Task M.0: definizione dei task M.1…M.n tramite handoff; nessun advance né commit da parte dell'executor
- Doc impact note: ogni task dichiara none|note; con note lo ZIP di chiusura include .ai-context/doc-notes/<tid>.md (formato fisso, max 15 righe)
- Wrapper .	ais (tais.cmd) per i comandi di stato; i messaggi rivolti all'utente stampano .	ais … al posto di python artifacts/tai-state.py …

## [1.2.3] - 2026-12-09

- extract-next-task.py v2.0: task con tid, fallback next_task, diagnostica
- startup-llm-session.py v2.2: tai-state.json, exit 2 accettato, blocco TAI-DIAGNOSTICS in info_next_task.md
- aux-skills/plan-legacy-to-task.md: conversione piano da next_task a task tid
- TurboAI.md v1.3, README.md v1.4: formato task con tid, tai-state.json, diagnostica all'avvio, aux-skills

## [1.2.2] - 2026-12-01

- list-files.cmd v3.0
- list-files.ps1 cancellato e sostituito con - list-files.py v3.0

## [1.2.1] - 2026-08-24

### Changed
 
- Readme.md
- skill-tools-use-channels-a-b_en.md v2.2.1
- skill-tools-use-channels-b_en.md v2.2.1

## [1.2.0] - 2026-08-24

### Added

- implementato - [agosto-rosso-T2.1] modifica gestione list-files
- implementato - [agosto-rosso-T1.2] Posizioni iniziali sfalsate per le finestre dei watcher
- implementato - [agosto-rosso-T1.1] aggiornate skill per il supporto alla funzionalia' introdotto in Turbo-AI 1.1.1 " Extra Startup Files"

### Changed

- list-files.cmd v2.0
- list-files.ps1 v2.0
- from-llm-watcher.py v1.4
- tail-watch.py v1.4.1
- from-llm-watcher.cmd v1.3
- tail-watch.cmd v1.3
- get-win-pos.ps1 v1.2
- skill-tools-use-channels-a-b_en.md v2.2.0
- skill-tools-use-channels-b_en.md v2.2.0
- skill-tools-use-channels-c_en.md v1.1.0

## [1.1.1] - 2026-08-21

### Added

- implementata - M9 - T9.1 - Per-task extra-files declaration mechanism - M9 chiusa - PLAN COMPLETED

### Changed

- skill-tools-use-channels-c_en.md v1.0.1
- startup-llm-session.py v2.1

## [1.1.0] - 2026-08-21

### Added

- implementata - M8 - T8.3 - contollare lo switch to .turbo-ai - M8 chiusa
- implementata - M8 - T8.2 - switch root `.catsw-utility` → `.turbo-ai` (copy + string update, history-preserving rename pending)
- implementata - M8 - T8.1_Estemporaneo + T8.1.2_Estemporaneo
- implementata - M8 - T8.1 - fatto assesment per T8.2 in .ai-context/ListaFileFromT8.1.md
- implementata - M7 - T7.1 - T7.2 - M7 chiusa
- implementata - M7 - T7.1 - Remove obsolete compatibility logic

### Changed

- extract-latest-changelog.py v1.2
- get-win-pos.ps1 1.1
- switch-skill.py v1.1
- move-to-history.py v1.2
- genera_zip.py v1.1
- unbundler.py v1.1
- folder-bundler.ps1 v1.1
- list-files.ps1 v1.3
- skill-tools-use-channels-a-b_en.md v2.1.4
- skill-tools-use-channels-b_en.md v2.1.4
- skill-tools-use-channels-c_en.md v1.0.0
- unbundler.cmd v1.2
- process-from-llm.cmd v1.3
- process-c-channel.cmd 1.1
- aaa-startup-llm-session.cmd 1.5
- purga-output.cmd v1.2
- startup-llm-session.py v1.9
- ContextBundler.exe v1.4
- extract-next-task.py v1.1
- skills a / b / c
- from-llm-watcher.py v1.3
- tail-watch.py v1.3
- tail-watch.cmd v1.2
- from-llm-watcher.cmd v1.2
- process-from-llm.py v1.10
- process-zip-and-scripts-from-llm.py v1.7

## [1.0.5] - 2026-08-19

### Added

- lavoro su piano - TurboAI utility toolchain v3.0 - FromLlm ZIP retention and temp execution - e altro aggiunto in corso d'opera
- modifiche distribuite su più giorni con file che hanno subito cambi versione multipli

### Added

- skill-tools-use-channels-c_en.md v0.3.0
- process-c-channel.cmd v1.0
- genera_zip.py v1.0
- unbundler.py v1.0
- genera-zip.cmd v1.0
- unbundler.cmd v1.1
- purga-output.cmd v1.1
- Tools/JurassicPark/20260730_vecchio_prototipo_UnBundler_basato_su_BundleFormatVersion_1_0.7z
- aggiunti ToolsTests/UnitTests
- aggiunti ToolsTests/skill-verification
- implementata - M6 - T6.5 - Add rotation regression tests - M6 chiusa
- implementata - M6 - T6.4 - Remove duplicate Python cleanup
- implementata - M6 - T6.3 - Centralize automatic invocation in wrappers
- implementata - M6 - T6.2 - Add timestamped root and temp rotation
- implementata - M6 - T6.1 - Consolidate the rotation contract
- implementata - M5 - T5.5 - Integrate with startup session and update governance - M5 completata
- implementata - M5 - T5.4 Add simulated routing and extraction tests
- implementata - M5 - T5.3 Implement Keep a Changelog extraction fallback
- implementata - M5 - T5.2 Implement default/override changelog routing
- implementata - M5 - T5.1 Assess installed changelog and startup tools
- implementata - M4 - Configurable ContextBundler output mode
- implementata - M3 - Regression tests
- implementata - M2 - Execute the script directly from the ZIP-defined temp path
- implementata - M1 - Archive the ZIP before extraction

### Changed

- tw.cmd v1.1
- tw.py v1.2
- from-llm-watcher.cmd v1.1
- aaa-startup-llm-session.cmd v1.4: seleziona skill iniziale se non presente
- from-llm-watcher.py v1.2 : supporto a FromC-*.py
- rinominato TickTack.cmd in tick-tack.cmd
- process-from-llm.cmd v1.2
- startup-llm-session.py v1.8 
- process-from-llm.py v1.7
- move-to-history.py v1.1 T6.1 + T6.2
- TickTack.cmd v1.2
- list-files.py v1.3
- list-files.cmd v1.1
- git-check.cmd v1.2 : scrive anche TurboAiWorkingRoot
- ContextBundler.exe v1.3 scrive anche TurboAiWorkingRoot
- aggiornamenti skill e doc

## [1.0.4] - 2026-08-13

### Added

- Contratto di archiviazione e validazione dei pacchetti `FromLlm-*.zip`: copia autorevole conservata in `history` con timestamp deterministico, validazione delle entry contro path assoluti e traversal prima dell'estrazione.
- Esecuzione controllata di un singolo script operativo dichiarato dall'inventario dello ZIP, con rimozione della copia estratta a fine esecuzione (la copia autorevole resta nello ZIP archiviato).
- Aggiornamento dei timestamp dei file estratti, per build incrementali coerenti.

### Changed

- Riorganizzazione della documentazione skill in canali A/B (versione EN).

Nota: sviluppo condotto in dogfooding con workflow multi-agente (verifica incrociata Grok/Claude Sonnet sul contratto ZIP, con Gemini in modalità spettatore entusiasta) — parte del piano evolutivo di TurboAI come framework pensato per lo sviluppo assistito da più LLM in collaborazione.

### Folclore

**IK0VCK**:
> Senti, Sezione 11 de che? Qua siamo alla Sezione 31 di Star Trek: le direttive formali si piegano quando c'è da mandare avanti la nave!
> Questo repo È il framework TurboAI, il dogfooding multi-agente è l'anima stessa del progetto. Meno burocrazia da >Starfleet Command, più operatività.
> Procedi con la release [1.0.4] includendo la nota sul dogfooding (e il tifo di Gemini) e dammi i comandi git per chiudere.

Sonnet5 (coda tra le gambe mode, un po' risentito):
> Riconosciuto il conflitto normativo e proceduto con la richiesta dell'utente
> Ok, è casa tua — la sezione 11 l'avete scritta voi, se decidete che per questo progetto il dogfooding è il prodotto (non solo il processo), è una scelta legittima. Segnalo solo una cosa pratica, non per fare il burocrate: se la direzione è questa, converrebbe aggiornare anche la Sezione 11 in skill-uso-tools.md, altrimenti ogni prossima sessione (mia o di Grok) continuerà a segnalartelo come violazione — la regola scritta e la prassi voluta finiranno per divergere. Se vuoi te la preparo come patch separata; per ora procedo con quello che hai chiesto.

## [1.0.3] - 2026-08-13

### Added

- ContextBundler con supporto output base64
- tool con valore base64 cablato per prova
- aggiornamento skills

## [1.0.2] - 2026-08-12

### Added

- base64-to-file.py 1.0: converte da base64 a UTF8
- file-to-base64.py 1.0: converte da UTF8 a base64
- get-win-pos.ps1 1.0: utility per determinare posizione e dimensione finestra del terminale

### Changed

- from-llm-watcher.py 1.1: migliorata gestione file nominati in modo creativo tipo "Scarica il context-request T2.1.md" invece di "context-request-T2.1.md"
- process-from-llm.py 1.1: migliorata gestione file nominati in modo creativo tipo "Scarica il context-request T2.1.md" invece di "context-request-T2.1.md"

## [1.0.1] - 2026-08-10

### Added

- ToolsTests/test-tw-writer.py per testare TailWatch 1.1

### Changed

- git-check.cmd 1.1 : migliorato output 
- process-from-llm.py 1.1 : ora esegue una move-to-history prima di esguire ContextBundler
- tw.py 1.1 : rilevamento azzeramento file migliorato basato su monitoraggio variazione inizio del file.
- ContextBundler 1.1 (vedere suo Changelog per i dettagli)

## [1.0.0] - 2026-08-09

### Added

- folder con tools turbo-ai di riferimento in .turbo-ai
- folder associato di governo .ai-context per sviluppi futuri in dogfooding
- folder Tools\ContextBundler con i sorgenti del tool ContextBundler.exe .NET 10 AOT

---  

[@IK0VCK]: https://github.com/IK0VCK