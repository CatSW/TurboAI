---
title: Readme - Manuale Utente & Architettura TurboAI
copyright: "© 2026 Stefano Vesco (IK0VCK) - CatSW. All rights reserved."
author: IK0VCK
version: 1.9
versione-turbo-ai: 1.6.0
updated: 2026-12-31
license: MIT
---

# Turbo-AI tools by IK0VCK @ CatSW

## Scopo

Guida rapida e operativa per l'utente all'uso degli strumenti di automazione e governance presenti nella directory `.turbo-ai`.

## 0. Prerequisiti

- **Python v3.x** (obbligatorio - versione non mandatoria, Consigliata v3.10 o superiore): verificare da prompt dei comandi con `python --version`.
- **Git v2.x** (obbligatorio non mandatoria, Consigliata v2.30+ o superiore): verificare con `git --version`.
- **PowerShell 7.x** (obbligatorio - versione non mandatoria).
- **ripgrep (`rg`) v15.1.0** (o superiore - consigliato): utilizzato dall'LLM per ricerche veloci nel codice.

*Lettura metodologica consigliata:* [TurboAI Documento TDM](./docs/TurboAI.md)

---

## Avvio di TurboAI

Per avviare una sessione TurboAI, eseguire `aaa-startup-llm-session.cmd` dalla cartella `.turbo-ai`.

Lo script apre automaticamente due finestre di supporto:

- **`from-llm-watcher.cmd`** — monitora la cartella Downloads in attesa di uno zip `FromLlm-*` (o di uno script `FromC-*` per il Canale C); quando lo trova, lo elabora automaticamente generando il context-out corrispondente.
- **`tail-watch.cmd`** — mostra in tempo reale il log/output corrente (`tail-watch.py` v1.5.1 con buffering a riga UTF-8 ed evidenziazione ANSI di stati `OK`/`PASS`, warning, errori, `PROSSIMO PASSO:` e comandi `.\tais`/`git`), con output compatto `[TAI-OUTCOME]` in `ToLlm.txt`.

Entrambe le finestre restano aperte per tutta la sessione di lavoro.

Sul **canale `G`** (Gateway API), `aaa-startup-llm-session.cmd` (`v1.7`) non avvia automaticamente `from-llm-watcher`, `tail-watch` né scrive il banner su `Downloads\ToLlm.txt` (evita race condition su `Downloads`). Riattivabili con `--with-watchers` o `TAI_FORCE_WATCHERS=1`.

All'avvio lo script rigenera `.ai-context/info_start_session/` (stato git, ultima sezione del changelog, `info_next_task.md` incluso eventuale blocco `##### Ereditato dai task chiusi`) e il bundle di avvio. Le skill del canale e del ruolo indicati in `tai-state.json` (`turbo-core` più la skill del ruolo) vengono materializzate da `skills/` in `info_start_session/info_skill_*.md`, con le direttive `<include path="..." />` espanse. Se l'estrazione del task segnala anomalie o la fase transitoria `<next_task>`, le righe `[TAI-DIAG]` compaiono in `ToLlm.txt` e in coda a `info_next_task.md`, nel blocco `TAI-DIAGNOSTICS`.

Al primo avvio:
- se `.ai-context/tai-state.json` manca o il `channel` non è valido, viene richiesta la selezione della skill tramite `switch-skill.cmd`;
- le finestre di `tail-watch` e `from-llm-watcher` chiedono di essere posizionate/ridimensionate manualmente (premere INVIO a operazione conclusa); la posizione viene salvata in `tail-watch.json`/`from-llm-watcher.json` e riutilizzata ai lanci successivi. Se si vuole cambiare posizione, cancellare il corrispettivo file json ed al prossimo avvio verrà richiesta la posizione.


## 1. Inventario del repository e Discovery (`ls.txt` / `rg`)

