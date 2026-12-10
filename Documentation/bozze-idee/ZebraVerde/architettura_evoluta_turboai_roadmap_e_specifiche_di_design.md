# Architettura Evoluta TurboAI: Macchina a Stati, Sistema Esperto e Fault-Tolerance
**Stato del documento:** Bozza consolidata di design / Roadmap incrementale  
**Obiettivo:** Trasformare TurboAI da un sistema basato su un'unica skill monolitica a un orchestratore semi-agentico a stati finiti, dotato di memoria architetturale persistente (**Sistema Esperto**) e meccanismi di recupero rapido in caso di degradazione del modello LLM.

---

## 1. Visione Architetturale: Dal Monolite alla Macchina a Stati
L'attuale struttura concentra in un'unica skill regole di pianificazione, aggiornamento del piano e implementazione operativa. Questo genera sovraccarico di contesto e aumenta il rischio di degradazione dell'attenzione dell'LLM durante sessioni complesse.

La nuova architettura si fonda su **tre pilastri**:
1. **Progressive Disclosure (Caricamento a Stati):** L'LLM riceve solo il kernel comune e la sotto-skill strettamente necessaria alla fase corrente, letta da un file di stato persistente sul disco.
2. **Dualismo Spazio/Tempo (`As-Is` vs `To-Be`):** Separazione netta tra lo stato attuale dell'architettura (**Sistema Esperto**) e la traiettoria evolutiva (**Piano Dinamico**).
3. **Osservabilità e Recovery Man-in-the-Loop:** Verifica deterministica delle azioni dell'LLM tramite watcher su `ToLlm` e iniezione rapida di micro-skill di riallineamento quando il modello degrada.

---

## 2. Scomposizione Modulare delle Skill

### 2.1 Kernel Comune (`turbo-core.md`) — *Sempre attivo*
Contiene il denominatore comune trasversale a tutte le modalità operative:
* **Protocollo Semi-Agentico:** Catalogo dei tool TurboAI, convenzioni sui file di scambio (`FromLlm-`, `FromC-`, formato report `ToLlm`), regole di interazione man-in-the-loop in chat.
* **Ispezione Codebase:** Modalità standard per richiedere ed esaminare i file della solution (utile sia in fase di analisi/pianificazione su progetti esistenti sia in esecuzione).
* **Regola di Co-evoluzione del Sistema Esperto:** Vincolo globale di verifica e aggiornamento della mappa architetturale ad ogni modifica rilevante del codice.

### 2.2 Le 4 Sotto-Skill Specializzate — *Caricate su stato*
1. **`plan-architect.md` (Design & Pianificazione Iniziale)**
   * *Attivazione:* Avvio progetto o nuova macro-release.
   * *Compito:* Analisi dei requisiti/codebase esistente, scomposizione in Milestone e Task atomici, definizione dei criteri di accettazione e inizializzazione dello scheletro del Sistema Esperto.
2. **`plan-executor.md` (Implementazione Ordinaria — Stato Default)**
   * *Attivazione:* Sviluppo quotidiano dei singoli task.
   * *Compito:* Esecuzione chirurgica del task corrente usando `PROJECT_MAP.md` per l'orientamento.
   * *Sentinelle (Trigger di uscita):*
     * Se emerge un imprevisto/bug/requisito mancante che altera il piano $\rightarrow$ innesca transizione a `plan-updater`.
     * Se viene completato l'ultimo task del piano $\rightarrow$ innesca transizione automatica a `expert-system`.
3. **`plan-updater.md` (Ricalibrazione On-Demand)**
   * *Attivazione:* Solo quando scatta la sentinella di anomalia durante l'esecuzione.
   * *Compito:* Aggiornamento strutturato di Milestone e Task (aggiunta task correttivi, split, aggiornamento dipendenze), registrazione del motivo della modifica e sincronizzazione dei nuovi limiti scoperti nel Sistema Esperto.
4. **`expert-system.md` (Consolidamento e Audit Architetturale)**
   * *Attivazione:* Automatica a chiusura piano (oppure manuale per audit di riallineamento).
   * *Compito:* Reverse-engineering del codice effettivamente prodotto per generare o riallineare da zero la mappa `PROJECT_MAP.md`, eliminando ogni residuo delle specifiche teoriche non realizzate.

---

