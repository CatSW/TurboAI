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

## M3 — Bridge Runner MitM e Integrazione Pipeline `ContextBundler` / ZIP / `ToLlm.txt` [DETTAGLIATA]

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

### API importabili e flag CLI retrocompatibili in process-zip-and-scripts-from-llm.py
<task tid="3.1">
3.1 - API importabili e flag CLI retrocompatibili in process-zip-and-scripts-from-llm.py

Objective: esporre un'API Python importabile a path esplicito (`process_zip_file`) e flag CLI opzionali (`--zip`, `--log-file`, `--no-tolllm-log`) in `.turbo-ai/artifacts/process-zip-and-scripts-from-llm.py`, mantenendo invariato al 100% il comportamento predefinito su `Downloads` quando invocato senza flag, e rafforzare `validate_zip_members` contro backslash/symlink.
Risk: R2 · Dependencies: 2.6 (M2 chiusa) · Doc impact: none

Target Paths / Actions:
- Modificare `.turbo-ai/artifacts/process-zip-and-scripts-from-llm.py`:
  - Definire `ZipProcessResult` (dataclass o dict documentato) e funzione importabile `process_zip_file(zip_path: Path, *, solution_root: Path | None = None, history_dir: Path | None = None, log_file: Path | None = None, write_tolllm_log: bool = True, on_log: Callable[[str], None] | None = None)` che: valida path esistente e ZIP leggibile; archivia in `history_dir` (`archive_zip_to_history(src_zip, history_dir=..., solution_root=...)` parametrizzabile, con fallback sicuro se il path e' fuori da `solution_root`); esegue `validate_zip_members` e `find_zip_declared_script`; estrae e aggiorna `mtime` (T4.1); esegue l'eventuale script dichiarato catturando sempre stdout/stderr/returncode in `output_lines` anche con `write_tolllm_log=False`; elimina lo script estratto nel blocco `finally` (T2.3).
  - Contratto log esplicito (nessuna scrittura sul globale `TO_LLM_PATH` quando chiamato via API con log isolato/disabilitato): con `write_tolllm_log=True` scrive su `log_file` se fornito, altrimenti su `TO_LLM_PATH` (`Downloads/ToLlm.txt`); con `write_tolllm_log=False` disabilita qualunque scrittura su file (mantenendo cattura `output_lines` in memoria e callback `on_log`). Rendere `log()` e `run_and_capture()` sicuri rispetto a questo contratto.
  - Aggiungere `argparse` in `main()` con flag opzionali `--zip <path>`, `--log-file <path>`, `--no-tolllm-log`; in assenza di `--zip` eseguire invariato il flusso storico su `Downloads` (ZIP o standalone script T2.4).
  - Rafforzare `validate_zip_members(members, solution_root, infos=None)`: normalizzare `\` -> `/`, rifiutare path assoluti, drive letter, traversal `..`, destinazioni fuori `solution_root` ed entry symlink (`(info.external_attr >> 16) & 0o170000 == 0o120000` se `infos` fornito; passarlo sempre in `process_zip_file` e nel ramo ZIP di `main()`). Rimuovere il doppio `.replace("\\", "/")` ridondante in `find_zip_declared_script`.
- Creare `ToolsTests/UnitTests/GatewayPipeline/__init__.py` e `ToolsTests/UnitTests/GatewayPipeline/test_process_zip_api.py` (solo stdlib `unittest` + `tempfile` + `importlib.util`):
  - Test `process_zip_file` con ZIP valido senza script e con script `.py` (verifica estrazione, timestamp, archiviazione in `history_dir`, cattura stdout/returncode, rimozione script in `finally`).
  - Test rifiuto traversal `..`, backslash traversal `a\..\..\b`, path assoluto Unix/Windows, symlink ZIP entry, >1 script in `.turbo-ai/temp/FromLlm-*` (nessuna estrazione su errore).
  - Test isolamento log: con `write_tolllm_log=False` nessun file log viene scritto (ma `output_lines` e' popolato); con `log_file` custom e `write_tolllm_log=True` scrive solo su `log_file` e `Downloads/ToLlm.txt` non viene creato ne' modificato.
  - Test CLI `--zip`, `--no-tolllm-log`, `--log-file` e verifica regressione flusso default senza flag (su directory finta via patch/env se applicabile).

Acceptance criteria:
- `process_zip_file()` importabile via `importlib.util` senza side effect su `Downloads/ToLlm.txt` (con `write_tolllm_log=False` o `log_file` esplicito).
- Flag `--zip`, `--log-file`, `--no-tolllm-log` funzionanti; senza flag il comportamento `Downloads` resta invariato.
- Entry symlink, backslash traversal, path assoluti e >1 script rifiutati prima dell'estrazione.
- Suite `ToolsTests/UnitTests/GatewayPipeline/test_process_zip_api.py` eseguita con esito 100% pass.
- PROPAGATE TO 3.2, 3.3, 3.4: firma esatta, contratto log (`write_tolllm_log`/`log_file`) e campi di ritorno di `process_zip_file(...)`, piu' firma aggiornata di `validate_zip_members(...)` in `.turbo-ai/artifacts/process-zip-and-scripts-from-llm.py`.

Out of scope: modifiche a `process-from-llm.py`, `gateway-bridge.py`, `unbundler.py`, `tai-state.py` o `Downloads` reali.
Rollback: ripristinare `.turbo-ai/artifacts/process-zip-and-scripts-from-llm.py` e rimuovere `ToolsTests/UnitTests/GatewayPipeline/__init__.py` e `ToolsTests/UnitTests/GatewayPipeline/test_process_zip_api.py`.

##### Extra Startup Files
- .ai-context/spec/channel-g-contract.md
- .turbo-ai/artifacts/process-zip-and-scripts-from-llm.py
- .turbo-ai/artifacts/downloads_path.py
</task>

### API importabili e flag CLI retrocompatibili in process-from-llm.py
<task tid="3.2">
3.2 - API importabili e flag CLI retrocompatibili in process-from-llm.py

Objective: esporre `process_context_request()` e flag CLI opzionali (`--request`, `--zip`, `--log-file`, `--no-tolllm-log`) in `.turbo-ai/artifacts/process-from-llm.py`, eliminando la delega cieca via subprocess verso `Downloads` quando il path ZIP e' noto e verificando i flag reali di `ContextBundler.exe`, mantenendo invariato il flusso default su `Downloads`.
Risk: R2 · Dependencies: 3.1 · Doc impact: none

Target Paths / Actions:
- Verificare preliminarmente `.turbo-ai/artifacts/ContextBundler.exe --help` (o output di uso non distruttivo) per accertare se accetta un path esplicito della request (es. `--request` / argomento posizionale); **non inventare flag non verificati**.
- Modificare `.turbo-ai/artifacts/process-from-llm.py`:
  - Definire `ContextRequestResult` (dataclass o dict documentato) e funzione importabile `process_context_request(request_path: Path, *, solution_root: Path | None = None, utility_root: Path | None = None, log_file: Path | None = None, write_tolllm_log: bool = True, bundler_exe: Path | None = None, bundler_runner: Callable[..., int] | None = None, archive_request: bool = False, on_log: Callable[[str], None] | None = None)` che: legge il contenuto della request prima della chiamata al bundler; risolve `base64` via `resolve_base64_mode(solution_root)`; invoca `ContextBundler.exe` con il flag verificato (o, se `ContextBundler.exe` non espone flag di path esplicito, solleva errore esplicito o applica il contratto verificato documentandolo chiaramente, lasciando `bundler_runner` iniettabile per i test); archivia solo se `archive_request=True`; applica lo stesso contratto log di `3.1` (`write_tolllm_log=True` -> scrive su `log_file` se fornito o `TO_LLM_PATH`; `write_tolllm_log=False` -> nessuna scrittura su file); cattura e restituisce `returncode`, `request_content`, `output_lines`, `bundle_path` (se individuabile), `base64_mode`, `base64_source`.
  - Sostituire la delega cieca in `run_process_zip_and_scripts()` quando e' noto un `zip_path`: caricare `.turbo-ai/artifacts/process-zip-and-scripts-from-llm.py` via `importlib.util.spec_from_file_location` e invocare `process_zip_file(zip_path, ...)` propagando `log_file`/`write_tolllm_log`/`on_log`. Mantenere il comportamento storico per gli script standalone `FromLlm-*.{py|ps1}` e per le post-azioni `FromC` su successo (fail-fast).
  - Aggiungere `argparse` in `main()` con `--request <path>`, `--zip <path>`, `--log-file <path>`, `--no-tolllm-log` (rifiutare la combinazione simultanea `--request` + `--zip` con exit code 2); senza flag resta invariato il flusso storico su `Downloads`.
  - Rendere `log()` rispettoso di `log_file` / `write_tolllm_log` senza mutare il globale `TO_LLM_PATH` quando chiamato via API.
- Creare `ToolsTests/UnitTests/GatewayPipeline/test_process_from_llm_api.py` (solo stdlib `unittest` + `tempfile` + `importlib.util`):
  - Test `process_context_request()` con `bundler_runner` finto e verifica cattura `request_content`, risoluzione `base64`, `output_lines`, mancata scrittura di `Downloads/ToLlm.txt` con `write_tolllm_log=False` e con `log_file` custom (`write_tolllm_log=True`).
  - Test delega esplicita `--zip` / `run_process_zip_and_scripts(zip_path=...)` verificando che passi il path esplicito a `process_zip_file()` senza riscansionare `Downloads`.
  - Test errore esplicito su `--request` e `--zip` passati insieme.
  - Test assenza regressioni sui helper `sanitize_name`, `is_context_request`, `is_fromllm`, `is_fromc_original`.

Acceptance criteria:
- Output reale di `ContextBundler.exe --help` verificato e registrato (nessun flag inventato).
- `process_context_request()` importabile senza side effect su `Downloads/ToLlm.txt`.
- Con path ZIP esplicito non esiste piu' delega cieca via subprocess che riscansiona `Downloads`.
- Flusso default senza flag preservato per watcher, `AB`, `B`, `C`, `FromC`.
- Suite `ToolsTests/UnitTests/GatewayPipeline/test_process_from_llm_api.py` e `test_process_zip_api.py` eseguite con esito 100% pass.
- PROPAGATE TO 3.4, 3.6: firma esatta e ritorno di `process_context_request(...)` in `.turbo-ai/artifacts/process-from-llm.py` e flag CLI reali supportati da `ContextBundler.exe` (o limitazione accertata).

Out of scope: riscrivere `ContextBundler.exe`, modificare `gateway-bridge.py`, `unbundler.py`, watcher `.cmd` o `tai-state.py`.
Rollback: ripristinare `.turbo-ai/artifacts/process-from-llm.py` e rimuovere `ToolsTests/UnitTests/GatewayPipeline/test_process_from_llm_api.py`.

##### Extra Startup Files
- .ai-context/spec/channel-g-contract.md
- .turbo-ai/artifacts/process-from-llm.py
- .turbo-ai/artifacts/process-zip-and-scripts-from-llm.py
- .turbo-ai/artifacts/downloads_path.py
</task>

### Classificatore deterministico risposte LLM e staging sicuro ZIP
<task tid="3.3">
3.3 - Classificatore deterministico risposte LLM e staging sicuro ZIP

Objective: implementare `.turbo-ai/artifacts/gateway_classifier.py` (solo stdlib) che classifica deterministicamente ogni risposta LLM nei 5 esiti esclusivi di `.ai-context/spec/channel-g-contract.md`, valida in modo strict i bundle `BundleFormatVersion 3` (senza `SystemExit` e senza tollerare troncamenti/mismatch) e li converte in ZIP sicuri in staging isolato riusando `unbundler.py`, `genera_zip.make_zip_from_tree` e `process-zip-and-scripts-from-llm.py`.
Risk: R2 · Dependencies: 3.1 · Doc impact: none

Target Paths / Actions:
- Creare `.turbo-ai/artifacts/gateway_classifier.py` (solo stdlib + import locali sicuri di `unbundler`, `genera_zip` e funzioni validate di `process-zip-and-scripts-from-llm.py` via `importlib.util`):
  - Costanti/Enum `ResponseKind`: `AMBIGUOUS_FAIL_SAFE`, `USER_QUESTION_STOP`, `ZIP_DELIVERY_MITM`, `CONTEXT_REQUEST_AUTO`, `TEXT_ONLY_STOP`.
  - Dataclass `ClassificationResult` con `kind`, `reason`, `context_request_name`, `context_request_text`, `context_request_paths`, `staged_zip_path`, `zip_members`, `declared_script`, `script_preview`, `file_previews`, `warnings`.
  - Funzione `classify_response(text: str, *, staging_dir: Path, solution_root: Path | None = None, artifact_zip_path: Path | None = None, description: str = "bridge") -> ClassificationResult` con ordine di valutazione rigoroso (primo match vincente):
    1. **Malformato / misto / insicuro -> `AMBIGUOUS_FAIL_SAFE`**: header blocco file V3 (`<<<FILE ...>>>`) senza relativa chiusura o tag di chiusura orfano; path duplicati, vuoti, assoluti, con `\`, drive letter `:`, traversal `..`, caratteri NUL o fuori da `staging_dir`/`solution_root` (validare preventivamente o intercettare `SystemExit` da `unbundler.die()` senza mai lasciarlo propagare); dichiarazione `bytes` o `sha256` non corrispondente al contenuto estratto; `>1` script in `.turbo-ai/temp/FromLlm-*.{py|ps1}`; combinazioni incompatibili (`context-request` + V3/ZIP, piu' `context-request` distinti, V3/ZIP + domanda/dubbio non risolto); `context-request` malformata (wildcard `*`/`?`, path assoluti/`..`, testo estraneo nella lista path).
    2. **Dubbi / domande esplicite -> `USER_QUESTION_STOP`**: precedenza assoluta su `context-request` e su `TEXT_ONLY_STOP`. Ignorare `?` e marker dentro code fence, URL (`?key=`, `?v=`), blocchi `context-request` e blocchi file V3. Rilevare in modo deterministico domande/richieste di conferma/scelta IT/EN (`?` in prosa esterna, `TAI-DIAGNOSTICS`, richieste esplicite di conferma/scelta/chiarimento).
    3. **Consegna ZIP / Bundle V3 -> `ZIP_DELIVERY_MITM`**: accetta blocco `BundleFormatVersion 3` (`# CONTEXT BUNDLE`, `# BundleFormatVersion: 3` + 1+ blocchi file completi) oppure `artifact_zip_path` (`FromLlm-*.zip`). Valida membri con `validate_zip_members(..., infos=...)` e `find_zip_declared_script(...)` di `process-zip-and-scripts-from-llm.py`; converte il V3 validato in ZIP dentro `staging_dir` (mai `Downloads`) via `genera_zip.make_zip_from_tree(tree_dir, zip_path)`, rimuovendo la directory di estrazione temporanea. Prepara `zip_members`, `declared_script`, `script_preview` (testo completo dell'eventuale script `.py`/`.ps1`) e anteprima testuale/diff sintetico dei file rispetto a `solution_root`.
    4. **Context-request standard -> `CONTEXT_REQUEST_AUTO`**: estrae blocco `context-request-*.md` (rimuovendo opzionale front-matter AI Studio `---\nfilename: context-request-*.md\n---` secondo formato noto); verifica prima riga `# files needed for ...` e lista di soli path relativi sicuri (no wildcard, no assoluti, no `..`, no dubbi espliciti).
    5. **Solo testo -> `TEXT_ONLY_STOP`**.
- Creare `ToolsTests/UnitTests/GatewayClassifier/__init__.py` e `ToolsTests/UnitTests/GatewayClassifier/test_gateway_classifier.py` (solo stdlib `unittest` + `tempfile`):
  - Test per ciascuno dei 5 esiti esclusivi.
  - Precedenza: `context-request` + domanda -> `USER_QUESTION_STOP`; V3 + `context-request` -> `AMBIGUOUS_FAIL_SAFE`; V3 + domanda -> `AMBIGUOUS_FAIL_SAFE`; piu' `context-request` -> `AMBIGUOUS_FAIL_SAFE`.
  - Sicurezza strict: blocco file V3 non chiuso -> `AMBIGUOUS_FAIL_SAFE`; `bytes`/`sha256` errati -> `AMBIGUOUS_FAIL_SAFE`; traversal `..`/drive/assoluto/symlink -> `AMBIGUOUS_FAIL_SAFE`; 2 script in `.turbo-ai/temp/FromLlm-*` -> `AMBIGUOUS_FAIL_SAFE`; `context-request` con wildcard `*` o `..` -> `AMBIGUOUS_FAIL_SAFE`.
  - Falso positivo domande: `?` dentro URL (`https://example.com/?key=x`), code fence e payload file V3 non deve attivare `USER_QUESTION_STOP`.
  - Front-matter AI Studio su `context-request-*.md` rimosso correttamente.
  - Conversione V3 -> ZIP via `genera_zip.make_zip_from_tree` verificando integrita' dello ZIP prodotto, presenza `script_preview` completo, pulizia albero temp, nessuna scrittura in `Downloads`, nessun `SystemExit`.

Acceptance criteria:
- Modulo `gateway_classifier.py` puro (stdlib + helper locali), zero rete, zero accessi a `Downloads`, zero `SystemExit` su input malformati/malevoli.
- Non altera `unbundler.py` ne' `genera_zip.py` (compatibilita' canale C preservata).
- Suite `ToolsTests/UnitTests/GatewayClassifier/test_gateway_classifier.py` eseguita con esito 100% pass.
- PROPAGATE TO 3.4, 3.5: API esatta di `.turbo-ai/artifacts/gateway_classifier.py` (`ResponseKind`, `ClassificationResult`, firma `classify_response` ed eventuali helper di preview/diff).

