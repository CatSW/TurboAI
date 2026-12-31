# Channel G Contract — Gateway, FSM MitM e Plugin Provider

- Status: Implemented (M2-M4, TID `4.3`; test solo offline) · Scope: vendor-neutral (`channel = "G"`)
- Encoding: UTF-8 LF · Non-secret config only · No auto-commit / auto-advance

## 1. Codice canale e startup verificato

Nota: rilevazione storica di M1 (`1.1`). Dal TID `1.2` `aaa-startup-llm-session.cmd` (v1.7) implementa la decisione sotto: su `G` watcher e `tail-watch` non partono.

- Codice canale in `.ai-context/tai-state.json`: `G` (Gateway API, vendor-neutral).
- File reali verificati sul repository (M1 discovery `1.1`):
  - `.turbo-ai/aaa-startup-llm-session.cmd` (v1.6): chiama `startup-llm-session.py --check-state` (exit 3 -> `switch-skill.cmd`), `move-to-history.cmd`, avvia **incondizionatamente** `from-llm-watcher.cmd` e `tail-watch.cmd` se non in esecuzione, esegue `startup-llm-session.py`, poi scrive banner su `%USERPROFILE%\Downloads\ToLlm.txt` (path hardcoded).
  - `.turbo-ai/switch-skill.cmd` (v1.0): `py "%~dp0artifacts\switch-skill.py"` (usa launcher `py`, senza `chcp 65001` / `PYTHONUTF8`).
  - `.turbo-ai/genera-zip.cmd` (v1.0): imposta UTF-8 e lancia `.turbo-ai/artifacts/genera_zip.py %*`.
  - `.turbo-ai/artifacts/genera_zip.py` (v1.1): riusa `unbundler.py` (`find_context_file`, `extract`, `die`, `warn`); accetta `--file/-f`, valida entry prima di scrivere, impacchetta `.turbo-ai/output/FromLlm-<desc>.zip`.
  - `.turbo-ai/process-c-channel.cmd` (v1.1): `purga-output.cmd` -> `genera-zip.cmd` -> sposta `output\FromLlm-*.zip` in `%USERPROFILE%\Downloads\` (path hardcoded).
- **Decisione startup per `channel == "G"`**:
  - `aaa-startup-llm-session.cmd` salta l'avvio automatico di `from-llm-watcher.cmd` e `tail-watch.cmd` (e la scrittura banner in `ToLlm.txt`). Motivo: il bridge `G` pilota trasporto e log in modo sincrono via API senza polling su `Downloads`, evitando race condition e processi superflui.
  - Watcher e `tail-watch` restano avviabili manualmente (o tramite flag opt-in esplicito) fuori dal flusso standard `G`.

## 2. FSM MitM

Stati e transizioni ammessi (tutte le transizioni applicative su codice/repo restano presidiate dall'utente):

- `SEND_BUNDLE` -> `CLASSIFY_RESPONSE` (invia bundle iniziale / follow-up al plugin provider).
- `CLASSIFY_RESPONSE` -> uno solo dei 5 esiti esclusivi:
  1. `CONTEXT_REQUEST_AUTO`: `context-request-*.md` standard valido, **zero** dubbi/domande esplicite, sotto `max_auto_context_turns`:
     - **gate pre-bundler (`SENSITIVE_CONTEXT_GATE`)**: controlla ogni path richiesto (rimuovendo eventuale suffisso slice `:start-end`); se rientra nella denylist (`.env`, `.env.*`, `secrets.json`, `appsettings*.json`, `*.pfx`, `*.pem`, `*.key`), si trova sotto `.git/` oppure e' ignorato da git (`git check-ignore --stdin -z`), ferma il flusso con `[A]pprova / [I]nterrompi`. Se `git` e' assente, in timeout o restituisce errore (`exit != 0` e `!= 1`), applica comportamento **fail-closed** trattando il path come sensibile;
     - esegue `ContextBundler.exe` sul path esplicito;
     - **gate post-bundler (`SENSITIVE_CONTEXT_GATE`)**: se l'header del bundle (prima del primo `<<<FILE `) riporta `# SecretWarnings: N` (`N > 0`), ferma il flusso con `[A]pprova / [I]nterrompi` prima dell'invio al provider mostrando **solo** path e avvisi redatti (mai valori dei segreti);
     - con `--non-interactive`: uscita pulita (`exit 0`) senza invocare `ContextBundler` (pre-gate) ne' inviare il bundle al provider (post-gate);
     - se non bloccato o approvato -> `SEND_TO_LLM_AUTO`. (Se raggiunto il cap -> stop utente `exit 4`.)
  2. `USER_QUESTION_STOP`: presenza di dubbi, richieste di scelta o domande esplicite -> stop MitM, risposta utente prima di proseguire.
  3. `ZIP_DELIVERY_MITM`: consegna `FromLlm-*.zip` o blocco `BundleFormatVersion 3` convertito in ZIP sicuro -> stop MitM obbligatorio con anteprima file, diff e script `.turbo-ai/temp/FromLlm-*.{py|ps1}` (max 1). Su approvazione utente -> `APPLY_APPROVED_ZIP`; su rifiuto -> stop/feedback utente.
  4. `TEXT_ONLY_STOP`: risposta testuale senza context-request né delivery ZIP -> stop utente.
  5. `AMBIGUOUS_FAIL_SAFE`: output misto (es. ZIP + domanda non risolta, più context-request contrastanti, bundle V3 malformato/tronco, violazione sicurezza path) -> stop immediato, nessuna azione automatica.
