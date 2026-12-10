# TurboAI — Skill-Verification & TurboAI-Benchmark

> Stato della conoscenza al 19/08/2026, ricostruito da memoria conversazionale.

---

## 1. Skill-Verification

**Percorso:** `C:\Repo\CatSW\TurboAI\ToolsTests\skill-verification`
**Obiettivo:** suite di test formali per verificare se un LLM interpreta/applica correttamente le skill di TurboAI (motivata da comportamenti diversi osservati tra Grok e GPT-5.6 a parità di skill).

### 1.1 Struttura del framework

```
skill-verification/
├── verifica-skill.cmd          # entry point guidato
├── README.md
├── Documentation/
│   └── Changelog.md            # versioning degli scenari
├── _common/
│   └── validators.py
├── reports/
│   └── <data>_report-<scenario>-<llm>/
│       ├── report-<scenario>-<llm>-<data>.md
│       ├── context-request-*.md
│       └── context-out-*.md
└── 01-start-session-acquisition/ ... 07-tolm-error-triage-patch/
    ├── scenario.md
    ├── golden/          # (in fase di deprecazione, vedi §1.4)
    ├── testdir/         # root fisica reale su cui gira lo scenario
    │   ├── .ai-context/
    │   ├── .catsw-utility/   # copia locale, isolata dal resto del repo
    │   └── src/...
    └── run_test.py      # setup + verify (checklist interattiva)
```

Ogni scenario ha un proprio `run_test.py` con due fasi: `setup` (prepara la fixture) e `verify` (checklist umana interattiva post-esecuzione, che scrive il report).

### 1.2 I sette scenari

| # | Nome | Stato |
|---|------|-------|
| 01 | start-session-acquisition | in lavorazione attiva (vedi §1.3–1.4) |
| 02 | discovery-then-request | non ancora conformato |
| 03 | declared-files-request | non ancora conformato |
| 04 | context-out-gap-followup | non ancora conformato |
| 05 | zip-delivery-sanity | non ancora conformato |
| 06 | single-script-delivery | non ancora conformato |
| 07 | tolm-error-triage-patch | non ancora conformato |

Solo lo scenario 01 è stato sviluppato ed eseguito ripetutamente finora; gli altri sei aspettano di essere allineati alla stessa pipeline (ciascuno probabilmente con propria `testdir` e `run_test.py` dedicato — es. lo scenario zip-delivery dovrà anche copiare lo zip dalla history nella cartella di report, oltre a verificarne la correttezza).

### 1.3 Scenario 01 — cronologia dei tentativi

1. **Primo tentativo (16/8) — FAIL (16/8, esito FALLITO):**
   - Task: rinominare una costante obsoleta (`MAX_RETRY_OLD` → `MAX_RETRY`) in `src/config.py` del progetto fittizio DemoWidget.
   - Problema A: la context-request generata dall'LLM conteneva testo non marcato come commento (`#`) — rischio di rompere l'esecuzione di `ContextBundler.exe`.
   - Problema B: il context-out prodotto non includeva il file richiesto (0 righe di codice) — il path di esecuzione non era gestito correttamente.
   - Comportamento positivo notato: Sonnet 5, di fronte a un context-out incoerente (root dichiarata diversa da quella reale, git log non pertinente, file assente), si è fermato e ha chiesto chiarimenti invece di modificare a rischio.

2. **Fix pipeline `testdir` (16/8) — PASS:**
   - Introdotta convenzione: i fixture reali vivono in `<scenario>/testdir/...`, con path espressi relativi alla vera `TurboAiWorkingRoot`, non a quelli narrativi di `golden/`.
   - Con questo fix lo scenario 01 è stato superato correttamente (context-out con contenuto reale del file).
   - Anomalia laterale non ancora investigata: nel git status del context-out compare occasionalmente un nome file corrotto tipo `../../.catsw-utility/~0,4~4,2~6,2-~8,2~10,2~12,2-ToLlm.txt` (possibile bug di parsing/encoding in ContextBundler o nella cattura di git status).

3. **Root cause "root condivisa" (17/8) — nuovo FAIL:**
   - Causa: `verifica-skill.cmd` avvia il watcher/tw usando sempre la `.catsw-utility` di skill-verification (la root del menu), non quella dello scenario specifico. Un path "pulito" dichiarato nel fixture poteva quindi risolvere per sbaglio su un file reale del meta-progetto skill-verification invece che sul fixture (successo con `Piano-Multi-Task.md`).
   - Fix strutturale: spostare fisicamente `.catsw-utility` dentro `01-start-session-acquisition/testdir/.catsw-utility`, così la root fisica coincide con quella narrata nello scenario.
   - Di conseguenza `golden/` perde senso: piano e governance vivono ora dentro `testdir/.ai-context/`.