L'inventario dei file serve unicamente quando la struttura del progetto non è nota all'LLM. Trattandosi di un approccio guidato dall'operatore (Man-In-The-Middle), hai pieno controllo sulla quantità di contesto fornita:

- **Esecuzione standard (`list-files.cmd`):** Apre un menu pre-filtrato e focalizzato sulle solution .NET/C#, escludendo automaticamente le cartelle di build (`bin`, `obj`) o dipendenze estere.
- **Gestione progetti estesi/legacy:** Se la solution contiene troppi file, puoi inviare all'LLM un subset ridotto del file `ls.txt` o rifiutare il dump completo, indicandogli di proseguire tramite ricerche mirate con `rg`.
- **Ricerche puntuali:** Se l'LLM richiede `list-files.cmd` ma sai già dove risiede il codice, puoi ignorare la richiesta e fornirgli direttamente i path dei file o l'output di un comando `rg`.

## 2. Esecuzione ricerche rapide con rg

Quando l'LLM richiede di cercare pattern o testi nel repository, fornisce un comando che invia l'output direttamente negli Appunti:

```PowerShell
rg <opzioni> <pattern> .. | Set-Clipboard
```

Eseguire il comando nella sessione PowerShell in .turbo-ai e incollare il contenuto degli Appunti nella chat LLM.

## 3. Gestione automazione ContextBundler

Quando l'LLM necessita di raccogliere il contesto di più file sorgente, genera un file scaricabile denominato:

context-request-<descrizione>.md

### Flusso operativo:

Download: Scaricare il file context-request-*.md fornito dall'LLM.

Elaborazione automatica: Il daemon watcher (from-llm-watcher) rileva il file nella cartella Downloads e avvia l'orchestratore (process-from-llm), che invoca `ContextBundler.exe` (v1.7 su `.NET 11` Native AOT: rifiuta path radicati/esterni, segnala `# ExcludedEntries` e `# SecretWarnings` senza esporre segreti, exit code 2 con entry escluse).

Output generato: Viene creato automaticamente il file context-out-<descrizione>.md dentro la cartella .turbo-ai.

Invio all'LLM: Trascinare e allegare in chat il file context-out-<descrizione>.md.

## 4. Raccolta output PowerShell multi-comando

Quando occorre eseguire test o verifiche complesse, l'LLM fornisce un blocco PowerShell che raccoglie gli esiti nel file %USERPROFILE%\Downloads\ToLlm.txt.

### Flusso operativo:

Incollare il blocco nella sessione PowerShell aperta in .turbo-ai.

Il blocco esegue i comandi e termina con il messaggio: Premi Invio o ESC 😄.

Trascinare il file ToLlm.txt dalla cartella Download alla chat LLM.

## 5. Ricezione ed applicazione artefatti (Canale A / B - Download Nativo)

Sui canali ad alta capacità (es. Claude, Grok o Gemini Advanced) l'LLM consegna le modifiche direttamente tramite file scaricabili con prefisso FromLlm-:

ZIP patch multi-file: FromLlm-<descrizione>.zip

Script singoli di verifica: FromLlm-<descrizione>.py (o .ps1)

### Flusso operativo:

Download: Scaricare il file FromLlm-*.

Applicazione automatica: from-llm-watcher rileva l'artefatto e invoca process-from-llm, che estrae lo ZIP nella root del repository o esegue lo script di verifica in .turbo-ai/temp/.

Log di esito: Gli esiti dell'esecuzione vengono scritti in ToLlm.txt.

Conferma: Allegare ToLlm.txt in chat quando richiesto.

## 6. Ricezione ed applicazione artefatti (Canale C - Python Generator Bridge)

Sui canali Web LLM con restrizioni sui download binari/ZIP (es. Gemini Free Tier, Google AI Studio e interfacce web standard):

