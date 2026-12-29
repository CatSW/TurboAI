# TAI-GUI: architettura semi-agentica e valutazione degli accordi d'uso

**Data del confronto:** 28 dicembre 2026  
**Progetto:** TAI-GUI, interfaccia per il workflow TurboAI / TDM 1.5.1  
**Stato:** sviluppo congelato; documento di conservazione dei requisiti e delle questioni aperte  
**Ambiente LLM discusso:** Microsoft Copilot Chat (Basic), account aziendale fornito da Capgemini, autenticazione organizzativa Microsoft Entra ID.

## 1. Obiettivo originale

TAI-GUI nasce per eliminare gli interventi manuali ripetitivi nello scambio di artefatti tra un LLM conversazionale e TurboAI. Il valore distintivo **non** è automatizzare semplicemente le operazioni locali, già gestite da TurboAI, ma automatizzare il trasporto e il ciclo di feedback tra chat e repository.

Il progetto è stato concepito come **semi-agentico**, non come agente autonomo con libertà di modificare il codice: il trasferimento di contesto e risultati diagnostici è automatico; il download di uno ZIP contenente modifiche applicabili alla solution resta una scelta esplicita dell'utente, dopo lettura e valutazione della risposta LLM.

TAI-GUI era inoltre progettato con **fallback su TurboAI liscio**: l'assenza o la disattivazione dell'interfaccia non deve bloccare il normale workflow TurboAI.

## 2. Workflow concordato

### 2.1 Ciclo Context Request

1. L'LLM rileva la necessità di ulteriori file e produce una **CR** come documento Markdown scaricabile (`context-request-*.md`).
2. **TAI-GUI rileva e scarica automaticamente** la CR dalla conversazione, senza richiedere un clic a ogni turno.
3. TurboAI / Context Bundler legge la CR e genera il corrispondente `context-out-*.md` con i file richiesti.
4. **TAI-GUI allega e invia automaticamente** il context-out alla conversazione LLM corretta.
5. L'LLM continua l'analisi usando il nuovo contesto; il ciclo può ripetersi se servono ulteriori fonti.

### 2.2 Ciclo esecuzione e feedback

1. TurboAI produce un file `ToLlm.txt` con l'esito dell'elaborazione locale (script, verifiche, errori, output).
2. **TAI-GUI rileva, allega e invia automaticamente** il ToLlm alla chat.
3. L'LLM interpreta il risultato e può produrre un nuovo artefatto, una correzione o una CR.

### 2.3 Ciclo ZIP: controllo umano obbligatorio

1. L'LLM genera uno ZIP `FromLlm-*.zip` e ne mostra il link in chat.
2. **L'utente legge la risposta e decide** se accettare la proposta oppure discutere correzioni con l'LLM.
3. **Soltanto l'utente clicca il link** per scaricare lo ZIP, tramite la WebView2 incorporata in TAI-GUI, come farebbe in un normale browser.
4. Il workflow TurboAI intercetta il pacchetto scaricato, lo archivia, valida le entry, estrae e applica lo script previsto, quindi produce il ToLlm.
5. Il successivo invio del ToLlm alla chat torna automatico.

**Decisione esplicita:** l'opzione di download automatico degli ZIP, originariamente prevista, è stata **rimossa** dalla modalità semi-agentica. La conferma manuale sullo ZIP è un gate di sicurezza sulle modifiche alla solution, non una conferma richiesta a ogni messaggio.

## 3. Tre automazioni essenziali

| Funzione | Comportamento target | Valore |
| --- | --- | --- |
| Download CR | TAI-GUI riconosce e scarica automaticamente il Markdown generato dall'LLM | Elimina la gestione manuale della richiesta di contesto |
| Upload context-out | TAI-GUI allega e invia automaticamente il bundle prodotto da TurboAI | Consente all'LLM di riprendere l'analisi senza intervento umano |
| Upload ToLlm | TAI-GUI allega e invia automaticamente il report di esecuzione | Chiude automaticamente il ciclo di feedback e correzione |

Queste tre funzioni sono **requisiti essenziali**, non optional. Una modalità in cui l'utente debba confermare manualmente ogni invio o download non realizza il valore atteso e **non è considerata una soluzione equivalente**. La preparazione locale automatica di file, da sola, non giustifica la prosecuzione del progetto TAI-GUI.

## 4. Architettura tecnica e confini

