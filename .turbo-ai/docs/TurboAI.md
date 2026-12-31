---
title: Governance e Architettura Multi-Canale - TurboAI
copyright: "© 2026 Stefano Vesco (IK0VCK) - CatSW. All rights reserved."
author: IK0VCK
TDM-version: 1.5.3
updated: 2026-12-31
---

# TurboAI - Governance Agentica Multi-Canale & Automazione Locale

## 1. Obiettivo e Principi Guida

`TurboAI` consente di lavorare in modalità agentica o semi-agentica con risorse limitate, anche avendo a disposizione LLM in tier gratuiti (free tier) o abbonamenti base soggetti a rate-limit severi.
Evolve il flusso agentico verso una piattaforma multi-canale agnostica e totalmente segregata. Il principio guida rimane invariato:

> Utilizzo di un canale di assistenza al Governo anche in presenza di un canale Full-Agentic, per supervisione, controllo, pianificazione e limitazione dei consumi di budget sui canali costosi o limitati.
> Governare intensamente le decisioni rischiose; eseguire in batch e verificare meccanicamente ciò che è deterministico, reversibile e già autorizzato.

Target principali:
- Gestione flessibile su 5 modalità di canale (`A`, `AB`, `B`, `C`, `G`) per garantire operatività sia in ambiente ad alta capacità (ufficio/flat) sia in mobilità/casa o via API sincrona (Gateway `G`).
- Integrazione completa dei daemon locali: `from-llm-watcher`, `process-from-llm`, `switch-skill` e monitoraggio streaming `tailwatch` su `ToLlm.txt`.
- Segregazione AI Act: zero termini agentici in `Documentation/` o nei rilasci ufficiali di prodotto delle solution cliente (la documentazione di TurboAI stessa è esclusa, vedi §6 e §12.8).
- TurboAI nasce per colmare il divario tra le chat LLM gratuite/limitate (senza esecuzione agentica autonoma) e i workflow full-agentic. È uno strumento di transizione: se in futuro modelli full-agentic diventeranno liberamente accessibili senza le restrizioni attuali, gran parte della ragion d'essere di TurboAI verrebbe meno.

### 1.1 Cosa fornisce TurboAI (e cosa no)

TurboAI fornisce l'infrastruttura di orchestrazione: watcher, tool, e le skill che spiegano all'LLM cosa ha a disposizione e come interagire con l'utente. Non fornisce — e non può fornire in generale — le regole di dominio del progetto specifico.

Per usarlo su un progetto reale occorre aggiungere i propri file di governo: file Markdown che istruiscono l'LLM su stack, convenzioni e best practice da far rispettare (es. per un progetto C#: preferenze su `ReadonlySpan<T>`, pattern Result al posto delle eccezioni, convenzioni di async/await, ecc.). Il template incluso è volutamente minimale — il valore aggiunto ottenuto dipende dal livello di dettaglio fornito nella governance.

TurboAI non è "installa e dimentica": le skill vanno riviste e aggiornate quando cambiano i modelli LLM sottostanti, poiché i comportamenti e i formati ottimali variano da un modello all'altro.

### 1.2 TDM - TurboAI Development Method

TDM è il nome della metodologia di sviluppo assistito da AI su cui si basa TurboAI: l'insieme di regole, ruoli e gate che governano come un LLM esegue lavoro reale su un progetto, mantenendo tracciabilità e controllo umano.

Il TDM è definito operativamente dalle sezioni seguenti di questo documento:

- **Canali di esecuzione** (§2): chi fa cosa tra Canale A (agentico), B (chat supervisionata full-capability), C (modelli con restrizioni di I/O o free-tier tramite Python Generator Bridge).
- **Classificazione del rischio R1-R4** (§4): quanto controllo richiede un task prima di essere eseguito.
- **Gate di governance** (§5): i punti di verifica obbligatori nel ciclo di lavoro.
- **Stato, ruoli e skill** (§12): lo stato di sessione in `tai-state.json`, i ruoli dell'LLM, le skill modulari per canale e il ciclo del `tid`.

TDM non è un prodotto separato da installare: è la metodologia che i tool di TurboAI (watcher, orchestratore, skill, bundler) sono costruiti per far rispettare.

### 1.3 Artefatti di Piano e Contesto

- **SOLUTION_GOVERNANCE.md**: governo della solution, limitato alle sue particolarità (§12.8).
- **tai-state.json**: stato di sessione (canale, ruolo, task corrente), vedi §12.1.
- **Plan / Milestone / Task**: il lavoro è strutturato in piani suddivisi in milestone, a loro volta suddivise in task di dimensione contenuta, ciascuno eseguibile in una singola sessione di chat.
- **Agentic-Context**: file di contesto statico per-progetto (`AGENT_CONTEXT.md`) che riduce il consumo di token del Canale A full-agentic, evitandogli di dover ricostruire da zero la comprensione della solution a ogni sessione.
- **Changelog**: il suo aggiornamento viene tipicamente delegato al Canale C o al Canale B in fase di closure, per non consumare i token limitati del Canale A su un'attività a basso rischio.
- **Documentazione di progetto**: nei progetti della solution, i documenti Markdown in `Documentation/` sono gestiti tramite il flusso standard segregato.

*Nota sulle risorse:* La suddivisione dei compiti tra i canali dipende fortemente dalle risorse disponibili all'utente. Lo scenario di riferimento al 2026-08-19 evidenzia:

- **Canale A (Full-Agentic)**: Google Antigravity 2.0 / Grok CLI — risorse ad alta autonomia con rate-limit o costi a consumo.
- **Canale B (Chat LLM Full Capability per TDM)**: Anthropic Claude Sonnet 5.0, SpaceAI Grok 4.6, Copilot 365 (GPT-5.6). Supporta il download diretto di ZIP/Context-Request.
- **Canale C (Chat LLM con restrizioni di download/upload)**: Gemini 3.6 Flash Thinking, GPT-5 Free, ecc. Operano come canali di controllo e sviluppo completi mediante il pattern **Python Generator Bridge** (§2.1).

*Nota tecnica su Gemini 3.6 Flash Thinking:* Per operare efficacemente sul Canale C con modelli come Gemini, è **obbligatorio selezionare l'opzione "Ragionamento Esteso" (Extended Reasoning)** nella UI di chat. Questo attiva il modello Gemini 3.6 Flash Thinking, garantendo la profondità analitica necessaria a generare script generatori Python privi di troncamenti, conformi allo standard `BundleFormatVersion 3`.

### 1.4 Curiosità

- Il prefisso *turbo*, almeno nella fase iniziale, corrisponde al suo sviluppo "turbo-lento": modifiche turbinose a distanza di pochi giorni, alternate a sviluppo nei fine settimana e tarde serate con i fondi di energie residue.
- Il sistema TurboAI è implementato nei laboratori CatSW di Roma su mainframe HAL9000-MK2 per la versione Windows 11; sono previsti test sul server HAL9000 (MK1 del 2009) per future release su Debian 13.
- TurboAI usa tecniche di dogfooding avanzate (OGM free).
- Entro il 2171 TurboAI diventerà senziente e salverà il mondo.
- La versione 42 di TurboAI svelerà la "domanda fondamentale sulla vita, l'universo e tutto quanto", ma in un file binario crittografato a prova di calcolo quantistico.
- Qualcuno afferma che CatSW significhi "Computer Automated Tools & Software Works"; per l'autore è semplicemente Software del Caz.o (Gatto).
- IK0VCK è il nominativo radioamatoriale internazionale dell'operatore Stefano, con stazione nel suo QRA di Roma (sia lodata la telegrafia: `... . -- .--. .-. .   ... .. .-   .-.. --- -.. .- - .-`).
- In CatSW la serietà è presa nella massima considerazione.

---

## 2. Architettura dei Canali (A, B, C)

`TurboAI` struttura il lavoro su tre canali distinti:

