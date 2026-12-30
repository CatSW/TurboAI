---
filename: traccia-piano-GeminiBridge.md
title: Bozza input per plan-definer - Piano GeminiBridge
alias: GeminiBridge
status: draft-input-for-plan-definer
source-role: expert-system
base-version: TurboAI 1.5.4 (commit 70e7b4c)
outgoing-plan: ZebraVerde (tid=end)
archive-previous: true
date: 2026-12-30
---

# Bozza di input e traccia: `GeminiBridge`

> **Scopo del documento**: raccolta delle decisioni già emerse nel brainstorming con `expert-system` e traccia orientativa per **`plan-definer`**. Non sostituisce `plan-definer`: scomposizione finale di milestone/task, stime, rischi, criteri formali e `Extra Startup Files` definitivi restano di competenza di `plan-definer` (dopo lettura diretta del codice/skill dove serve).
> **Nota allegato**: non è un `context-request-*` né un `FromC-*`, quindi il watcher `aistudio-rename.py` non lo processa automaticamente.
> **Provenienza dati**: riferimenti a moduli/versioni tratti da `.ai-context/EXPERT_KB.md`, `.ai-context/SOLUTION_GOVERNANCE.md` e `.ai-context/info_start_session/*` del bundle di avvio. I file non inclusi nel bundle vanno verificati in `plan-definer` o in discovery.

---

## 1. Requisiti confermati

1. **Archiviazione piano uscente (`ZebraVerde`) — primo test reale**:
   - `plan-definer` deve inizializzare `GeminiBridge` archiviando `ZebraVerde` tramite `plan-apply.py --init --archive-previous` (introdotto in `ZebraVerde-7.10`, destinazione `.ai-context/PianiCompletati/`).
   - Questo passaggio serve anche a **testare per la prima volta sul campo** tale meccanismo.
2. **Nuovo canale dedicato e vendor-neutral**:
   - **Non** è un'estensione di Channel C e **non** è un alias di `AB`: cambiano pesantemente contratto di risposta, automazione del ciclo e gate utente.
   - Nome del canale ancora da fissare in `plan-definer` (ipotesi: **`K` = Key** oppure **`G` = Gateway**; **non** legato nominalmente a Gemini).
3. **Meccanismo a plugin per vendor (disaccoppiamento a basso costo)**:
   - Il canale resta vendor-agnostic; le specificità del provider vivono in un **plugin**.
   - Primo plugin concreto: **Gemini (via API key su AI Studio)**.
   - Anche se l'MVP parte cablato/semplice per Gemini, prevedere da subito un contratto minimo a basso costo per disaccoppiare il vendor (così futuri vendor si aggiungono come plugin senza creare un nuovo canale).
4. **Semi-agentico = Man-in-the-Middle (MitM) sulla consegna ZIP**:
   - Mantiene il contratto TurboAI: bundle -> `context-request-*` o consegna ZIP con artefatti e script `.py`/`.ps1` -> pipeline -> `ToLlm.txt`.
   - **`context-request-*` (nessun dubbio del modello)**: lettura automatica e re-invio del nuovo bundle senza chiedere conferma.
   - **Dubbio / domanda / bivio decisionale del modello**: stop e richiesta di conferma/scelta all'utente **prima** di leggere altro contesto o preparare un nuovo ZIP.
   - **Consegna ZIP (`FromLlm-*.zip` / payload con file e script)**: **stop obbligatorio MitM** prima di applicarlo, così l'utente può ispezionare ciò che il modello ha scritto.
   - **Dopo l'esecuzione approvata dello ZIP**: lettura **automatica** di `ToLlm.txt` e re-invio al modello per la prossima azione.
   - **Test fallito o build rotta**: il modello può preparare **subito** una nuova patch/ZIP senza aspettare il permesso per progettarla, ma **deve fermarsi a chiedere conferma utente prima di applicarla**.

---

## 2. Vincoli e punti fermi emersi

- Riusare il *control plane* e la pipeline sicura già esistenti (`tai-state.py`, `startup-llm-session.py`, `ContextBundler.exe`, `process-zip-and-scripts-from-llm.py`, `unbundler.py`, `validate_zip_members`, `safe_rel_path`, max 1 script in `.turbo-ai/temp/`, `ToLlm.txt`).
- Nessuna regressione sui canali `AB`, `B` e `C` (incluso `C - AI Studio`).
- Nessun `tai-state.py advance`, `git commit`, push o modifica manuale a `tai-state.json` / `SOLUTION_GOVERNANCE.md` senza controllo utente esplicito.
- Nessuna API key o credenziale in repository, bundle, `ToLlm.txt`, transcript o test.
- `Tools/TAIGUI/` resta `[CONGELATO - NON MANTENUTO]` (fuori scope).
- Guardrail minimi sul loop semi-agentico (es. limite turni automatici `context-request`, limite tentativi fix consecutivi, timeout, cleanup script temporanei anche su `Ctrl+C`/errore).

---

## 3. Impatto preliminare noto (da verificare sul codice)