- **Frontend:** applicazione TAI-GUI con WebView2, che ospita la conversazione autenticata dell'utente.
- **Trasporto LLM:** rilevamento degli artefatti e interazione con l'interfaccia della chat. Il meccanismo concreto di upload/download (DOM, WebView2, eventi sintetici, altre API) **non è stato ancora documentato né verificato** in questa discussione.
- **TurboAI / TDM:** gestione del piano, dei ruoli, delle CR, del Context Bundler e dei risultati ToLlm.
- **Orchestratore locale:** pacchetti `FromLlm-*.zip`, archiviazione in history, validazione, estrazione, script Python, esiti e rollback secondo il contratto TurboAI.
- **Gate umano:** clic esplicito sul link ZIP solo dopo revisione del contenuto della risposta LLM.
- **Fallback:** TurboAI senza TAI-GUI, mantenendo la possibilità di trasferire manualmente CR, context-out e ToLlm.
- **Portabilità futura:** separare l'adapter del provider LLM dal motore locale per poter usare LLM locali o provider con integrazioni programmatiche espressamente autorizzate.

## 5. Accordi d'uso: ciò che è stato verificato

### 5.1 Account aziendale e condizioni consumer

Le condizioni supplementari Microsoft Copilot del 18 agosto 2026 dichiarano espressamente che **non si applicano agli utenti che accedono con un account aziendale, scolastico o organizzativo (Entra)**. Tali condizioni consumer contengono un divieto di utilizzo di bot/scraper, ma non è corretto applicarlo automaticamente all'utenza aziendale Capgemini.

Fonte ufficiale: https://www.microsoft.com/it-it/copilot/termsofuse

### 5.2 Licenza Copilot Chat (Basic)

La schermata mostrata dall'utente riporta **Copilot Chat (Basic)**. La documentazione Microsoft descrive questa esperienza come disponibile agli utenti Microsoft 365 idonei senza add-on Copilot. Le interazioni aziendali beneficiano delle protezioni enterprise previste per il servizio, ma **protezione dei dati e autorizzazione all'automazione della GUI sono questioni diverse**.

Fonti ufficiali:
- https://learn.microsoft.com/copilot/overview
- https://learn.microsoft.com/en-us/copilot/plan/privacy-and-protections

### 5.3 API ufficiali

La Microsoft 365 Copilot Chat API (preview) permette conversazioni programmatiche, ma la documentazione indica che richiede l'add-on Microsoft 365 Copilot e non supporta attualmente utenti con la sola licenza Basic. Inoltre non offre tutte le funzioni di creazione file necessarie al workflow ZIP.

Fonte ufficiale: https://learn.microsoft.com/en-us/microsoft-365/copilot/extensibility/api/ai-services/chat/overview

### 5.4 RPA e browser automation Microsoft

Microsoft documenta categorie di RPA assistita/non assistita e strumenti di browser automation in propri prodotti. Questo dimostra che l'automazione di interfacce è un paradigma tecnico riconosciuto, **non** che qualunque prodotto Microsoft possa essere pilotato automaticamente da applicazioni terze o che Copilot Chat (Basic) autorizzi WebView2 automation.

Fonti ufficiali:
- https://www.microsoft.com/licensing/terms/en-US/product/Microsoft365
- https://learn.microsoft.com/en-us/azure/foundry/agents/how-to/tools/browser-automation

## 6. Valutazione puntuale delle funzioni

| Funzione | Rischio contrattuale specifico | Esito della ricerca |
| --- | --- | --- |
| Download automatico della CR dalla chat | Accesso automatico al contenuto/link della chat, eventuale interazione automatica con la pagina | **Non verificato come consentito**; nessun divieto enterprise specifico trovato nelle fonti pubbliche consultate |
| Upload e invio automatico del context-out | Automazione dell'interfaccia autenticata e dell'invio di un messaggio/allegato | **Non verificato come consentito**; è un'interazione automatica con il servizio, anche se il file è prodotto localmente |
| Upload e invio automatico del ToLlm | Stesso profilo dell'upload context-out, con possibile ripetizione su più turni | **Non verificato come consentito**; la frequenza limitata non equivale ad autorizzazione |
| Clic manuale per scaricare ZIP | Azione diretta dell'utente sulla chat visualizzata in WebView2 | **Uso manuale ordinario**; resta da verificare la compatibilità dell'hosting WebView2 e le policy aziendali |
| Validazione/applicazione locale ZIP | Modifiche al repository da parte di TurboAI | Non è di per sé automazione della chat; richiede i consueti controlli locali e autorizzazioni sul repository |