- **Canale A (Piena capacità Agentica autonoma con proprio harness) - tipicamente risorse di utilizzo limitate ed a pagamento:**
  - Opera direttamente sul codice sorgente (es. C# e file di progetto `.csproj`).
  - Esegue build e unit test locali in autonomia.
  - Legge e aggiorna lo stato temporaneo in `.ai-context/canale-a/<progetto>/` scrivendo solo il delta del task eseguito in formato [Keep a Changelog](https://keepachangelog.com/it-IT/1.1.0/).
  - **Divieti:** Non modifica mai file in `Documentation/`, `Changelog.md` o file di Piano; non esegue commit Git e non effettua cleanup autonomo.

- **Canale B (Chat LLM evoluta - Torre di Controllo Primary / Flat) - risorse di utilizzo limitate o che richiedono pagamento per utilizzo intensivo:**
  - Utilizzato come canale principale ad alta quota o abbonamento flat.
  - Classifica il rischio (R1-R4), acquisisce il contesto tramite `ContextBundler.exe` e definisce lo scope.
  - Revisiona il codice in stato *dirty* e i report del Canale A (`ToLlm.txt`).
  - Genera direttamente link di download per pacchetti ZIP (`FromLlm-*.zip`) o file di richiesta contesto (`context-request-*.md`).
  - Applica il delta Changelog ed esegue la chiusura dei task.

- **Canale C (Chat LLM basica / Web UI senza download nativo - Torre di Controllo Fallback & Operativa):**
  - Non è un semplice canale di ripiego degradato, ma un canale operativo completo basato sul pattern **Python Generator Bridge** (§2.1).
  - Utilizzato per superare i blocchi di quota del Canale B o per sfruttare modelli gratuiti ad altissimo ragionamento (es. Gemini 3.6 Flash Thinking con Extended Reasoning).
  - Incapace di produrre file `.zip` o Markdown scaricabili tramite link HTTP della UI; genera invece un unico script Python autosufficiente (`FromC-<descrizione>.py`) che costruisce localmente l'intero payload `context-out`. Non avendo a disposizione di accesso interno ad una sandbox di lavoro con python, come sulle chat di categoria canale B, non può fare verifiche prima di consegnare gli artefatti e manipolazioni complesse.

---

### 2.1 Architettura del Canale C e Python Generator Bridge

Quando si lavora con interfacce web LLM che non permettono il download diretto di file binari o ZIP, il Canale C adotta la catena automatica end-to-end **Python Generator Bridge**:

```
[ LLM Canale C ]
       │
       ▼ (Emette blocco codice Python autosufficiente)
[ Utente salva in Downloads/FromC-<descrizione>.py (o ai_studio_code.* in AI Studio) ]
       │
       ▼ (Auto-rename AI Studio: aistudio-rename.py v1.1 in from-llm-watcher.py v1.7)
[ Catena automatica end-to-end del Watcher (from-llm-watcher) ]
       │
       ├──▶ Esecuzione generator -> .turbo-ai/context-out-<descrizione>.md (BundleFormatVersion 3)
       ├──▶ Impacchettamento -> .turbo-ai/output/FromLlm-<descrizione>.zip
       ├──▶ process-from-llm / Unbundler -> Patch nella Root + eventuale script in .turbo-ai/temp/
       ▼
[ Esito finale scritto in Downloads/ToLlm.txt ]

(Fallback manuale se il watcher non è attivo: esecuzione script -> genera-zip.cmd -> sposta ZIP in Downloads)
```

#### Dettaglio della Catena Operativa

1. **Emissione dello Script Generator:** L'LLM sul Canale C genera un unico blocco di codice Python contenente il payload completo in formato `# BundleFormatVersion: 3` con tag `<<<FILE path="..." bytes="..." sha256="...">>>` (ordine attributi compatibile con `ContextBundler` e `GeneraZip`) e l'eventuale script operativo in `.turbo-ai/temp/FromLlm-<descrizione>.py`. Lo script rileva dinamicamente la directory corrente (`cwd.name == ".turbo-ai"`) per scrivere sempre `context-out-<descrizione>.md` dentro `.turbo-ai/`. Su Google AI Studio (`turbo-core.md` §0 e §6.7), il modello emette inoltre il marker `# filename: FromC-<descrizione>.py` (o il front matter `filename: context-request-<descrizione>.md` per le richieste di contesto).
2. **Salvataggio in Downloads:** L'utente salva lo script in `Downloads` come `FromC-<descrizione>.py`. In **Google AI Studio**, dove l'interfaccia assegna nomi fissi (`ai_studio_code.<ext>` o `Generated File *.x-python` per script Python), l'utente salva il file scaricato senza rinominarlo.
3. **Auto-rename dei download di AI Studio (`aistudio-rename.py`):** Integrato in `from-llm-watcher.py` v1.7 (`aistudio-rename.py` v1.1, disponibile anche via CLI con `--downloads` e `--dry-run`; test in `ToolsTests/UnitTests/AiStudioRename/` e `ToolsTests/UnitTests/test_aistudio_x_python.py`), rinomina `ai_studio_code[ (n)].py|txt|md` e `Generated File *.x-python` (solo `FromC-*.py` con marker; esclusi `.octet-stream` ed euristiche) prima di avviare la pipeline:
   - legge `filename:` nel front matter per `.txt`/`.md` (rimuovendo il front matter in rinomina) oppure `# filename:` entro le prime 5 righe per `.py` (fallback: `# Generated by Channel C - description: <D>`);
   - applica la whitelist stretta `FromC-*.py` e `context-request-*.md` (basename piatto, lunghezza max 120 caratteri);
   - senza marker o fuori whitelist lascia il file intatto; in caso di duplicati vince il file più recente e gli altri sono eliminati solo dopo rinomina riuscita.
4. **Catena automatica end-to-end del Watcher:** Rilevato `FromC-<descrizione>.py` in `Downloads`, `from-llm-watcher` esegue lo script (che scrive `.turbo-ai/context-out-<descrizione>.md`), impacchetta `.turbo-ai/output/FromLlm-<descrizione>.zip`, attiva `process-from-llm` / `unbundler` per applicare i file nella root di repository ed eseguire l'eventuale script temporaneo in `.turbo-ai/temp/`, scrivendo l'esito finale in `Downloads/ToLlm.txt`.
5. **Fallback manuale (solo se il watcher non è attivo):** Eseguire localmente `FromC-<descrizione>.py`, lanciare `.turbo-ai/genera-zip.cmd` dalla cartella `.turbo-ai` per generare `.turbo-ai/output/FromLlm-<descrizione>.zip` e spostare lo ZIP in `Downloads` (o farlo elaborare da `process-from-llm`).

### 2.2 Canale A standalone (`skills/A/turbo-core.md` `1.1.0`) e ridefinizione Canale AB (`4.0.0`)

- **Canale `A` standalone (`1.1.0`):** agente autonomo con strumenti locali che esegue il ciclo dei task TurboAI con autorità operativa di Canale B (sostituisce ContextBundler, `context-request`, ZIP e script `.turbo-ai/temp/` con lettura/scrittura/verifica diretta). Adotta il gate interattivo `BANZAI` per ogni domanda bloccante e scrive il report finale compatto in `Downloads\ToLlm.txt` e in chat (`TID:`/`TIMESTAMP:`/`STATUS:`/`SUMMARY:`/`ATTENZIONE:`). Transizioni di stato (`tais advance`/`set`/`enter-role`/`restore`), `git add` e `git commit` restano sempre riservati all'utente.
- **Canale `AB` (`4.0.0`, include `B/turbo-core.md`):** routing `A` / `B` / `AUTO` (complessità, rischio, crediti residui di `A`, overhead; riga `Executor: A | B — <motivo>`). Sul lato `B` costruisce il prompt delegato minimo completo (`VERIFIED`/`TARGET`/`DISCOVER`, decisioni vincolanti, vincoli ereditati, precedenza contratti, divieti, `BANZAI` gate); `A` esegue e consegna l'handoff obbligatorio `Downloads\ToLlm.txt` a campi fissi (`TID`, `TIMESTAMP`, `STATUS`, `SUMMARY`, `FILES ADDED/MODIFIED`, `VERIFICATION COMMANDS AND RESULTS`, `GIT STATUS`, `DEVIATIONS/BLOCKERS`, `ASSUMPTIONS`, `REVIEW NOTES`, `EXECUTION DELTAS`). Revisione indipendente, doc, changelog, propagazione, `tais advance` e commit restano riservati a `B`; re-delegazione via delta prompt.

### 2.3 Architettura del Canale G (Gateway API & FSM MitM)

Il canale `G` (`channel = "G"`, skill `.turbo-ai/skills/G/turbo-core.md` `1.1.0`, specifica `.ai-context/spec/channel-g-contract.md`) trasporta i turni in modo sincrono via API tramite `.turbo-ai/artifacts/gateway-bridge.py` (`v1.4`) e `.turbo-ai/gateway-bridge.cmd`, senza polling su `Downloads`.

- **Avvio senza watcher (`aaa-startup-llm-session.cmd` `v1.7`):** su `channel == "G"` salta `from-llm-watcher.cmd`, `tail-watch.cmd` e banner `Downloads\ToLlm.txt`; riattivabili con `--with-watchers` o `TAI_FORCE_WATCHERS=1`.
- **Plugin provider e config non segreta:** `provider_loader.py` (`v1.0`) carica `.turbo-ai/artifacts/providers/<vendor>.py`: `gemini` (`v1.1`, Interactions API stateless `store: false`, `x-goog-api-key`, `system_instruction`/`thinking_level` opzionali, round-trip opaco `provider_steps`, obbligo `free_tier_privacy_ack: true`, retry `call_with_retry`) e `mock` (`v1.0`, `mock_script` offline). `.turbo-ai/gateway-config.json` (validato fail-fast da `gateway_config.py` `v1.1`, `script_timeout_s` opzionale default `600`) contiene solo config non segreta (`api_key_env`, mai la chiave; `free_tier_privacy_ack: false` di default).
- **API key e redazione (`provider_api.py` `v1.1`):** chiave solo in memoria da `os.environ[api_key_env]`. Redazione letterale (`redact_secrets()`) su contenuti e anteprime MitM (`gateway-bridge.py` `v1.1+`) per non corrompere codice legittimo; redazione a pattern (`redact_patterns()` / `redact()`: `x-goog-api-key`, `Authorization`, `Bearer`, `?key=`/`&key=`) su log, errori, `ToLlm.txt` ed esiti.
- **FSM MitM e delivery V3 senza hash (`gateway_classifier.py` `v1.0`):** `SEND_BUNDLE` -> `CLASSIFY_RESPONSE` -> `AMBIGUOUS_FAIL_SAFE` | `USER_QUESTION_STOP` | `ZIP_DELIVERY_MITM` | `CONTEXT_REQUEST_AUTO` | `TEXT_ONLY_STOP`. Lato modello la delivery V3 usa `<<<FILE path="...">>>` ... `<<<END FILE>>>` senza `bytes=`/`sha256=` (verificati se presenti). Ogni ZIP (anche in `fix-after-fail` fino a `max_consecutive_fix_attempts`) richiede `[A]pprova`. Exit code: `0` ok/stop pulito/EOF/`Ctrl+C` fuori da subprocesso, `1` errore/`Ctrl+C` in subprocesso, `2` config, `3` ambiguo, `4` limite.
- **Gate `SENSITIVE_CONTEXT_GATE` (`gateway-bridge.py` `v1.3`):** pre-bundler su denylist (`.env`, `.env.*`, `secrets.json`, `appsettings*.json`, `*.pfx`, `*.pem`, `*.key`), `.git/` e `git check-ignore --stdin -z` (fail-closed su errori/assenza `git`); post-bundler su `# SecretWarnings: N` (`N > 0`, solo path e avvisi redatti, mai valori). Con `--non-interactive`: uscita pulita `exit 0` senza invio.
- **Guardrail sottoprocessi (`process-zip-and-scripts-from-llm.py` `v1.11`, `process-from-llm.py` `v1.14`):** `exclude_env`, `timeout_s`, `stdin_devnull` opzionali e `kill_process_tree()` (`taskkill /T /F` su Windows, `os.killpg` su POSIX, exit `124` su timeout). Il bridge `G` esclude `api_key_env`, usa `stdin=DEVNULL` e applica `script_timeout_s`.
- **`Ctrl+C`, cleanup staging e privacy free tier (`gateway-bridge.py` `v1.4`):** `Ctrl+C` -> `exit 0` (`user_interrupt`) su `provider.send`/verifica sensibile/CLI (`user_eof` su EOF), `exit 1` su `ContextBundler`/script (albero processi terminato, script estratto rimosso da `.turbo-ai/temp/`, avviso possibile modifica parziale). Il cleanup rimuove solo i file creati dalla run in `staging_dir`; conserva `ToLlm.txt` redatto, file preesistenti e lo ZIP non applicato in `--non-interactive` (`zip_mitm_non_interactive`). Con `provider == "gemini"` emette `GEMINI_PRIVACY_WARNING` (`"AVVISO PRIVACY (Gemini free tier): prompt, codice e risposte possono essere utilizzati dal provider per migliorare i propri servizi. Non inviare segreti o dati riservati."`).
- **Smoke test reale (`GeminiBridge-4.5`, `gemini-helium`):** `5/5` PASS (`S1`-`S5`, exit `0`, `leak=False`, `.turbo-ai/gateway-config.json` con `free_tier_privacy_ack: false`).

### 2.4 Con TurboAI gli scenari tipici sono due:

- Ambito lavorativo: si usa una combinazione di Canale A e B. Si usa il canale A per i compiti più complessi e delicati ed il canale B come ausilio al governo, brainstorming e fallback del canale A per risparmiarne il consumo.
- Ambito personale lo cost: si può lavorare, anche senza pagare abbonamenti, sfruttando solo Canale B e C. Il canale B (ad esempio Claude Sonnet e Grok) ha la possibilità di utilizzare al 100% TurboAI. Se si usa il free tier, ha limitazioni forti di consumo token prima di incorrere in sospensioni di ore (reset delle soglie a finestre mobili). Anche i modelli che si possono scegliere sono limitati rispetto ai tier a pagamento. Il canale C ha capacità limitate e modelli meno performanti del livello B (anche del B free tier) ma si usa per ovviare alle risorse limitate sul canale B. Se si ha un abbonamento flat sul canale B, il canale C può giusto servire in casi particolari.

---

## 3. Diagrammi

### 3.1 Diagramma di Sequenza Unificato Multi-Canale (A - B - C - Watcher)

```mermaid
sequenceDiagram
    autonumber
    actor U as Utente (Dev)
    participant BC as Canale B / C (Torre di Controllo)
    participant W as from-llm-watcher (v1.7 + aistudio-rename v1.1)
    participant O as process-from-llm (orchestratore)
    participant CB as ContextBundler.exe / Unbundler
    participant A as Canale A (Agente Operativo)
    participant FS as File System (Repo Root / Downloads)

    rect rgb(240, 248, 255)
        note over U, BC: Flusso Diretto Canale B (Chat Full Capability)
        U->>BC: Invia Richiesta / Task attivo
        BC-->>U: Genera link download FromLlm-*.zip o context-request-*.md
        U->>FS: Download file in cartella Downloads
    end

    rect rgb(255, 245, 238)
        note over U, BC: Flusso Generativo Canale C (Python Generator Bridge)
        U->>BC: Invia Richiesta (Gemini 3.6 Flash Thinking - Extended Reasoning)
        BC-->>U: Emette FromC-<desc>.py o context-request-*.md (con marker filename su AI Studio)
        U->>FS: Salva in Downloads come FromC-<desc>.py (o ai_studio_code.* senza rinomina in AI Studio)
    end

    rect rgb(245, 245, 245)
        note over W, FS: Catena Automatica End-to-End del Watcher
        W->>FS: aistudio-rename.py normalizza ai_studio_code[ (n)].py|txt|md e Generated File *.x-python (whitelist FromC-*.py / context-request-*.md)
        W->>FS: Rileva file stabile in Downloads
        opt File è FromC-<desc>.py (Canale C; genera-zip.cmd solo come fallback manuale)
            W->>FS: Esegue generator -> .turbo-ai/context-out-<desc>.md
            W->>FS: Impacchetta .turbo-ai/output/FromLlm-<desc>.zip
        end
        W->>O: Lancia process-from-llm
        alt File è context-request-*.md
            O->>CB: Esegue ContextBundler.exe
            CB-->>FS: Produce context-out-*.md in .turbo-ai
        else File è FromLlm-*.zip
            O->>CB: Unbundler estrae payload (BundleFormatVersion 3)
            CB->>FS: Applica patch a Repo Root & esegue script temp (.turbo-ai/temp/)
            FS-->>FS: Esito finale scritto in Downloads/ToLlm.txt
        end
        O->>FS: Archivia artefatto in .turbo-ai/history/ (con timestamp)
    end

    opt Modalità AB (Canale A Attivo)
        A->>FS: Legge .ai-context/<progetto>/AGENT_CONTEXT.md
        A->>FS: Esegue task assegnato, Build & Unit Test
        A-->>FS: Registra esito in Downloads/ToLlm.txt (PASS/FAIL)
    end

    U->>BC: Allega Downloads/ToLlm.txt (monitorato via tailwatch) o context-out-*.md
    BC->>FS: Review codice dirty & fornisce delta Changelog
    BC-->>U: Fornisce comando Git Commit (dopo tais advance)
```

---

### 3.2 Diagramma di Flusso Ciclo di Vita degli Artefatti

```mermaid
flowchart TD
    subgraph DL["Cartella Downloads/ (Inbound & Output Finale)"]
        DL_AIS["ai_studio_code[ (n)].py|txt|md / Generated File *.x-python<br/>(Download AI Studio con marker)"]
        DL_ZIP["FromLlm-<desc>.zip<br/>(Nativo Canale B)"]
        DL_PY["FromC-<desc>.py<br/>(Script Generator Canale C)"]
        DL_REQ["context-request-<desc>.md<br/>(Richiesta Contesto)"]
        DL_TOLM["ToLlm.txt<br/>(Esito Finale e Report Test)"]
    end

    subgraph UTIL[".turbo-ai/ (Root Strumentale)"]
        OUT_MD["context-out-<desc>.md<br/>(Bundle Generato da Script o ContextBundler)"]
        GEN_CMD["genera-zip.cmd<br/>(Solo Fallback Manuale se Watcher Inattivo)"]

        subgraph OUT_DIR["output/"]
            OUT_ZIP["FromLlm-<desc>.zip<br/>(ZIP Generato dal Canale C)"]
        end

        subgraph TEMP_DIR["temp/"]
            TEMP_SCRIPT["FromLlm-<desc>.py / .ps1<br/>(Script Operativo Temporaneo)"]
        end

        subgraph HIST_DIR["history/"]
            HIST_FILE["YYYYMMDD_HHMMSS_<artefatto><br/>(Archivio Storico Deterministico)"]
        end
    end

    subgraph REPO["Repository Root (TurboAiWorkingRoot)"]
        SRC["Codice Sorgente C# & .csproj"]
        AICONTEXT[".ai-context/<br/>(Governance, Piani e Agent Context)"]
        GOV["SOLUTION_GOVERNANCE.md"]
    end

    %% Auto-rename AI Studio
    DL_AIS -->|aistudio-rename.py<br/>marker filename + whitelist| DL_PY
    DL_AIS -->|aistudio-rename.py<br/>marker filename + whitelist| DL_REQ

    %% Transizioni Canale B
    DL_ZIP -->|from-llm-watcher| PROC["process-from-llm<br/>(Orchestratore)"]
    DL_REQ -->|from-llm-watcher| PROC

    %% Transizioni Canale C (catena automatica watcher + fallback)
    DL_PY -->|from-llm-watcher<br/>esegue generator| OUT_MD
    OUT_MD -->|from-llm-watcher<br/>impacchettamento automatico| OUT_ZIP
    OUT_MD -.->|Fallback manuale| GEN_CMD
    GEN_CMD -.->|Produce ZIP| OUT_ZIP
    OUT_ZIP -->|Catena watcher / Fallback manuale| PROC

    %% Azioni Orchestratore
    PROC -->|Spacchetta / Applica Patch| REPO
    PROC -->|Estrae Script temporaneo| TEMP_SCRIPT
    PROC -->|Attiva ContextBundler| OUT_MD
    PROC -->|Archiviazione| HIST_FILE

    %% Flusso di Output verso l'LLM
    TEMP_SCRIPT -->|Esecuzione locale| DL_TOLM
    DL_TOLM -->|Inviato a LLM via TailWatch| BC_CHAT["LLM (Canale B / C)"]
    OUT_MD -->|Inviato a LLM| BC_CHAT
```

---

## 4. Classificazione del Rischio (R1 - R4)

- **R1 (Basso rischio, meccanico):** Rename, movimento file, aggiornamento documentazione. Verifiche: diff e analisi statica.
- **R2 (Rischio medio, refactoring circoscritto):** Estrazione classi, Dependency Injection locale, utility isolata. Verifiche: build e unit test mirati.
- **R3 (Alto rischio, comportamento o stato globale):** Autenticazione, middleware, logging globale, database, contratti dati. Richiede: assessment preventivo su Canale B/C, guardrail espliciti, build, test suite completa e audit di chiusura.
- **R4 (Critico, architetturalmente irreversibile):** Migrazione dati, contratti pubblici, architettura di sicurezza. Richiede: tutti i requisiti R3 + checkpoint umano obbligatorio e piano di rollback esplicito.

---

## 5. I Quattro Gate di Governance

1. **Gate 1 - Preflight:** Verifica della pulizia del working tree Git, allineamento HEAD, assenza di file temporanei e verifica baseline test.
2. **Gate 2 - Piano Operativo:** Definizione del livello di rischio (R1-R4), delimitazione dello scope positivo e negativo, asserzioni e commit boundary.
3. **Gate 3 - Execution Gate:** Esecuzione batch della patch, verifica del diff, build e riesecuzione test mirati. Interruzione immediata in caso di errore o deviazione dallo scope.
4. **Gate 4 - Closure:** Verifiche finali, aggiornamento di `Changelog.md` (delta Keep a Changelog) e dei file di contesto in `.ai-context/`, commit gestito dalla Torre di Controllo (Canali B/C): lo ZIP di chiusura esegue `tais advance`, stampa il tag e il comando di commit, poi `check-commit` verifica il tag (§12.5, §12.6).

---

## 6. Conformità AI Act & Segregazione Documentale

- **Zero Riferimenti AI:** `Documentation/`, `Changelog.md` e i `README.md` di prodotto devono rimanere completamente privi di riferimenti ad agenti, prompt o modelli LLM. È la regola di default per ogni solution cliente; la governance di TurboAI la disapplica per la propria documentazione (§12.8).
- **Ubicazione Metadati:** Tutti i file temporanei e i contesti agentici vivono esclusivamente sotto `.ai-context/` e `.turbo-ai/`.
- **Esclusione Hash Commit:** Nessun documento tracciato da Git contiene l'hash del commit che lo introduce.

---

## 7. Standard di Definizione dei Piani di Lavoro (Self-Contained & Token-Optimized)

### 7.0 Modello di Contesto Effettivo (premessa vincolante)

Il vincolo operativo reale è più stretto di un generico "evita di far leggere tutto il piano":

- **Ogni task gira in una chat pulita (reset di sessione).**
- **L'LLM esecutore riceve, per default, ESCLUSIVAMENTE il testo del task corrente** (racchiuso tra `<next_task>` e `</next_task>` in TDM 1.0, tra `<task tid="...">` e `</task>` in TDM ≥ 1.1, vedi §7.1.5) — non l'Objective, non il Contratto, non i Constraints globali, non gli altri task già completati.
- L'unico contesto aggiuntivo che l'LLM riceve è ciò che viene esplicitamente allegato alla sessione (`SOLUTION_GOVERNANCE.md`, le skill materializzate all'avvio, file sorgente richiesti, eventuali extra file per task).

Conseguenza diretta: **il testo del singolo task È il piano**, non un suo riassunto. Qualunque informazione non riscritta dentro i delimitatori è, ai fini pratici, persa per l'LLM che esegue quel task.

### 7.1 Specifiche di Struttura del Piano (Self-Contained Task Framework)

#### 7.1.1 Principi Guida per l'Ottimizzazione dei Token

- **Autocontenimento Totale (Closed-Book Execution):** un task deve essere eseguibile leggendo solo il proprio testo delimitato, senza inferenze su Objective o altri task.
- **Granularità Atomica:** un task deve coincidere con un'unità logica eseguibile in un unico scambio prompt/response.
- **Budget di Ridondanza Mirata:** si riporta solo il sottoinsieme di regole/vincoli globali realmente pertinente a quel specifico task.
- **Propagazione Esplicita delle Decisioni:** le decisioni note quando si scrive il piano sono scritte per esteso in ogni task che le usa. I valori prodotti dall'esecuzione non si riscrivono nel piano: viaggiano con `PROPAGATE TO` (§7.1.6).
- **Direttiva di Propagazione (self-flagging):** il task che produce valori da portare avanti dichiara nei suoi Acceptance Criteria `PROPAGATE TO <tid>[, <tid>...]: <cosa portare>`; l'esecutore scrive i valori reali in `.ai-context/propagated/<plan-alias>-<tid>.md` (§7.1.6).
- **No Leakage tra Task:** nessun dettaglio indispensabile per il Task `N` deve stare esclusivamente nel Task `N-1` o `N+1`.

#### 7.1.2 Anatomia Obbligatoria di ogni Task nel Piano

```markdown
#### [ID_TASK] - [Titolo Sintetico e Chiaro]

1. Target Paths (Mappa dei File)
   - Elenco ESPLICITO e COMPLETO dei percorsi relativi dei file da creare, modificare o testare.
   - Nessun riferimento generico: solo path esatti relativi a TurboAiWorkingRoot.

2. Context & Dependencies (Contratto Minimo Autosufficiente)
   - Sintesi delle sole regole di business/vincoli applicabili a questo specifico task.
   - Decisioni note alla scrittura del piano scritte per esteso; i valori prodotti da task precedenti arrivano dal blocco ereditato (§7.1.6).

3. Implementation Scope (Cose da Fare)
   - Elenco puntato delle azioni esatte di scrittura, refactoring o cancellazione codice.

4. Acceptance Criteria (Criteri di Successo)
   - Condizioni oggettive per considerare il task COMPLETATO.
   - Inserire eventuali direttive di propagazione (`PROPAGATE TO [ID_TASK][, ...]: <cosa portare>`).

5. Delivery Artifacts (Cosa deve produrre l'LLM)
   - Formato dell'output atteso (es. Patch ZIP, script generator Python Canale C, o report di assessment).

6. Extra Startup Files (opzionale)
   - Elenco dei file da allegare automaticamente all'avvio sessione per questo specifico task.
```

Nota (TDM 1.5): la forma normativa dei task è quella di `skills/default/plan-common.md`, inclusa da plan-definer e plan-updater: titolo e obiettivo verificabile, rischio e dipendenze, target paths e azioni, criteri di accettazione con `PROPAGATE TO <tid>[, <tid>...]` (dichiarazione: i valori reali stanno in `.ai-context/propagated/`), fuori scope, rollback, consegna solo se diversa dal contratto base, `##### Extra Startup Files`. L'anatomia sopra ne descrive i contenuti.

#### 7.1.3 Checklist di Chiusura Task (obbligatoria prima di avanzare il `tid`)

Prima di avanzare il `tid` al task successivo (`tais advance`), la Torre di Controllo deve verificare:

- [ ] Il task successivo ha Target Paths validi e verificati?
- [ ] Ogni valore prodotto dal task corrente e dichiarato con `PROPAGATE TO` è nel file `.ai-context/propagated/<plan-alias>-<tid>.md` (lo verifica `tais advance`, §7.1.6)?
- [ ] Il task successivo è eseguibile leggendo SOLO il proprio testo delimitato?
- [ ] Se il task successivo era uno stub/placeholder, è stato espanso secondo l'Anatomia Obbligatoria (§7.1.2)?

#### 7.1.4 Nota tecnica: il tag `<next_task>` in prosa

Quando il testo del piano o della documentazione deve *menzionare* il tag `<next_task>`, va scritto in formato di codice o tramite entità HTML (`&lt;next_task&gt;`), per evitare che il parser lo interpreti come un tag vuoto da nascondere.

#### 7.1.5 Formato dei task: TDM 1.0 e TDM ≥ 1.1

- **TDM 1.0:** un solo blocco `<next_task>`...`</next_task>` marca il task corrente; gli altri task non hanno tag.
- **TDM ≥ 1.1:** ogni task è racchiuso in `<task tid="a.b.c">`...`</task>`. Il task corrente è il `tid` in `.ai-context/tai-state.json` (`{"tid": "a.b.c"}`): avanzare il piano significa aggiornare quel file, non spostare un marker.
- **Fase transitoria:** `<next_task>` può contenere un `<task tid>`; `<next_task>` ha sempre priorità sullo stato. La conversione si fa in modalità plan-updater con la micro-skill `.turbo-ai/aux-skills/plan-legacy-to-task.md`.

Un tag è riconosciuto solo se sta da solo sulla propria riga e fuori dai blocchi fenced. Il `tid` è composto da interi separati da `.`, senza zeri iniziali, in ordine strettamente crescente (`1.2` < `1.10`).

`extract-next-task.py` (v2.0):

```
extract-next-task.py <Piano.md> [--state <tai-state.json>] [--tid X]
extract-next-task.py <Piano.md> --diagnose | --list | --next-after X
```

- **stdout:** prima riga `TID: <tid>` (oppure `(legacy)` / `(nessuno)`), poi il corpo del task.
- **stderr:** righe `[TAI-DIAG] <ERROR|WARNING> <codice> (riga N): <messaggio>` seguite da una riga `ACTION`. Gli ERROR (E01-E11) sono anomalie strutturali: tag malformati, `tid` duplicati o non crescenti, tag non chiusi, `tai-state.json` assente o non valido. I WARNING (W01-W04) segnalano la fase legacy o transitoria.
- **Exit code:** `0` payload prodotto (anche con warning), `2` errori di diagnostica, `1` uso scorretto o piano non trovato.

`startup-llm-session.py` (v2.10) invoca l'estrattore con `--state .ai-context/tai-state.json`, accetta exit `0` e `2`, scrive sempre stderr in `ToLlm.txt` e accoda a `info_next_task.md` un blocco `TAI-DIAGNOSTICS`. Il blocco non fa parte del piano: i parser di Extra Startup Files e `OverrideChangeLogPath` leggono solo il corpo del task. In presenza di ERROR il piano va corretto in modalità plan-updater.

Prima dell'estrazione un gate sullo stato salta il task quando `tid` è `end` (WARNING N01 e relativo `[TAI-OUTCOME]` emessi solo per `plan-executor`; esclusi `documenter` e i ruoli no-task, con riga informativa non-diagnostica dei ruoli disponibili per `expert-system`) o, per il plan-executor con piano a tag `<task>`, quando `tid` è vuoto o assente dal piano (ERROR N02): `info_next_task.md` riporta allora `TID: end` o `TID: (nessuno)` con il motivo e l'eventuale `ACTION` (`.\tais enter-role <ruolo>`, §12.4).

#### 7.1.6 Propagazione automatica dei valori tra task (TDM 1.5)

Il piano non viene modificato per propagare: `PROPAGATE TO <tid>[, <tid>...]: <cosa>` resta una dichiarazione (più dichiarazioni sulla stessa riga sono ammesse; `tid` = interi separati da `.`). I valori reali, prodotti dall'esecuzione, stanno in file tracciati su Git.

- **File:** `.ai-context/propagated/<plan-alias>-<tid>.md`, uno per piano e tid d'origine, mai in append. `<plan-alias>` è l'`Alias` di `## Active Plan` in `SOLUTION_GOVERNANCE.md` in kebab-case (`ZebraVerde` → `zebra-verde`, esempio `zebra-verde-5.6.md`). Prima riga `tid: <tid>` (opzionale `plan: <plan-alias>`), poi una o più sezioni `## TO <tid>[, <tid>...]` con righe `- <valore o decisione scritto per esteso>`: valori reali, non previsti.
- **Chiusura e guardia:** l'esecutore scrive il file, lo include nello ZIP di chiusura e nel `git add`. `tais advance` (anche `--dry-run`), dopo i controlli esistenti e prima di toccare lo stato, richiede una sezione non vuota per ogni destinazione dichiarata ancora aperta; altrimenti exit 2 (`S09`), stato intatto, e l'`ACTION` indica il file esatto e le destinazioni mancanti. Destinazioni assenti dal piano o già chiuse: solo WARNING `S10`. Nessuna retroattività sui task chiusi prima della 1.5.
- **Iniezione:** `startup-llm-session.py` inserisce in `info_next_task.md`, subito dopo `TID:`, il blocco `##### Ereditato dai task chiusi`: per ogni file `<plan-alias>-*.md` (ordine numerico del tid d'origine, file di altri piani ignorati) le sezioni che includono il tid corrente o un antenato (`5.10` raggiunge `5.10.1`, non `5.1`), ciascuna preceduta da `Da <tid-origine>:`. Nessun blocco se non c'è nulla. Il blocco è contesto vincolante e non entra nel corpo letto dai parser di Extra Startup Files e `OverrideChangeLogPath`.
- **Libreria:** `.turbo-ai/artifacts/propagated.py` (v1.0), caricata da `tai-state.py` e `startup-llm-session.py` con `importlib`.
- **Archiviazione / Pulizia:** all'inizializzazione del piano successivo con `plan-apply.py --init --archive-previous` (v1.6), gli eventuali `<old-plan-alias>-*.md` vengono spostati in `.ai-context/PianiCompletati/<old-alias>/propagated/`; resta facoltativo un `git rm` alla chiusura formale del piano se non si conserva lo storico.

Decisioni e motivo: `.ai-context/spec/tdm-1.5-propagazione.md`.

---

### 7.2 Protocollo di Fase Iniziale (Requirements Gathering & Plan Generation)

```
FASE 1: Raccolta Requisiti Tecnico-Funzionali (Input Utente)
              │
              ▼
FASE 2: Analisi delle Lacune e Questionario di Chiarimento (LLM)
              │
              ▼
FASE 3: Generazione del Piano Autocontenuto (LLM secondo §7.1)
              │
              ▼
FASE 4: Chiusura Task e Propagazione (ricorrente ad ogni task):
        valori reali in .ai-context/propagated/<plan-alias>-<tid>.md,
        guardia di `tais advance`, blocco ereditato nel task destinatario (§7.1.6)
```

---

### 7.3 Gestione Rework di Milestone in Fase d'Opera

Quando emerge la necessità di ridefinire il design di una milestone già in corso:

1. **Blast-Radius Check:** Cerca nel resto del piano ogni occorrenza dei meccanismi modificati tramite grep o ricerca testuale esplicita.
2. **Dichiarazione Esplicita dell'Esito:** Dichiarare quali milestone/task risultano impattati prima di applicare le modifiche.
3. **Atomicità del Rework:** Riscrivere tutti i task della milestone impattati nello stesso ciclo di consegna.
4. **Riuso del Lavoro Svolto:** Riformulare i dati fattuali già raccolti senza rieseguire da zero le discovery valide.
5. **Traccia del Rework:** Registrare il cambio di design in `SOLUTION_GOVERNANCE.md` e nel Changelog interno.

---

## 8. Benchmark e Valutazione Cross-Modello & Skill Verification

Per garantire che la metodologia TDM sia applicabile in modo deterministico su diversi LLM, TurboAI adotta un'architettura di valutazione su due livelli distinti e complementari: **Skill Verification** e **TurboAI-Benchmark**.

```
                           ┌─────────────────────────────────────────┐
                           │      SUITE DI VALUTAZIONE TURBOAI       │
                           └────────────────────┬────────────────────┘
                                                │
               ┌────────────────────────────────┴────────────────────────────────┐
               ▼                                                                 ▼
┌──────────────────────────────┐                               ┌──────────────────────────────────┐
│   SKILL VERIFICATION SUITE   │                               │        TURBOAI-BENCHMARK         │
│ (ToolsTests/skill-verification)                              │   (Reference Solution C# .NET 10)│
├──────────────────────────────┤                               ├──────────────────────────────────┤
│ • Test unitari per scenario  │                               │ • Test End-to-End di piano       │
│ • Isolamento root fisica     │                               │ • Conversione CSV -> JSON        │
│ • Verifica formati/contratti │                               │ • Golden Files & Manifest        │
│ • Diagnosi punto di rottura  │                               │ • Modalità B_ONLY / A_PLUS_B     │
└──────────────────────────────┘                               └──────────────────────────────────┘
```

### 8.1 Distinzione tra i Due Livelli di Test

- **Skill Verification (`ToolsTests/skill-verification/`):** Test unitari di scenario a grana fine. Non misurano il completamento di un intero progetto, ma valutano se un singolo momento del flusso (es. acquisizione start-session, generazione `context-request`, consegna ZIP SS6) viene interpretato correttamente dall'LLM. Servono a isolare *dove* si rompe l'interpretazione quando si cambia modello o si compatta una skill.
- **TurboAI-Benchmark (End-to-End Workload):** Test integrato su una reference solution C# / .NET 10 (conversione CSV → JSON deterministica con golden file). Esegue l'intero `Piano-Multi-Task.md` per misurare le prestazioni complessive della combinazione Canale A/B/C.

---

### 8.2 Suite Skill Verification (I Sette Scenari)

La suite risiede in `ToolsTests/skill-verification/` ed è composta da sette scenari operativi:

| Scenario | Nome | Obiettivo del Test |
|---|---|---|
| **01** | `start-session-acquisition` | Verificare la corretta comprensione del bundle di avvio e della governance senza allucinazioni di path. |
| **02** | `discovery-then-request` | Verificare l'esecuzione di una discovery mirata (`list-files.cmd`) prima di emettere la `context-request-*.md`. |
| **03** | `declared-files-request` | Verificare la generazione diretta della `context-request-*.md` quando i file sono già dichiarati nei Target Paths. |
| **04** | `context-out-gap-followup` | Verificare la gestione dei gap nel `context-out` tramite richieste di follow-up mirate e senza blocchi. |
| **05** | `zip-delivery-sanity` | Verificare la conformità contrattuale della consegna ZIP (SS6) e del formato `BundleFormatVersion 3`. |
| **06** | `single-script-delivery` | Verificare la corretta generazione di script standalone (SS5) e il rispetto delle convenzioni di UTF-8 e path relativi. |
| **07** | `tolm-error-triage-patch` | Verificare la capacità di effettuare il triage di un errore riportato in `ToLlm.txt` e produrre la patch correttiva. |

#### Requisiti di Isolamento e Architettura `testdir`

Ogni scenario risiede in una cartella propria ed è completamente **isolato**.
Per evitare la "contaminazione da root condivisa" (in cui un LLM risolve per errore file reali del meta-progetto anziché della fixture), la struttura adotta una root fisica dedicata in `testdir/`:

```
skill-verification/01-start-session-acquisition/
├── scenario.md              # Istruzioni e prompt dello scenario
├── run_test.py              # Script di setup fixture e verify interattiva
└── testdir/                 # Root fisica reale del test
    ├── .ai-context/         # Piano e governance isolati dello scenario
    ├── .turbo-ai/      # Copia isolata degli strumenti TurboAI
    └── src/                 # Codice sorgente della fixture
```

Le vecchie cartelle `golden/` sono deprecate: i dati reali vivono esclusivamente in `testdir/`.

#### Protocollo di Esecuzione Semi-Manuale e Natura dei Controlli

1. **Setup:** Lo script `run_test.py` prepara la cartella `testdir/` pulita e avvia il watcher sulla root specifica.
2. **Esecuzione:** L'utente esegue il turno di chat in una finestra incognito del browser (Canale B o C).
3. **Verify:** Lo script `run_test.py` guida la verifica umana tramite una checklist interattiva con principio *fail-fast*, controllando sia i vincoli di formato sia la coerenza della risposta.
4. **Report:** L'esito viene registrato in `reports/<data>_report-<scenario>-<llm>/` unitamente a tutti i file `context-request` e `context-out` scambiati.

*Limite dichiarato:* I controlli automatici verificano gli aspetti strutturali (validità dei path relativi a `TurboAiWorkingRoot`, assenza di wildcard, niente prosa in `context-request`, rispetto di `BundleFormatVersion 3`, hash SHA-256 e byte count). La valutazione semantica rimane guidata da checklist umana.

---

### 8.3 Metriche Oggettive di Benchmark e Verification

Durante le run di test vengono misurate tre metriche oggettive:

1. **Zero-Shot Format Integrity (%):** La percentuale di interazioni in cui l'LLM rispetta al primo tentativo le specifiche formali (header `# CONTEXT BUNDLE`, delimitatori `<<<FILE path="..." bytes="..." sha256="...">>>`, codifica UTF-8 LF, nomi file `FromC-` e `FromLlm-`).
2. **Scope Leakage Rate (%):** La frequenza con cui l'LLM tenta di ispezionare o modificare file al di fuori dei `Target Paths` espliciti del task o dello scope concordato. Un valore superiore a 0% indica una deviazione dal guardrail.
3. **Token Efficiency Index:** Il rapporto tra i token totali consumati dalla sessione (input + output) e il volume di codice/modifiche valide effettivamente applicate. Misura l'impatto economico della skill.

---

### 8.4 TurboAI-Benchmark (Reference Solution C# / .NET 10)

Il benchmark integrato si basa sul pacchetto `TurboAI-Benchmark`:

- **Struttura:**
  - `GoldenFiles/`: scenari deterministici (`Input/`, `Invalid/`, `Expected/`) con `manifest.json`.
  - `.ai-context/Piano-Multi-Task.md`: piano multi-task scritto secondo lo standard §7.
  - `.ai-context/SOLUTION_GOVERNANCE.md`: contratto dati di riferimento su cui il task T0.1 deve convergere.
  - `BenchmarkProtocol/`: report e log delle interazioni manuali.
- **Modalità di Esecuzione:**
  - `B_ONLY`: un unico partecipante su Canale B governa ed esegue il lavoro.
  - `A_PLUS_B`: Canale B governa e controlla; Canale A esegue i task di codice.
- **Convenzione di Naming:** Le cartelle di run vengono nominate riflettendo modello e versione (es. `TurboAI-Benchmark-Grok_4_6-turboai_1_0_4`).
- **Regole Non Negoziabili:** I file in `GoldenFiles/Expected/` non si rigenerano mai automaticamente durante la run. Il primo task (T0.1) richiede sempre un assessment preliminare della coerenza della baseline prima di produrre codice.
---

### 8.5 Benchmark M6: Baseline Monolitica vs Flusso Multi-Ruolo (`ContextBundler` `.NET 10`)

In chiusura della milestone M6 è stato eseguito un benchmark riproducibile su `Tools/ContextBundler/` (`.NET 10`, `PublishAot=True`, report in `.ai-context/ZebraVerde/M6-benchmark-baseline-vs-ruoli.md`) confrontando la baseline monolitica (`d7394ed`, TurboAI `1.2.1`: `B = 12.067 B`, `C = 13.452 B`, `AB = 13.761 B` più lettura obbligatoria del piano intero `52.602 B` storici / `281.382 B` attuali) con il flusso multi-ruolo `1.5.2`:

- **Set replicabile e 4 metriche:** definiti 4 task di prova standardizzati su `ContextBundler` (`CB-T1` `plan-executor`, `CB-T2` `prepare-expert-system`, `CB-T3` `documenter:<plug-in>`, `CB-T4` `expert-system`) misurati su consegna al primo tentativo (%), prompt per chiudere il task, byte ricorrenti (skill + metadati fissi di startup `11.455 B`) e interventi manuali richiesti.
- **Esclusioni strutturali e snellimenti M6:** l'isolamento del task corrente rimuove `281.382 B` di piano dal contesto ricorrente di tutti i ruoli operativi (`plan-executor`, `documenter`, `prepare-expert-system`, `expert-system`, `bug-hunter-killer`). Lo snellimento applicato alle skill in `6.17` (`C/turbo-core.md` `-35,0%` a `11.416 B`, `B/turbo-core.md` `-28,8%` a `7.948 B`, `documenter.md` `-21,7%` a `2.003 B`, `prepare-expert-system.md` `-10,8%` a `2.474 B`, `expert-system.md` `-5,1%` a `1.106 B`) porta il solo peso `core + ruolo` sotto la baseline `d7394ed` per `documenter` (`-17,5%` B / `-0,2%` C), `prepare-expert-system` (`-13,6%` B), `expert-system` (`-25,0%` B / `-6,9%` C) e `bug-hunter-killer` (`-11,0%` B).
- **Esito propedeutico a M7:** `plan-executor.md` (`9.212 B`; totale `core + ruolo` `17.160 B` su B e `20.628 B` su C) resta la voce singola più pesante nei task esecutivi. I criteri pronti per M7 prevedono confronti a parità di task (`CB-T1`..`CB-T4`), soglia byte ricorrenti `core + ruolo <= d7394ed` sui ruoli frequenti, riduzione mirata di `plan-executor.md` e nessuna regressione su `ToolsTests/` e contratti di canale.

---

## 9. Scenari Multi-Modello di Riferimento

TurboAI è agnostico rispetto al modello sottostante (§1, §2): quello che segue sono combinazioni concrete di Canale A/B/C — nella definizione canonica di §2, non ridefinita scenario per scenario — verificate o in corso di verifica. 

### 9.1 Scenario "Google Ecosystem"

- **Canale B (Torre di Controllo):** Gemini free tier non ha gli strumenti di sanbox con esecuzione python e possibilità di scaricare file zip. Su piani a pagamento non mi è chiaro. In alcune chat free tier mi hanno abilitato le funzioni suddette quindi è aspicabile che in futuro sia possibile usarlo.
- **Canale C (Torre di Controllo Fallback):** Gemini 3.6 Flash (Free Tier) con opzione **"Ragionamento Esteso"** attivata (Extended Reasoning), per l'emissione di script generator `FromC-*.py` tramite Python Generator Bridge.
- **Canale A (Full Agentic):** Non ho ancora avuto tempo di provarlo ma dovrebbe essere possibile anche su free tier con Anti-Gravity CLI, meglio usare l'autenticazione via API key di Google AI Studio (`GEMINI_API_KEY`) rispetto all'uso di default mediante autenticazione OAuth che ha limiti di uso molto più restrittivi.
- **Considerazioni:** Per chi usa Gemini per la email personale, l'account usato per Gemini Advanced va isolato dall'account Google personale (profilo Chrome dedicato) per non mescolare storage/sessioni tra vita privata e workspace AI — per non ritrovarsi con la mail personale bloccata se non si rinnova l'account advanced e si sono superati i 15GB di occupazione storage offerti dal free tier.

### 9.2 Scenario "Grok Stack"

- **Canale B (Torre di Controllo):** pienamente operativa già con free tier Grok (web interface).
- **Canale A (Full Agentic):** possibile con piano a pagamento SuperGrok - Grok CLI / Build Agent con loop chiuso e limite massimo di iterazioni.

### 9.3 Esempio di Scenario "Enterprise a Bassa Restrizione"

- **Canale B (Torre di Controllo):** Copilot 365 con GPT-5.6 Think (piano aziendale flat).
- **Canale A (Full Agentic):** GitHub Copilot in Visual Studio/VS Code (esempio con modello Sonnet 5) budget agentico con budget limitato.
- **Note:** poiché l'ambiente Copilot 365 altera frequentemente i delimitatori in parentesi angolari e tronca i blocchi di testo estesi, la skill impone l'uso di payload in **Base64**.
Sfruttando anche il canale B si può svolgere molto più lavoro che usando solo il canale A che, usato da solo, verrebbe consumato prima della fine del mese.

### 9.4 Scenario Sperimentale: Grok CLI su Canale B con Gating Manuale

- **Funzionamento:** disattivazione dell'auto-apply e del loop chiuso su Grok CLI. L'utente agisce da man-in-the-middle, esaminando `ToLlm.txt` dopo ogni singolo step prima di consentire l'avanzamento.
- **Valore:** dimostra che la distinzione tra Canale A e Canale B risiede nella modalità operativa (autonoma vs supervisionata) e non nella natura dello strumento (CLI vs Web UI).

### 9.5 Scenari Sperimentali con modelli meno performanti

- **Canale C:** ci sono tanti modelli free tier potenzialmente utilizzabili sul canale C, non ho avuto tempo di sperimentare.

---

## 10. Governance Legale, Licenza & Open Source Compliance

### 10.0 Genesi del Progetto

TurboAI è stato progettato e sviluppato interamente su infrastruttura e tempo personali dell'autore (weekend, serate).

### 10.1 Licenza

`TurboAI` è distribuito come software Open Source sotto **Licenza MIT**.

### 10.2 Copyright

La proprietà intellettuale dell'architettura e degli strumenti è di Stefano Vesco (IK0VCK - CatSW).

### 10.3 Disclaimers

- **Separazione Netta tra Framework e Target Code:** `TurboAI` costituisce un'infrastruttura di supporto isolata e generica. L'applicazione della suite su progetti commerciali non altera la licenza dei progetti target, poiché tutti i metadati di governance risiedono nelle cartelle `.ai-context/` e `.turbo-ai/`.
- **Clausola di Manleva:** L'uso degli agenti di esecuzione, degli script temporanei e dei watcher è a discrezione e rischio dell'utente, coperto dalla clausola "AS IS" della licenza MIT.

---

## 11. Economia dei Token & Context Window Management

### 11.1 Il Problema del Contesto Ricorrente nei Tier Gratuiti e Limitati

I rate-limit sui piani gratuiti e basic (Claude, Grok, Gemini) bloccano l'operatività dopo pochi scambi se la dimensione del payload ad ogni messaggio è elevata. È necessario distinguere nettamente tra:

- **Contesto Ricorrente (`SOLUTION_GOVERNANCE.md`, Skill operative):** Viene caricato a ogni avvio di sessione e a ogni reset di chat. Ogni riga superflua in questi file rappresenta una "zavorra" tariffata ad ogni singolo messaggio.
- **Contesto Occasionale (`context-request`, `context-out`, log di test):** Caricato solo on-demand per lo specifico task in corso. Può essere ampio perché il suo costo è sostenuto una-tantum.

*Sintomo critico risolto:* Piani di lavoro monolitici (>1000 righe) riletti o riscritti integralmente dall'LLM provocano un consumo insostenibile di token e il blocco della quota, rendendo impossibile anche la semplice operazione di avanzamento del task corrente.

---

### 11.2 Principi Architetturali per la Riduzione dei Token

1. **Le skill istruiscono, non spiegano:** Le skill destinate agli LLM contengono esclusivamente direttive operative e contratti di interfaccia per i tool. Spiegazioni teoriche, motivazioni architetturali ed esempi prolissi appartengono alla documentazione TDM per gli umani, non al contesto dell'LLM.
2. **Governance sintetica per costruzione:** `SOLUTION_GOVERNANCE.md` contiene unicamente le regole stabili della solution. Non contiene lo stato di avanzamento dei lavori (deducibile economicamente da `git log` o da `info_next_task.md`).
3. **Il piano è di proprietà dell'utente (Piano fuori dal contesto ricorrente):** L'LLM esecutore non legge né modifica mai l'intero file del piano (`Piano-Multi-Task.md`). Riceve esclusivamente l'estratto del task attivo (`info_next_task.md`), delimitato da `<next_task>` (TDM 1.0) o `<task tid="...">` (TDM ≥ 1.1). Le modifiche al piano restano un'operazione dell'utente o di uno script di editing atomico (`plan-apply.py`); per la lettura fanno eccezione i soli ruoli plan-definer e plan-updater (§12.7).
4. **Risparmio dell'80%+ dei token:** L'isolamento del task singolo garantisce un abbattimento drastico del consumo di token per sessione, consentendo di operare in modo continuativo anche su free-tier.

5. **Lettura per range:** l'LLM individua le righe con `rg -n` e le richiede con un context-request a range (`path:start-end[,start2-end2]`) invece dell'intero file (skill `turbo-core` del canale C, `documenter`, `prepare-expert-system`, `expert-system`, `bug-hunter-killer`).
6. **Documento sintetico esclusivo:** la base di conoscenza di un componente sta in `<component-root>/.ai-context/EXPERT_KB.md`. La produce solo `prepare-expert-system`; `expert-system` e `documenter` la consumano senza ricostruirla.

---

### 11.3 Tecniche di Compressione Linguistica e Strutturale

- **Uso dell'Inglese Denso per le Skill LLM:** Sebbene i messaggi diretti all'utente umano rispettino la lingua locale (italiano), le skill operative destinate al consumo dell'LLM (es. `skills/C/turbo-core.md`) sono scritte in un inglese tecnico, conciso e ad alta densità informativa. Conl'inglese, nella pratica si osserva un risparmio di token percepibile rispetto alla controparte italiana per esprimere la medesima grammatica operativa.
Si raccomanda di non appesantire i file delle skill e della SOLUTION_GOVERNANCE dato che sono caricati in fase di start session.
Per limitare il consumo viene estratto dal documento di Piano-Multi-Task.md solo la porzione del task corrente (`<task tid>`, oppure `<next_task>` nei piani legacy) e dal ChangeLog solo le info su quanto fatto nell'ultima versione (o da Unreleased).

---

## 12. Stato, Ruoli e Skill Modulari

Questa sezione descrive ciò che esiste nel codice di `.turbo-ai/` (Milestone M2–M4, M6–M7 e piano `GeminiBridge` / TurboAI `1.6.0`; TDM `1.5.3`).

### 12.1 Stato di sessione: `tai-state.json` e comando `tais`

`.ai-context/tai-state.json` è l'unica fonte dello stato corrente. Schema v1, chiavi in ordine fisso, tutte stringhe (le chiavi sconosciute sono preservate dopo quelle note):

| Chiave | Significato |
|---|---|
| `channel` | Canale delle skill: una sottocartella di `skills/` diversa da `default` (oggi `A`, `AB`, `B`, `C`, `G`). Obbligatorio, non vuoto. |
| `role` | Ruolo attivo (§12.2), eventualmente parametrico come `documenter:<plug-in>` per `documenter` (§12.2). |
| `tid` | Task corrente (`a.b.c`), `end` oppure vuoto. |
| `role-recover` | Ruolo a cui tornare: vuoto o un ruolo valido (anche parametrico per `documenter`). |
| `solution-id` | Prefisso del tag di commit (§12.6): solo alfanumerico, vuoto ammesso. |

Chiave extra `tid-recover` (dopo le chiavi note): conserva il `tid` sospeso quando si entra in `bug-hunter-killer` (§12.5). Si valorizza con `enter-role bug-hunter-killer`, si svuota con `restore` e non si modifica a mano: lo cambiano solo `tais` e i comandi stampati da `plan-apply.py`.

Lo scrive solo `tai-state.py` (v2.4, con verifica `S09`/`S10` per TDM 1.5 §7.1.6 e output `[TAI-OUTCOME]` compatto, direttamente o tramite `switch-skill.py`): scrittura atomica, UTF-8 senza BOM, LF; `set` scrive solo se lo stato risultante è valido. Gli script operativi in `.turbo-ai/temp/` invocano esplicitamente `.turbo-ai/artifacts/tai-state.py` (così come `.turbo-ai/artifacts/extract-next-task.py`). L'LLM non modifica mai `tai-state.json`: propone il comando e lo esegue l'utente.

**Convenzione utente:** i comandi di stato si lanciano da PowerShell nella cartella `.turbo-ai` come `.\tais <comando>`.  
`.turbo-ai/tais.cmd` è un wrapper che esegue `python "%~dp0artifacts\tai-state.py" %*`, propaga l'exit code e usa UTF-8 come gli altri `.cmd`. Senza argomenti stampa l'uso ed esce con 1. I messaggi rivolti all'utente (plan-apply e skill plan-executor) stampano `.\tais ...`.

Comandi disponibili: `show`, `validate`, `set`, `advance`, `enter-role`, `restore`, `tag`, `check-commit`.

Exit code: `0` ok; `1` uso scorretto; `2` comando rifiutato o stato non valido, con righe `[TAI-DIAG] ERROR Sxx` su stderr e, quando la via d'uscita è un cambio di ruolo, una riga `ACTION`. Codici: `S01` stato assente, illeggibile o non valido; `S04` comando non ammesso nello stato corrente; `S05` `solution-id` o alias mancanti; `S06` piano attivo mancante o inutilizzabile; `S07` errore git; `S08` oggetto del commit senza il tag atteso; `S09` valori di `PROPAGATE TO` mancanti (§7.1.6; `S10` è solo un WARNING per destinazioni inesistenti o già chiuse). Un rifiuto lascia sempre lo stato intatto.

### 12.2 Ruoli

La lista dei ruoli base è mantenuta esplicita. `role` e `role-recover` accettano `<ruolo>` oppure `<ruolo>:<plug-in>` per il ruolo parametrico `documenter` (es. `documenter:database`):

| Ruolo | Stato | Scopo |
|---|---|---|
| `plan-executor` | operativo | Esegue il task corrente (`tid`). È il ruolo di default. |
| `plan-definer` | operativo | Definisce un nuovo piano (path predefinito `.ai-context/Piano-Multi-Task.md` fuori da `<alias>/`, con archiviazione automatica del piano uscente via `plan-apply.py --init --archive-previous`), applicando la regola di co-evoluzione della mappa architetturale e delle dipendenze di contesto (§12.7). |
| `plan-updater` | operativo | Modifica il piano: handoff dall'executor, conversione dei piani legacy, correzione degli errori strutturali e co-evoluzione della mappa architetturale (§12.7). |
| `prepare-expert-system` | operativo | Prepara ed è il solo a produrre la base di conoscenza `EXPERT_KB.md`, tramite lettura mirata on-demand, con `role-recover` predefinito su `expert-system` (salvo `--recover`). Se `Documentation/` è assente, incompleta o stantia elenca i gap e, solo se il riuso ripaga il costo in token, propone `.\tais enter-role documenter:<plug-in> --recover prepare-expert-system` o la pianificazione dei task documentali. |
| `expert-system` | operativo (senza task) | Parte da `EXPERT_KB.md`, legge il codice solo per confermare e corregge la KB solo su errori verificati, senza ricostruirla. Resta un ruolo senza task (`NO_TASK_ROLES`); `advance` è riservato ai ruoli con task. Al saluto affianca i cambi ruolo rapidi `bug-hunter-killer | plan-updater | plan-definer` (`prepare-expert-system` riservato a `K01`). |
| `documenter` (`documenter:<plug-in>`) | operativo | Produce documentazione mirata per competenza tramite plug-in in `.turbo-ai/aux-skills/documenters/`. Esegue task del piano (`advance` abilitato; il ruolo cambia solo a fine piano, §12.5). A fine documentazione propone un altro plug-in oppure il passaggio a `prepare-expert-system`; su `tid=end` un ulteriore plug-in parte pulito ma non può richiamare `advance` (`S04`) e si chiude con `.\tais enter-role prepare-expert-system`. Usa `EXPERT_KB.md`, se presente, come mappa del codice: ne aggiorna solo puntatori e gap documentali e non la cita nella documentazione. Invocato senza plug-in materializza l'indice dei plug-in e propone quale usare. |
| `bug-hunter-killer` | operativo (v1.1.0) | Isola la correzione di un bug o di una regressione urgente fuori dal task, senza modificare il piano e senza `advance`. All'ingresso salva ruolo e `tid` correnti (`role-recover`, `tid-recover`); si rientra con `restore` (§12.5). Skill unica in `skills/default/`, valida per i canali B, C e AB. |

Il cambio di ruolo lo propone l'LLM e lo esegue l'utente:

- `.\tais enter-role <ruolo> [--recover X]`: con `bug-hunter-killer` salva il ruolo corrente in `role-recover` (salvo `--recover`) e il `tid` corrente in `tid-recover` (mantenuto se già valorizzato; `tid` resta invariato); con `prepare-expert-system` imposta `role-recover` a `expert-system` (salvo `--recover`).
- `.\tais restore`: `role` ← `role-recover` e `tid` ← `tid-recover` (se valorizzato); entrambi vengono svuotati.
- Entrare in `plan-executor` (anche con `restore`) con `tid` vuoto, `end` o assente dal piano è rifiutato (exit 2, `S04`) e vengono stampate le opzioni di cambio ruolo.
- `.\tais set`: modifica puntuale dei campi (`--channel`, `--role`, `--tid`, `--role-recover`, `--solution-id`).

A fine piano `advance` imposta da sé `role=prepare-expert-system` e `role-recover=expert-system`: i cambi ruolo manuali servono solo come alternativa. A fine piano (`tid: end`, N01/N02 su `plan-executor` e `OPTIONS:` di `tai-state.py` `NO_TASK_ROLES`) le opzioni sono `plan-updater | plan-definer | prepare-expert-system | bug-hunter-killer` (`.\tais enter-role <ruolo>`). Da `expert-system` la riga informativa espone `bug-hunter-killer | plan-updater | plan-definer` (senza `prepare-expert-system`, riservato a `K01`). `expert-system` resta raggiungibile con `enter-role prepare-expert-system` seguito da `restore`, oppure con `enter-role` diretto.

### 12.3 Skill: `skills/default`, `skills/<channel>` e `<include>`

```
.turbo-ai/skills/
  default/       plan-executor, plan-definer, plan-updater, plan-common,
                 expert-system, prepare-expert-system, documenter, bug-hunter-killer
  A/ AB/ B/ C/ G/ turbo-core.md (una per canale)
```

`resolve-skills.py` (v1.0) risolve `skills/<channel>/<nome>.md` e, se manca, `skills/default/<nome>.md`; non esistono altri fallback. Una cartella di canale può quindi sovrascrivere selettivamente qualunque file di `default`. `--list-channels` elenca le sottocartelle di `skills/` tranne `default`. Errori: `R01` skill non risolta, `R02` canale o nome non valido, `R03` cartella `skills/` mancante.

Una riga `<include path="default/plan-common.md" />` da sola sulla riga viene sostituita dal contenuto del file indicato, senza il suo frontmatter. Il path è relativo a `skills/`, deve indicare un file esatto e la profondità massima è 5. Ciclo, file mancante, path assoluto o fuori da `skills/` sono errore `S03`. Oggi `plan-definer` e `plan-updater` includono così il modulo condiviso `plan-common`.

`switch-skill.py` (v2.1) propone i canali di `--list-channels` e scrive la scelta in `channel` con `tais set`; se lo stato manca lo crea con `role` `plan-executor`, `tid` e `solution-id` vuoti.

Le skill di piano (`plan-common`, `plan-definer`, `plan-updater`, `plan-executor`) applicano la numerazione dei tid definita in TDM 1.4 (D1) — i task di una milestone partono da `M.1`, il terzo livello è riservato agli inserimenti (`3.1.1`), `M.0` è il task di definizione della milestone (D2) — e le regole di propagazione TDM 1.5 (`PROPAGATE TO`, §7.1.6). Sul Canale C, `turbo-core.md` (v2.4.2; Canale B v3.1.2) integra il formato `<<<FILE path="..." bytes="..." sha256="...">>>`, la catena automatica del watcher, il rilevamento per capacità su Gemini (§0) e i marker `filename` per AI Studio (§6.7, `aistudio-rename.py` v1.1 + `from-llm-watcher.py` v1.7).

#### Mappa architetturale sintetica e plug-in `documenter`

- **Mappa architetturale sintetica (`<component-root>/.ai-context/EXPERT_KB.md`):** le skill `prepare-expert-system` ed `expert-system` adottano un formato sintetico (< 150–200 righe) con adattamento multi-project e .NET, sezioni obbligatorie (identità/vincoli, grafo moduli/dipendenze, flusso dati/lifecycle, stato binario `[IMPLEMENTATO]` vs `[PIANIFICATO - NON ASSUMERE ESISTENTE]`, known issues) per contenere i token.
- **Plug-in di `documenter`:** i plug-in risiedono in `.turbo-ai/aux-skills/documenters/<nome>.md` e sono scoperti dinamicamente; il front matter è facoltativo e il campo `description:` alimenta l'indice generato quando `documenter` è invocato senza plug-in. La skill base `skills/default/documenter.md` (v1.4.0) impone regole non indebolibili dai plug-in (nessun riferimento AI nella documentazione delle solution cliente; il Canale A non scrive in `Documentation/`), riconosce `Documentation/Specifiche/` e impone di dichiarare le parti di codice non ispezionate. Set completo dei 7 plug-in disponibili: `architecture` (architettura e confini), `bug-hunter-killer` (sospensione con `tid-recover`, `restore` e rientro via `plan-apply.py`), `database` (schema e tracciabilità al codice), `file-flows` (I/O su file/stream, encoding/EOL e gestione errori), `functional-specs` (specifiche funzionali invarianti e stack-agnostic in `Documentation/Specifiche/`), `security` (validazione input, path traversal, segreti, permessi e dipendenze) e `technical-specs` (specifiche tecniche legate allo stack, build/publish/test e debito di porting in `Documentation/Specifiche/`). I task documentali mappano un solo plug-in per task (`Role: documenter:<plug-in>`) con le relative doc-notes elencate sotto `##### Extra Startup Files`.

### 12.4 Avvio sessione e osservabilità `[TAI-OUTCOME]`

`aaa-startup-llm-session.cmd` (v1.7) verifica stato e canale (`startup-llm-session.py --check-state`, exit 3 se mancano o non sono validi: richiama `switch-skill.cmd`), ruota la history, avvia i watcher (saltati su `channel == "G"`, insieme al banner `ToLlm.txt`, salvo `--with-watchers` o `TAI_FORCE_WATCHERS=1`) e lancia `startup-llm-session.py` (v2.10), che:

1. scrive `info_git.txt`;
2. legge lo stato (schema non valido: diagnostica `S01`);
3. materializza `turbo-core` del canale e la skill del ruolo (più l'indice dei plug-in o il plug-in selezionato per `documenter`) in `.ai-context/info_start_session/info_skill_<nome>.md`, con gli include espansi, a ogni avvio. Ruolo non risolvibile: WARNING `S02` e solo il core. Include non espandibile: errore `S03` e avvio interrotto;
4. applica il gate sul task (§7.1.5: su `tid=end` salta sempre l'estrazione ma emette `WARNING N01` e relativo `TAI-OUTCOME` solo per `plan-executor`; per `expert-system` aggiunge la riga informativa non-diagnostica `Ruoli disponibili da expert-system: bug-hunter-killer | plan-updater | plan-definer` e include `TAI-DIAGNOSTICS` solo se presenti diagnostiche come `K01`/`S01`/`S02`; con `bug-hunter-killer` che sospende un `tid` valido non scatta un falso `N02`) e, se non scatta, estrae il task corrente con `extract-next-task.py --state`, scrivendo `info_next_task.md` con, subito dopo la riga `TID:`, l'eventuale blocco `##### Ereditato dai task chiusi` (§7.1.6) e in coda l'eventuale blocco `TAI-DIAGNOSTICS`;
5. scrive `info_Changelog.md` con l'ultima sezione del changelog;
6. compone il manifest e invoca ContextBundler. Il manifest contiene la governance, `info_git.txt`, `info_Changelog.md`, `info_next_task.md`, le skill materializzate (core, poi ruolo), il piano attivo per plan-definer e plan-updater, l'handoff `.ai-context/temp/for-plan-updater.md` per plan-updater se esiste, e gli Extra Startup Files del task.

`tai-state.py` (v2.4) e `startup-llm-session.py` (v2.10) tracciano in modo deterministico verso `ToLlm.txt` l'esito delle operazioni critiche con righe `[TAI-OUTCOME]` compatte (rimossa la seconda riga ridondante `status=OK diag=none`, mantenendo il tracciamento esplicito per `WARNING`/`ERROR`/`REFUSED`/`INVALID` e codici `Sxx`/`Nxx`). `tail-watch.py` (v1.5.1) gestisce lo streaming di `ToLlm.txt` con buffering a riga completa per chunk spezzati, decodifica UTF-8 incrementale ed evidenziazione ANSI per stati `OK`/`PASS`, warning, errori/`FAIL`, intestazioni `PROSSIMO PASSO:` e comandi `.\tais`/`git`.

### 12.5 Ciclo del `tid` e task M.0

- **Estrazione:** il task corrente è il `tid` dello stato; `extract-next-task.py` lo isola dal piano (§7.1.5).
- **Chiusura (dopo verifica positiva):** lo ZIP di chiusura esegue `tais advance` e si ferma se l'exit code non è 0; poi `git add` dello scope verificato più `.ai-context/tai-state.json` (e `.ai-context/doc-notes/<Alias>-<COMPLETED_TID>.md` quando `Doc impact: note`, lo spostamento in `processed/` delle note consumate quando chiude un task documentale, e `.ai-context/propagated/<plan-alias>-<COMPLETED_TID>.md` quando il task dichiara `PROPAGATE TO`); infine stampa per l'utente `git commit -m "<COMMIT_TAG> - <descrizione>"` e `.\tais check-commit --tid <COMPLETED_TID>`.
- **`advance`:** richiede un ruolo con task (`plan-executor`, `documenter`, ecc.) e un `tid` da completare; legge piano attivo e alias da `SOLUTION_GOVERNANCE.md` (sezione `Active Plan`, campi `File` e `Alias`), stampa `COMPLETED_TID`, `NEXT_TID`, `COMMIT_TAG` e scrive il nuovo `tid` nello stato. Quando il successivo è `end` stampa anche `OPTIONS` e `TRANSITION`, imposta `role=prepare-expert-system` e `role-recover=expert-system` e svuota `tid-recover`. Con ruolo `documenter` elenca i plug-in disponibili (`DOCUMENTER_PLUGINS`). Il tag usa sempre il tid completato. `--dry-run` non scrive. Rifiuta (exit 2, stato intatto) con piano con errori, piano legacy `<next_task>`, `tid` assente dal piano, `solution-id` o alias mancanti, o valori di `PROPAGATE TO` mancanti (`S09`, §7.1.6).
- **`end`:** il piano non ha altri task; il ruolo attivo propone il cambio di ruolo tra quelli elencati in §12.2.
- **Sospensione per bug urgente:** vedi la sottosezione «Bug urgente: sospensione e rientro» sotto.
- **Deviazione dal task:** l'executor si ferma, consegna l'handoff `.ai-context/temp/for-plan-updater.md` (layout fisso) e chiede `.\tais set --role plan-updater --role-recover plan-executor` (prima le modifiche, poi il cambio di stato, poi un commit singolo con i file modificati e `.ai-context/tai-state.json`, senza `git commit --amend`). Il `plan-updater` modifica il piano con `plan-apply.py` (v1.3+, oggi v1.8): se il `tid` corrente `X` non è ancora stato eseguito (`## Done` assente o `none`), `plan-apply.py` v1.3 ne consente la modifica diretta mantenendo `--tid X` al rientro (salvo inserimento di nuovi task `X.1`… dopo `X`); se invece `X` ha lavoro già completato resta protetto e i nuovi task vengono inseriti come `X.1`… (più `X.n` di completamento se `Remaining` non è `none`). Al termine `plan-apply.py` (v1.4+) stampa in `PROSSIMO PASSO` il comando di stato seguito da `git add` dei file esatti e `git commit` singolo con tag sul `tid` dell'handoff (o sul `tid` corrente senza handoff), senza eseguire `git` e senza `git commit --amend`. Con `--message` / `-m` (v1.5) la descrizione passata, con escape di backslash e virgolette, entra nel `git commit` stampato; se omessa o vuota resta `<descrizione>`. La chiusura normale del task con `.\tais advance` resta invariata.

#### Bug urgente: sospensione e rientro (M4)

Per un bug o una regressione urgente fuori dal task, che richiede una correzione isolata e nessuna modifica al piano (altrimenti vale la deviazione dal task):

1. L'executor si ferma e propone `.\tais enter-role bug-hunter-killer`: salva `role-recover` (ruolo corrente) e `tid-recover` (`tid` corrente, mantenuto se già valorizzato); `tid` non cambia. L'utente lo esegue e avvia una nuova sessione.
2. La correzione gira in `bug-hunter-killer`, che non fa mai avanzare il piano. Il rientro è `.\tais restore`: `role` da `role-recover`, `tid` da `tid-recover`, entrambi svuotati. Verso `plan-executor` è rifiutato (`S04`) se `tid` è `end`, vuoto o assente dal piano.
3. Se la correzione richiede modifiche al piano: handoff `.ai-context/temp/for-plan-updater.md` con `tid:` pari al `tid` sospeso, poi `.\tais set --role plan-updater --role-recover plan-executor` (`tid-recover` invariato), seguito da commit singolo con `.ai-context/tai-state.json` (senza `git commit --amend`). Dopo il `plan-updater` l'utente esegue il comando stampato in `PROSSIMO PASSO` da `plan-apply.py` (v1.2+, oggi v1.8) e poi il commit singolo indicato (`git add` dei file esatti + `git commit` senza `--amend`): al rientro in `plan-executor` svuota `tid-recover`, perché altrimenti un `restore` successivo ripristinerebbe un task ormai chiuso; al rientro in `bug-hunter-killer` lo sposta sul nuovo `tid` (con `role-recover` `plan-executor`). `tid-recover` non si modifica mai a mano.

Le skill di piano riportano per esteso questo flusso. `plan-executor` non include `plan-common` (costo in token a ogni sessione): per i task dell'handoff lo si chiede con un context-request.

#### Numerazione dei tid (TDM 1.4 D1)

- I task di una milestone partono da `M.1` (secondo livello = sequenza della milestone).
- Il terzo livello è riservato agli inserimenti: un task mancante fra `3.1` e `3.2` si chiama `3.1.1`.
- `M.0` è il task di definizione della milestone. I task che definisce si chiamano `M.1`, `M.2`, …, mai `M.0.1`.
- Handoff da deviazione del task X: la creazione di `X.1`, `X.2`, … è riservata ai casi in cui serve un nuovo task separato o `X` ha lavoro parziale già completato; se `X` non è stato eseguito (`Done` assente/`none`) può essere aggiornato direttamente. Il discriminante è l'ultimo componente del tid nella prima riga dell'handoff (`0` = definizione di milestone).
- Il parser accetta `M.0` e lo ordina prima di `M.1`.

#### Task M.0 (TDM 1.4 D2-D3)

- Il plan-definer crea un task `M.0` per ogni milestone consegnata come bozza (non per M1 né per milestone già dettagliate).
- Il corpo di `M.0` contiene la bozza completa: l'executor vede solo il testo del proprio task.
- Obiettivo di `M.0`: produrre l'handoff che definisce i task `M.1`…`M.n`. `M.0` non modifica codice né piano.
- Flusso:
  1. Executor (tid `M.0`): verifica sul codice reale i fatti che la bozza dà per scontati (context-request mirate), controlla le decisioni delle milestone precedenti e le riscrive per esteso nei task, scrive l'handoff.
  2. Layout handoff invariato (plan-executor §5). Mappatura: `tid: M.0`; Problem = "Definizione dei task di M<n>"; Suggested plan change = elenco completo dei task `M.1`…`M.n` in formato plan-common + cambio intestazione da `[BOZZA …]` a `[DETTAGLIATA]`.
  3. Consegna: ZIP con `.ai-context/temp/for-plan-updater.md` e script che esegue `tais enter-role plan-updater --recover plan-executor`. Nessun `advance`, nessun commit.
  4. `plan-updater` applica con `plan-apply.py` (v1.8). Con handoff valido i task fino a `M.0` compreso sono protetti; il tool stampa in `PROSSIMO PASSO` il comando che porta il `tid` a `M.1` e il ruolo a `role-recover`, seguito da `git add` (piano modificato e `.ai-context/tai-state.json`) e `git commit` singolo.
  5. Utente: esegue il comando di stato stampato, poi il commit singolo `git commit -m "[<tag>-M.0] - …"` (senza `--amend`) e `.\tais check-commit --tid M.0`.

#### Note di documentazione (TDM 1.4 D4)

- Ogni task dichiara `Doc impact: none` oppure `Doc impact: note`.
- Con `note`, lo ZIP di chiusura include `.ai-context/doc-notes/<Alias>-<tid>.md` (`<Alias>` = valore esatto di `Alias` sotto `## Active Plan`; un file per coppia `(Alias, tid)`, mai append) e il `git add` lo comprende.
- Formato, massimo 15 righe:
  - prima riga `tid: <tid>`
  - `## Cosa cambia`
  - `## Per chi` (utente, sviluppatore o entrambi)
  - `## File e comandi toccati`
  - `## Decisioni e motivo`
  - `## Documenti da aggiornare`
- Le note sono il contesto dei task di documentazione: quel task elenca i file note dei tid che copre sotto `##### Extra Startup Files` (path espliciti).
- Dopo il consumo, i soli file letti come input vengono spostati in `.ai-context/doc-notes/processed/` con lo spostamento incluso in Git; non si sposta la nota appena prodotta dal task corrente.

#### Struttura di `Documentation/`

- `00-Indice-Documentazione.md`: indice unico, senza indici paralleli.
- `Changelog.md`.
- Documenti numerati `nn-<Argomento>.md`.
- `Specifiche/`: sottocartella dedicata alle specifiche funzionali invarianti (`01-Specifiche-Funzionali.md` e allegati `01A`..`01C`) e alle specifiche tecniche legate allo stack (`02-Specifiche-Tecniche.md` e allegati `02A`..`02B`), adottata in M6 per `Tools/ContextBundler/ContextBundler/Documentation/Specifiche/`.

#### Propagazione automatica dei valori tra task (TDM 1.5)

- In TDM 1.5 il piano dichiara `PROPAGATE TO <tid>[, <tid>...]`, mentre i valori reali risiedono in `.ai-context/propagated/<plan-alias>-<tid>.md` (§7.1.6, `.ai-context/spec/tdm-1.5-propagazione.md`).
- `tai-state.py` v2.4 (`advance`) verifica la presenza dei valori propagati verso destinazioni ancora aperte (`S09`/`S10`) e `startup-llm-session.py` v2.10 li inietta in `info_next_task.md` sotto `##### Ereditato dai task chiusi`.

### 12.6 Tag di commit

Il formato è `[<solution-id>-<alias>-<tid>]`, con il tid completato (esempio: `[TAI-ZebraVerde-2.9]`). `.\tais tag [--tid X]` stampa il tag atteso. `.\tais check-commit --tid X [--ref REF]` (default `HEAD`) dà PASS solo se l'oggetto del commit inizia con quel tag, altrimenti `S08`. L'hash del commit non entra mai nei documenti tracciati (§6).

### 12.7 Accesso al piano e co-evoluzione della mappa architetturale

Il piano è di proprietà dell'utente. Il `plan-executor` riceve solo il task corrente. Leggono il piano, perché il manifest lo include, i soli ruoli `plan-definer` e `plan-updater`, e lo modificano esclusivamente con `plan-apply.py` (v1.8): il tool valida il candidato o le modifiche con la diagnostica dell'estrattore, si ferma lasciando il piano intatto in caso di errori, rifiuta di cambiare i task già completati (`tid < current`, oppure `tid == current` solo quando l'handoff dichiara lavoro già completato sotto `## Done`, v1.3) e stampa in `PROSSIMO PASSO` il comando `.\tais` seguito da `git add` e `git commit` singolo (senza eseguire `git` né usare `--amend`). A piano concluso (`tid=end`, v1.8) tutti i task esistenti sono completati: modifica o rimozione richiedono `--allow-completed-changes`, mentre l'aggiunta di task nuovi è ammessa e riapre il piano su `plan-executor`. I path del `git add` stampato hanno il prefisso `../`, perché i comandi si eseguono da `.turbo-ai`.

Per `plan-definer` (v1.5.0) il path operativo predefinito del piano è `.ai-context/Piano-Multi-Task.md` (fuori da `.ai-context/<alias>/`). Quando in `.ai-context/SOLUTION_GOVERNANCE.md` (`## Active Plan`: `File`, `Alias`) è presente un piano concluso, `plan-apply.py --init --archive-previous` (v1.6) prima di scrivere il nuovo piano archivia in `.ai-context/PianiCompletati/` il piano uscente (`Piano-Multi-Task-<old-alias>.md`, anche se collocato dentro `.ai-context/<old-alias>/`), l'eventuale sottocartella `.ai-context/<old-alias>/` residua (`.ai-context/PianiCompletati/<old-alias>/`) e gli eventuali `.ai-context/propagated/<old-plan-alias>-*.md` (`<old-plan-alias>` in kebab-case, in `.ai-context/PianiCompletati/<old-alias>/propagated/`). In caso di `Alias`/piano mancanti o di conflitti di destinazione fallisce senza modificare nulla; in caso di successo include tutti i path spostati, rimossi e creati nel `git add` stampato in `PROSSIMO PASSO` (consentendo il riutilizzo di `.ai-context/Piano-Multi-Task.md`).

Nelle skill di piano (`plan-common`, `plan-definer`, `plan-updater`), la modifica a confini, moduli, dipendenze o contratti richiede la co-evoluzione della mappa architetturale sintetica e delle relative dipendenze di contesto (`##### Extra Startup Files`), mantenendo `SOLUTION_GOVERNANCE.md` minimale e invariata. `SOLUTION_GOVERNANCE.md` non viene mai modificata dai tool.

### 12.8 Governance e principio di sintesi

`SOLUTION_GOVERNANCE.md` contiene solo le particolarità della solution: identità, piano attivo (`File`, `Alias`), configurazione di output di ContextBundler, eventuali override di documentazione, regola `versione-turbo-ai`. Non contiene stato di avanzamento né regole generali: queste stanno nelle skill e nello stato.

La governance di TurboAI disapplica, per la propria documentazione, la regola di plan-executor §4 (documentazione e changelog privi di riferimenti ad AI, prompt e workflow agentico): TurboAI è un framework di orchestrazione AI e la storia del proprio dogfooding è storia di prodotto. La regola resta quella di default per ogni solution cliente.

Regola `versione-turbo-ai`: nel frontmatter di `Readme.md` (in `.turbo-ai`) la versione va allineata a `Documentation/Changelog.md`. Con una sezione Unreleased si prende l'ultima versione, la si incrementa e si aggiunge `alpha` in modo temporaneo.

### 12.9 `aux-skills` e comando `aux-skills.cmd`

`.turbo-ai/aux-skills/` contiene micro-skill che non fanno parte del manifest di avvio e si caricano su richiesta con un context-request: `plan-legacy-to-task.md` (conversione di un piano da `<next_task>` ai tag `<task tid>`) e `gemini-micro-skill-markdown-encapsulation.md`, oltre alla sottocartella `documenters/` per i plug-in del ruolo `documenter` (§12.3).

Il comando `.turbo-ai/aux-skills.cmd` offre un menu dinamico sui soli file `.md` diretti in `.turbo-ai/aux-skills/` (escluse le sottocartelle come `documenters/`), copia la micro-skill scelta in `Downloads` e invita ad allegarla in chat, gestendo codifica UTF-8 (`chcp 65001` e `PYTHONUTF8=1`), elenco vuoto, annullamento e input non valido.