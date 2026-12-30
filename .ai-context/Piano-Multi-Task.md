---
title: Piano Multi-Task — TurboAI: GeminiBridge
solution: TurboAI
solution_id: TAI
release_target: TurboAI 1.6.0
workflow: TDM 1.5.2
project_alias: GeminiBridge
status: IN_PROGRESS
updated: 2026-12-30
---

# Piano Multi-Task — TurboAI: GeminiBridge

## Regole Generali del Piano
- **Approccio incrementale:** solo `M1` e' dettagliata con task atomici `1.1...1.4`; `M2...M5` restano in bozza con task `M.0` contenente la bozza integrale. L'executor esegue `M.0` al cambio milestone e consegna l'handoff a `plan-updater`.
- **Nuovo canale vendor-neutral:** canale **`G` (Gateway)**, separato da `AB`/`B`/`C`; il vendor vive in un plugin provider (primo plugin: Gemini AI Studio via API key, trasporto Python stdlib REST `urllib.request`, zero nuove dipendenze).
- **Riuso formati TurboAI e MitM:** il modello emette `context-request-*.md` standard o consegna ZIP standard (`FromLlm-*.zip` / payload `BundleFormatVersion 3`); `context-request` senza dubbi parte in automatico via `ContextBundler.exe`; domande/dubbi e ogni consegna ZIP impongono stop MitM prima di procedere; dopo ZIP approvato, `ToLlm.txt` torna al modello in automatico; su build/test falliti il modello prepara subito una patch ma con nuovo gate MitM prima dell'applicazione.
- **Ambito free tier:** solo free tier AI Studio (nessuna logica di billing/cost-accounting nel MVP; attenzione a rate-limit `429`, timeout e privacy dei dati inviati). Eventuale estensione futura `AB` -> `GB` e' fuori scope.
- **Sicurezza e confini:** nessuna API key o credenziale in repo, bundle, `ToLlm.txt`, transcript o test; nessun `tai-state.py advance`, `git commit`, push o edit manuale a `tai-state.json` / `SOLUTION_GOVERNANCE.md` senza controllo utente; `Tools/TAIGUI/` resta `[CONGELATO - NON MANTENUTO]`.
- **Allineamento TDM:** `workflow` parte da `TDM 1.5.2` e passa a `TDM 1.5.3` in chiusura del core `GeminiBridge` (`M4`) per includere canale `G`, plugin provider e gestione API key.
- **Tracciamento commit:** `[TAI-GeminiBridge-<TID>]`; nessun hash nei file tracciati; ordine chiusura: modifiche -> cambio stato (`.\tais`) -> commit singolo.

---

## M1 — Specifica Contratto Gateway, Canale `G` nel Control Plane e Skill [DETTAGLIATA]

### Specifica contratto canale G, FSM MitM e interfaccia plugin
<task tid="1.1">
Specifica contratto canale G, FSM MitM e interfaccia plugin

Objective: completare la discovery dei file di startup/packaging non ancora ispezionati e produrre `.ai-context/spec/channel-g-contract.md` che fissa formalmente macchina a stati MitM, riuso dei formati TurboAI, contratto plugin provider, schema configurazione non segreta e policy segreti/free tier.
Risk: R1 · Dependencies: nessuna · Doc impact: note

Target Paths / Actions:
1. Discovery mirata (usare `rg --files .turbo-ai` / `context-request` runtime, senza inventare path):
   - verificare `.turbo-ai/aaa-startup-llm-session.cmd`, `.turbo-ai/switch-skill.cmd` e il file reale dietro `.turbo-ai/genera-zip.cmd` (es. `genera_zip.py`);
   - verificare se `aaa-startup-llm-session.cmd` avvia incondizionatamente `from-llm-watcher` e `tail-watch` e decidere se per `channel == "G"` debbano essere saltati/resi opzionali;
   - verificare se `process-from-llm.py` e `process-zip-and-scripts-from-llm.py` convenga esporli via funzioni importabili o flag CLI opzionali (`--zip` / `--request`) in M3 per evitare race condition con file casuali in `Downloads`.
2. Creare `.ai-context/spec/channel-g-contract.md` (LF, UTF-8, compatto <= 140 righe) fissando:
   - codice canale `G` (Gateway), vendor-neutral;
   - **FSM MitM**: `SEND_BUNDLE` -> `CLASSIFY_RESPONSE` -> (`CONTEXT_REQUEST_AUTO` | `USER_QUESTION_STOP` | `ZIP_DELIVERY_MITM` | `TEXT_ONLY_STOP` | `AMBIGUOUS_FAIL_SAFE`) -> `APPLY_APPROVED_ZIP` -> `SEND_TO_LLM_AUTO` -> loop fix-after-fail con nuovo `ZIP_DELIVERY_MITM`;
   - **Regola classificazione risposte (riuso standard TurboAI)**: precedenza a dubbi/domande esplicite (`USER_QUESTION_STOP`); `context-request-*.md` standard (`# files needed for ...`) senza dubbi -> auto `ContextBundler.exe`; consegna ZIP (`FromLlm-*.zip` o blocco `BundleFormatVersion 3` convertibile in ZIP sicuro) -> stop MitM obbligatorio con anteprima file/diff/script; solo testo -> stop utente; output misto/ambiguo/malformato -> `AMBIGUOUS_FAIL_SAFE` (stop);
   - **Contratto minimo plugin provider** (modulo Python in `.turbo-ai/artifacts/providers/<vendor>.py`, caricato via `importlib.util.spec_from_file_location`, nessun ciclo): dataclass/dict richiesta/risposta, system instruction, history multi-turno, usage opzionale, eccezioni tipizzate (`AuthError`, `RateLimitError`, `TransientError`, `FatalError`), redazione segreti;
   - **Schema `.turbo-ai/gateway-config.json` (solo config non segreta)**: `provider`, `model`, `api_key_env` (es. `GEMINI_API_KEY`), `max_auto_context_turns`, `max_consecutive_fix_attempts`, `http_timeout_s`, `retry_max`, `free_tier_privacy_ack`; divieto assoluto di chiavi nel file;
   - **Confini**: `tai-state.py advance`, `git commit`, push, edit `tai-state.json` / `SOLUTION_GOVERNANCE.md` restano sotto controllo utente; nota privacy free tier (dati potenzialmente usati dal provider secondo ToS).
3. Creare `.ai-context/doc-notes/GeminiBridge-1.1.md` (max 15 righe, prima riga `tid: 1.1`, formato D4).

