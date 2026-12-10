# Strategia "Sistema Esperto" per Progetti Software Assistiti da IA
**Stato del documento:** Bozza di brainstorming / Materiale grezzo da rivedere e raffinare  
**Scopo:** Definire un framework metodologico generalizzato per mantenere una mappa tecnica sintetica (`PROJECT_MAP.md` o `SYSTEM_MAP.md`) che consenta agli LLM di orientarsi e intervenire in modo chirurgico in progetti software multi-file, riducendo il consumo di contesto ed evitando allucinazioni architetturali.

---

## 1. Obiettivo della Metodologia
Nei progetti multi-file o in fase di refactoring da monolite a struttura modulare, fornire ogni volta l'intero codebase all'IA genera dispersione di attenzione, alto consumo di token e rischio di modifiche incoerenti.

La strategia **"Sistema Esperto"** consiste nel mantenere nella root del progetto (o nella cartella di configurazione del flusso di lavoro IA) un **indice semantico e topologico ad alta densità**. Questo file non è documentazione discorsiva per utenti finali, ma una **mappa telemetrica e vincolante** pensata per essere letta per prima dall'IA ad ogni sessione.

---

## 2. Anatomia Standard del File di Mappa (`PROJECT_MAP.md`)
Per restare efficace e non trasformarsi esso stesso in rumore di contesto, il file deve mantenersi indicativamente **sotto le 150-200 righe** (~1.500-2.000 token) ed essere articolato in cinque sezioni fisse:

### Sezione 1: Identità e Vincoli Globali (5-10 righe)
* **Stack tecnologico e runtime:** linguaggi, librerie ammesse, eventuale assenza di bundler/dipendenze esterne, entry point principale.
* **Versione e stato architetturale:** es. monolite in dismissione, refactoring modulare in corso, versione stabile.
* **Invarianti del sistema:** regole matematiche, di dominio o architetturali che non devono mai essere violate (es. separazione netta tra logica di dominio/stato e layer di presentazione/rendering; convenzioni su unità di misura o sistemi di coordinate).

### Sezione 2: Grafo delle Dipendenze e Mappa Moduli (Tabella compatta)
Una vista tabellare che dichiara i confini di ogni modulo per impedire accoppiamenti indebiti o duplicazioni di logica:

| Modulo / Percorso | Responsabilità Unica | Dipende da (Import) | Espone (API / Eventi / Contratti) |
| :--- | :--- | :--- | :--- |
| `percorso/modulo_a` | Descrizione sintetica di cosa fa | `nessuna` (modulo puro) | Funzioni/classi esportate |
| `percorso/modulo_b` | Descrizione sintetica di cosa fa | `modulo_a` | Interfaccia pubblica / eventi |

### Sezione 3: Flusso Dati e Lifecycle (Max 10 righe)
Descrizione lineare della propagazione degli eventi e delle mutazioni di stato all'interno dell'applicazione:
* *Schema astratto:* `Input Utente / Evento` $\rightarrow$ `Mutazione Stato Centralizzato` $\rightarrow$ `Ricalcolo Logica di Dominio` $\rightarrow$ `Invalidazione / Aggiornamento Viste`.