Secondo `.ai-context/EXPERT_KB.md`:
- `tai-state.py` (`v2.4`), `resolve-skills.py` (`v1.0`), `switch-skill.py` (`v2.1`), `startup-llm-session.py` (`v2.10`) — gestione nuovo codice canale, risoluzione skill (`<channel>/<name>.md` fallback `default/<name>.md`) e comportamento di startup (valutare se in questo canale `from-llm-watcher` / `tail-watch` servano o vadano esclusi).
- Nuova skill `.turbo-ai/skills/<channel>/turbo-core.md` (ed eventuali override mirati solo se necessari).
- Nuovo layer plugin provider (pattern suggerito coerente con TurboAI: moduli Python caricati via `importlib.util.spec_from_file_location`, nessun ciclo) + plugin `gemini` (REST `urllib.request` stdlib come opzione zero-dipendenze consigliata) + plugin `mock` per test offline deterministici.
- Runner/bridge locale del nuovo canale (entrypoint `.cmd` UTF-8/CRLF + `.py` UTF-8/LF).
- Test (`ToolsTests/`, `TurboAI-Benchmark/`), `Documentation/Changelog.md`, `.turbo-ai/Readme.md` (`versione-turbo-ai`), `.turbo-ai/docs/TurboAI.md`, `.ai-context/EXPERT_KB.md`.

---

## 4. Traccia orientativa di milestone e accenni task (non vincolante)

*Spunti raccolti nel brainstorming da riorganizzare liberamente in `plan-definer`:*

- **Discovery e specifica contratto**: verifica sui file di orchestrazione e skill esistenti; chiusura decisioni (`K` vs `G`, stdlib REST vs SDK, formato busta risposta LLM — es. riuso `BundleFormatVersion 3` —, schema config non segreta e policy segreti); mini-spec macchina a stati MitM e interfaccia plugin.
- **Canale nel control plane e skill**: aggiunta del nuovo canale in `tai-state.py`, `switch-skill.py`, `resolve-skills.py`, `startup-llm-session.py`; scrittura `turbo-core.md` del canale; test di non regressione su `AB`/`B`/`C`.
- **Plugin provider e Gemini**: loader/contratto plugin disaccoppiato, lookup API key da env var e redazione segreti; implementazione plugin `gemini` (system instruction, storia, retry/backoff `429`, errori, usage token); implementazione `mock` per test offline; unit test relativi.
- **Bridge MitM e integrazione ZIP/`ToLlm.txt`**: classificatore deterministico dell'output (`context-request`, `user-question`, `zip-delivery`, `text-only`, fail-safe su output ambiguo); auto-esecuzione `context-request` via `ContextBundler.exe` (stop se dubbio); gate MitM ispezionabile per consegna ZIP (lista file, diff, script completo, approva/rifiuta con nota/interrompi); esecuzione post-approvazione con `process-zip-and-scripts-from-llm.py`, lettura automatica `ToLlm.txt` e loop fix-after-fail con nuovo gate MitM.
- **Guardrail, sicurezza e controlli operativi**: limiti loop (`max_auto_context_turns`, `max_consecutive_fix_attempts`), timeout, eventuale budget token/costi e modello per ruolo, valutazione *context caching* opzionale, gestione `Ctrl+C`/cleanup `.turbo-ai/temp/`, audit no-leak API key.
- **Test E2E, smoke test reale e docs**: suite E2E con `mock` su tutti i rami MitM; smoke test reale con API key Gemini su scenario controllato; aggiornamento Changelog, `Readme.md`, `TurboAI.md` ed `EXPERT_KB.md`.

---

## 5. Punti ancora aperti per `plan-definer`

1. **Codice canale definitivo**: `K` (Key) vs `G` (Gateway) o altra lettera vendor-neutral.
2. **Trasporto plugin Gemini**: Python stdlib (`urllib.request`, zero nuove dipendenze) vs SDK `google-genai`.
3. **Formato busta risposta LLM** per distinguere in modo deterministico `context-request` / `user-question` / `zip-delivery` / `text-only`.
4. **Tier API, privacy, budget e modelli**: free vs paid tier AI Studio, limiti default, configurazione modello per ruolo e caching opzionale.
5. **Debito noto `downloads_path.py` (`EXPERT_KB.md` §5.1)**: `plan-apply.py`, `startup-llm-session.py`, `aistudio-rename.py` e `list-files.py` non usano ancora `downloads_path.py` (in caso di `Downloads` reindirizzata su Windows possono divergere). Decidere se lasciarlo **fuori scope** (consigliato per non allargare `GeminiBridge`) o includerlo come task accessorio.

---

## 6. Riferimenti utili per la discovery iniziale

**Confermati da `EXPERT_KB.md`**:
- `.turbo-ai/artifacts/tai-state.py`, `resolve-skills.py`, `switch-skill.py`, `startup-llm-session.py`
- `.turbo-ai/artifacts/process-from-llm.py`, `process-zip-and-scripts-from-llm.py`, `unbundler.py`, `genera_zip.py`, `plan-apply.py`
- `.ai-context/EXPERT_KB.md`

**Da confermare come path esatti**:
- `.turbo-ai/skills/default/plan-definer.md` (non inclusa nel bundle di startup `expert-system`)
- `.turbo-ai/skills/{AB,B,C}/turbo-core.md` e skill `default/`
- Struttura delle suite `ToolsTests/UnitTests/*` e `ToolsTests/tai-state/*`
