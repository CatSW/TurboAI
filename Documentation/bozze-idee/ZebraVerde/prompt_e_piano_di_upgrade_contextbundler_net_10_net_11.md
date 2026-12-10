# ContextBundler — Piano di Evoluzione (.NET 10 → .NET 11 Native AOT) & Prompt Base

Questo documento sintetizza il brainstorming tecnico per l'upgrade e l'ottimizzazione architetturale del **ContextBundler** (componente di **TurboAI**), pensato come caso di studio di *dogfooding* per mostrare il ciclo semi-agentico di evoluzione del tool.

---

## 1. Sintesi del Contesto Tecnico

* **Componente:** `ContextBundler` — tool console compilato in **Native AOT single-file** (attualmente su **.NET 10**).
* **Scopo:** assemblare un bundle di file di testo (sorgenti, JSON, XML, Markdown) in un formato proprietario strutturato con:
  * **Header globale** (metadati generali, stato/informazioni Git, elenco file);
  * **Blocchi per singolo file** (header/scaffold del file, path relativo, contenuto testuale, delimitatori/gate di apertura e chiusura).
* **Modalità di output in base al target LLM:**
  * **Output testuale diretto:** per modelli che non alterano gli allegati (es. Anthropic Sonnet, Google Gemini, xAI Grok).
  * **Output codificato in Base64:** per target come **Microsoft Copilot**, dove i middleware tendono a riassumere o alterare il contenuto degli allegati testuali; la codifica Base64 (~+33% di dimensione) preserva l'integrità opaca del bundle fino al modello.
* **Obiettivo dell'attività:** le prestazioni attuali su `.NET 10` AOT sono già molto soddisfacenti. L'intervento serve a:
  1. Misurare l'impatto della migrazione a **.NET 11 Native AOT** (solo ricompilazione + aggiornamento pacchetti).
  2. Valutare un cambio architetturale da esecuzione **lineare** a **pipeline a stadi** (con eventuale gestione efficiente di buffer, backpressure e codifica Base64).
  3. Documentare l'intero processo (baseline, milestone, sub-task, test plan e tabelle comparative) come caso dimostrativo di dogfooding di TurboAI.

---

## 2. Roadmap a Milestone (Per il Flusso Semi-Agentico TurboAI)

1. **M1 — Baseline & Harness di Misura (.NET 10 AOT)**
   * Congelare la build attuale `.NET 10` Native AOT single-file.
   * Definire dataset di test ripetibili (es. piccolo ~50 file / ~450 KB, medio ~300 file / ~4 MB, grande) e testare sia output testuale sia output Base64 (target Copilot).
   * Predisporre uno script Python che esegua warm-up + run multipli (mediana, min/max, memoria/allocazioni) e generi le metriche di riferimento.
2. **M2 — Migrazione a .NET 11 Native AOT (Senza Cambi Architetturali)**
   * Aggiornare TargetFramework a `.NET 11` e relative dipendenze.
   * Eseguire build AOT single-file e rilanciare la stessa suite di benchmark di M1 per isolare i benefici del solo runtime/compilatore .NET 11.
3. **M3 — Analisi & Refactoring Architetturale (Pipeline / Buffer / Base64)**
   * Analizzare il codice corrente per identificare tempi morti tra I/O disco, formattazione blocchi e codifica Base64.
   * Valutare l'introduzione di una **pipeline a stadi** con backpressure e ordine preservato (lettura → formattazione/codifica → scrittura), pooling dei buffer (`ArrayPool<byte>`) e pre-dimensionamento per evitare riallocazioni.
   * Valutare (opzionalmente) un flag `--tune` o parametri di concorrenza controllata, verificando che non degradino le prestazioni su singoli SSD consumer.