**Conclusione documentale:** nella ricerca effettuata non è emerso né un divieto esplicito *specificamente applicabile* ai tre automatismi su Copilot Chat (Basic) Entra, né un permesso espresso a usare WebView2 per automatizzare la UI. L'assenza di un divieto individuato **non prova** che il workflow sia autorizzato. Non è possibile quantificare la probabilità di sospensione dell'account dalle fonti pubbliche esaminate.

## 7. Preoccupazione dell'utente e posizione prudenziale

L'utente ritiene ragionevole aspettarsi una **notifica o un avvertimento preventivo** in caso di modalità d'uso non consentita, anziché un blocco diretto, soprattutto quando la documentazione pubblica non esplicita chiaramente il divieto per l'utenza enterprise. Questa è un'aspettativa comprensibile, ma **non è una garanzia contrattuale accertata**. Le fonti consultate non stabiliscono un obbligo generale di preavviso per questo specifico scenario.

La scelta dell'utente è di **non rischiare l'account aziendale** in assenza di una conferma affidabile. La precedente esperienza con Gemini e Anthropic, che avevano segnalato rischi di ban per automazione della chat, ha motivato il congelamento del progetto; tali segnalazioni non sono automaticamente trasferibili alle condizioni Microsoft enterprise.

## 8. Decisioni e stato

- **Confermato:** architettura semi-agentica con tre automatismi essenziali e ZIP manuale.
- **Escluso:** download automatico degli ZIP nella modalità target.
- **Escluso come sostituto equivalente:** richiesta di intervento manuale a ogni turno per CR/context-out/ToLlm.
- **Confermato:** fallback a TurboAI liscio.
- **Sospeso:** sviluppo/attivazione del trasporto automatico verso Copilot Chat (Basic), finché il relativo permesso non sia chiarito.
- **Possibile in futuro:** ripresa con un LLM locale (ad esempio Ollama o llama.cpp) oppure con un provider/API che autorizzi esplicitamente l'integrazione. La compatibilità tecnica e le licenze dei modelli scelti andranno comunque verificate.
- **Separato dal progetto TAI-GUI:** proseguimento del task GedPlusMigration (riallineamento Documentation, TDM 1.5.1, Prepare, Expert System), senza cambiare in questa fase ruolo o sessione solo per TAI-GUI.

## 9. Verifica necessaria per sbloccare Copilot enterprise

Chiedere al referente IT/licensing/compliance Capgemini, eventualmente tramite il referente Microsoft, una risposta **scritta e riferita al tenant e alla licenza effettiva** alla seguente domanda:

> Per un utente autenticato con Microsoft Entra ID e licenza Copilot Chat (Basic), è consentito utilizzare una applicazione desktop interna basata su WebView2 che, nella sessione autenticata dell'utente, (1) rilevi e scarichi automaticamente link a CR Markdown generati da Copilot, (2) alleghi e invii automaticamente context-out Markdown generati da un tool locale e (3) alleghi e invii automaticamente report ToLlm, mantenendo obbligatorio il clic umano sul link per scaricare qualunque ZIP di modifica del repository? Sono previste restrizioni su UI automation, eventi sintetici, lettura del DOM, limiti di frequenza, uso di sessioni/cookie o applicazioni embedded? In caso di violazione sono previsti avvisi, throttling o sospensione, e con quali procedure?

Una risposta positiva dovrebbe identificare esplicitamente le **tre automazioni**: una generica autorizzazione all'uso di WebView2 o all'RPA di Office non sarebbe sufficiente.

## 10. Criteri di ripresa del progetto

1. Chiarimento delle condizioni di accesso per il provider prescelto, o passaggio a LLM locale.
2. Recupero del codice TAI-GUI e verifica dell'implementazione effettiva del transport.
3. Test con fixture locali e chat simulata, senza automatizzare un account reale durante la verifica dei permessi.
4. Test end-to-end: CR -> context-out -> risposta -> ZIP manuale -> ToLlm automatico.
5. Test di fallback a TurboAI liscio, errori di upload, duplicati, retry, sessione scaduta, disconnessione, interruzione e recupero.
6. Garanzia che nessun ZIP venga scaricato automaticamente e che nessuna modifica al repository sia attivata prima del gate umano previsto.
7. Protezione di credenziali, cookie, allegati e dati aziendali; audit locale privo di segreti.

---

**Nota di accuratezza:** questo documento registra requisiti e risultati di una ricerca pubblica, non costituisce un parere legale né un'autorizzazione di Microsoft o Capgemini. Non afferma che il progetto sia vietato, né che l'assenza di un divieto pubblico escluda conseguenze sull'account.