Out of scope: chiamate LLM/rete, loop runner MitM (`gateway-bridge.py`), modifiche a `unbundler.py`, `genera_zip.py`, `tai-state.py`.
Rollback: rimuovere `.turbo-ai/artifacts/gateway_classifier.py`, `ToolsTests/UnitTests/GatewayClassifier/__init__.py` e `ToolsTests/UnitTests/GatewayClassifier/test_gateway_classifier.py`.

##### Extra Startup Files
- .ai-context/spec/channel-g-contract.md
- .turbo-ai/artifacts/unbundler.py
- .turbo-ai/artifacts/genera_zip.py
- .turbo-ai/artifacts/process-zip-and-scripts-from-llm.py
</task>

### Runner/Bridge locale MitM (gateway-bridge.py) e unit test FSM
<task tid="3.4">
3.4 - Runner/Bridge locale MitM (gateway-bridge.py) e unit test FSM

Objective: implementare `.turbo-ai/artifacts/gateway-bridge.py` (solo stdlib + moduli M2 + `3.1`/`3.2`/`3.3`) con l'intera FSM MitM di `.ai-context/spec/channel-g-contract.md`, ispezione obbligatoria degli ZIP/diff/script, redazione segreti, round-trip `provider_steps` e limiti anti-loop, piu' suite offline di unit test FSM.
Risk: R3 · Dependencies: 3.1, 3.2, 3.3 · Doc impact: none