## 3. Il "Sistema Esperto" (`PROJECT_MAP.md`)
È una mappa tecnica sintetica (target: **< 150-200 righe**) persistita nel repository e inclusa di default nei bundle di contesto. Consente all'LLM di intervenire nei punti corretti senza rileggere l'intero progetto.

* **Struttura standard:**
  1. **Identità e Vincoli Globali:** Stack, entry point, versione/stato architetturale, invarianti inviolabili.
  2. **Mappa Moduli e Dipendenze:** Tabella compatta (`Modulo` | `Responsabilità unica` | `Dipendenze` | `API/Contratti esposti`).
  3. **Flusso Dati e Lifecycle:** Propagazione sintetica degli eventi e mutazioni di stato.
  4. **Stato Funzionalità:** Distinzione binaria netta tra `[IMPLEMENTATO]` (verificato nel codice) e `[PIANIFICATO - NON ASSUMERE ESISTENTE]`.
  5. **Limiti e Problemi Noti (Known Issues):** Edge case, debito tecnico e workaround intenzionali da non rompere.
* **Governance:** Nessuna voce può essere marcata come `[IMPLEMENTATO]` se non è verificata nel codice reale.

---

## 4. Orchestrazione Deterministica e Meccanismo di Recovery

### 4.1 Macchina a Stati su Filesystem (`.turbo-ai/state.json`)
Il passaggio tra modalità non è affidato alla memoria della chat, ma a un file di stato locale:
1. Quando l'LLM rileva una condizione di cambio stato (es. fine piano $\rightarrow$ `expert-system`), genera il comando/script per aggiornare `.turbo-ai/state.json` con la nuova modalità target.
2. L'LLM scrive obbligatoriamente l'esito dell'operazione nel report `ToLlm` e invita l'utente ad avviare una nuova sessione.
3. Lo script utente `start-session.cmd` legge `.turbo-ai/state.json` e assembla automaticamente il bundle esatto (`turbo-core.md` + sotto-skill attiva + `PROJECT_MAP.md` + file del task).

### 4.2 Osservabilità via Watcher e Menu Dinamico di Recovery
Per gestire i casi in cui un modello LLM degrada (es. dimentica la sintassi dei tool o fallisce l'aggiornamento di `state.json`):
* **Verifica via Watcher:** Il watcher locale su `ToLlm` mostra immediatamente all'utente se l'operazione critica (es. cambio stato) è andata a buon fine o ha generato errore.
* **Menu Dinamico CLI (`.cmd`):** Uno script lato utente legge dinamicamente tutti i file `.md` presenti in una cartella dedicata alle micro-skill di ripristino (es. `.turbo-ai/recovery-skills/`) e genera un menu selettivo senza voci hardcodate.
* **Iniezione Rapida via `Downloads`:** Selezionando la micro-skill opportuna (es. *refresh protocollo cambio stato* o *refresh formato tool FromLlm*), lo script la copia nella cartella `Downloads` dell'utente per un drag & drop immediato nella chat corrente, riallineando il modello senza perdere la sessione.

---

## 5. Piano di Implementazione Incrementale (Messa a Terra)
Per evitare di introdurre troppa complessità in una sola volta, l'adozione avviene per step verificabili:

* **Step 1 — Introduzione del Sistema Esperto (`PROJECT_MAP.md`):**
  * Definire il template standard di `PROJECT_MAP.md` ed esercitarlo sul progetto pilota (refactoring modulare v3.0), eseguendo a fine piano l'audit di riallineamento sul codice reale e introducendo la regola di aggiornamento continuo.
* **Step 2 — Scomposizione Skill e Macchina a Stati (`.turbo-ai/state.json`):**
  * Spezzare la skill monolitica in `turbo-core.md` + le 4 sotto-skill (`plan-architect`, `plan-executor`, `plan-updater`, `expert-system`).
  * Aggiornare lo script `start-session.cmd` affinché legga `state.json` e componga il bundle in base allo stato attivo.
* **Step 3 — Trigger Automatico di Fine Piano e `plan-updater`:**
  * Automatizzare il passaggio `plan-executor` $\rightarrow$ `expert-system` al completamento dell'ultimo task e testare la deviazione su `plan-updater` in caso di imprevisti in corso d'opera.
* **Step 4 — Menu Dinamico delle Micro-Skill di Recovery:**
  * Creare la cartella `.turbo-ai/recovery-skills/`, scrivere le prime 2-3 micro-skill di refresh (cambio stato, sintassi tool) e realizzare lo script `.cmd` con menu dinamico e copia automatica in `Downloads`.