4. **`verifica-skill.cmd` v1.3 (18/8):**
   - Selezione scenario spostata prima dell'avvio di watcher/tw.
   - `.catsw-utility` usata determinata per scenario (se esiste `testdir/.catsw-utility` la usa, altrimenti quella condivisa).
   - Watcher/tw sempre fermati e riavviati con la root corretta (non solo "verifica se già attivo").
   - Aggiunto promemoria a video di aprire una finestra incognito/privata per la chat LLM sotto test.
   - Corretto un bug preesistente (`type null >` → `type nul >`).
   - Corretto anche `Piano-Multi-Task.md` dello scenario (doppio prefisso `testdir/` nel target path).

5. **Stato al 18/8 (fine sessione):**
   - Copiata temporaneamente in `testdir/.catsw-utility` l'intera `.catsw-utility` corrente di TurboAI (soluzione provvisoria).
   - Prossimo passo pianificato: script in `_common/` che copia da `TurboAI/.catsw-utility` solo lo stretto necessario ma aggiornato, per ogni `testdir` di scenario.
   - Da aggiungere `.catsw-utility` delle testdir al `.gitignore`.
   - Todo aperto: rieseguire lo scenario 01 con la v1.3 e verificare l'esito definitivo (storico: FAIL → PASS → nuovo FAIL per root condivisa → fix applicato, in attesa di riverifica).

### 1.4 Convenzioni consolidate

- **Report:** cartella `reports/<data>_report-<scenario>-<llm>/` contenente report + tutti i `context-request-*.md`/`context-out-*.md` prodotti durante l'esecuzione (in futuro automatizzato da `run_test.py`, oggi in parte manuale).
- **Fixture:** vivono in `<scenario>/testdir/`, non in `golden/` (ormai residuale/deprecata) — `golden/` restava solo narrativa disaccoppiata dalla root fisica reale, causa di bug.
- **Path:** sempre relativi alla vera `TurboAiWorkingRoot` fisica dello scenario, mai a path fittizi interni ai fixture.
- **Checklist `run_test.py`:** principio fail-fast (se un passo precedente ha richiesto intervento manuale, interrompere la sequenza), domande riformulate senza logica negata, dinamica/progressiva per scenari più complessi del 01.
- **Versionamento:** ogni report deve riportare versione di TurboAI e versione dello scenario eseguito; `Documentation/Changelog.md` traccia le modifiche al sistema di test.

### 1.5 Todo aperti (riepilogo)

- Riverificare scenario 01 con `verifica-skill.cmd` v1.3.
- Script di copia "stretto necessario" per `.catsw-utility` nelle testdir.
- Eliminare/deprecare `golden/` per lo scenario 01 (e valutare per gli altri).
- Verificare se il pattern "root fisica isolata per scenario" va esteso agli altri 6 scenari.
- Conformare gli scenari 02–07 alla stessa pipeline (testdir + run_test.py aggiornato).
- Investigare l'anomalia di encoding nel nome file del git status.

---

## 2. TurboAI-Benchmark

Su questo elemento ho **solo un riferimento isolato**, non un progetto sviluppato insieme a me — quindi qui non posso darti dettagli sui "ruoli": non li ho mai registrati.

Quello che risulta:

- Ricevuto come allegato `TurboAI-Benchmark.zip`, prodotto da Gemini insieme ad altre bozze di documentazione TDM (`DescrizioneTDM.md`, `FaseDefinizionePiano.md`, `Guida_all_Integrazione_di_Anti-Gravity_CLI.md`, `Turbo_AI___Documentazione_Orchestrazione_e_Scenari.md`, `TDM-Rework-Metodologia-Addendum.md`, `AccountGeminiAdvanced.md`).
- Descritto come: **reference solution .NET 10** per conversione **CSV → JSON deterministica**, con **golden file**, **manifest degli scenari**, e un **protocollo a due modalità: `B_ONLY` / `A_PLUS_B`** (presumibilmente riferito ai Canali B e A del TDM — Canale A = LLM agentico esecutore, Canale B = chat con capacità piena — ma questa è una mia inferenza dal contesto TDM, non qualcosa che hai confermato per il Benchmark specificamente).
- Scopo dichiarato: da integrare come supporto a **dogfooding**, **test di non-regressione** e **fine-tuning delle skill**.
- Stato: bozza non ancora integrata/valutata nel progetto.

**Cosa manca per completare questa sezione:** struttura interna dello zip, ruoli/attori previsti nello scenario di benchmark, cosa distingue concretamente `B_ONLY` da `A_PLUS_B` nell'esecuzione, criteri di scoring rispetto al golden file. Se hai questi dettagli (magari dalla documentazione di Gemini stessa) posso integrarli — altrimenti serve che tu me li passi o li recuperiamo dallo zip.
