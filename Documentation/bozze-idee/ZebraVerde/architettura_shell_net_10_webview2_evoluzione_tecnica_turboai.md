# Evoluzione Tecnica TurboAI: Shell Desktop .NET 10 + WebView2
**Stato del documento:** Bozza di brainstorming / Specifiche architetturali per fase successiva  
**Prerequisito:** Consolidamento del livello di governance (Macchina a stati `.turbo-ai/state.json`, Sistema Esperto e scomposizione delle skill).  
**Obiettivo:** Evolvere TurboAI dal modello manuale a *"guinzaglio agentico"* (basato su download e drag & drop manuali) a un orchestratore desktop nativo in **.NET 10 + WebView2** capace di automatizzare il ciclo di scambio file con gli LLM web (inclusi i free tier), mantenendo sicurezza deterministica, alert su input umano e fallback manuale immediato.

---

## 1. Concetto Chiave: Dal "Guinzaglio Agentico" all'Autopilota Condizionato
Attualmente TurboAI opera con un ponte asincrono sul filesystem (`Downloads` $\rightarrow$ `ContextBundler` / estrazione patch `.zip` + script Python $\rightarrow$ feedback in `ToLlm`), in cui l'utente funge da trasportatore manuale dei file tra la chat web e l'ambiente locale.

Incapsulando l'interfaccia web dell'LLM dentro una shell desktop **.NET 10** basata su **`Microsoft.Web.WebView2`**, l'applicazione può intercettare il ciclo di vita della conversazione e chiudere il loop in modo trasparente, senza dipendere da API a consumo e restando agnostica rispetto al provider.

---

## 2. Gestione Differenziata dei Canali (Profilo di Rischio)

### 2.1 Canale Read-Only (`context-request` $\rightarrow$ `context-out`) — *Sempre Automatico*
* **Natura:** Operazione di sola lettura dei sorgenti locali; zero impatto sullo stato del repository.
* **Flusso:**
  1. L'LLM genera un link/file di `context-request`.
  2. La shell intercetta/avvia il download in automatico.
  3. Il watcher locale invoca `ContextBundler` e genera `context-out`.
  4. La shell allega automaticamente `context-out` nella chat e invia il turno.

### 2.2 Canale Write / Execute (`patch .zip` + script $\rightarrow$ `ToLlm`) — *Doppio Livello Configurabile*
1. **Modalità Default — Approvazione 1-Click (Man-in-the-Loop Snello):**
   * Quando l'LLM produce lo `.zip` operativo, la shell mette in pausa l'esecuzione.
   * L'utente legge la spiegazione del modello in chat e preme un unico pulsante **"Approva ed Esegui"**.
   * La shell esegue in sequenza automatizzata: `download zip` $\rightarrow$ `estrazione nella solution` $\rightarrow$ `esecuzione script Python / build / unit test` $\rightarrow$ `upload e invio automatico di ToLlm` con l'esito.
2. **Modalità Opzionale — Full Autopilota (Con Paracadute Git):**
   * Attivabile tramite toggle dedicato su task semplici o isolati.
   * Anche lo `.zip` viene scaricato, applicato e validato senza fermarsi, arrestando il ciclo solo al completamento del task (pronto per il commit Git atomico) oppure in caso di errore/anomalia nei check deterministici di `ToLlm`.
   * *Rete di sicurezza:* Grazie ai commit granulari a fine task, qualsiasi deragliamento in full autopilot si risolve con un `git reset` allo stato dell'ultimo task validato.

---

## 3. Rilevamento Input Umano e Sistema di Allerta (`AwaitingUserDecision`)
Durante l'esecuzione può accadere che l'LLM non emetta un artefatto operativo, ma ponga una domanda o richieda una scelta progettuale all'utente (*"Preferisci l'approccio A o B?"*).

