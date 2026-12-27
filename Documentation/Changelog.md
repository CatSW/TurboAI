---
title: Changelog TurboAI
copyright: "© 2026 Stefano Vesco (IK0VCK) - CatSW. All rights reserved."
author: IK0VCK
type: changelog
product: Turbo-AI Tools
license: MIT
updated: 2026-12-27
---
# Changelog TurboAI

Redatto seguendo le convenzioni di [Keep a Changelog](https://keepachangelog.com/it-IT/1.1.0/)

## [Unreleased]

> ATTENZIONE: TAIGUI e relativa milestone ZebraVerde-M5 sono stati sospesi e congelati perchè potrebbero violare i contratti con possibile ban profilo! Tali limiti sono pensati contro crawler ed usi intensivi non contro questo tool che sarebbe utile solo sul free-tier dove i limiti di token non consentirebbero un abuso reale. Però per come sono state scritte le regole si potrebbe incorrere nel ban.

### Changed

- [ZebraVerde-5.6.1] Propagazione automatica dei valori tra task (TDM 1.5): `PROPAGATE TO` resta dichiarazione nel piano e i valori reali stanno in `.ai-context/propagated/<plan-alias>-<tid>.md`; `tai-state.py` v2.1 rifiuta `advance` (S09) senza i valori, `startup-llm-session.py` v2.7 li inserisce in `info_next_task.md` sotto `##### Ereditato dai task chiusi`; nuova libreria `propagated.py` v1.0 e test `ToolsTests/UnitTests/Propagated/test_propagated.py`; allineate le skill di piano e `turbo-core` B, AB e C e il TDM (`.turbo-ai/docs/TurboAI.md`, `.ai-context/spec/tdm-1.5-propagazione.md`)
- [ZebraVerde-5.6.1] Percorsi espliciti `.turbo-ai/artifacts/tai-state.py` e `.turbo-ai/artifacts/extract-next-task.py` nelle skill dei canali `B`, `AB`, `C` e `default` (`plan-executor`, `plan-common`, `documenter`, `expert-system`, `prepare-expert-system`): gli script in `.turbo-ai/temp/` cercavano `tai-state.py` nella root di `.turbo-ai/`
- [ZebraVerde-5.5.2] Skill Canale C (`turbo-core.md` v2.3.0): rilevamento del canale per capacità (§0, solo Gemini) con avviso se la sessione potrebbe operare come Canale A o B, e marker `filename` per AI Studio (§6.7) negli artefatti: generatore, context-request e istruzione utente
- [ZebraVerde-5.5.1] Auto-rename dei download di AI Studio: `aistudio-rename.py` e `from-llm-watcher.py` v1.6 rinominano `ai_studio_code[ (n)].py|txt|md` dal marker indicato dal modello e avviano il flusso esistente
- [fatto tramite google aistudio] **Skill Canale C (`turbo-core-c.md` v2.2.0)**:
  - Allineate introduzione, § 6.1, § 6.2 e § 6.5 al comportamento reale della catena automatica end-to-end attivata da `FromC-<description>.py` in `Downloads` fino a `Downloads\ToLlm.txt`, eliminando le istruzioni obsolete sull'esecuzione manuale di `genera-zip.cmd` (ora indicato solo come fallback).
  - Reso standard nel template § 6.2 / § 6.4 il rilevamento dinamico della directory corrente (`cwd.name == ".turbo-ai"`) per scrivere sempre `context-out-<description>.md` dentro `.turbo-ai`.
- [5.2.2] Modificabilità diretta del `tid` corrente non ancora eseguito da parte di `plan-updater` e `plan-apply.py` v1.3 (anche con handoff se `Done` è assente/`none`), mantenendo `--tid X` al rientro senza nuovi task dopo `X`; allineate le skill di piano (`plan-updater` v1.4.0, `plan-executor` v1.5.0, `plan-common` v1.4.0), i test unitari (`ToolsTests/UnitTests/PlanRoles/test_plan_roles.py`) e il TDM (`.turbo-ai/docs/TurboAI.md`)
- [ZebraVerde-5.2.1] Rettifica formato `<<<FILE path="..." bytes="..." sha256="...">>>` in `.turbo-ai/skills/C/turbo-core.md` (v2.1.0) per compatibilità con `ContextBundler` e `GeneraZip`, e allineamento delle regole comuni rispetto al Canale B

### Fixed

- Ordine modifiche -> cambio di stato (`.\tais set` / `enter-role` / `restore`) -> commit singolo con i file modificati e `.ai-context/tai-state.json` (senza `git commit --amend`): `plan-apply.py` v1.4 stampa in `PROSSIMO PASSO` il comando di stato seguito da `git add` dei file esatti e `git commit` con tag sul `tid` dell'handoff (o `tid` corrente senza handoff), senza eseguire `git`; allineate `turbo-core` (`B` v3.1.1, `C` v2.4.1, inclusa da `AB`), `plan-updater` v1.6.0, `plan-executor` v1.6.1 (§5 deviazione e §6 M.0; chiusura normale con `advance` invariata), `bug-hunter-killer` v1.2.1, `plan-definer` v1.3.1 e `ToolsTests/UnitTests/PlanRoles/test_plan_roles.py`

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