Acceptance criteria:
- `.ai-context/spec/channel-g-contract.md` esiste, UTF-8 LF, <= 140 righe, e copre FSM MitM, riuso formati TurboAI, contratto plugin, schema `gateway-config.json`, confini e nota privacy free tier.
- Path reali di startup/wrapper (`aaa-startup-llm-session.cmd`, `switch-skill.cmd`, script di `genera-zip.cmd`) verificati sul repository.
- `.ai-context/doc-notes/GeminiBridge-1.1.md` conforme D4 e inclusa nello ZIP di chiusura.
- PROPAGATE TO 1.2, 1.3, 1.4: path spec, decisione su `from-llm-watcher`/`tail-watch` per canale `G`, path verificati degli script di startup/packaging.
- PROPAGATE TO 2.0, 3.0: firma esatta interfaccia plugin e schema `gateway-config.json`, regola classificazione e strategia riuso `process-from-llm.py` / `process-zip-and-scripts-from-llm.py`.

Out of scope:
- Modifiche a codice Python/wrapper `.cmd`/skill; implementazione plugin o bridge runner; `downloads_path.py`; modifiche a `Tools/TAIGUI/`.

Rollback: rimozione di `.ai-context/spec/channel-g-contract.md` e `.ai-context/doc-notes/GeminiBridge-1.1.md`.

##### Extra Startup Files
- .ai-context/EXPERT_KB.md
- .turbo-ai/artifacts/process-from-llm.py
- .turbo-ai/artifacts/process-zip-and-scripts-from-llm.py
- .turbo-ai/artifacts/unbundler.py
</task>

### Supporto canale G nel control plane e wrapper startup
<task tid="1.2">
Supporto canale G nel control plane e wrapper startup

Objective: verificare e adeguare control plane (`resolve-skills.py`, `switch-skill.py`, `tai-state.py`, `startup-llm-session.py`) e `aaa-startup-llm-session.cmd` (solo se deciso in `1.1`) affinche' il canale `G` sia selezionabile, validato e avviabile senza alcuna regressione su `AB`, `B`, `C`.
Risk: R2 · Dependencies: 1.1 · Doc impact: note