### Sezione 4: Stato Funzionalità (Implementato vs Pianificato)
Separazione netta e binaria per impedire all'IA di dare per esistenti moduli futuri o di inserire hook prematuri:
* **`[IMPLEMENTATO]`**: Elenco delle sole funzionalità effettivamente presenti e funzionanti nel codice attuale.
* **`[PIANIFICATO - NON ASSUMERE ESISTENTE]`**: Funzionalità previste nella roadmap ma non ancora sviluppate (l'IA non deve farvi riferimento né predisporre codice morto per esse, salvo esplicita richiesta).

### Sezione 5: Limiti, Debito Tecnico e Problemi Noti (Known Issues)
Elenco puntato dei punti fragili, edge-case o workaround intenzionali presenti nel codice.
* *Funzione:* Impedire che l'IA, nel tentativo di "pulire" o "ottimizzare" il codice, rimuova soluzioni difensive scambiandole per bug o errori di stile.

---

## 3. Regole di Governance e Ciclo di Vita
Affinché la mappa non diventi obsoleta dopo poche iterazioni (diventando controproducente), devono essere applicate tre regole operative:

1. **Regola di Innesco (Co-evoluzione obbligatoria):**
   Ogni prompt o task di modifica al codice deve includere come vincolo di accettazione l'aggiornamento contestuale della mappa *se e solo se* l'intervento altera responsabilità, dipendenze, interfacce pubbliche, limiti noti o lo stato `[IMPLEMENTATO]` / `[PIANIFICATO]`.
2. **Verifica contro il Codice Reale (Anti-Allucinazione):**
   L'aggiornamento della mappa deve essere verificato rispetto al codice effettivamente scritto e non rispetto alle intenzioni iniziali. Nulla può essere marcato come `[IMPLEMENTATO]` se non è concretamente presente nei file generati.
3. **Audit di Riallineamento a Fine Milestone:**
   Al completamento di una fase architetturale importante (es. chiusura di un refactoring modulare o rilascio di una major release), prima di iniziare nuove funzionalità, va eseguito un task dedicato esclusivamente al **reverse-engineering del codice reale** per rigenerare/riallineare la mappa da zero ed eliminare ogni residuo delle specifiche di design iniziali.

---

## 4. Integrazione nel Flusso di Lavoro (Bundling del Contesto)
* **Inclusione permanente:** Il file `PROJECT_MAP.md` va configurato come elemento fisso in ogni pacchetto di contesto inviato all'IA.
* **Caricamento selettivo (Slicing):** Quando si interviene su un singolo sottosistema, si invia all'IA esclusivamente `PROJECT_MAP.md` + i soli 1-3 file direttamente coinvolti nella modifica. La mappa garantisce la conoscenza dei contratti e delle interfacce verso il resto del sistema senza doverne allegare il codice sorgente.

---

## 5. Esempio Applicativo (Caso d'uso: Applicazione di Calcolo e Visualizzazione Scientifica)
> *Nota: Questa sezione ha puro valore illustrativo per mostrare come tradurre le regole astratte sopra definite in un caso concreto (es. un esploratore interattivo di funzioni/polinomi sul piano complesso).*

* **Esempio di Tabella Moduli:**
  * `math/core.js`: Valutazione funzione $f(z)$, derivate, ricerca radici, conversione parametri $\leftrightarrow$ radici. *Dipendenze:* nessuna (funzioni pure).
  * `state/store.js`: Stato reattivo centralizzato, serializzazione URL, cronologia undo/redo. *Dipendenze:* `math/core.js`.
  * `render/view2d.js`: Rendering piano 2D, interazione drag & drop, curve di livello. *Dipendenze:* `math/core.js`, `state/store.js`.
  * `render/view3d.js`: Generazione mesh 3D, normali, camera e illuminazione. *Dipendenze:* `math/core.js`, `state/store.js`.
* **Esempio di Flusso Dati:**
  `Drag di un punto in view2d.js` $\rightarrow$ `aggiornamento coordinate in store.js` $\rightarrow$ `ricalcolo coefficienti in core.js` $\rightarrow$ `notifica invalidazione mesh a view3d.js`.
* **Esempio di Known Issue da proteggere:**
  *"La griglia 3D utilizza un clamping adattivo sui valori estremi per evitare overflow del buffer grafico su funzioni di grado elevato: non rimuovere il clamping durante il refactoring del renderer."*

---

## 6. Spunti Aperti per la Revisione Successiva
* [ ] Definire il nome standard e il percorso fisso del file all'interno dei propri repository (es. `PROJECT_MAP.md` nella root oppure `.ai/SYSTEM_MAP.md`).
* [ ] Scrivere il blocco di testo standardizzato ("clause") da incollare nei template di prompt per imporre l'aggiornamento e la verifica della mappa.
* [ ] Stabilire una soglia massima rigida di righe/token oltre la quale la mappa va compressa o rifattorizzata.
* [ ] Valutare come integrare il controllo di coerenza della mappa nella checklist di verifica post-generazione.