* **Rilevamento deterministico:** Al termine dello streaming della risposta, se non viene rilevato alcun artefatto scaricabile previsto dal protocollo TurboAI (`context-request` o `.zip`), la shell transita automaticamente nello stato **`AwaitingUserDecision`**.
* **Notifica Multimodale ad Alta Visibilità:**
  * **Segnale acustico:** Emissione di un avviso sonoro per richiamare l'attenzione dell'utente anche se impegnato su altre finestre/monitor.
  * **Cambio cromatico UI:** Cambio netto del colore dello sfondo/cornice della finestra (es. passaggio a tonalità ambra/arancione ad alto contrasto) con indicatore di stato *"In attesa di risposta utente"*.
  * Appena l'utente risponde nel prompt, la shell torna al colore operativo normale e riprende il monitoraggio.

---

## 4. Architettura Multi-Provider basata su Profili JSON (`providers/*.json`)
Per evitare di dover ricompilare l'applicazione .NET ogni volta che un provider web aggiorna la propria interfaccia grafica (SPA React/Web), tutta la logica di interazione con il DOM è esternalizzata in file di configurazione JSON selezionabili da menu a runtime (es. `claude.json`, `gemini.json`, `grok.json`, ecc.).

* **Contenuto indicativo di un profilo JSON:**
  * `providerName` e `chatUrl`: nome visualizzato nel selettore e URL di partenza.
  * `downloadDetection`: selettori CSS, attributi `data-*` o pattern regex per individuare i link/pulsanti di download degli artefatti generati.
  * `uploadMechanism`: selettore dell'elemento `<input type="file">` (da popolare deterministically tramite **Chrome DevTools Protocol** `DOM.setFileInputFiles` esposto da `WebView2`).
  * `promptControls`: selettori per textarea di input, pulsante di invio e indicatori di stato (*streaming in corso* vs *risposta completata*).
* **Manutenzione a caldo:** In caso di modifiche alla UI di un provider, è sufficiente aggiornare i selettori/regex nel relativo file `.json` e ricaricare il profilo senza rebuild del codice C#.

---

## 5. Graceful Degradation (Fallback al "Guinzaglio Agentico" Manuale)
Poiché `WebView2` ospita comunque la pagina web completa e interattiva del provider, il sistema garantisce continuità operativa anche in caso di rottura dei selettori DOM:

* **Rilevamento Fallimento Automazione:** Se un selettore del profilo JSON va in timeout o non trova l'elemento atteso durante download/upload, la shell non si blocca né va in errore critico.
* **Degradazione Controllata:** L'applicazione mostra un avviso non bloccante (*"Automazione DOM non riuscita — Fallback manuale attivo"*) e passa in modalità passthrough.
* **Continuità:** L'utente può cliccare manualmente il link di download o trascinare il file direttamente dentro la finestra `WebView2` (esattamente come nel flusso attuale), mantenendo comunque attivi il watcher locale, l'esecuzione automatica delle patch e la barra di stato di TurboAI.

---

## 6. Componenti Tecnici Chiave (Stack .NET 10)
* **Host UI:** Applicazione Desktop Windows (.NET 10 — WPF o WinForms) con controllo `Microsoft.Web.WebView2`.
* **Bridge DOM $\leftrightarrow$ .NET:** `ExecuteScriptAsync` e `MutationObserver` iniettato con notifiche via `window.chrome.webview.postMessage(...)`.
* **Gestione Download:** Intercettazione nativa tramite evento `CoreWebView2.DownloadStarting` per salvataggio diretto nella cartella monitorata senza finestre di dialogo del browser.
* **Gestione Upload:** Iniezione diretta dei percorsi locali (`context-out`, `ToLlm`) tramite `CoreWebView2.CallDevToolsProtocolMethodAsync("DOM.setFileInputFiles", ...)`.
* **Pannello di Controllo Integrato:** Barra/sidebar laterale .NET affiancata al `WebView2` con selettore profilo LLM, toggle `1-Click / Full Autopilot`, pulsante di approvazione patch, indicatore stato macchina (`state.json`) e log in tempo reale del watcher `ToLlm`.