- **Emissione dello Script Generatore:** L'LLM emette un blocco di codice Python autosufficiente contenente il payload del bundle (`BundleFormatVersion 3`) ed eventuali script operativi in `.turbo-ai/temp/`.
- **Salvataggio in Downloads:** Salvare il codice nella cartella `%USERPROFILE%\Downloads\` come `FromC-<descrizione>.py` (il prefisso `FromC-` attiva la catena automatica del watcher). Su **Google AI Studio**, salvare il file scaricato (`ai_studio_code[ (n)].py|txt|md` o `Generated File *.x-python` per script Python) in `Downloads` senza rinominarlo: `aistudio-rename.py` (v1.1, integrato in `from-llm-watcher.py` v1.7) lo rinomina automaticamente dal marker `filename` / `# Generated by Channel C - description:` (whitelist `FromC-*.py` e `context-request-*.md`).
- **Catena automatica end-to-end del Watcher (`from-llm-watcher`):** Rilevato `FromC-<descrizione>.py`, il watcher esegue lo script (che crea `.turbo-ai/context-out-<descrizione>.md`), impacchetta `.turbo-ai/output/FromLlm-<descrizione>.zip`, attiva `process-from-llm` / `unbundler` per applicare i file nella root del repository ed eseguire l'eventuale script temporaneo in `.turbo-ai/temp/`, scrivendo l'esito finale in `%USERPROFILE%\Downloads\ToLlm.txt`.
- **Fallback manuale (solo se il watcher non è attivo):** Eseguire manualmente `FromC-<descrizione>.py`, poi dalla cartella `.turbo-ai` lanciare:

```DOS
genera-zip.cmd
```
Lo script produce `.turbo-ai\output\FromLlm-<descrizione>.zip`; spostare quindi lo ZIP in `Downloads` (o farlo elaborare manualmente da `process-from-llm`).

## 6.1 Canale G (Gateway API & Bridge MitM), Canale A e Canale AB

- **Canale `G` (`gateway-bridge.cmd`):** bridge locale sincrono con FSM MitM esplicita, plugin provider (`gemini` / `mock`), configurazione non segreta in `.turbo-ai/gateway-config.json` (`api_key_env`, `script_timeout_s` opzionale default `600`, `free_tier_privacy_ack: false` di default) e API key letta solo da variabile ambiente. Ogni consegna ZIP/V3 (senza `bytes=`/`sha256=` lato modello) richiede `[A]pprova`; le `context-request` sensibili (denylist, `.git/`, `git check-ignore` fail-closed, `# SecretWarnings`) passano dal gate `SENSITIVE_CONTEXT_GATE` (`--non-interactive`: uscita pulita `exit 0`). I sottoprocessi escludono `api_key_env`, usano `stdin=DEVNULL` e timeout (`exit 124`, terminazione albero processi). Su `Ctrl+C`: `exit 0` durante `provider.send`/verifica sensibile/CLI, `exit 1` (con avviso di possibile modifica parziale) durante `ContextBundler`/script; lo staging conserva `ToLlm.txt` redatto, file preesistenti e lo ZIP non applicato in `--non-interactive`. Con `provider == "gemini"` viene emesso l'avviso privacy free tier (`GEMINI_PRIVACY_WARNING`, richiesto `free_tier_privacy_ack: true` per inviare).
- **Canale `A` (`skills/A/turbo-core.md` `1.1.0`):** agente autonomo che esegue il ciclo dei task TurboAI con report finale in `Downloads\ToLlm.txt` e gate `BANZAI`; transizioni `tais`, `git add` e `git commit` restano riservati all'utente.
- **Canale `AB` (`skills/AB/turbo-core.md` `4.0.0`):** routing `A` / `B` / `AUTO`, prompt delegato costruito su `B`, handoff `Downloads\ToLlm.txt`, revisione e chiusura riservate a `B`.

## 7. Utility Script in .turbo-ai

Layout delle Utility