- `APPLY_APPROVED_ZIP` -> applica ZIP validato ed esegue l'eventuale script dichiarato catturando stdout/stderr/returncode:
  - successo finale -> stop utente per verifica/chiusura;
  - fallimento con retry abilitato (`<= max_consecutive_fix_attempts`) -> `SEND_TO_LLM_AUTO` (invia output di errore redatto) -> `CLASSIFY_RESPONSE` -> nuovo `ZIP_DELIVERY_MITM` obbligatorio per ogni patch successiva;
  - cap tentativi superato -> stop utente.
- `SEND_TO_LLM_AUTO` -> `CLASSIFY_RESPONSE` (nuovo turno multi-turno nella stessa conversazione).

Nota: il loop `fix-after-fail` non può mai auto-applicare uno ZIP successivo senza un nuovo `ZIP_DELIVERY_MITM`.

## 3. Regola classificazione risposte (riuso standard TurboAI)

Ordine di valutazione rigoroso (primo match vincente):
1. **Malformato / misto / insicuro -> `AMBIGUOUS_FAIL_SAFE`**: path assoluti/drive/`..`, >1 script in `.turbo-ai/temp/`, header `<<<FILE` senza chiusura `<<<END FILE>>>`, payload troncato, oppure combinazione incompatibile di azioni (es. context-request + delivery ZIP nello stesso turno).
2. **Dubbi / domande esplicite -> `USER_QUESTION_STOP`**: ha **precedenza assoluta** su `context-request` (evita auto-risposte mentre il modello chiede conferme o segnala contraddizioni).
3. **Consegna ZIP / Bundle V3 -> `ZIP_DELIVERY_MITM`**:
   - artefatto `FromLlm-*.zip` oppure blocco `BundleFormatVersion 3` (`# CONTEXT BUNDLE`, `# BundleFormatVersion: 3`, entry `<<<FILE path="...">>>` ... `<<<END FILE>>>`; `bytes=` e `sha256=` NON emessi lato modello ma verificati dal classificatore se presenti);
   - validazione preventiva obbligatoria (`unbundler.safe_rel_path`, `unbundler.safe_target`, `validate_zip_members`, `find_zip_declared_script`);
   - conversione V3 -> ZIP sicuro in staging isolato del bridge (mai `Downloads`) riusando `unbundler.py` e `genera_zip.make_zip_from_tree`.