4. **M4 — Verifica Comparativa & Report Finale**
   * Rieseguire la suite completa su v1 (`.NET 10` lineare) e v2 (`.NET 11` evoluta).
   * Produrre tabelle comparative trasparenti (evidenziando sia i miglioramenti sia gli scenari in cui il collo di bottiglia resta l'I/O del filesystem).

---

## 3. Prompt Base da Usare con l'LLM (Da Affinare Prima del Run)

Copia e adatta il prompt seguente quando avvierai la sessione di lavoro con TurboAI allegando i sorgenti del `ContextBundler`:

```text
Agisci come un Senior .NET Performance & Systems Architect specializzato in Native AOT, I/O ad alte prestazioni e architetture pipeline.

Sto evolvendo il componente `ContextBundler` (parte del mio strumento TurboAI) da .NET 10 Native AOT single-file a .NET 11 Native AOT single-file.
Le prestazioni attuali sono già buone, ma voglio usare questo upgrade come caso di studio tecnico rigido e misurabile, separando:
1) l'effetto della sola migrazione a .NET 11;
2) l'effetto di un eventuale refactoring architetturale mirato.

### Contesto del tool attuale
- Input: insieme di file testuali (sorgenti, JSON, XML, Markdown) con path relativi alla solution, più raccolta metadati Git per l'header globale.
- Formato output: singolo file strutturato con header globale + blocchi sequenziali per ciascun file (header/scaffold, path, contenuto, gate/delimitatori).
- Modalità output:
  - Testuale diretta (per LLM come Sonnet, Gemini, Grok).
  - Codificata in Base64 (necessaria per Microsoft Copilot per evitare che il middleware alteri o riassuma il contenuto).
- Architettura attuale: prevalentemente lineare/sequenziale.

### Vincoli e criteri ingegneristici
- Il codice deve restare 100% compatibile con Native AOT single-file (zero reflection non trim-safe, zero warning AOT).
- Evita ottimizzazioni speculative o micro-ottimizzazioni illeggibili: ogni proposta deve avere una motivazione chiara legata a I/O, allocazioni/GC, buffer o CPU.
- Considera che su singoli SSD standard aprire molti file in parallelo può peggiorare il throughput rispetto a una lettura sequenziale o a una pipeline a stadi con concorrenza controllata e backpressure.
- L'ordine dei file nel bundle finale deve essere sempre deterministico e preservato.

### Cosa ti chiedo in questa fase (Analisi e Piano)
1. **Analisi del codice allegato:** individua come avviene oggi il flusso (raccolta Git, lettura file, costruzione stringhe/buffer, codifica Base64 per Copilot, scrittura finale) ed evidenzia eventuali allocazioni superflue, copie intermedie di memoria o punti in cui CPU e I/O si bloccano a vicenda.
2. **Valutazione architetturale:** valuta se conviene passare a una **pipeline a stadi** (es. Stage 1 lettura con buffer pooling, Stage 2 formattazione/codifica Base64, Stage 3 scrittura ordinata) o mantenere un flusso lineare con buffer pre-allocati (`ArrayPool<byte>` / `Span<T>` / scrittura streaming).
3. **Piano operativo a Milestone e Sub-task:** produci un piano strutturato in milestone incrementali:
   - M1: Harness di benchmark (script Python + dataset riproducibili) per misurare la baseline `.NET 10` AOT (sia modalità testuale che Base64).
   - M2: Migrazione pura a `.NET 11` AOT e confronto A/B con M1.
   - M3: Implementazione delle ottimizzazioni architetturali selezionate + unit test di regressione (verifica integrità output testuale e decodifica Base64).
   - M4: Benchmark finale e template delle tabelle comparative.
4. **Criteri di accettazione:** definisci per ogni milestone come verificare che l'output sia byte-for-byte equivalente (a parità di metadati) e quali metriche raccogliere (tempo mediano, picco RAM, allocazioni).

Non generare ancora lo zip delle modifiche: prima presentami l'analisi tecnica del codice attuale e il piano dettagliato delle milestone affinché possiamo validarlo insieme.
```