Target Paths / Actions:
1. Ispezionare e verificare i punti di risoluzione canale in `.turbo-ai/artifacts/resolve-skills.py`, `.turbo-ai/artifacts/switch-skill.py`, `.turbo-ai/artifacts/tai-state.py` e `.turbo-ai/artifacts/startup-llm-session.py` (usando `rg -n` prima di editare).
2. Applicare solo gli adeguamenti necessari emersi da `1.1` (es. in `aaa-startup-llm-session.cmd` saltare o rendere opzionale l'avvio di `from-llm-watcher` / `tail-watch` quando `channel == "G"`, mantenendo invariato il comportamento di `AB`, `B`, `C`). Incrementare `VERSION` e intestazione di ogni file modificato.
3. Individuare via `rg` e aggiornare/estendere i test unitari esistenti (es. `ToolsTests/UnitTests/StartupSkills/test_startup_skills.py`, `ToolsTests/tai-state/test_tai_state.py`) verificando:
   - canali `AB`, `B`, `C` invariati;
   - selezione/validazione/risoluzione canale `G` (con fixture temporanea di `skills/G/turbo-core.md` se il file reale arriva in `1.3`).
4. Eseguire la suite `ToolsTests/` pertinente e registrare l'esito in `ToLlm.txt`.
5. Creare `.ai-context/doc-notes/GeminiBridge-1.2.md` (max 15 righe, prima riga `tid: 1.2`, formato D4).

Acceptance criteria:
- Nessuna regressione sui canali `AB`, `B`, `C`; `channel == "G"` supportato correttamente dal control plane e dal wrapper startup secondo `1.1`.
- Test unitari nuovi ed esistenti verdi; `.ai-context/doc-notes/GeminiBridge-1.2.md` conforme D4 e inclusa nello ZIP di chiusura.
- PROPAGATE TO 1.3, 1.4: elenco esatto file modificati, eventuali nuove flag/env var startup per canale `G` e versioni aggiornate.

Out of scope:
- Scrittura della skill `.turbo-ai/skills/G/turbo-core.md` (`1.3`); loader/plugin provider (`M2`); runner MitM (`M3`); `downloads_path.py` (`M5`).

Rollback: `git restore` dei file modificati e rimozione di `.ai-context/doc-notes/GeminiBridge-1.2.md`.

##### Extra Startup Files
- .ai-context/spec/channel-g-contract.md
- .turbo-ai/artifacts/resolve-skills.py
- .turbo-ai/artifacts/switch-skill.py
- .turbo-ai/artifacts/tai-state.py
- .turbo-ai/artifacts/startup-llm-session.py
- ToolsTests/UnitTests/StartupSkills/test_startup_skills.py
- ToolsTests/tai-state/test_tai_state.py
</task>

### Skill di canale G turbo-core e verifica risoluzione
<task tid="1.3">
Skill di canale G turbo-core e verifica risoluzione

Objective: creare `.turbo-ai/skills/G/turbo-core.md` (vendor-neutral, densa, inglese, UTF-8 LF) conforme a `.ai-context/spec/channel-g-contract.md`, confermando il riuso via fallback delle skill `default/` e verificando risoluzione e materializzazione del canale `G`.
Risk: R2 · Dependencies: 1.2 · Doc impact: note

Target Paths / Actions:
1. Richiedere via `context-request` runtime `.turbo-ai/skills/B/turbo-core.md` se utile come riferimento di struttura/numerazione sezioni comuni (non elencato in `Extra Startup Files` per `turbo-core` §3.2).
2. Creare `.turbo-ai/skills/G/turbo-core.md` (`title: turbo-core-g`, `version: 1.0.0`, `updated: 2026-12-30`, `audience: LLM`, `mode: Channel G (Gateway)`), zero prosa superflua, includendo:
   - ruolo control tower su canale Gateway vendor-neutral;
   - regole sessione, `TurboAiWorkingRoot`, `rg -n` + range `:start-end`, lettura startup bundle / `TAI-DIAGNOSTICS` / `##### Ereditato dai task chiusi`;
   - contratto risposta compatibile con standard TurboAI (`context-request-*.md` senza dubbi -> auto-bundle; domande/dubbi -> stop utente obbligatorio; consegna `FromLlm-*.zip` / payload `BundleFormatVersion 3` -> stop MitM obbligatorio; loop post-approvazione con `ToLlm.txt` e fix-after-fail soggetto a nuovo gate MitM);
   - rischi `R1`-`R4`, portabilita' script UTF-8, `PROPAGATE TO`, confini stato/ruoli (`.\tais`, mai editare `tai-state.json`/piano/governance), divieto assoluto di API key/segreti nei payload e nota free tier;
   - token discipline e verifica secondaria obbligatoria.
3. Verificare che le skill ruolo in `default/` risolvano via fallback su canale `G` senza duplicazione di file; se un solo ruolo richiede nota esplicita specifica per `G`, documentare la necessita' come deviazione senza duplicare l'intera skill.
4. Verificare `resolve-skills.py --list-channels` (include `G`), `resolve-skills.py --channel G --name turbo-core`, materializzazione con `startup-llm-session.py` su directory di test e suite `ToolsTests/UnitTests/StartupSkills/test_startup_skills.py`.
5. Co-evolvere `.ai-context/EXPERT_KB.md` registrando canale `G` (`skills/G/turbo-core.md`), spec `channel-g-contract.md` e aggiornamenti di `1.2`.
6. Creare `.ai-context/doc-notes/GeminiBridge-1.3.md` (max 15 righe, prima riga `tid: 1.3`, formato D4).

Acceptance criteria:
- `.turbo-ai/skills/G/turbo-core.md` esiste, LF UTF-8, sintetica e coerente con `.ai-context/spec/channel-g-contract.md`.
- `resolve-skills.py --list-channels` elenca `AB`, `B`, `C`, `G`; materializzazione `G` + ruoli `default/` senza errori `S02`/`S03`.
- Suite `StartupSkills` verde; `.ai-context/EXPERT_KB.md` aggiornata; `.ai-context/doc-notes/GeminiBridge-1.3.md` conforme D4.
- PROPAGATE TO 1.4: byte di `skills/G/turbo-core.md`, esito verifica fallback ruoli e sezioni aggiornate in `EXPERT_KB.md`.

Out of scope:
- Modifiche alle skill `AB`, `B`, `C` o `default/`; implementazione plugin provider (`M2`) o bridge MitM (`M3`).

Rollback: rimozione di `.turbo-ai/skills/G/turbo-core.md`, `.ai-context/doc-notes/GeminiBridge-1.3.md` e `git restore` di `.ai-context/EXPERT_KB.md`.

##### Extra Startup Files
- .ai-context/spec/channel-g-contract.md
- .ai-context/EXPERT_KB.md
- ToolsTests/UnitTests/StartupSkills/test_startup_skills.py
</task>

### Allineamento Changelog Unreleased, Readme alpha e verifica M1
<task tid="1.4">
Allineamento Changelog Unreleased, Readme alpha e verifica M1

Objective: consolidare la chiusura di `M1` in `Documentation/Changelog.md` (`## [Unreleased]`), `.turbo-ai/Readme.md` (`versione-turbo-ai: 1.6.0-alpha` per regola governance) e `.ai-context/EXPERT_KB.md` (marker baseline aggiornato se necessario), verificando la suite completa `ToolsTests/`.
Risk: R1 · Dependencies: 1.3 · Doc impact: none

Target Paths / Actions:
1. Aggiornare `Documentation/Changelog.md` aprendo `## [Unreleased]` sopra `## [1.5.4]` con voci sintetiche per `GeminiBridge-1.1`..`1.3` (spec contratto Gateway/MitM/plugin, supporto canale `G` nel control plane, `skills/G/turbo-core.md`).
2. Aggiornare il front-matter di `.turbo-ai/Readme.md` impostando `versione-turbo-ai: 1.6.0-alpha` (regola `versione-turbo-ai` di `SOLUTION_GOVERNANCE.md` per presenza di `Unreleased`).
3. Verificare la coerenza di `.ai-context/EXPERT_KB.md` (incluso eventuale marker baseline `expert-kb-baseline`) e controllare che `TurboAI.md` resti a `TDM 1.5.2` (il bump a `TDM 1.5.3` avverra' in `M4` a implementazione conclusa).
4. Eseguire l'intera suite `ToolsTests/` (Python `unittest`) e riportare il conteggio test verdi in `ToLlm.txt`.

Acceptance criteria:
- `Documentation/Changelog.md` ha `## [Unreleased]` con le voci di `M1` senza alterare le release storiche.
- `.turbo-ai/Readme.md` ha `versione-turbo-ai: 1.6.0-alpha`.
- Suite `ToolsTests/` interamente verde; `Tools/TAIGUI/` non toccato.

Out of scope:
- Taglio release `1.6.0` o bump `TDM 1.5.3` (previsti in `M4`); spostamento di `doc-notes` (consolidate in `M4`); inizio `M2`.

Rollback: `git restore` di `Documentation/Changelog.md`, `.turbo-ai/Readme.md` e `.ai-context/EXPERT_KB.md`.

##### Extra Startup Files
- .ai-context/spec/channel-g-contract.md
- .ai-context/EXPERT_KB.md
- .ai-context/doc-notes/GeminiBridge-1.1.md
- .ai-context/doc-notes/GeminiBridge-1.2.md
- .ai-context/doc-notes/GeminiBridge-1.3.md
- Documentation/Changelog.md
- .turbo-ai/Readme.md
</task>

---

## M2 — Layer Plugin Provider, Plugin `gemini` (stdlib REST) e Plugin `mock` [DETTAGLIATA]

### Definizione dei task di M2
<task tid="2.0">
2.0 - Definizione dei task di M2

Objective: produrre l'handoff `.ai-context/temp/for-plan-updater.md` che definisce i task `2.1...2.k` di `M2`, pronti per `plan-updater` (D1-D3 di `.ai-context/spec/tdm-1.4-numerazione-m0.md` e `.ai-context/spec/tdm-1.5-propagazione.md`). `2.0` non modifica codice ne' piano.
Risk: R1 · Dependencies: 1.4 · Doc impact: none

Actions:
1. Leggi la bozza di `M2` in fondo a questo testo, integrale, e verifica `.ai-context/spec/channel-g-contract.md` piu' i valori ereditati da `M1`.
2. Verifica sul codice reale eventuali convenzioni di `.turbo-ai/artifacts/` e `ToolsTests/UnitTests/`.
3. Scomponi la bozza in task `2.1...2.k` atomici e closed-book (ultimo task = allineamento Changelog `Unreleased` e `EXPERT_KB.md`).
4. Scrivi l'handoff nel layout di `plan-executor` sezione 5: prima riga `tid: 2.0`; Problem = "Definizione dei task di M2"; Suggested plan change = elenco completo task `2.1...2.k` in formato `plan-common` e cambio intestazione da `[BOZZA]` a `[DETTAGLIATA]`; Done = verifiche svolte; Remaining = none; Commit = no.
5. Consegna: ZIP con l'handoff e script che esegue `tai-state.py enter-role plan-updater --recover plan-executor`. Nessun advance, nessun commit. Poi sessione nuova.

Acceptance criteria:
- Ogni task proposto e' closed-book, con `tid` `2.1...2.k` crescenti, `Doc impact`, Target Paths esatti, `##### Extra Startup Files` come ultima sezione (senza `.turbo-ai/skills/*`, wildcard o file startup automatici).
- L'handoff comincia con `tid: 2.0`.

Out of scope: scrivere il piano, modificare codice o skill.
Rollback: nessuno (solo file temporanei).

Bozza di M2 (testo integrale)
Intestazione: M2 — Layer Plugin Provider, Plugin `gemini` (stdlib REST) e Plugin `mock` [BOZZA]

**Obiettivi e specifiche raccolte:**
- **Loader e contratto plugin disaccoppiato:** modulo Python in `.turbo-ai/artifacts/` (caricamento dinamico via `importlib.util.spec_from_file_location`, nessun ciclo) conforme a `.ai-context/spec/channel-g-contract.md`, con errori tipizzati (`AuthError`, `RateLimitError`, `TransientError`, `FatalError`).
- **Configurazione non segreta e redazione segreti:** caricamento e validazione rigorosa di `.turbo-ai/gateway-config.json` (provider, modello, `api_key_env`, timeout, retry, limiti free tier, `free_tier_privacy_ack`); API key letta esclusivamente da variabile d'ambiente; helper di redazione deterministica per impedire fughe di chiavi in log, eccezioni e transcript.
- **Plugin `gemini` (stdlib REST):** chiamata diretta all'API REST Gemini tramite `urllib.request` (zero nuove dipendenze esterne), system instruction, storia multi-turno, gestione errori HTTP (`401`/`403`, `429` retry/backoff controllato adatto al free tier, `5xx`, timeout), estrazione testo e metadata `usage` se presenti.
- **Plugin `mock`:** provider offline deterministico e scriptabile per simulare tutti i rami del loop MitM senza rete ne' API key.
- **Test e co-evoluzione:** unit test offline (loader, validazione config, redazione segreti, parsing HTTP/errori Gemini con mock, retry `429`, plugin `mock`); aggiornamento `.ai-context/EXPERT_KB.md` e `Documentation/Changelog.md` (`## [Unreleased]`).

##### Extra Startup Files
- .ai-context/spec/channel-g-contract.md
- .ai-context/spec/tdm-1.4-numerazione-m0.md
- .ai-context/spec/tdm-1.5-propagazione.md
</task>

### Tipi provider, redazione, retry ed emendamento contratto G
<task tid="2.1">
2.1 - Tipi provider, redazione, retry ed emendamento contratto G
Objective: modulo condiviso dei tipi provider e contratto `G` allineato a `gemini-helium` e alla Interactions API.
Risk: R3 · Dependencies: 2.0 · Doc impact: none

Target Paths / Actions:
- Crea `.turbo-ai/artifacts/provider_api.py` (stdlib, header copyright/MIT/`# Version 1.0`, nessun import da bridge, `tai-state` o plugin). Interfaccia `provider_api` (import semplice `import provider_api`, con `.turbo-ai/artifacts` in `sys.path`): dataclass `ProviderRequest(model: str, system_instruction: str, messages: list[dict[str, Any]], timeout_s: int, metadata: dict = {})`; `ProviderResponse(text: str, model: str, finish_reason=None, usage=None, raw_id=None, provider_steps: list[dict] | None = None)`; base `ProviderError(Exception)` e sottoclassi `AuthError`, `RateLimitError(message, retry_after_s: int | None = None)`, `TransientError`, `FatalError`; `redact(text: str, secrets=()) -> str`; `call_with_retry(fn, retry_max: int, sleep=time.sleep)`. Ogni messaggio e' `{"role": "user"|"assistant", "content": str}`; un messaggio assistant puo' avere `provider_steps` (lista opaca da ripassare invariata).
- `redact` sostituisce con `[REDACTED]` ogni secret non vuoto e i valori di `x-goog-api-key`, `Authorization`, token `Bearer` e query `?key=` / `&key=`.
- `call_with_retry` esegue `fn()` e ritenta solo `RateLimitError` e `TransientError`, al massimo `retry_max` volte; attesa = `retry_after_s` se presente, altrimenti `min(2**n, 60)` con n = 0,1,2...; poi rilancia l'ultima eccezione.
- Modifica `.ai-context/spec/channel-g-contract.md` §5: `messages: list[dict[str, Any]]`, `provider_steps` nel messaggio assistant e in `ProviderResponse`. Motivo da scrivere: in modalita' stateless (`store=false`) gli step del modello, inclusi i `thought` con signature, vanno rimandati esattamente come ricevuti.
- Modifica `.ai-context/spec/channel-g-contract.md` §6: esempio con `model: gemini-helium`, `thinking_level: high`, `http_timeout_s: 300`; `thinking_level` (stringa, facoltativo; assente = default del modello); il plugin `gemini` usa la Interactions API con `store: false`; `temperature` non configurabile (ignorata dal modello); il plugin `gemini` richiede sempre `free_tier_privacy_ack: true` perche' non puo' distinguere il piano.
- Crea `ToolsTests/UnitTests/GatewayApi/__init__.py` e `ToolsTests/UnitTests/GatewayApi/test_provider_api.py` (redazione, retry con `sleep` iniettato, gerarchia eccezioni).

Acceptance criteria:
- `python -m unittest discover -s ToolsTests/UnitTests/GatewayApi -v` (da TurboAiWorkingRoot) verde, senza rete e senza API key reale.
- Il contratto non cita piu' `gemini-2.5-pro`.

Out of scope: loader, config, plugin.
Rollback: `git restore` del contratto ed eliminazione dei file nuovi.

##### Extra Startup Files
- .ai-context/spec/channel-g-contract.md
- .turbo-ai/artifacts/downloads_path.py
- ToolsTests/UnitTests/Downloads/test_downloads_path.py
</task>

### Configurazione gateway non segreta
<task tid="2.2">
2.2 - Configurazione gateway non segreta
Objective: caricamento e validazione fail-fast di `.turbo-ai/gateway-config.json`.
Risk: R3 · Dependencies: 2.1 · Doc impact: none

Target Paths / Actions:
- Crea `.turbo-ai/artifacts/gateway_config.py`: `load_gateway_config(path=None) -> dict` (default `.turbo-ai/gateway-config.json` risolto da `__file__`, lettura `utf-8-sig`) e `get_api_key(config, environ=None) -> str` (legge `environ[config['api_key_env']]`, default `os.environ`; assente o vuota: `AuthError` che cita solo il nome della variabile).
- Chiavi obbligatorie: `provider` (regex `^[a-z0-9_-]+$`), `model` (stringa non vuota), `api_key_env` (regex `^[A-Z_][A-Z0-9_]*$`, cosi' una chiave incollata per errore viene rifiutata senza essere stampata), `max_auto_context_turns`, `max_consecutive_fix_attempts`, `retry_max` (int >= 0), `http_timeout_s` (int > 0), `free_tier_privacy_ack` (bool). Facoltativa: `thinking_level` (regex `^[a-z]+$`). I bool non valgono come int.
- Chiave sconosciuta (incluse `api_key`, `token`, `secret`, `password`, `authorization`), file assente, JSON non valido o tipo errato: `FatalError`; il messaggio non riporta mai i valori.
- Crea `.turbo-ai/gateway-config.json`: provider `gemini`, model `gemini-helium`, api_key_env `GEMINI_API_KEY`, thinking_level `high`, max_auto_context_turns 4, max_consecutive_fix_attempts 2, http_timeout_s 300, retry_max 3, free_tier_privacy_ack false.
- Crea `ToolsTests/UnitTests/GatewayConfig/__init__.py` e `ToolsTests/UnitTests/GatewayConfig/test_gateway_config.py`.
- Interfaccia `provider_api` (import semplice `import provider_api`, con `.turbo-ai/artifacts` in `sys.path`): dataclass `ProviderRequest(model: str, system_instruction: str, messages: list[dict[str, Any]], timeout_s: int, metadata: dict = {})`; `ProviderResponse(text: str, model: str, finish_reason=None, usage=None, raw_id=None, provider_steps: list[dict] | None = None)`; base `ProviderError(Exception)` e sottoclassi `AuthError`, `RateLimitError(message, retry_after_s: int | None = None)`, `TransientError`, `FatalError`; `redact(text: str, secrets=()) -> str`; `call_with_retry(fn, retry_max: int, sleep=time.sleep)`. Ogni messaggio e' `{"role": "user"|"assistant", "content": str}`; un messaggio assistant puo' avere `provider_steps` (lista opaca da ripassare invariata).

Acceptance criteria:
- `python -m unittest discover -s ToolsTests/UnitTests/GatewayConfig -v` (da TurboAiWorkingRoot) verde, senza rete e senza API key reale.
- Il file JSON versionato si carica senza errori e non contiene segreti.

Out of scope: loader plugin, chiamate HTTP.
Rollback: eliminazione dei file nuovi.

##### Extra Startup Files
- .ai-context/spec/channel-g-contract.md
- .turbo-ai/artifacts/provider_api.py
</task>

### Loader plugin e provider mock
<task tid="2.3">
2.3 - Loader plugin e provider mock
Objective: caricamento dinamico dei provider e provider offline deterministico.
Risk: R2 · Dependencies: 2.2 · Doc impact: none

Target Paths / Actions:
- Crea `.turbo-ai/artifacts/provider_loader.py`: `load_provider(config, environ=None, providers_dir=None)`. Valida il nome con `^[a-z0-9_-]+$`, carica `providers/<provider>.py` con `importlib.util.spec_from_file_location` (nome modulo `tai_provider_<provider>`, registrato in `sys.modules` prima di `exec_module`), chiama `create_provider(config, api_key)`. Per `mock` `api_key` e' vuota; per gli altri viene da `gateway_config.get_api_key`. Modulo o factory assenti, errore di import: `FatalError` redatto.
- Crea `.turbo-ai/artifacts/providers/mock.py`: `create_provider(config, api_key)` con `send(request)`; consuma in ordine `config['mock_script']` (chiave solo in memoria, rifiutata nel JSON): voce `str` = `ProviderResponse(text=voce, model=request.model, finish_reason='completed')`, voce eccezione = `raise`; script assente o esaurito: `FatalError`. Espone `requests` (lista delle richieste ricevute).
- Crea `ToolsTests/UnitTests/GatewayProviders/__init__.py` e `ToolsTests/UnitTests/GatewayProviders/test_loader_mock.py`; lo script di test copre risposte testo, context-request, consegna ZIP e domanda, piu' le quattro eccezioni.
- Interfaccia `provider_api` (import semplice `import provider_api`, con `.turbo-ai/artifacts` in `sys.path`): dataclass `ProviderRequest(model: str, system_instruction: str, messages: list[dict[str, Any]], timeout_s: int, metadata: dict = {})`; `ProviderResponse(text: str, model: str, finish_reason=None, usage=None, raw_id=None, provider_steps: list[dict] | None = None)`; base `ProviderError(Exception)` e sottoclassi `AuthError`, `RateLimitError(message, retry_after_s: int | None = None)`, `TransientError`, `FatalError`; `redact(text: str, secrets=()) -> str`; `call_with_retry(fn, retry_max: int, sleep=time.sleep)`. Ogni messaggio e' `{"role": "user"|"assistant", "content": str}`; un messaggio assistant puo' avere `provider_steps` (lista opaca da ripassare invariata).

Acceptance criteria:
- `python -m unittest discover -s ToolsTests/UnitTests/GatewayProviders -v` (da TurboAiWorkingRoot) verde, senza rete e senza API key reale.
- Nessun import circolare tra loader, `provider_api` e plugin.

Out of scope: plugin `gemini`, FSM (M3).
Rollback: eliminazione dei file nuovi.

##### Extra Startup Files
- .ai-context/spec/channel-g-contract.md
- .turbo-ai/artifacts/provider_api.py
- .turbo-ai/artifacts/gateway_config.py
</task>

### Plugin gemini: richiesta e risposta Interactions API
<task tid="2.4">
2.4 - Plugin gemini: richiesta e risposta Interactions API
Objective: plugin `gemini` stdlib che costruisce la richiesta e interpreta la risposta riuscita.
Risk: R3 · Dependencies: 2.3 · Doc impact: none

Target Paths / Actions:
- Crea `.turbo-ai/artifacts/providers/gemini.py`: `create_provider(config, api_key)`; `FatalError` se `free_tier_privacy_ack` non e' `true`, `AuthError` se `api_key` vuota. Solo `urllib.request`; trasporto iniettabile nei test.
- POST `https://generativelanguage.googleapis.com/v1beta/interactions`, header `x-goog-api-key` e `Content-Type: application/json`, timeout `request.timeout_s`. Mai la chiave nell'URL.
- Body: `model`, `store: false`, `system_instruction` (omesso se vuoto), `generation_config: {thinking_level}` (omesso se non configurato), `input`.
- `input`: messaggio user -> `{type: 'user_input', content: [{type: 'text', text}]}`; assistant con `provider_steps` -> step accodati invariati; assistant senza -> `{type: 'model_output', content: [{type: 'text', text}]}`. L'ultimo messaggio deve essere user, altrimenti `FatalError`.
- Risposta: `text` = concatenazione dei blocchi `text` degli step `model_output`; `provider_steps` = `steps` completo e invariato; `finish_reason` = `status`; `raw_id` = `id`; `model` = `model`; `usage` = `input_tokens`/`output_tokens`/`total_tokens` da `total_input_tokens`/`total_output_tokens`/`total_tokens` se presenti.
- `status` diverso da `completed`, JSON non valido o testo vuoto: `FatalError` (messaggio redatto, con lo status).
- Crea `ToolsTests/UnitTests/GatewayGemini/__init__.py` e `ToolsTests/UnitTests/GatewayGemini/test_gemini_payload.py` (payload, round-trip degli step su due turni, parsing).
- Interfaccia `provider_api` (import semplice `import provider_api`, con `.turbo-ai/artifacts` in `sys.path`): dataclass `ProviderRequest(model: str, system_instruction: str, messages: list[dict[str, Any]], timeout_s: int, metadata: dict = {})`; `ProviderResponse(text: str, model: str, finish_reason=None, usage=None, raw_id=None, provider_steps: list[dict] | None = None)`; base `ProviderError(Exception)` e sottoclassi `AuthError`, `RateLimitError(message, retry_after_s: int | None = None)`, `TransientError`, `FatalError`; `redact(text: str, secrets=()) -> str`; `call_with_retry(fn, retry_max: int, sleep=time.sleep)`. Ogni messaggio e' `{"role": "user"|"assistant", "content": str}`; un messaggio assistant puo' avere `provider_steps` (lista opaca da ripassare invariata).

Acceptance criteria:
- `python -m unittest discover -s ToolsTests/UnitTests/GatewayGemini -v` (da TurboAiWorkingRoot) verde, senza rete e senza API key reale.
- Un test verifica `store` = false e che la chiave non compaia in URL, body o `repr` del provider.

Out of scope: errori HTTP e retry (2.5), streaming, tool/function calling.
Rollback: eliminazione dei file nuovi.

##### Extra Startup Files
- .ai-context/spec/channel-g-contract.md
- .turbo-ai/artifacts/provider_api.py
- .turbo-ai/artifacts/provider_loader.py
- .turbo-ai/artifacts/providers/mock.py
</task>

### Plugin gemini: errori HTTP, retry e redazione
<task tid="2.5">
2.5 - Plugin gemini: errori HTTP, retry e redazione
Objective: mappatura tipizzata degli errori con retry controllato adatto al free tier.
Risk: R3 · Dependencies: 2.4 · Doc impact: none

Target Paths / Actions:
- Modifica `.turbo-ai/artifacts/providers/gemini.py`: `send` usa `provider_api.call_with_retry(..., config['retry_max'])`.
- Mappa: 401/403, oppure 400 con `API_KEY_INVALID` nel body -> `AuthError`; 429 -> `RateLimitError` (`retry_after_s` da header `Retry-After` se intero); 408, 5xx, timeout, `URLError`, `OSError` di rete -> `TransientError`; altri 4xx -> `FatalError`.
- Il dettaglio d'errore e' il body troncato a 500 caratteri e passato a `redact` con la chiave; rilancio con `raise ... from None`.
- Crea `ToolsTests/UnitTests/GatewayGemini/test_gemini_errors.py`: ogni codice, retry 429 poi successo, retry esaurito, nessun retry su `AuthError`/`FatalError`, chiave assente dal traceback formattato; `sleep` mockato.
- Interfaccia `provider_api` (import semplice `import provider_api`, con `.turbo-ai/artifacts` in `sys.path`): dataclass `ProviderRequest(model: str, system_instruction: str, messages: list[dict[str, Any]], timeout_s: int, metadata: dict = {})`; `ProviderResponse(text: str, model: str, finish_reason=None, usage=None, raw_id=None, provider_steps: list[dict] | None = None)`; base `ProviderError(Exception)` e sottoclassi `AuthError`, `RateLimitError(message, retry_after_s: int | None = None)`, `TransientError`, `FatalError`; `redact(text: str, secrets=()) -> str`; `call_with_retry(fn, retry_max: int, sleep=time.sleep)`. Ogni messaggio e' `{"role": "user"|"assistant", "content": str}`; un messaggio assistant puo' avere `provider_steps` (lista opaca da ripassare invariata).

Acceptance criteria:
- `python -m unittest discover -s ToolsTests/UnitTests/GatewayGemini -v` (da TurboAiWorkingRoot) verde, senza rete e senza API key reale.

Out of scope: smoke test reale con API key (M4, a mano dell'utente).
Rollback: `git restore` di `gemini.py` ed eliminazione del test nuovo.

##### Extra Startup Files
- .ai-context/spec/channel-g-contract.md
- .turbo-ai/artifacts/provider_api.py
- .turbo-ai/artifacts/providers/gemini.py
- ToolsTests/UnitTests/GatewayGemini/test_gemini_payload.py
</task>

### Allineamento Changelog ed Expert KB per M2
<task tid="2.6">
2.6 - Allineamento Changelog ed Expert KB per M2
Objective: documentazione coerente con il layer provider implementato.
Risk: R1 · Dependencies: 2.5 · Doc impact: none

Target Paths / Actions:
- Aggiungi in `Documentation/Changelog.md` sotto `## [Unreleased]` le voci M2 (`GeminiBridge-2.1`..`2.5`), senza toccare le release storiche.
- Aggiorna `.ai-context/EXPERT_KB.md`: tabella moduli (`provider_api.py`, `gateway_config.py`, `provider_loader.py`, `providers/`), `gateway-config.json`, stato M2 `[IMPLEMENTATO]`, M3 `[PIANIFICATO]`, marker `expert-kb-baseline` all'HEAD corrente.
- M2 non cambia il TDM. Verifica che `versione-turbo-ai` in `.turbo-ai/Readme.md` resti allineata alla Unreleased (`1.6.0-alpha`).
- Esegui le suite `ToolsTests/UnitTests/GatewayApi`, `GatewayConfig`, `GatewayProviders`, `GatewayGemini`.

Acceptance criteria:
- Tutte le suite verdi.
- Changelog ed Expert KB descrivono solo cio' che esiste nel codice.

Out of scope: codice.
Rollback: `git restore` dei documenti.

##### Extra Startup Files
- Documentation/Changelog.md
- .ai-context/EXPERT_KB.md
- .turbo-ai/Readme.md
- .ai-context/spec/channel-g-contract.md
</task>

---

## M3 — Bridge Runner MitM e Integrazione Pipeline `ContextBundler` / ZIP / `ToLlm.txt` [BOZZA]

### Definizione dei task di M3
<task tid="3.0">
3.0 - Definizione dei task di M3

Objective: produrre l'handoff `.ai-context/temp/for-plan-updater.md` che definisce i task `3.1...3.k` di `M3`, pronti per `plan-updater` (D1-D3 di `.ai-context/spec/tdm-1.4-numerazione-m0.md` e `.ai-context/spec/tdm-1.5-propagazione.md`). `3.0` non modifica codice ne' piano.
Risk: R1 · Dependencies: M2 chiusa · Doc impact: none

Actions:
1. Leggi la bozza di `M3` in fondo a questo testo, integrale, e verifica `.ai-context/spec/channel-g-contract.md`, i moduli plugin di `M2` e gli script reali (`process-from-llm.py`, `process-zip-and-scripts-from-llm.py`, `unbundler.py`).
2. Scomponi la bozza in task `3.1...3.k` atomici e closed-book (ultimo task = allineamento Changelog `Unreleased` e `EXPERT_KB.md`).
3. Scrivi l'handoff nel layout di `plan-executor` sezione 5: prima riga `tid: 3.0`; Problem = "Definizione dei task di M3"; Suggested plan change = elenco completo task `3.1...3.k` in formato `plan-common` e cambio intestazione da `[BOZZA]` a `[DETTAGLIATA]`; Done = verifiche svolte; Remaining = none; Commit = no.
4. Consegna: ZIP con l'handoff e script che esegue `tai-state.py enter-role plan-updater --recover plan-executor`. Nessun advance, nessun commit. Poi sessione nuova.

Acceptance criteria:
- Ogni task proposto e' closed-book, con `tid` `3.1...3.k` crescenti, `Doc impact`, Target Paths esatti, `##### Extra Startup Files` come ultima sezione.
- L'handoff comincia con `tid: 3.0`.

Out of scope: scrivere il piano, modificare codice o skill.
Rollback: nessuno (solo file temporanei).

Bozza di M3 (testo integrale)
Intestazione: M3 — Bridge Runner MitM e Integrazione Pipeline `ContextBundler` / ZIP / `ToLlm.txt` [BOZZA]

**Obiettivi e specifiche raccolte:**
- **Classificatore deterministico risposte LLM:** distingue `context-request` standard TurboAI (`context-request-*.md`), consegna ZIP standard TurboAI (`FromLlm-*.zip` o blocco `BundleFormatVersion 3` convertibile in ZIP valido via helper sicuri), domanda/dubbio utente (precedenza allo stop), solo testo e output ambiguo (`AMBIGUOUS_FAIL_SAFE`).
- **Integrazione sicura e retrocompatibile con la pipeline esistente:** riuso diretto o hook opzionali su `process-from-llm.py` / `process-zip-and-scripts-from-llm.py` / `ContextBundler.exe` / `validate_zip_members` / `find_zip_declared_script` / `unbundler.py` per evitare collisioni con file estranei in `Downloads`, preservando al 100% i canali `AB`, `B`, `C`.
- **Runner/Bridge locale MitM (`.turbo-ai/artifacts/gateway-bridge.py` + `.turbo-ai/gateway-bridge.cmd` CRLF/UTF-8):**
  - `context-request` senza dubbi -> `ContextBundler.exe` e re-invio automatico del bundle;
  - dubbio/domanda utente -> stop e prompt input utente prima di qualsiasi altra azione;
  - consegna ZIP -> **stop MitM obbligatorio** con ispezione chiara (lista file, diff sintetico/contenuto, script completo `.py`/`.ps1`), scelte `[A]pprova / [R]ifiuta con nota / [I]nterrompi`;
  - dopo ZIP approvato -> esecuzione tramite `process-zip-and-scripts-from-llm.py`, lettura automatica `ToLlm.txt` e re-invio al modello;
  - build/test falliti -> il modello puo' preparare subito una patch/ZIP successiva, sempre con nuovo stop MitM prima dell'applicazione;
  - nessun `tai-state.py advance`, `git commit`, push o modifica manuale di stato/governance senza controllo utente.
- **Test e co-evoluzione:** unit test classificatore, staging sicuro ZIP e transizioni FSM MitM; aggiornamento `.ai-context/EXPERT_KB.md` e `Documentation/Changelog.md` (`## [Unreleased]`).

##### Extra Startup Files
- .ai-context/spec/channel-g-contract.md
- .turbo-ai/artifacts/process-from-llm.py
- .turbo-ai/artifacts/process-zip-and-scripts-from-llm.py
- .turbo-ai/artifacts/unbundler.py
</task>

---

## M4 — Guardrail Free Tier, Audit No-Leak, E2E Mock, Smoke Test Reale, Taglio `1.6.0` e `TDM 1.5.3` [BOZZA]

### Definizione dei task di M4
<task tid="4.0">
4.0 - Definizione dei task di M4

Objective: produrre l'handoff `.ai-context/temp/for-plan-updater.md` che definisce i task `4.1...4.k` di `M4`, pronti per `plan-updater` (D1-D3 di `.ai-context/spec/tdm-1.4-numerazione-m0.md` e `.ai-context/spec/tdm-1.5-propagazione.md`). `4.0` non modifica codice ne' piano.
Risk: R1 · Dependencies: M3 chiusa · Doc impact: none

Actions:
1. Leggi la bozza di `M4` in fondo a questo testo, integrale, e verifica i moduli di `M2` e `M3` e le `doc-notes` accumulate (`GeminiBridge-*.md`).
2. Scomponi la bozza in task `4.1...4.k` atomici e closed-book, includendo eventuale task `documenter` (singolo plug-in) e chiusura finale `TDM 1.5.3` + taglio `TurboAI 1.6.0`.
3. Scrivi l'handoff nel layout di `plan-executor` sezione 5: prima riga `tid: 4.0`; Problem = "Definizione dei task di M4"; Suggested plan change = elenco completo task `4.1...4.k` in formato `plan-common` e cambio intestazione da `[BOZZA]` a `[DETTAGLIATA]`; Done = verifiche svolte; Remaining = none; Commit = no.
4. Consegna: ZIP con l'handoff e script che esegue `tai-state.py enter-role plan-updater --recover plan-executor`. Nessun advance, nessun commit. Poi sessione nuova.

Acceptance criteria:
- Ogni task proposto e' closed-book, con `tid` `4.1...4.k` crescenti, `Doc impact`, Target Paths esatti, `##### Extra Startup Files` come ultima sezione.
- L'handoff comincia con `tid: 4.0`.

Out of scope: scrivere il piano, modificare codice o skill.
Rollback: nessuno (solo file temporanei).

Bozza di M4 (testo integrale)
Intestazione: M4 — Guardrail Free Tier, Audit No-Leak, E2E Mock, Smoke Test Reale, Taglio `1.6.0` e `TDM 1.5.3` [BOZZA]

**Obiettivi e specifiche raccolte:**
- **Guardrail loop semi-agentico free tier:** `max_auto_context_turns`, `max_consecutive_fix_attempts`, timeout HTTP e sottoprocessi, gestione `Ctrl+C`/eccezioni con cleanup sicuro di `.turbo-ai/temp/` e transcript redatto (zero chiavi).
- **Audit sicurezza no-leak e privacy free tier:** verifica automatica/mirata che nessuna API key o segreto possa comparire in repo, bundle, `ToLlm.txt`, transcript, log o test; avviso privacy free tier chiaro all'utente e in documentazione.
- **Suite E2E offline con plugin `mock`:** copertura di tutti i rami MitM (`context-request` auto, stop domanda, consegna ZIP approvata + ritorno `ToLlm.txt`, rifiuto con nota, loop fix-after-fail con secondo gate MitM, output ambiguo fail-safe, superamento limiti loop, `Ctrl+C`/cleanup).
- **Smoke test reale Gemini free tier (lato utente):** esecuzione guidata con API key locale dell'utente (mai condivisa in chat/repo) su scenario controllato e raccolta esiti.
- **Chiusura documentazione, `TDM 1.5.3` e taglio `TurboAI 1.6.0`:** aggiornamento `.turbo-ai/docs/TurboAI.md` a **`TDM 1.5.3`** (nuovo canale `G` Gateway, plugin provider, gestione API key/redazione, ciclo MitM e vincoli free tier), consolidamento `Documentation/Changelog.md` (`## [1.6.0]`), `.turbo-ai/Readme.md` (`versione-turbo-ai: 1.6.0`), co-evoluzione `.ai-context/EXPERT_KB.md`, archiviazione `doc-notes` in `.ai-context/doc-notes/processed/` e regressione completa `ToolsTests/`.

##### Extra Startup Files
- .ai-context/spec/channel-g-contract.md
- .ai-context/EXPERT_KB.md
- .turbo-ai/docs/TurboAI.md
- Documentation/Changelog.md
- .turbo-ai/Readme.md
</task>

---

## M5 — Unificazione `downloads_path.py` (Debito `EXPERT_KB.md` §5.1) [BOZZA]

### Definizione dei task di M5
<task tid="5.0">
5.0 - Definizione dei task di M5

Objective: produrre l'handoff `.ai-context/temp/for-plan-updater.md` che definisce i task `5.1...5.k` di `M5`, pronti per `plan-updater` (D1-D3 di `.ai-context/spec/tdm-1.4-numerazione-m0.md` e `.ai-context/spec/tdm-1.5-propagazione.md`). `5.0` non modifica codice ne' piano.
Risk: R1 · Dependencies: M4 chiusa · Doc impact: none

Actions:
1. Leggi la bozza di `M5` in fondo a questo testo, integrale, e ispeziona `downloads_path.py`, `plan-apply.py`, `startup-llm-session.py`, `aistudio-rename.py` e `list-files.py`.
2. Scomponi la bozza in task `5.1...5.k` atomici e closed-book (ultimo task = chiusura debito `EXPERT_KB.md` §5.1, Changelog e `Readme.md`).
3. Scrivi l'handoff nel layout di `plan-executor` sezione 5: prima riga `tid: 5.0`; Problem = "Definizione dei task di M5"; Suggested plan change = elenco completo task `5.1...5.k` in formato `plan-common` e cambio intestazione da `[BOZZA]` a `[DETTAGLIATA]`; Done = verifiche svolte; Remaining = none; Commit = no.
4. Consegna: ZIP con l'handoff e script che esegue `tai-state.py enter-role plan-updater --recover plan-executor`. Nessun advance, nessun commit. Poi sessione nuova.

Acceptance criteria:
- Ogni task proposto e' closed-book, con `tid` `5.1...5.k` crescenti, `Doc impact`, Target Paths esatti, `##### Extra Startup Files` come ultima sezione.
- L'handoff comincia con `tid: 5.0`.

Out of scope: scrivere il piano, modificare codice o skill.
Rollback: nessuno (solo file temporanei).

Bozza di M5 (testo integrale)
Intestazione: M5 — Unificazione `downloads_path.py` (Debito `EXPERT_KB.md` §5.1) [BOZZA]

**Obiettivi e specifiche raccolte:**
- **Risoluzione unica di `Downloads`:** estendere `.turbo-ai/artifacts/downloads_path.py` (Registro Windows `{374DE290-123F-4565-9164-39C4925E467B}` con fallback `Path.home() / "Downloads"`) ai quattro tool residui segnalati in `EXPERT_KB.md` §5.1: `plan-apply.py`, `startup-llm-session.py`, `aistudio-rename.py` (default CLI) e `list-files.py` (al posto di Known Folder API duplicata).
- **Test e regressione:** unit test con Registro Windows mockato e fallback `Path.home() / "Downloads"` (coprendo anche `Downloads` reindirizzata) senza toccare la vera `Downloads`; regressione completa `ToolsTests/`.
- **Allineamento finale:** chiusura del debito §5.1 in `.ai-context/EXPERT_KB.md`, aggiornamento `Documentation/Changelog.md` (`1.6.1`), `.turbo-ai/Readme.md` (`versione-turbo-ai`) e verifica coerenza `.turbo-ai/docs/TurboAI.md`.

##### Extra Startup Files
- .turbo-ai/artifacts/downloads_path.py
- .turbo-ai/artifacts/plan-apply.py
- .turbo-ai/artifacts/startup-llm-session.py
- .turbo-ai/artifacts/aistudio-rename.py
- .turbo-ai/artifacts/list-files.py
- .ai-context/EXPERT_KB.md
</task>