4. **Context-request standard -> `CONTEXT_REQUEST_AUTO`**: blocco `context-request-*.md` con prima riga `# files needed for ...` e lista di path relativi sicuri (senza wildcard, senza dubbi espliciti); eventuali front-matter AI Studio rimossi solo secondo formato noto. La classificazione resta `CONTEXT_REQUEST_AUTO`: il gate `SENSITIVE_CONTEXT_GATE` (pre-bundler e post-bundler) viene applicato dal bridge prima di `ContextBundler.exe` e prima dell'invio al provider.
   - Contratto reale verificato `ContextBundler.exe` V1.7.0.0: exit `0` anche con `# SecretWarnings`, exit `2` con `# ExcludedEntries` (file bundle comunque scritto su `outputFile.md`); header `# SecretWarnings: <N>` seguito da `#   <rel_path> | <kind> | riga <line>` e `# ExcludedEntries: <N>` seguito da `#   <path> | <reason>` (nessun valore di segreto emesso nell'header).
5. **Solo testo -> `TEXT_ONLY_STOP`**: nessuna richiesta strutturata né artefatto da applicare.

## 4. Strategia riuso pipeline TurboAI (M3)

Verifica su `process-from-llm.py` (v1.12) e `process-zip-and-scripts-from-llm.py` (v1.9):
- **Limite attuale**: entrambi i `main()` selezionano il file più recente in `Downloads` (`latest_by_mtime`) e scrivono/troncano `Downloads/ToLlm.txt`; non espongono flag `--zip`/`--request` né API importabili senza side effect su `Downloads`.
- **Strategia per M3** (retrocompatibile con watcher e test esistenti):
  - esporre funzioni importabili a path esplicito (`process_context_request(request_path, ...)` e `process_zip_file(zip_path, ...)`), riusando `resolve_base64_mode`, `archive_zip_to_history`, `validate_zip_members`, `find_zip_declared_script`, `invoke_llm_script`;
  - aggiungere flag CLI opzionali (`--request <path>`, `--zip <path>`, `--no-tolllm-log` o `--log-file <path>`); senza flag resta invariato il comportamento attuale su `Downloads`;
  - `process-from-llm.py` non deve delegare in modo cieco via subprocess a `Downloads`: passa il path esplicito al modulo ZIP.
  - Il bridge `G` passa sempre path di staging isolati, eliminando race condition con file casuali in `Downloads`.

## 5. Contratto minimo plugin provider

- Path modulo: `.turbo-ai/artifacts/providers/<vendor>.py` (es. `gemini.py`).
- Caricamento: `importlib.util.spec_from_file_location` (acyclic, nessun import circolare verso bridge o `tai-state`).
- Dipendenze: preferire stdlib Python 3.10+; dipendenze opzionali isolate nel plugin.
- Factory richiesta: `create_provider(config: dict, api_key: str) -> ProviderPlugin` (metodo `send`).

### Strutture dati (modulo condiviso `.turbo-ai/artifacts/provider_api.py`)
- `ProviderRequest`:
  - `model: str`
  - `system_instruction: str`
  - `messages: list[dict[str, Any]]` (`{"role": "user"|"assistant", "content": "..."}`, history multi-turno; un messaggio `assistant` puo' includere `provider_steps`, lista opaca di dict da ripassare invariata)
  - `timeout_s: int`
  - `metadata: dict[str, Any]` (opzionale, default `{}`, privo di segreti)
- `ProviderResponse`:
  - `text: str`
  - `model: str`
  - `finish_reason: str | None = None`
  - `usage: dict[str, int] | None = None` (opzionale: `input_tokens`, `output_tokens`, `total_tokens`)
  - `raw_id: str | None = None` (opzionale, non segreto)
  - `provider_steps: list[dict[str, Any]] | None = None` (opzionale, lista opaca di step del modello)
- Motivo di `provider_steps`: in modalita' stateless (`store=false`) gli step del modello, inclusi i `thought` con signature, vanno rimandati esattamente come ricevuti.
- Firma metodo: `def send(self, request: ProviderRequest) -> ProviderResponse`.

### Eccezioni tipizzate (base `ProviderError(Exception)`)
- `AuthError`: chiave assente/invalida/permessi negati (no retry).
- `RateLimitError`: HTTP 429 / quota temporanea (retry backoff fino a `retry_max`, opzionale `retry_after_s: int | None = None`).
- `TransientError`: timeout, errore rete, HTTP 5xx (retry backoff fino a `retry_max`).
- `FatalError`: richiesta invalida, risposta non recuperabile, errore di configurazione (no retry).

### Redazione segreti (obbligatoria nel plugin e nel bridge)
- Mai includere API key, token Bearer, header `Authorization` / `x-goog-api-key` o query param `?key=...` in messaggi d'errore, traceback, log, `repr()`, `ToLlm.txt` o artifact persistiti.
- `api_key` passa solo in memoria da `os.environ[config["api_key_env"]]` e viene redatta con `[REDACTED]` prima di ogni log/eccezione.

## 6. Schema `.turbo-ai/gateway-config.json` (solo config non segreta)

```json
{
  "provider": "gemini",
  "model": "gemini-helium",
  "thinking_level": "high",
  "api_key_env": "GEMINI_API_KEY",
  "max_auto_context_turns": 4,
  "max_consecutive_fix_attempts": 2,
  "http_timeout_s": 300,
  "retry_max": 3,
  "free_tier_privacy_ack": false
}
```

- `provider` (`str`): nome modulo plugin in `.turbo-ai/artifacts/providers/<provider>.py` (solo `[a-z0-9_-]+`).
- `model` (`str`): identificativo modello provider (es. `gemini-helium`).
- `thinking_level` (`str`, facoltativo): livello di ragionamento del modello; se assente si applica il default del modello.
- `api_key_env` (`str`): **nome** variabile ambiente contenente la chiave (es. `GEMINI_API_KEY`), mai il valore.
- `max_auto_context_turns` (`int >= 0`): limite loop automatici `CONTEXT_REQUEST_AUTO`.
- `max_consecutive_fix_attempts` (`int >= 0`): limite loop `fix-after-fail` prima dello stop utente.
- `http_timeout_s` (`int > 0`): timeout singola chiamata HTTP.
- `retry_max` (`int >= 0`): retry massimi per `RateLimitError` / `TransientError`.
- `free_tier_privacy_ack` (`bool`): consenso esplicito privacy free tier (obbligatorio `true` prima del primo invio su piano free tier; vedi vincolo plugin `gemini` sotto).
- **Plugin `gemini`**:
  - usa la Interactions API con `store: false`;
  - `temperature` non e' configurabile (ignorata dal modello);
  - richiede sempre `free_tier_privacy_ack: true` perche' non puo' distinguere il piano.
- **Divieto assoluto segreti**: chiavi sconosciute o campi tipo `api_key`, `token`, `secret`, `password`, `authorization` nel JSON causano `FatalError` immediato (fail-fast).

## 7. Confini di sicurezza e privacy free tier

- Restano **sempre** sotto controllo utente (il bridge non li esegue autonomamente):
  - `tai-state.py advance` (salvo esecuzione dentro script approvato dall'utente in `ZIP_DELIVERY_MITM`);
  - `git commit`, `git push`, rewrite history, deploy;
  - modifica manuale di `.ai-context/tai-state.json` e `.ai-context/SOLUTION_GOVERNANCE.md`.
- **Gate MitM sulle `context-request` sensibili**: i path in denylist (`.env`, `.env.*`, `secrets.json`, `appsettings*.json`, `*.pfx`, `*.pem`, `*.key`), sotto `.git/` o ignorati da git (`git check-ignore`, fail-closed se `git` assente/errore) richiedono approvazione esplicita `[A]pprova / [I]nterrompi` prima di eseguire `ContextBundler.exe`; allo stesso modo un bundle con `# SecretWarnings` nell'header richiede approvazione esplicita prima dell'invio al provider (con `--non-interactive`: uscita pulita `exit 0` senza invio). Nei prompt MitM e nei log sono ammessi solo path e avvisi redatti, **mai** valori dei segreti.
- **Nota privacy free tier**: sui piani API free tier i prompt, i bundle di codice e le risposte possono essere registrati o utilizzati dal provider per migliorare i propri modelli secondo i relativi Terms of Service. Verificare sempre di non inviare segreti/credenziali/dati riservati e confermare consapevolmente `free_tier_privacy_ack: true` solo quando accettabile.