```DOS
.turbo-ai/
  ├── unbundler.cmd          # Wrapper Windows per unbundler.py (estrazione debug)
  ├── genera-zip.cmd         # Converte context-out-*.md in FromLlm-*.zip
  ├── purga-output.cmd       # Svuota la cartella output/ dagli ZIP generati
  ├── gateway-bridge.cmd     # Wrapper UTF-8 per gateway-bridge.py (canale G, FSM MitM)
  ├── gateway-config.json    # Config non segreta del canale G (mai segreti; free_tier_privacy_ack: false)
  ├── tais.cmd               # Wrapper per tai-state.py (comandi di stato: show, advance, enter-role, …)
  ├── aux-skills.cmd         # Menu interattivo per copiare una micro-skill da aux-skills/ in Downloads
  ├── aux-skills/            # Micro-skill ausiliarie e plug-in documenter (documenters/: architecture, bug-hunter-killer, database, file-flows, functional-specs, security, technical-specs)
  ├── skills/                # Skill per canale e ruolo (default/ + override per canale), materializzate all'avvio in .ai-context/info_start_session/
  ├── artifacts/
  │   ├── unbundler.py       # Motore di decompressione bundle (Format v3 e legacy)
  │   ├── genera_zip.py      # Motore di compressione bundle in ZIP
  │   ├── gateway-bridge.py  # Runner/Bridge MitM del canale G (v1.4)
  │   ├── providers/         # Plugin provider del canale G (gemini.py, mock.py)
  │   └── get-win-pos.ps1    # salva la posizione e dimensione delle finestre dei watcher al primo avvio in file json
  ├── output/                # Cartella di destinazione degli ZIP prodotti da genera-zip.cmd
  ├── temp/                  # Cartella di esecuzione script temporanea
  ├── history/               # Cartella salvataggio file processati
  ├── docs                   # Cartella Documentazione con Documento TurboAI.md (TDM -> TurboAI Development Method) 
  └── context-out-<desc>.md  # File di bundle da processare
```

Guida rapida all'uso di genera-zip.cmd:

1. Copiare o generare un file context-out-<descrizione>.md (in chiaro BundleFormatVersion 3 o Base64) dentro .turbo-ai\.
2. Eseguire genera-zip.cmd.
3. Recuperare lo ZIP creato in .turbo-ai\output\FromLlm-<descrizione>.zip.
4. Usare purga-output.cmd per ripulire la cartella output/ a lavoro ultimato.

## 8. Riepilogo dei file di workflow

- ls.txt: inventario dei file di progetto (generato solo su richiesta).

- context-request-*.md: manifest di richiesta contesto generato dall'LLM.

- context-out-*.md: bundle compresso/strutturato generato da ContextBundler o dallo script FromC-*.py.

- FromC-*.py: script generatore Python emesso dal Canale C (da salvare in Downloads).

- FromLlm-*.zip / FromLlm-*.py: pacchetti ZIP o script applicativi elaborati da process-from-llm.

- ToLlm.txt: log e report delle verifiche locali (da allegare in chat).

- info_next_task.md: estratto del task corrente, con eventuale blocco TAI-DIAGNOSTICS; generato all'avvio in `.ai-context/info_start_session/`.

- tai-state.json: stato di sessione in `.ai-context/` (`channel`, `role`, `tid`, `role-recover`, `solution-id`, eventuale `tid-recover`), gestito con `tais` (vedi TDM §12).

- doc-notes / propagated / EXPERT_KB.md: in `.ai-context/doc-notes/<Alias>-<tid>.md` (archiviate in `processed/` dopo il consumo), `.ai-context/propagated/<plan-alias>-<tid>.md` (`PROPAGATE TO`) e `<component-root>/.ai-context/EXPERT_KB.md`.

## 9. Licenza & Note Legali

Questo progetto è distribuito sotto Licenza MIT. Per il testo completo, consultare il file `LICENSE` presente nella radice del repository.

- Copyright: © 2026 Stefano Vesco (IK0VCK) - CatSW.
- Uso Commerciale e Privato: Gratuito e consentito senza restrizioni.