Target Paths / Actions:
- Creare `.turbo-ai/artifacts/gateway-bridge.py`:
  - Caricamento fail-fast config e plugin via `gateway_config.load_gateway_config()` e `provider_loader.load_provider(config)` (non raddoppiare retry attorno a `provider.send()`; `gemini.py` gestisce gia' `call_with_retry()`).
  - Redazione `[REDACTED]` via `provider_api.redact()` su tutto cio' che viene stampato, loggato, salvato in staging o re-inviato al modello (includendo la API key letta solo in memoria se disponibile).
  - Preservazione history multi-turno `messages`: ogni risposta `assistant` conserva `provider_steps` opachi (se presenti su `ProviderResponse`) da rimandare invariati al turno successivo (`store: false`).
  - FSM MitM esplicita (stati `SEND_BUNDLE`, `CLASSIFY_RESPONSE`, `CONTEXT_REQUEST_AUTO`, `USER_QUESTION_STOP`, `ZIP_DELIVERY_MITM`, `APPLY_APPROVED_ZIP`, `SEND_TO_LLM_AUTO`, `TEXT_ONLY_STOP`, `AMBIGUOUS_FAIL_SAFE`):
    - `CONTEXT_REQUEST_AUTO`: applica il limite `max_auto_context_turns` (stop utente al superamento); scrive la request in staging isolato, invoca `process_context_request(..., log_file=staging_dir / "ToLlm.txt", write_tolllm_log=True)` (mai `Downloads/ToLlm.txt`) e re-invia il bundle risultante al modello (gestendo esplicitamente l'eventuale limitazione/esito di `ContextBundler.exe` accertato in `3.2`).
    - `USER_QUESTION_STOP`: mostra risposta redatta e ferma il flusso con prompt utente (replica -> `SEND_TO_LLM_AUTO`, oppure `[I]nterrompi` / EOF -> stop pulito).
    - `ZIP_DELIVERY_MITM`: **stop MitM obbligatorio** su ogni consegna ZIP (anche in `fix-after-fail`). Stampa riepilogo ispezione: lista file (nuovi/sovrascrittura vs `solution_root`), diff unificato o anteprima contenuto file testuali, testo **completo** dell'eventuale script `.turbo-ai/temp/FromLlm-*.{py|ps1}`. Prompt interattivo `[A]pprova / [R]ifiuta con nota / [I]nterrompi` (re-prompt su scelta invalida; EOF -> stop). `[R]` invia la nota come turno `user` -> `SEND_TO_LLM_AUTO`; `[I]` esce senza toccare il repo; `[A]` -> `APPLY_APPROVED_ZIP`.
    - `APPLY_APPROVED_ZIP`: invoca `process_zip_file(staged_zip, solution_root=..., log_file=staging_dir / "ToLlm.txt", write_tolllm_log=True)` (lettura automatica del log `ToLlm.txt` isolato di staging, nessuna collisione con `Downloads/ToLlm.txt`). Se `returncode == 0`: stampa esito e si ferma per verifica utente (mai `advance`, `commit`, `push`). Se `returncode != 0`: incrementa `consecutive_fix_attempts`; se `<= max_consecutive_fix_attempts` re-invia output redatto -> `SEND_TO_LLM_AUTO` -> `CLASSIFY_RESPONSE` (ogni patch successiva ripassa da `ZIP_DELIVERY_MITM`); oltre il cap si ferma.
    - `TEXT_ONLY_STOP`: mostra testo redatto e ferma l'utente (con opzione replica o stop).
    - `AMBIGUOUS_FAIL_SAFE`: mostra diagnosi e si ferma subito (exit non-zero), zero azioni automatiche.
  - CLI `argparse`: `--config <path>` (default `.turbo-ai/gateway-config.json`), `--bundle <path>` o `--prompt <text>` (mutuamente esclusivi, uno obbligatorio), `--system-file <path>` (opzionale), `--staging-dir <path>` (opzionale, isolata, mai `Downloads`), `--non-interactive` (non blocca su `input()`, termina pulito agli stop MitM).
  - Seam iniettabili (`provider`, `input_fn`, `output_fn`, `request_runner`, `zip_runner`, `solution_root`, `staging_dir`) per test deterministici offline.
  - Divieto assoluto di `tai-state.py advance`, `git commit`, `git push` o scrittura su `.ai-context/tai-state.json` e `.ai-context/SOLUTION_GOVERNANCE.md`.
- Creare `ToolsTests/UnitTests/GatewayBridge/__init__.py` e `ToolsTests/UnitTests/GatewayBridge/test_gateway_bridge_fsm.py` (solo stdlib `unittest` + `MockProvider` + runner finti):
  - `CONTEXT_REQUEST_AUTO`: ciclo automatico con invio bundle e stop esatto al raggiungimento di `max_auto_context_turns`.
  - `USER_QUESTION_STOP`: precedenza, replica utente e interruzione.
  - `ZIP_DELIVERY_MITM`: `[A]` successo -> stop (verifica zero chiamate a `git`/`tai-state`), `[R]` con nota -> re-invio -> secondo stop MitM obbligatorio, `[I]` -> zero chiamate a `zip_runner`.
  - `fix-after-fail`: fallimento script -> output redatto re-inviato -> secondo ZIP impone nuovo stop MitM; stop al superamento di `max_consecutive_fix_attempts`.
  - `AMBIGUOUS_FAIL_SAFE` e `TEXT_ONLY_STOP`: stop senza esecuzione runner.
  - Verifica round-trip `provider_steps` invariati su multi-turno.
  - Verifica redazione segreti su console, log staging e messaggi re-inviati al modello.
  - Verifica `--non-interactive` e config fail-fast (`free_tier_privacy_ack: false` rifiutato con `gemini`).

Acceptance criteria:
- Tutte le transizioni FSM conformi a `.ai-context/spec/channel-g-contract.md` §2 e §7.
- Nessun double-retry attorno a `provider.send()`; `provider_steps` preservati invariati; segreti redatti `[REDACTED]`.
- `ZIP_DELIVERY_MITM` non aggirabile neppure in `fix-after-fail`.
- Suite `ToolsTests/UnitTests/GatewayBridge/test_gateway_bridge_fsm.py` eseguita con esito 100% pass (zero rete).
- PROPAGATE TO 3.5: flag CLI, codici di uscita e firme dei seam iniettabili di `.turbo-ai/artifacts/gateway-bridge.py`.

Out of scope: chiamate live a Gemini API, modifiche a `gateway-config.json` (resta `free_tier_privacy_ack: false`), modifiche a `tai-state.py`, creazione di `gateway-bridge.cmd` (`3.5`).
Rollback: rimuovere `.turbo-ai/artifacts/gateway-bridge.py`, `ToolsTests/UnitTests/GatewayBridge/__init__.py` e `ToolsTests/UnitTests/GatewayBridge/test_gateway_bridge_fsm.py`.

##### Extra Startup Files
- .ai-context/spec/channel-g-contract.md
- .turbo-ai/artifacts/provider_api.py
- .turbo-ai/artifacts/gateway_config.py
- .turbo-ai/artifacts/provider_loader.py
- .turbo-ai/artifacts/providers/mock.py
- .turbo-ai/artifacts/gateway_classifier.py
- .turbo-ai/artifacts/process-from-llm.py
- .turbo-ai/artifacts/process-zip-and-scripts-from-llm.py
- .turbo-ai/gateway-config.json
</task>

### Wrapper gateway-bridge.cmd e test di integrazione end-to-end offline
<task tid="3.5">
3.5 - Wrapper gateway-bridge.cmd e test di integrazione end-to-end offline

Objective: fornire il launcher Windows `.turbo-ai/gateway-bridge.cmd` (CRLF/UTF-8) e una suite di integrazione end-to-end offline che collega `gateway-bridge.py` + `gateway_classifier.py` + `process_zip_file()` reale + `MockProvider` in directory temporanea isolata, verificando anche la non-interferenza con `Downloads/ToLlm.txt`.
Risk: R2 · Dependencies: 3.4 · Doc impact: none

Target Paths / Actions:
- Creare `.turbo-ai/gateway-bridge.cmd` (CRLF, `@echo off`, `chcp 65001 >nul`, `set "PYTHONUTF8=1"`, `set "PYTHONIOENCODING=utf-8"`, `python "%~dp0artifacts\gateway-bridge.py" %*`, propagazione esatta di `%ERRORLEVEL%` con `exit /b %ERRORLEVEL%`).
- Creare `ToolsTests/UnitTests/GatewayBridge/test_gateway_bridge_e2e.py` (solo stdlib `unittest` + `tempfile` + `MockProvider`, zero rete):
  - Flusso E2E V3 -> `gateway_classifier` -> ZIP in staging -> `[A]` -> `process_zip_file()` reale su `solution_root` temporanea -> esecuzione script `.turbo-ai/temp/FromLlm-*.py` reale -> lettura `ToLlm.txt` di staging -> stop su successo e verifica eliminazione script estratto (T2.3) + archiviazione ZIP in `history/`.
  - Flusso E2E `fix-after-fail` reale: primo ZIP con script `.py` che stampa su stdout/stderr e termina con exit code 1 -> lettura `ToLlm.txt` di staging e re-invio al `MockProvider` -> secondo ZIP che passa con exit code 0 dopo nuovo stop MitM `[A]`.
  - Verifica isolamento `Downloads`: un file sentinella `Downloads/ToLlm.txt` (finto via `tempdir`/env) e file estranei `FromLlm-other.zip` / `context-request-other.md` non vengono letti, modificati ne' troncati.
  - Verifica formale `.turbo-ai/gateway-bridge.cmd`: presenza CRLF (no bare LF), `chcp 65001`, `PYTHONUTF8=1`, `PYTHONIOENCODING=utf-8`, riferimento relativo a `%~dp0artifacts\gateway-bridge.py`, nessuna path assoluta/username hardcoded.
  - Eseguire discovery/test complessivi sui gruppi `GatewayApi`, `GatewayConfig`, `GatewayProviders`, `GatewayGemini`, `GatewayPipeline`, `GatewayClassifier`, `GatewayBridge` (nessuna regressione).

Acceptance criteria:
- `.turbo-ai/gateway-bridge.cmd` conforme alle convenzioni `.cmd` UTF-8/CRLF del repo.
- Suite `ToolsTests/UnitTests/GatewayBridge/test_gateway_bridge_e2e.py` e tutte le suite `ToolsTests/UnitTests/Gateway*` eseguite con esito 100% pass.
- Nessun file reale in `Downloads` o nel repo toccato durante i test.
- PROPAGATE TO 3.6: elenco esatto file aggiunti/modificati in M3 e conteggi test verificati per ciascuna suite `ToolsTests/UnitTests/Gateway*`.

Out of scope: test live API con chiave reale, modifica di `.turbo-ai/gateway-config.json` o `aaa-startup-llm-session.cmd`.
Rollback: rimuovere `.turbo-ai/gateway-bridge.cmd` e `ToolsTests/UnitTests/GatewayBridge/test_gateway_bridge_e2e.py`.

##### Extra Startup Files
- .ai-context/spec/channel-g-contract.md
- .turbo-ai/artifacts/gateway-bridge.py
- .turbo-ai/artifacts/gateway_classifier.py
- .turbo-ai/artifacts/process-from-llm.py
- .turbo-ai/artifacts/process-zip-and-scripts-from-llm.py
- .turbo-ai/artifacts/providers/mock.py
- .turbo-ai/gateway-config.json
</task>

### Allineamento Changelog Unreleased ed Expert KB per M3
<task tid="3.6">
3.6 - Allineamento Changelog Unreleased ed Expert KB per M3

Objective: allineare `Documentation/Changelog.md` (`## [Unreleased]`) e `.ai-context/EXPERT_KB.md` con tutte le consegne reali di M3 (`3.1`-`3.5`), verificare la coerenza di `.ai-context/spec/channel-g-contract.md` rispetto all'implementazione e registrare l'esito complessivo dei test `Gateway*`.
Risk: R1 · Dependencies: 3.5 · Doc impact: none

Target Paths / Actions:
- Aggiornare `Documentation/Changelog.md` aggiungendo nella sezione `## [Unreleased]` (senza alterare le release storiche ne' incrementare la versione di release, secondo prassi M2) le voci `[GeminiBridge-3.1]`...`[GeminiBridge-3.5]` sotto `### Added` / `### Changed` (API importabili e flag CLI retrocompatibili su `process-zip-and-scripts-from-llm.py` e `process-from-llm.py`, `gateway_classifier.py`, `gateway-bridge.py`, `gateway-bridge.cmd`, relative suite test e conteggi verificati). Rispettare l'override di `SOLUTION_GOVERNANCE.md` per il changelog interno TurboAI.
- Aggiornare `.ai-context/EXPERT_KB.md` con stato effettivo di M3: architettura moduli (`gateway_classifier.py`, `gateway-bridge.py`, `gateway-bridge.cmd`), contratto API importabili dei due script pipeline, nota sull'eventuale comportamento verificato di `ContextBundler.exe` (`3.2`), garanzie di isolamento da `Downloads/ToLlm.txt` e confini MitM.
- Aggiornare `.ai-context/spec/channel-g-contract.md` solo se emergono piccoli scostamenti fattuali accertati durante `3.1`-`3.5` (es. status da `Drafted` a stato coerente o note CLI `ContextBundler.exe`), senza indebolire i vincoli di sicurezza.
- Verificare coerenza con `git status` / `git diff` e confermare `.turbo-ai/gateway-config.json` ancora con `free_tier_privacy_ack: false` e nessun segreto tracciato.

Acceptance criteria:
- `Documentation/Changelog.md` (`## [Unreleased]`) e `.ai-context/EXPERT_KB.md` allineati esattamente ai file e ai conteggi test reali di M3.
- `.turbo-ai/gateway-config.json` invariato (`free_tier_privacy_ack: false`), zero segreti nel diff.
- Nessuna modifica a codice sorgente o test.

Out of scope: release tagging/bump versione nel front-matter (si aggiorna solo `## [Unreleased]`), modifiche codice, push remoto.
Rollback: ripristinare `Documentation/Changelog.md`, `.ai-context/EXPERT_KB.md` e (se toccato) `.ai-context/spec/channel-g-contract.md`.

##### Extra Startup Files
- Documentation/Changelog.md
- .ai-context/EXPERT_KB.md
- .ai-context/spec/channel-g-contract.md
</task>

---

## M4 — Guardrail Free Tier, Audit No-Leak, E2E Mock, Smoke Test Reale, Taglio `1.6.0` e `TDM 1.5.3` [DETTAGLIATA]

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

### Delivery V3 senza hash e redazione non distruttiva
<task tid="4.1">
4.1 - Delivery V3 senza hash e redazione non distruttiva

Objective: far si' che un payload V3 prodotto da un LLM arrivi al gate MitM e venga applicato byte per byte, senza alterazioni causate dalla redazione a pattern e senza obbligo di `bytes=`/`sha256=` lato modello.
Risk: R3 · Dependencies: 4.0 · Doc impact: note

Target Paths / Actions:
- Se la sessione non e' su canale `G`, richiedere via `context-request` runtime `.turbo-ai/skills/G/turbo-core.md` (non elencato in `Extra Startup Files` per `turbo-core` §3.2).
- Modificare `.turbo-ai/skills/G/turbo-core.md` (§6.3, §10; versione `1.0.0` -> `1.1.0`): il blocco file e' `<<<FILE path="...">>>` ... `<<<END FILE>>>`; il modello NON emette `bytes=` ne' `sha256=` (non affidabili via API senza esecuzione di codice). Il classificatore continua a verificarli se presenti. Allineare `.ai-context/spec/channel-g-contract.md` (§3).
- Modificare `.turbo-ai/artifacts/provider_api.py`: separare la redazione letterale dei segreti noti (per contenuti: bundle iniziale, context bundle, messaggi utente, risposta del modello) dalla redazione a pattern (per log, errori, eccezioni e output degli script). Non rompere la firma esistente di `redact()` usata dai plugin/test esistenti.
- Modificare `.turbo-ai/artifacts/gateway-bridge.py`: usare la sola redazione letterale sui contenuti e sull'anteprima MitM (l'utente approva esattamente cio' che viene applicato); mantenere i pattern su log, errori ed esiti.
- Estendere i test (`ToolsTests/UnitTests/GatewayApi/test_provider_api.py` e `ToolsTests/UnitTests/GatewayBridge/test_gateway_bridge_e2e.py`):
  - sorgente C# con `Authorization = new ...` e `Bearer token` in prosa resta identico nel bundle inviato e nel file applicato;
  - payload V3 senza `bytes=`/`sha256=` arriva a `ZIP_DELIVERY_MITM` e viene applicato byte per byte;
  - chiave API letterale passata come segreto resta sempre `[REDACTED]` (anche nei contenuti);
  - payload V3 senza `<<<END FILE>>>` resta `AMBIGUOUS_FAIL_SAFE`.
- Eseguire le suite `ToolsTests/UnitTests/Gateway*` (inclusi `GatewayApi`, `GatewayClassifier`, `GatewayBridge`).
- Creare `.ai-context/doc-notes/GeminiBridge-4.1.md` (max 15 righe, prima riga `tid: 4.1`, formato D4).

Acceptance criteria:
- Nuovi test e tutte le suite `ToolsTests/UnitTests/Gateway*` verdi (zero rete).
- `.turbo-ai/skills/G/turbo-core.md` (`1.1.0`) e `.ai-context/spec/channel-g-contract.md` coerenti; `gateway_classifier.py` continua a validare `bytes=`/`sha256=` quando presenti.
- `.ai-context/doc-notes/GeminiBridge-4.1.md` conforme D4 e inclusa nello ZIP di chiusura.
- PROPAGATE TO 4.2, 4.3, 4.4: nomi e firme esatte degli helper di redazione letterale vs pattern in `.turbo-ai/artifacts/provider_api.py`.

Out of scope: rimozione del controllo `bytes=`/`sha256=` quando presenti in `gateway_classifier.py`; modifiche agli altri canali (`A`, `AB`, `B`, `C`); modifica di `.turbo-ai/gateway-config.json`.
Rollback: `git restore` dei file modificati ed eliminazione di `.ai-context/doc-notes/GeminiBridge-4.1.md`.

##### Extra Startup Files
- .ai-context/spec/channel-g-contract.md
- .turbo-ai/artifacts/provider_api.py
- .turbo-ai/artifacts/gateway-bridge.py
- .turbo-ai/artifacts/gateway_classifier.py
- ToolsTests/UnitTests/GatewayApi/test_provider_api.py
- ToolsTests/UnitTests/GatewayBridge/test_gateway_bridge_e2e.py
</task>

### Guardrail sui sottoprocessi: ambiente, stdin, timeout
<task tid="4.2">
4.2 - Guardrail sui sottoprocessi: ambiente, stdin, timeout

Objective: impedire che gli script degli ZIP approvati e `ContextBundler` lanciati dal bridge `G` ricevano la API key, restino bloccati su `stdin` o superino il timeout configurato, mantenendo invariati i default per gli altri canali (`AB`, `B`, `C`).
Risk: R3 · Dependencies: 4.1 · Doc impact: note

Target Paths / Actions:
- Modificare `.turbo-ai/artifacts/process-zip-and-scripts-from-llm.py` e `.turbo-ai/artifacts/process-from-llm.py`: aggiungere parametri opzionali per escludere variabili d'ambiente dal processo figlio, impostare un timeout e usare `stdin=DEVNULL` quando invocati dal bridge. I default quando invocati da watcher o CLI senza flag restano invariati per `AB`, `B`, `C`.
- Gestione timeout: terminare l'intero albero dei processi (`taskkill /T /F` su Windows; terminazione sicura dell'albero anche se il figlio non produce output); restituire returncode diverso da `0` e messaggio esplicito in `output_lines` (cosi' lo script entra nel ciclo `fix-after-fail`).
- Modificare `.turbo-ai/artifacts/gateway_config.py`: aggiungere chiave facoltativa `script_timeout_s` (`int > 0`, bool rifiutato come int, default `600`). Aggiornare `.turbo-ai/gateway-config.json` solo se necessario (mantenendo `free_tier_privacy_ack: false` e zero segreti).
- Modificare `.turbo-ai/artifacts/gateway-bridge.py`: passare il nome della variabile in `config["api_key_env"]` come variabile esclusa dall'ambiente figlio, il timeout `script_timeout_s` e `stdin=DEVNULL` ai runner (`process_zip_file` / `process_context_request`).
- Estendere i test (`ToolsTests/UnitTests/GatewayPipeline/test_process_zip_api.py`, `ToolsTests/UnitTests/GatewayPipeline/test_process_from_llm_api.py`, `ToolsTests/UnitTests/GatewayConfig/test_gateway_config.py`):
  - lo script figlio non vede la variabile esclusa (`api_key_env`);
  - uno script che chiama `input()` termina invece di restare appeso;
  - uno script che dorme generando un sottoprocesso nipote viene ucciso allo scadere del timeout e ritorna exit non-zero;
  - validazione `script_timeout_s` (default `600`, rifiuto `0`, negativi, stringhe e `bool`);
  - default invariati per gli altri canali (`AB`, `B`, `C`).
- Eseguire tutte le suite `ToolsTests/UnitTests/Gateway*`.
- Creare `.ai-context/doc-notes/GeminiBridge-4.2.md` (max 15 righe, prima riga `tid: 4.2`, formato D4).

Acceptance criteria:
- Tutte le suite `ToolsTests/UnitTests/Gateway*` verdi (zero rete).
- Nessuna chiave in `api_key_env` ereditata dagli script figlio o da `ContextBundler` quando lanciati dal bridge.
- `.turbo-ai/gateway-config.json` resta con `free_tier_privacy_ack: false` e zero segreti.
- `.ai-context/doc-notes/GeminiBridge-4.2.md` conforme D4 e inclusa nello ZIP di chiusura.
- PROPAGATE TO 4.3, 4.4: nomi/firme esatte dei parametri di esclusione env, timeout e `stdin` in `process-zip-and-scripts-from-llm.py` e `process-from-llm.py`, eventuale helper tree-kill riusabile su `Ctrl+C`, e nome/default di `script_timeout_s` in `gateway_config.py`.

Out of scope: sandbox OS contro script ostili (il gate MitM resta la difesa primaria); modifiche a `ContextBundler.exe` o agli altri canali.
Rollback: `git restore` dei file modificati ed eliminazione di `.ai-context/doc-notes/GeminiBridge-4.2.md`.

##### Extra Startup Files
- .turbo-ai/artifacts/process-zip-and-scripts-from-llm.py
- .turbo-ai/artifacts/process-from-llm.py
- .turbo-ai/artifacts/gateway-bridge.py
- .turbo-ai/artifacts/gateway_config.py
- .turbo-ai/gateway-config.json
- ToolsTests/UnitTests/GatewayPipeline/test_process_zip_api.py
- ToolsTests/UnitTests/GatewayPipeline/test_process_from_llm_api.py
- ToolsTests/UnitTests/GatewayConfig/test_gateway_config.py
</task>

### Gate MitM sulle context-request sensibili
<task tid="4.3">
4.3 - Gate MitM sulle context-request sensibili

Objective: impedire che file potenzialmente sensibili o segnalati da `ContextBundler` siano inviati al provider senza approvazione esplicita dell'utente.
Risk: R3 · Dependencies: 4.2 · Doc impact: note

Target Paths / Actions:
- Discovery obbligatoria (non dedurre il formato): eseguire `.turbo-ai/artifacts/ContextBundler.exe` su un bundle di prova isolato contenente un segreto finto e una entry esclusa (invocazione verificata in `3.2`: `<rootPath> <inputFile.md> [outputFile.md] [--stdout] [--base64]`, nessun `--request`; `--help` esce con `1`), registrando il formato esatto delle righe `# SecretWarnings` e `# ExcludedEntries` e l'exit code reale (storicamente exit `2` con entry escluse in `1.6.0`).
- Modificare `.turbo-ai/artifacts/gateway-bridge.py` (rispettando gli exit code M3: `0` ok/stop pulito, `1` errore, `2` config, `3` ambiguo, `4` limite raggiunto):
  - prima di `ContextBundler`, controllare ogni path richiesto nella `context-request`: se e' `.env`, `.env.*`, `secrets.json`, `appsettings*.json`, `*.pfx`, `*.pem`, `*.key`, si trova sotto `.git/` oppure e' ignorato da git (`git check-ignore`), fermare il flusso con gate `[A]pprova / [I]nterrompi`;
  - se `git` e' assente o restituisce errore, trattare il path come sensibile (fail-closed);
  - dopo `ContextBundler`, se l'header del bundle riporta `# SecretWarnings`, fermare il flusso con lo stesso gate `[A]pprova / [I]nterrompi` prima dell'invio al provider (mostrare solo path e avvisi, **mai** i valori dei segreti);
  - con `--non-interactive`: uscita pulita senza inviare il bundle al provider.
- Allineare `.ai-context/spec/channel-g-contract.md` (§2, §3, §7) documentando il gate MitM sulle `context-request` sensibili.
- Estendere `ToolsTests/UnitTests/GatewayBridge/test_gateway_bridge_fsm.py` con un caso per ogni ramo (denylist pattern, `.git/`, `git check-ignore`, `git` assente/errore, `# SecretWarnings` post-bundler, `--non-interactive`, e richiesta innocua che resta automatica).
- Eseguire tutte le suite `ToolsTests/UnitTests/Gateway*`.
- Creare `.ai-context/doc-notes/GeminiBridge-4.3.md` (max 15 righe, prima riga `tid: 4.3`, formato D4).

Acceptance criteria:
- Formato reale di `# SecretWarnings`, `# ExcludedEntries` ed exit code verificato su `ContextBundler.exe` installato.
- Tutte le suite `ToolsTests/UnitTests/Gateway*` verdi (zero rete).
- Nessun valore di segreto stampato nel prompt MitM o nei log.
- `.ai-context/doc-notes/GeminiBridge-4.3.md` conforme D4 e inclusa nello ZIP di chiusura.
- PROPAGATE TO 4.4: formato reale verificato di `# SecretWarnings`/`# ExcludedEntries` ed exit code di `ContextBundler.exe`, eventuali helper/exit code introdotti in `gateway-bridge.py` per il gate sensibile.

Out of scope: scrivere un secret scanner proprio; modificare `ContextBundler.exe`; modifiche ad altri canali.
Rollback: `git restore` dei file modificati ed eliminazione di `.ai-context/doc-notes/GeminiBridge-4.3.md`.

##### Extra Startup Files
- .ai-context/spec/channel-g-contract.md
- .turbo-ai/artifacts/gateway-bridge.py
- .turbo-ai/artifacts/gateway_classifier.py
- .turbo-ai/artifacts/process-from-llm.py
- ToolsTests/UnitTests/GatewayBridge/test_gateway_bridge_fsm.py
</task>

### Ctrl+C, pulizia dello staging e avviso privacy
<task tid="4.4">
4.4 - Ctrl+C, pulizia dello staging e avviso privacy

Objective: garantire che `Ctrl+C` in qualsiasi fase chiuda il bridge in modo pulito, che lo staging non accumuli sorgenti/bundle residui e che l'avviso privacy free tier sia sempre visibile con `provider=gemini`.
Risk: R2 · Dependencies: 4.3 · Doc impact: note

Target Paths / Actions:
- Modificare `.turbo-ai/artifacts/gateway-bridge.py` (staging sempre isolato fuori da `Downloads`; nessun `advance`, `commit` o `push` automatico):
  - `KeyboardInterrupt` durante `provider.send`: registrare `user_interrupt` e terminare con exit `0`;
  - `KeyboardInterrupt` durante `ContextBundler` o esecuzione script: terminare l'intero albero dei processi (riusando l'helper di `4.2`), terminare con exit `1` e avvisare esplicitamente che il repository puo' essere stato modificato in parte; lo script estratto in `.turbo-ai/temp/` resta rimosso dal blocco `finally` esistente (`T2.3`);
  - pulizia a fine sessione: rimuovere dallo staging i soli file creati dalla run (bundle, context-request e ZIP); conservare sempre il transcript `ToLlm.txt` (redatto) e, con `--non-interactive`, lo ZIP non applicato; **non** rimuovere mai file preesistenti in una `--staging-dir` fornita dall'utente;
  - avviso privacy all'avvio: con `provider == "gemini"`, stampare un avviso chiaro ricordando che sul free tier prompt, codice e risposte possono essere usati dal provider e di non inviare dati riservati.
- Estendere `ToolsTests/UnitTests/GatewayBridge/test_gateway_bridge_fsm.py`:
  - `KeyboardInterrupt` in ciascuna delle tre fasi (`provider.send`, `ContextBundler`, esecuzione script);
  - verifica residui in `--staging-dir` (file run puliti, `ToLlm.txt` conservato, ZIP conservato in `--non-interactive`, file preesistenti intatti);
  - verifica presenza avviso privacy con `provider="gemini"`;
  - verifica assenza della chiave nel transcript redatto.
- Eseguire tutte le suite `ToolsTests/UnitTests/Gateway*`.
- Creare `.ai-context/doc-notes/GeminiBridge-4.4.md` (max 15 righe, prima riga `tid: 4.4`, formato D4).

Acceptance criteria:
- Tutte le suite `ToolsTests/UnitTests/Gateway*` verdi (zero rete).
- File preesistenti in `--staging-dir` mai eliminati; transcript `ToLlm.txt` sempre conservato e privo di chiavi.
- `.ai-context/doc-notes/GeminiBridge-4.4.md` conforme D4 e inclusa nello ZIP di chiusura.
- PROPAGATE TO 4.5, 4.6: exit code effettivi su `Ctrl+C`, regole finali di cleanup staging e testo sintetico dell'avviso privacy di `gateway-bridge.py`.

Out of scope: cancellazione automatica dei transcript; modifica di `.turbo-ai/gateway-config.json`.
Rollback: `git restore` dei file modificati ed eliminazione di `.ai-context/doc-notes/GeminiBridge-4.4.md`.

##### Extra Startup Files
- .turbo-ai/artifacts/gateway-bridge.py
- .turbo-ai/artifacts/process-zip-and-scripts-from-llm.py
- .turbo-ai/artifacts/process-from-llm.py
- ToolsTests/UnitTests/GatewayBridge/test_gateway_bridge_fsm.py
</task>

### Smoke test reale Gemini free tier (lato utente)
<task tid="4.5">
4.5 - Smoke test reale Gemini free tier (lato utente)

Objective: verificare end-to-end il ciclo reale del canale `G` con il modello configurato (`gemini-helium`) e registrare gli esiti senza esporre la API key in chat o nel repository.
Risk: R2 · Dependencies: 4.4 · Doc impact: note

Target Paths / Actions:
- Se utile come riferimento, richiedere via `context-request` runtime `.turbo-ai/skills/G/turbo-core.md` (non elencato in `Extra Startup Files` per `turbo-core` §3.2).
- Verificare con `git check-ignore .ai-context/temp/smoke/` che `.ai-context/temp/smoke/` sia ignorata da Git, quindi preparare in quella cartella una copia locale di `.turbo-ai/gateway-config.json` (`model: gemini-helium`, `thinking_level: high`, `http_timeout_s: 300`, `api_key_env: GEMINI_API_KEY`, Interactions API stateless `store: false`): l'utente imposta manualmente `free_tier_privacy_ack: true` sulla sola copia locale (il file versionato `.turbo-ai/gateway-config.json` resta **tassativamente** `free_tier_privacy_ack: false`).
- Fornire i comandi guidati da eseguire da `.turbo-ai` (verificando i path relativi esatti rispetto a `cwd = .turbo-ai`): `.\gateway-bridge.cmd --config ..\.ai-context\temp\smoke\gateway-config.json --system-file skills\G\turbo-core.md --prompt "<prompt innocuo>"`. La API key resta solo nella variabile d'ambiente locale dell'utente (`GEMINI_API_KEY`), mai in chat, repo o file.
- Eseguire e raccogliere gli esiti dei 5 scenari controllati (nessun dato riservato):
  1. risposta solo testo (`TEXT_ONLY_STOP`);
  2. `context-request` su un file innocuo (`CONTEXT_REQUEST_AUTO`);
  3. delivery V3 senza hash che crea `.ai-context/temp/smoke/out.txt` (approvazione `[A]`);
  4. rifiuto `[R]` con nota di feedback;
  5. domanda esplicita del modello (`USER_QUESTION_STOP`).
- Un eventuale difetto fuori scope segue il flusso deviazione / `bug-hunter-killer`: non correggere codice in questo task.
- Creare `.ai-context/doc-notes/GeminiBridge-4.5.md` (max 15 righe, prima riga `tid: 4.5`, formato D4).

Acceptance criteria:
- Esito, exit code ed eventuali anomalie registrati per ciascuno dei 5 scenari; nessuna API key presente nel transcript `ToLlm.txt` ne' nel repository.
- `.turbo-ai/gateway-config.json` versionato invariato (`free_tier_privacy_ack: false`).
- `.ai-context/doc-notes/GeminiBridge-4.5.md` conforme D4 e inclusa nello ZIP di chiusura.
- PROPAGATE TO 4.6: modello effettivamente usato, esito ed exit code per ogni scenario, limiti osservati e conferma assenza chiavi nel transcript.

Out of scope: modifiche al codice sorgente; test di altri provider; commit di file sotto `.ai-context/temp/smoke/`.
Rollback: eliminare `.ai-context/temp/smoke/` e `.ai-context/doc-notes/GeminiBridge-4.5.md`.

##### Extra Startup Files
- .turbo-ai/gateway-config.json
- .turbo-ai/gateway-bridge.cmd
</task>

### Documentazione, TDM 1.5.3 e taglio TurboAI 1.6.0
<task tid="4.6">
4.6 - Documentazione, TDM 1.5.3 e taglio TurboAI 1.6.0

Objective: consolidare tutta la documentazione di `GeminiBridge` (e le skill `A`/`AB` fuori piano), avanzare il TDM a `1.5.3`, tagliare la release `TurboAI 1.6.0`, archiviare le doc-notes consumate e verificare la regressione completa `ToolsTests/`.
Risk: R2 · Dependencies: 4.5 · Doc impact: none

Target Paths / Actions:
- Richiedere via `context-request` runtime `.turbo-ai/skills/A/turbo-core.md` e `.turbo-ai/skills/AB/turbo-core.md` per confermare dettagli esatti (non elencati in `Extra Startup Files` per `turbo-core` §3.2).
- Aggiornare `.turbo-ai/docs/TurboAI.md` portando `TDM-version` a `1.5.3`: documentare canale `G` (Gateway), plugin provider (`gemini` / `mock`), gestione API key e redazione letterale vs pattern, ciclo MitM, delivery V3 senza hash, gate `context-request` sensibili, timeout/esclusione env sottoprocessi, `Ctrl+C`/cleanup staging, vincoli free tier, flag `--with-watchers` / `TAI_FORCE_WATCHERS=1`, oltre al canale `A` (`skills/A/turbo-core.md` `1.1.0`) e alla ridefinizione del canale `AB` (`4.0.0`).
- Consolidare `Documentation/Changelog.md`: promuovere `## [Unreleased]` in `## [1.6.0]` (con data release), includendo le voci di `M1`-`M4` e conservando le voci `[Fuori piano]` per le skill `A` (`1.1.0`) e `AB` (`4.0.0`), senza alterare le release storiche. (In TurboAI vige l'override di `SOLUTION_GOVERNANCE.md` su `plan-executor` §4.)
- Aggiornare `.turbo-ai/Readme.md`: impostare `versione-turbo-ai: 1.6.0` nel front-matter (eliminando `-alpha`, coerente con `Documentation/Changelog.md`) e descrivere brevemente `gateway-bridge.cmd`, canale `G` e avvio `--with-watchers`/`TAI_FORCE_WATCHERS=1`.
- Co-evolvere `.ai-context/EXPERT_KB.md`: allineare versioni (`TDM 1.5.3`, `1.6.0`), moduli, canali (`A`, `AB`, `B`, `C`, `G`), conteggi test aggiornati, esiti smoke test (ereditati da `4.5`), known issues risolte in `M4` (§5) e marker `expert-kb-baseline`.
- Spostare in `.ai-context/doc-notes/processed/` (includendo gli spostamenti in Git) le sole doc-notes lette come input (`GeminiBridge-1.1.md`, `1.2.md`, `1.3.md`, `4.1.md`, `4.2.md`, `4.3.md`, `4.4.md`, `4.5.md`).
- Eseguire la regressione completa `ToolsTests/` (suite `unittest` Python; `ToolsTests/skill-verification` restano test LLM manuali) e registrare l'esito in `ToLlm.txt`. Verificare che `.turbo-ai/gateway-config.json` abbia ancora `free_tier_privacy_ack: false` e zero segreti tracciati.

Acceptance criteria:
- `.turbo-ai/docs/TurboAI.md` (`TDM-version: 1.5.3`), `Documentation/Changelog.md` (`## [1.6.0]`), `.turbo-ai/Readme.md` (`versione-turbo-ai: 1.6.0`) ed `.ai-context/EXPERT_KB.md` coerenti tra loro e con il codice reale.
- Tutte le 8 doc-notes di input archiviate in `.ai-context/doc-notes/processed/`; nessuna nota persa o rimasta duplicata.
- Regressione completa `ToolsTests/` verde; `.turbo-ai/gateway-config.json` ancora con `free_tier_privacy_ack: false` e zero segreti tracciati; `Tools/TAIGUI/` non toccato.

Out of scope: nuove funzionalita', modifica di codice sorgente/test o `push` remoto.
Rollback: `git restore` dei documenti modificati e ripristino delle doc-notes da `.ai-context/doc-notes/processed/`.

##### Extra Startup Files
- .turbo-ai/docs/TurboAI.md
- Documentation/Changelog.md
- .turbo-ai/Readme.md
- .ai-context/EXPERT_KB.md
- .ai-context/spec/channel-g-contract.md
- .ai-context/doc-notes/GeminiBridge-1.1.md
- .ai-context/doc-notes/GeminiBridge-1.2.md
- .ai-context/doc-notes/GeminiBridge-1.3.md
- .ai-context/doc-notes/GeminiBridge-4.1.md
- .ai-context/doc-notes/GeminiBridge-4.2.md
- .ai-context/doc-notes/GeminiBridge-4.3.md
- .ai-context/doc-notes/GeminiBridge-4.4.md
- .ai-context/doc-notes/GeminiBridge-4.5.md
</task>

---

## M5 — Unificazione `downloads_path.py` (Debito `EXPERT_KB.md` §5.1) [DETTAGLIATA]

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

### Adozione `downloads_path.py` in `plan-apply.py` e `startup-llm-session.py`
<task tid="5.1">
5.1 - Adozione `downloads_path.py` in `plan-apply.py` e `startup-llm-session.py`

Objective: sostituire il fallback hardcoded `Path.home() / "Downloads" / "ToLlm.txt"` in `plan-apply.py` e `startup-llm-session.py` con `downloads_path.get_downloads_path()`, preservando la precedenza di `TURBOAI_TOLLM_PATH` in `plan-apply.py` e l'attributo di modulo `TO_LLM_PATH` patchabile dai test in entrambi gli script.
Risk: R2 · Dependencies: 5.0 · Doc impact: note

Target Paths / Actions:
1. In `.turbo-ai/artifacts/plan-apply.py`: spostare l'inizializzazione di `TO_LLM_PATH` dopo la definizione di `ApplyError` e `_load_sibling` (attualmente `TO_LLM_PATH` e' a riga 81 prima di `ApplyError` riga 84 e `_load_sibling` riga 124; `log()` continua a leggere il globale `TO_LLM_PATH`). Caricare `downloads_path.py` tramite `_load_sibling("downloads_path", "downloads_path.py")` (senza assumere `.turbo-ai/artifacts` in `sys.path`): se `os.environ.get("TURBOAI_TOLLM_PATH")` e' valorizzata mantiene la precedenza, altrimenti usa `get_downloads_path() / "ToLlm.txt"`. Mantenere `TO_LLM_PATH` come attributo di modulo di tipo `Path` e aggiornare `# Version 1.9` / `VERSION = "1.9"`.
2. In `.turbo-ai/artifacts/startup-llm-session.py`: spostare l'inizializzazione di `TO_LLM_PATH` dopo la definizione di `find_script` e `_load_sibling` (attualmente `TO_LLM_PATH` e' a riga 275 prima di `_load_sibling` riga 567; `log()` continua a leggere il globale `TO_LLM_PATH`). Caricare `downloads_path.py` tramite `_load_sibling("downloads_path", "downloads_path.py", Path(__file__).resolve().parent)` (senza assumere `.turbo-ai/artifacts` in `sys.path`) e impostare `TO_LLM_PATH = get_downloads_path() / "ToLlm.txt"`. In `main()`, prima di `TO_LLM_PATH.write_text("", encoding="utf-8")`, eseguire `TO_LLM_PATH.parent.mkdir(parents=True, exist_ok=True)`. Mantenere `TO_LLM_PATH` come attributo di modulo di tipo `Path` (non introdurre variabili env non richieste come `TURBOAI_TOLLM_PATH`). Aggiornare `# Version 2.11` / `VERSION = "2.11"`.
3. Eseguire `ToolsTests/UnitTests/PlanRoles/test_plan_roles.py` e `ToolsTests/UnitTests/StartupSkills/test_startup_skills.py` verificando che tutti i test passino senza scrivere nella vera cartella `Downloads`.
4. Produrre la nota `.ai-context/doc-notes/GeminiBridge-5.1.md` (max 15 righe, prima riga `tid: 5.1`, layout `plan-common`).

Acceptance criteria:
- Nessun riferimento residuo a `Path.home() / "Downloads"` in `plan-apply.py` e `startup-llm-session.py`.
- `TURBOAI_TOLLM_PATH` mantiene la precedenza assoluta in `plan-apply.py`.
- Entrambi i moduli funzionano anche se caricati via `importlib.util.spec_from_file_location` senza `.turbo-ai/artifacts` in `sys.path` e senza `NameError` in import.
- `PlanRoles` e `StartupSkills` passano interamente senza toccare la vera `Downloads`.
- Nota `.ai-context/doc-notes/GeminiBridge-5.1.md` presente nello ZIP di chiusura e nel `git add`.
- PROPAGATE TO 5.4: versioni finali di `plan-apply.py` e `startup-llm-session.py`, esito dei test `PlanRoles` e `StartupSkills`.

Out of scope: modificare `downloads_path.py`, `aistudio-rename.py`, `list-files.py`, `ToolsTests/skill-verification/sync-turbo-ai.py` o la documentazione.
Rollback: `git checkout -- .turbo-ai/artifacts/plan-apply.py .turbo-ai/artifacts/startup-llm-session.py` e rimozione di `.ai-context/doc-notes/GeminiBridge-5.1.md`.

##### Extra Startup Files
- .turbo-ai/artifacts/downloads_path.py
- .turbo-ai/artifacts/plan-apply.py
- .turbo-ai/artifacts/startup-llm-session.py
- ToolsTests/UnitTests/PlanRoles/test_plan_roles.py
- ToolsTests/UnitTests/StartupSkills/test_startup_skills.py
</task>

### Adozione `downloads_path.py` in `aistudio-rename.py` e `list-files.py`
<task tid="5.2">
5.2 - Adozione `downloads_path.py` in `aistudio-rename.py` e `list-files.py`

Objective: unificare la risoluzione di `Downloads` in `aistudio-rename.py` (default CLI) e `list-files.py` (rimuovendo la Known Folder API duplicata via `ctypes`) delegando a `downloads_path.get_downloads_path()`.
Risk: R2 · Dependencies: 5.0 · Doc impact: note

Target Paths / Actions:
1. In `.turbo-ai/artifacts/aistudio-rename.py`: aggiungere un loader locale basato su `importlib.util.spec_from_file_location` ancorato a `Path(__file__).resolve().parent` (che riusa `sys.modules["downloads_path"]` se gia' caricato, senza richiedere `.turbo-ai/artifacts` in `sys.path`). Far restituire a `default_downloads() -> Path` il valore di `get_downloads_path()`. Mantenere invariato il flag `--downloads` e aggiornare il testo `help` rimuovendo `%%USERPROFILE%%\Downloads` (indicare il default risolto via `downloads_path.py`). Aggiornare `# Version 1.2` e la docstring `Version 1.2`.
2. In `.turbo-ai/artifacts/list-files.py`: rimuovere il blocco duplicato `ctypes` / `SHGetKnownFolderPath(FOLDERID_Downloads)` in `get_downloads_dir()` e delegare a `downloads_path.get_downloads_path()` caricato via `importlib.util.spec_from_file_location` ancorato a `Path(__file__).resolve().parent` (riuso di `sys.modules["downloads_path"]` se presente). Preservare il tipo di ritorno `str` e il comportamento fail-fast: se `not path.is_dir()`, sollevare `RuntimeError("Impossibile individuare la cartella Download dell'utente corrente.")`, altrimenti restituire `str(path)`. Aggiornare `# Version 3.1`.
3. Eseguire `ToolsTests/UnitTests/AiStudioRename/test_aistudio_rename.py`; aggiornare solo eventuali asserzioni sul default `USERPROFILE` mockando `winreg`/`downloads_path` senza toccare la vera `Downloads`.
4. Produrre la nota `.ai-context/doc-notes/GeminiBridge-5.2.md` (max 15 righe, prima riga `tid: 5.2`, layout `plan-common`).

Acceptance criteria:
- `aistudio-rename.py` non legge piu' `USERPROFILE` in `default_downloads()`; `--downloads` continua a sovrascrivere il default.
- `list-files.py` non contiene piu' `SHGetKnownFolderPath` ne' `ctypes` per `FOLDERID_Downloads`, ritorna `str` e solleva `RuntimeError` se la directory non esiste.
- Entrambi i moduli funzionano se caricati dinamicamente senza `.turbo-ai/artifacts` in `sys.path`.
- `ToolsTests/UnitTests/AiStudioRename/test_aistudio_rename.py` passa interamente.
- Nota `.ai-context/doc-notes/GeminiBridge-5.2.md` presente nello ZIP di chiusura e nel `git add`.
- PROPAGATE TO 5.4: versioni finali di `aistudio-rename.py` e `list-files.py`, esito dei test `AiStudioRename`.

Out of scope: modificare `downloads_path.py`, `from-llm-watcher.py`, `plan-apply.py`, `startup-llm-session.py` o la documentazione.
Rollback: `git checkout -- .turbo-ai/artifacts/aistudio-rename.py .turbo-ai/artifacts/list-files.py ToolsTests/UnitTests/AiStudioRename/test_aistudio_rename.py` e rimozione di `.ai-context/doc-notes/GeminiBridge-5.2.md`.

##### Extra Startup Files
- .turbo-ai/artifacts/downloads_path.py
- .turbo-ai/artifacts/aistudio-rename.py
- .turbo-ai/artifacts/list-files.py
- ToolsTests/UnitTests/AiStudioRename/test_aistudio_rename.py
</task>

### Unit test `Downloads` reindirizzata e regressione `ToolsTests/`
<task tid="5.3">
5.3 - Unit test `Downloads` reindirizzata e regressione `ToolsTests/`

Objective: estendere `ToolsTests/UnitTests/Downloads/test_downloads_path.py` per verificare i 4 tool migrati (`plan-apply.py`, `startup-llm-session.py`, `aistudio-rename.py`, `list-files.py`) con Registro Windows mockato (inclusa `Downloads` reindirizzata) e fallback `Path.home() / "Downloads"`, senza mai toccare la vera `Downloads`; poi eseguire la regressione completa `ToolsTests/`.
Risk: R1 · Dependencies: 5.1, 5.2 · Doc impact: none

Target Paths / Actions:
1. Conservare i 3 test esistenti in `ToolsTests/UnitTests/Downloads/test_downloads_path.py` e aggiungere test deterministici e isolati (`TemporaryDirectory` + mock `sys.platform = "win32"` + mock `sys.modules["winreg"]` + mock `Path.home()` + ripristino di `sys.modules` e `os.environ` in `tearDown`/`try-finally`, rimuovendo `downloads_path` e i moduli caricati dinamicamente tra un test e l'altro) per:
   - `plan-apply.py`: `TO_LLM_PATH` usa il percorso reindirizzato dal Registro Windows mockato (senza `TURBOAI_TOLLM_PATH`), ricade su `Path.home() / "Downloads" / "ToLlm.txt"` su `OSError` del Registro, e rispetta la precedenza di `TURBOAI_TOLLM_PATH`.
   - `startup-llm-session.py`: `TO_LLM_PATH` usa il percorso reindirizzato dal Registro Windows mockato e ricade su `Path.home() / "Downloads" / "ToLlm.txt"` su `OSError`.
   - `aistudio-rename.py`: `default_downloads()` restituisce la cartella reindirizzata dal Registro Windows mockato e ricade su `Path.home() / "Downloads"` su `OSError` (senza usare `USERPROFILE`).
   - `list-files.py`: `get_downloads_dir()` restituisce come `str` la cartella reindirizzata dal Registro Windows mockato, ricade su `Path.home() / "Downloads"` se esistente, e solleva `RuntimeError` se la cartella risolta non esiste.
2. Eseguire la suite `Downloads` (`python -m unittest ToolsTests/UnitTests/Downloads/test_downloads_path.py -v`).
3. Eseguire la regressione completa `ToolsTests/` ricordando la nota `EXPERT_KB.md` §5.6: `ToolsTests/UnitTests/TailWatch/test_process_to_llm_dedup.py` chiama `PZ.main()` senza mockare `sys.argv`, quindi va eseguito direttamente con `python ToolsTests/UnitTests/TailWatch/test_process_to_llm_dedup.py` e non tramite `unittest discover -s/-p/-t`. Rilevare i conteggi reali (totale test, numero file, conteggio `Downloads`, conteggio `Gateway*`).

Acceptance criteria:
- Tutti i nuovi test e i 3 test preesistenti in `test_downloads_path.py` passano senza toccare la vera cartella `Downloads`.
- Regressione completa `ToolsTests/` verde (0 fail, 0 error), inclusa l'esecuzione diretta di `test_process_to_llm_dedup.py`.
- PROPAGATE TO 5.4: conteggio reale dei test `ToolsTests/` (totale test, numero file, conteggio `Downloads`, conteggio `Gateway*`) ed esito regressione inclusa esecuzione diretta di `test_process_to_llm_dedup.py`.

Out of scope: modificare codice di produzione in `.turbo-ai/artifacts/`, cambiare `ToolsTests/skill-verification/sync-turbo-ai.py`, aggiornare documentazione o Changelog.
Rollback: `git checkout -- ToolsTests/UnitTests/Downloads/test_downloads_path.py`.

##### Extra Startup Files
- ToolsTests/UnitTests/Downloads/test_downloads_path.py
- .turbo-ai/artifacts/downloads_path.py
- .turbo-ai/artifacts/plan-apply.py
- .turbo-ai/artifacts/startup-llm-session.py
- .turbo-ai/artifacts/aistudio-rename.py
- .turbo-ai/artifacts/list-files.py
</task>

### Chiusura debito `EXPERT_KB.md` §5.1, Changelog `1.6.1` e allineamento finale
<task tid="5.4">
5.4 - Chiusura debito `EXPERT_KB.md` §5.1, Changelog `1.6.1` e allineamento finale

Objective: chiudere il debito §5.1 in `.ai-context/EXPERT_KB.md`, rilasciare `TurboAI 1.6.1` in `Documentation/Changelog.md`, allineare `.turbo-ai/Readme.md` (`versione-turbo-ai`) e verificare la coerenza di `.turbo-ai/docs/TurboAI.md`.
Risk: R1 · Dependencies: 5.1, 5.2, 5.3 · Doc impact: none

Target Paths / Actions:
1. Leggere `.ai-context/doc-notes/GeminiBridge-5.1.md`, `.ai-context/doc-notes/GeminiBridge-5.2.md` e i valori in `##### Ereditato dai task chiusi`.
2. In `.ai-context/EXPERT_KB.md`: rimuovere il punto §5.1 (debito risolto, rinumerando se opportuno), aggiornare nella sezione §2 le versioni reali di `plan-apply.py`, `startup-llm-session.py`, `aistudio-rename.py` e `list-files.py` e la riga di dipendenza verso `downloads_path.py` (ora estesa ai 4 tool), aggiornare i conteggi reali di `ToolsTests/` in §4 con i valori ereditati da `5.3`, aggiornare la sintesi versione a `1.6.1` (TDM resta `1.5.3`) e aggiornare `expert-kb-baseline` solo con un commit gia' esistente (mai con l'hash del commit corrente che lo introduce).
3. In `Documentation/Changelog.md`: preservare integralmente lo storico e aggiungere la nuova sezione Keep a Changelog `## [1.6.1] - <YYYY-MM-DD>` con le voci `[GeminiBridge-5.1]`, `[GeminiBridge-5.2]`, `[GeminiBridge-5.3]` e `[GeminiBridge-5.4]` (usando le versioni e i conteggi reali ereditati). (In TurboAI vige l'override di `SOLUTION_GOVERNANCE.md` su `plan-executor` §4.)
4. In `.turbo-ai/Readme.md`: allineare `versione-turbo-ai: 1.6.1` nel front matter (coerenza richiesta da `SOLUTION_GOVERNANCE.md`).
5. Verificare `.turbo-ai/docs/TurboAI.md` per eventuali riferimenti obsoleti alla risoluzione di `Downloads` (aggiornare solo se presenti; lasciare `TDM-version: 1.5.3`).
6. Spostare solo le note di input `.ai-context/doc-notes/GeminiBridge-5.1.md` e `.ai-context/doc-notes/GeminiBridge-5.2.md` in `.ai-context/doc-notes/processed/` includendo lo spostamento nel `git add` di chiusura.

Acceptance criteria:
- Debito §5.1 rimosso da `.ai-context/EXPERT_KB.md` e versioni/dipendenze/conteggi allineati ai valori ereditati da `5.1`–`5.3`.
- `Documentation/Changelog.md` contiene `## [1.6.1]` in formato Keep a Changelog con storico intatto.
- `.turbo-ai/Readme.md` ha `versione-turbo-ai: 1.6.1`.
- `.turbo-ai/docs/TurboAI.md` verificato e coerente (`TDM-version: 1.5.3`).
- `GeminiBridge-5.1.md` e `GeminiBridge-5.2.md` spostati in `.ai-context/doc-notes/processed/`.
- Nessuna modifica a codice o test.

Out of scope: modificare `.turbo-ai/artifacts/*`, `ToolsTests/*`, `ToolsTests/skill-verification/sync-turbo-ai.py`, `SOLUTION_GOVERNANCE.md` o avanzare `TDM-version`.
Rollback: `git checkout -- .ai-context/EXPERT_KB.md Documentation/Changelog.md .turbo-ai/Readme.md .turbo-ai/docs/TurboAI.md` e ripristino delle due doc-notes da `.ai-context/doc-notes/processed/`.

##### Extra Startup Files
- .ai-context/EXPERT_KB.md
- Documentation/Changelog.md
- .turbo-ai/Readme.md
- .turbo-ai/docs/TurboAI.md
- .ai-context/doc-notes/GeminiBridge-5.1.md
- .ai-context/doc-notes/GeminiBridge-5.2.md
</task>