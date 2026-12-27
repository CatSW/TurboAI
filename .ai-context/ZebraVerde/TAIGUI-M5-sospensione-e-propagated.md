# TAIGUI (M5) — Archivio sospensione, stato tecnico e `propagated` `5.x`

- **Data sospensione/congelamento:** `2026-12-27`
- **Ultimo commit prima dello stop:** `b3d9d64 [TAI-ZebraVerde-5.9.1] - TAIGUI e relativa milestone ZebraVerde-M5 sono stati sospesi e congelati!`
- **Changelog collegati:** `Documentation/Changelog.md` (`## [Unreleased]` — `Deprecated` + avviso in testa) e `Tools/TAIGUI/TAIGUI/Documentation/Changelog.md`
- **Stato del codice:** `Tools/TAIGUI/` resta nel repository come codice non mantenuto; launcher `.turbo-ai/taigui.cmd`.

## 1. Motivo della sospensione

Lo sviluppo di `TAIGUI` (automazione DOM/upload/invio su chat web consumer tramite `WebView2`) e il resto della milestone `M5` (`5.9.2`–`5.16`) sono stati sospesi e congelati per possibile violazione dei termini d'uso e delle policy anti-automazione:

- **Anthropic Consumer Terms** (`https://www.anthropic.com/legal/consumer-terms`): vietano l'accesso automatizzato a `claude.ai` tramite bot/script salvo API key o permesso esplicito.
- **Google Terms** (`https://policies.google.com/terms`, in vigore dal `2026-07-30`) e **`robots.txt` di AI Studio** (`https://aistudio.google.com/robots.txt`, letto il `2026-12-27`): escludono `/app` e `/prompts/` (`Allow /prompts/new_chat`).
- **Nota operativa:** tali limiti nascono contro crawler ed usi intensivi, non contro un uso assistito sul free-tier limitato dai token, ma per come sono formulati espongono l'account al rischio di ban.

## 2. Stato dei task `M5` al momento dello stop

### Task chiusi (preservati nel piano e su Git)
- **TAIGUI:** `5.0`, `5.1`, `5.2`, `5.3`, `5.4`, `5.4.1`, `5.5`, `5.6`, `5.7`, `5.8`, `5.9` (parziale, commit `5c39efc`), `5.9.1` (fix `Uploader` per evento `change`, commit `66b1a27`).
- **Interventi trasversali sul framework TurboAI (extra-milestone):** `5.2.1` (fix attributi `BundleFormatVersion 3` in Canale C), `5.2.2` (modificabilità `tid` corrente in `plan-updater`/`plan-apply.py`), `5.5.1` (`aistudio-rename.py` + watcher v1.6), `5.5.2` (rilevamento canale e marker AI Studio in Canale C), `5.6.1` (propagazione automatica TDM 1.5).

### Task annullati (`RIP`)
- `5.9.2`: completamento calibrazione sul DOM reale (download su Claude e chiusura di `5.9`).
- `5.10`: canale read-only automatico (`ContextOutGuard`, `AutomationStep`, `ReadOnlyChannel`, `--selftest readonly`).
- `5.11`: iniezione `aux-skills` dal pannello (`AuxSkillCatalog`).
- `5.12`: canale write 1-Click e ritorno `ToLlm` (`WriteChannel`, `--selftest write`).
- `5.13`: modalità `Full Autopilot` con guardie e commit automatico.
- `5.14`–`5.15`: plug-in `documenter:shell-desktop` e guida `Documentation/TAIGUI.md`.
- `5.16`: consolidamento TDM/Changelog di fine `M5` (la parte relativa a TurboAI `5.5.1`, `5.5.2`, `5.6.1` e alle parti completate di `M5` è stata spostata al task `6.1` di `M6`).

### Artefatti e note esistenti
- Doc-notes in `.ai-context/doc-notes/`: `5.1.md`, `5.3.md`, `5.5.md`, `5.5.1.md` (i dettagli raccolti durante `5.9` sono nel testo del task `5.9.2` in `.ai-context/Piano-Multi-Task.md`).
- Profilo locale calibrato durante `5.9`: `%LOCALAPPDATA%\TAIGUI\providers\claude.json` (selettori osservati riportati nel task `5.9.2`).

## 3. Contenuto integrale di `.ai-context/propagated/zebra-verde-5.*.md`

### 3.1 File specifici di TAIGUI (`5.3`–`5.8`)

#### `.ai-context/propagated/zebra-verde-5.3.md`
```markdown
tid: 5.3
plan: zebra-verde
## TO 5.7, 5.9
- Schema v1 dei profili provider (`ProviderProfileParser`), chiuso: una chiave sconosciuta è un errore, ogni novità richiede `schemaVersion` 2. Chiavi radice: `schemaVersion`, `providerName`, `chatUrl`, `allowedHosts`, `downloadDetection`, `uploadMechanism`, `promptControls`, `autoSendText`, `timeouts`. Obbligatorie: `schemaVersion`, `providerName`, `chatUrl`; tutte le altre hanno un default.
- `allowedHosts`: lista non vuota di host, portati in minuscolo e senza duplicati; se manca vale l'host di `chatUrl`. Il confronto in `ApprovalPolicy.IsHostAllowed` è esatto e senza distinzione di maiuscole.
- `autoSendText`: testo inviato con l'allegato, default `Allegato.`.
- `timeouts` (millisecondi, interi maggiori di zero): `stepMs` 8000, `streamEndDebounceMs` 1200, `artifactGraceMs` 4000.
- Altri default: `uploadMechanism.fileInputSelector` = `input[type="file"]`, `promptControls.inputSelector` = `textarea`, `promptControls.sendSelector` = `button[type="submit"]`. Opzionali (null se assenti): `uploadMechanism.openUploadSelector`, `promptControls.streamingIndicatorSelector`, `promptControls.completedIndicatorSelector`. I selettori CSS sono solo controllati come stringhe non vuote; le regex di `downloadDetection.attributePatterns` sono validate con Regex .NET. I default dei selettori generici vanno raffinati in 5.9.
- Cartelle: `providers` accanto all'eseguibile e `%LOCALAPPDATA%\TAIGUI\providers`; a parità di nome file vince la seconda, ma se è invalida resta la bundled e l'errore è riportato. Un file il cui nome inizia con `_` è un template (`IsTemplate`): caricato, non selezionabile. Ricarica a caldo con debounce di 500 ms ed evento `ProfilesChanged`; un file rotto non blocca gli altri.
```

#### `.ai-context/propagated/zebra-verde-5.4.md`
*(Nota: `5.9.1` ha successivamente aggiornato la verifica di `Uploader.UploadAsync` tramite listener sull'evento `change` e polling fino a 3 s, fermandosi senza ritentare se CDP accetta ma manca evidenza.)*
```markdown
tid: 5.4
plan: zebra-verde
## TO 5.9, 5.10, 5.11, 5.12
- Variante CDP funzionante: `nodeId` (`DOM.getDocument`, `DOM.querySelector`, poi `DOM.setFileInputFiles` con `files` e `nodeId`), senza `DOM.enable`. `--selftest upload` la verifica su file fino a 25 MiB.
- `DOM.enable` non serve. Resta nel fallback di `Uploader`, che prova in ordine `nodeId`, `nodeId+DOM.enable`, `objectId`, `objectId+DOM.enable` e si ferma alla prima variante che popola davvero l'input; una volta chiamato, `DOM.enable` resta attivo per la sessione CDP.
- `Uploader.UploadAsync(string cssSelector, string absolutePath)` (shell, `internal`) restituisce `UploadResult(bool Success, string? Variant, IReadOnlyList<string> Attempts)`. Il percorso deve essere assoluto e il file esistere (`ArgumentException`, `FileNotFoundException`); dopo la chiamata verifica dal DOM `files.length == 1` e il nome del primo file.
- Limite di dimensione osservato: nessuno fino a 25 MiB (`ShellOptions.MaxArtifactBytes`), il valore usato dalla prova informativa `LIMIT-PROBE` del selftest.
```

#### `.ai-context/propagated/zebra-verde-5.5.md`
```markdown
tid: 5.5
plan: zebra-verde
## TO 5.8, 5.10, 5.12, 5.13
- `ApprovalPolicy.Decide(ArtifactKind kind, ApprovalMode mode, bool hostAllowed, long sizeBytes, long maxArtifactBytes = ApprovalPolicy.MaxArtifactBytes)` restituisce `ApprovalDecision` (`AutoApprove`, `AskUser`, `Reject`, `PassThrough`). Regole in ordine: `ArtifactKind.Unknown` → `PassThrough`; host non consentito o `sizeBytes` oltre il massimo → `Reject` (dimensione negativa = ignota, qui mai rifiutata); `ContextRequest` → `AutoApprove`; ZIP e script → `AutoApprove` con `ApprovalMode.Autopilot`, `AskUser` con `OneClick`. `ApprovalMode`: `OneClick` (predefinito) e `Autopilot` (selezionabile da 5.13). `ApprovalPolicy.MaxArtifactBytes` = 25 MiB; `ApprovalPolicy.IsHostAllowed(string? sourceUri, IEnumerable<string>? allowedHosts)` confronta l'host in modo esatto, senza distinzione di maiuscole.
- `PendingArtifact(string Path, ArtifactKind Kind, long SizeBytes, IReadOnlyList<string> Entries)` (record, Core): file nella cartella pending con il nome originale; `Entries` sono i nomi delle voci di uno ZIP (mai estratto), vuoto per gli altri tipi.
- `DownloadInterceptor` (shell, `internal`, `IDisposable`, da usare dal thread UI): costruttore `(CoreWebView2 core, ShellOptions options)`; proprietà `Mode` (`ApprovalMode`, predefinita `OneClick`) e `ActiveProfile` (`ProviderProfile?`: senza profilo nessun host è consentito e gli artefatti riconosciuti vengono rifiutati).
- Eventi: `EventHandler<PendingArtifact> ArtifactPending` (artefatto completo in attesa di decisione) ed `EventHandler<ArtifactRejection> ArtifactRejected`, con `ArtifactRejection(string FileName, string Reason)` e `Reason` uguale a `host not allowed` oppure `too large`.
- Metodi: `string Approve(PendingArtifact artifact)` sposta il file in `ShellOptions.DownloadsDir` (nome conservato, `-N` prima dell'estensione se occupato) e restituisce il percorso finale; `void Reject(PendingArtifact artifact)` elimina il file. Entrambi lanciano `InvalidOperationException` se l'artefatto è sconosciuto o già gestito.
- Comportamento: la context-request approvata va direttamente in Downloads, dove il watcher Python prende il controllo; mai estrarre né eseguire. Un auto-approvato che a download completato supera il limite viene eliminato e segnalato con `ArtifactRejected`. Nome non riconosciuto = comportamento predefinito del browser. Selftest: `--selftest download --downloads <cartella temporanea>`.
```

#### `.ai-context/propagated/zebra-verde-5.6.md`
```markdown
tid: 5.6
## TO 5.10, 5.12, 5.13
- `ContextOutWatcher(string turboAiDir, WatcherTiming? timing = null, TimeProvider? timeProvider = null)`; `ContextOutWatcher.Create(ShellOptions)` osserva `<root>/.turbo-ai`; `StartWatching()` (lancia se la cartella manca; ripetuto è no-op) e `Dispose()`.
- Evento `EventHandler<ContextOutReadyEventArgs> ContextOutReady`: proprietà `FilePath` (percorso completo di `context-out-<X>.md`) e `RequestName` (`context-request-<X>.md`). Solo eventi in tempo reale: i file già presenti all'avvio non vengono notificati.
- `ToLlmWatcher(string downloadsDir, WatcherTiming? timing = null, TimeProvider? timeProvider = null)`; `ToLlmWatcher.Create(ShellOptions)` usa `ShellOptions.DownloadsDir`. Osserva solo `ToLlm.txt` (in Downloads il nome non alterna mai: `tick-tack.cmd` copia in `.turbo-ai\<timestamp>-ToLlm.txt` e non rinomina l'originale).
- Evento `EventHandler<ToLlmUpdatedEventArgs> ToLlmUpdated`: `FilePath`, `Text` (intero contenuto, UTF-8 oppure UTF-16 con BOM), `Result`. Un `ToLlm.txt` vuoto (gli script lo troncano prima di scrivere) non genera evento. `aaa-startup-llm-session.cmd` appende `READY :)` a ToLlm.txt: genera un evento con `Result` `Unknown`.
- Entrambi gli eventi arrivano su thread del pool: chi si iscrive deve rientrare nel thread UI e non deve lanciare eccezioni (un'eccezione del gestore viene ingoiata).
- Stabilità del file: `WatcherTiming.Default` = 2 s senza variazioni di lunghezza e ora di ultima scrittura, sondaggio ogni 250 ms (come `from-llm-watcher.py`, che guarda solo la dimensione).
- `enum ToLlmResult { Unknown = 0, Ok, Failed }`: `Unknown` è il valore predefinito di proposito. `ToLlmResultParser.Parse(string?)`: vince l'ultima riga che inizia con `RISULTATO:`; `OK` dà `Ok`; `FAIL`, `FAIL (...)` danno `Failed`; qualsiasi altro valore, maiuscole diverse o nessuna riga dà `Unknown`.
- `IWatcherProbe.IsWatcherRunningAsync(CancellationToken cancellationToken = default)` restituisce `Task<bool>`; lancia `WatcherProbeException` quando non può rispondere (sconosciuto non equivale a "non in esecuzione"). Implementazione della shell: `WmiWatcherProbe` (WMI `Win32_Process`, `python.exe` con `from-llm-watcher.py` nella riga di comando, ripiego su `powershell.exe` con la stessa query di `aaa-startup-llm-session.cmd`); pacchetto `System.Management` 11.0.0. Regole di corrispondenza in `WatcherProbeRules` (Core).
## TO 5.13
- Soltanto `plan-apply.py` scrive la riga standard `RISULTATO: OK` / `RISULTATO: FAIL (...)` (ultima riga del suo ToLlm). Ogni altro ToLlm dà `ToLlmResult.Unknown`, quindi l'Autopilot richiede esplicitamente `Ok` e per quei ToLlm resta inattivo.
- Se uno script appende righe dopo un `RISULTATO:` precedente nello stesso file, l'ultima riga `RISULTATO:` presente vince comunque.
```

#### `.ai-context/propagated/zebra-verde-5.7.md`
```markdown
tid: 5.7
## TO 5.8, 5.9, 5.10
- Stati (`TAIGUI.Core.TurnState`): `Idle` (nessun turno, anche dopo un turno concluso con artefatto), `Streaming` (risposta in corso, oppure fine ancora in conferma con debounce e grace), `AwaitingUserDecision` (risposta finita senza artefatto: termina solo con `UserSubmitted`), `AutomationDegraded` (passthrough manuale fino a `Recovered`).
- Eventi (`TAIGUI.Core.TurnEvent`): `StreamingStarted`, `StreamingEnded`, `ArtifactDetected`, `UserSubmitted`, `Degraded`, `Recovered`. Collegamenti previsti nella shell, ancora da fare in MainWindow: `DomBridge.StreamingChanged(true)` a `StreamingStarted`, `DomBridge.StreamingChanged(false)` a `StreamingEnded`, `DomBridge.UserSubmitted` a `UserSubmitted`, `PromptDriver.Degraded` a `Degraded`. Nessuno solleva ancora `ArtifactDetected` (da `DownloadInterceptor` per i download classificati e per le corrispondenze di `downloadDetection`) né `Recovered`.
- API di `TurnStateMachine`: `new TurnStateMachine(ProviderTimeouts timeouts, TimeProvider? timeProvider = null)`, `TurnState Raise(TurnEvent)`, `TurnState Tick()`, `State`, `IsSettling`, `DateTimeOffset? NextDeadline`, `event EventHandler<TurnStateChangedEventArgs> StateChanged` (`Previous`, `Current`, `Trigger`; `Trigger` è null se il cambio è dovuto al tempo). Non ha timer e non è thread-safe: la shell deve chiamare `Tick()` quando raggiunge `NextDeadline` (es. `DispatcherTimer`) e usarla dal thread UI.
- Transizioni: da `Idle`, `StreamingStarted` va a `Streaming` e `Degraded` a `AutomationDegraded`, il resto è ignorato. In `Streaming`, `StreamingEnded` è confermato dopo `streamEndDebounceMs` senza `StreamingStarted` e da quel momento parte `artifactGraceMs` (attesa totale dal primo `StreamingEnded` = debounce + grace); un secondo `StreamingEnded` non riavvia l'orologio; `StreamingStarted` annulla fine e grace; un `ArtifactDetected` visto prima o durante la grace dà `Idle` appena la fine è confermata; senza artefatto allo scadere dà `AwaitingUserDecision`; `UserSubmitted` durante la conferma dà `Idle`, durante lo streaming è ignorato. Un artefatto dopo la grace è tardivo e ignorato. In `AwaitingUserDecision` solo `UserSubmitted` (a `Idle`) e `Degraded`; `StreamingStarted` è ignorato. In `AutomationDegraded` solo `Recovered` (sempre a `Idle`).
- Firma di `PromptDriver` (shell, `internal`): `new PromptDriver(CoreWebView2 core)`, `ProviderProfile? ActiveProfile { get; set; }`, `Task<PromptSendResult> SendAsync(string text, CancellationToken cancellationToken = default)`, `event EventHandler<PromptSendResult> Degraded`. `PromptSendResult(bool Sent, string? FailedStep, string? Detail)` con `PromptSendResult.Success`; `FailedStep` vale `fill`, `send-enabled` o `click`. Senza profilo attivo `SendAsync` lancia `InvalidOperationException`. Ogni passo è ritentato ogni 100 ms fino a `timeouts.stepMs`; allo scadere (o per errore non recuperabile `invalid-selector` o `unsupported-element`) restituisce il fallimento e solleva `Degraded`. `fill` sostituisce il contenuto dell'input (anche per `contenteditable`, con `selectAll` prima di `insertText`). `SendAsync` non verifica che la pagina abbia accettato il prompt: la conferma è il `user-submit` del bridge, che parte anche per i click del driver.
- Firma di `DomBridge` (shell, `internal`): `new DomBridge(CoreWebView2 core)`, `Task InstallAsync(ProviderProfile profile)` (script per ogni documento futuro, eseguito subito nella pagina corrente; una nuova chiamata sostituisce il bridge precedente), `event EventHandler<bool> StreamingChanged`, `event EventHandler UserSubmitted`, `Dispose()`. Accetta i messaggi solo se `ApprovalPolicy.IsHostAllowed(e.Source, allowedHosts)`. Lo script gira solo nel frame principale; `Enter` conta come invio solo con input non vuoto, senza Shift e fuori dalla composizione IME. Senza `streamingIndicatorSelector` non invia nessuno stato di streaming (la macchina resta in `Idle`): 5.9 deve decidere come gestirlo. Un `streamingIndicatorSelector` non valido fallisce in silenzio nel bridge.
- Script e messaggi (Core, `DomScripts`, puri e testati): `BuildBridgeScript(PromptControls, int throttleMs = 250)`, `BuildSetTextScript`, `BuildSendStateScript`, `BuildClickScript`, `ParseResult`, `TryParseBridgeMessage`; messaggi `{type:"state", streaming}` e `{type:"user-submit"}`; i selettori entrano negli script solo come configurazione JSON.
- Verifica dei test con SDK .NET 10: `dotnet test` sul csproj dei test fallisce (Microsoft.Testing.Platform richiede opt-in); gli script di verifica devono lanciare direttamente `Tools\TAIGUI\artifacts\bin\TAIGUI.Tests\Debug\TAIGUI.Tests.exe` (exit code 0 = PASS; a 5.7 sono 237 test).
```

#### `.ai-context/propagated/zebra-verde-5.8.md`
```markdown
tid: 5.8
## TO 5.9, 5.10, 5.11, 5.12, 5.13
- Controlli del pannello (x:Name in `Tools/TAIGUI/TAIGUI/MainWindow.xaml`): `WindowFrame` (Border della cornice, 6 px, ambra `#FFFFB000` quando `IsAwaitingUserDecision`), `Browser` (WebView2, colonna 0), `SidePanel` (colonna 1, 320 px), `AlertBanner`, `ProfileCombo`, `StateChannelText`, `StateRoleText`, `StateTidText`, `StateStatusText`, `WatcherIndicator`, `ModeOneClickRadio`, `ModeAutopilotRadio` (IsEnabled legato a `IsAutopilotAvailable`, oggi false), `PendingEmptyText`, `PendingList`, `LogList`.
- Punto di registrazione in `MainWindow.xaml.cs`: `InitializePanel(ShellOptions)` crea il `PanelViewModel` (`TAIGUI.Core`, DataContext della finestra) solo se `ShellOptions.SelfTest` e' null (i selftest con nome possiedono il proprio `DownloadInterceptor`) e avvia loader dei profili, monitor di `tai-state.json` e sonda del watcher ogni 15 s (`DispatcherTimer`); `AttachDownloadInterceptor()` crea il `DownloadInterceptor` quando WebView2 e' pronto (campo `_interceptor`, `Mode` non impostato) e collega `ArtifactPending` a `AddPending` e `ArtifactRejected` al log. I pulsanti sono `PendingItem.ApproveCommand` e `RejectCommand` (`RelayCommand`) e chiamano `Approve()` e `Reject()` tramite i delegati passati al costruttore del view-model.
- API del view-model per i task successivi: `AddLog(source, message)` (log da 500 righe), `AddPending(PendingArtifact)`, `ApplyProfiles(ProviderProfileLoadResult)`, `ApplyState(TaiStateReadResult)`, `RefreshWatcherAsync(CancellationToken)`, `SelectedProfile` con evento `SelectedProfileChanged(Profile, Navigate)` (`Navigate` e' true solo per la scelta dell'utente, false dopo una ricarica a caldo; `MainWindow` aggiorna `_interceptor.ActiveProfile` e naviga a `ChatUrl`). Ogni metodo che modifica lo stato passa dal delegato `post` del costruttore (la shell passa il dispatcher).
- Allerta: `IDisposable PanelViewModel.Attach(TurnStateMachine)` oppure `OnTurnStateChanged(previous, current, trigger)`. L'ingresso in `AwaitingUserDecision` imposta `IsAwaitingUserDecision` e solleva `AwaitingUserDecisionEntered` (la shell suona `SystemSounds.Exclamation` e chiama `WindowAlert.Flash`); l'uscita verso qualunque stato la azzera. Collegamento ancora da fare: la shell non crea la `TurnStateMachine`, non chiama `Tick()` a `NextDeadline` e non collega `DomBridge` e `PromptDriver`. Prima va sollevato `ArtifactDetected` dal `DownloadInterceptor`, altrimenti ogni risposta con artefatto darebbe un falso allarme.
- Modalita': `PanelViewModel.Mode` e' sempre `OneClick`, `TrySetMode(ApprovalMode.Autopilot)` restituisce false e `AutopilotTooltip` vale "disponibile dal task 5.13". 5.13 deve rendere disponibile `IsAutopilotAvailable`, impostare `DownloadInterceptor.Mode` (oggi non toccato) e non persistere la scelta.
- Avvio: `App.xaml.cs` costruisce `ShellOptions` anche all'avvio normale (il flag `--selftest-start` e' escluso dal parsing); una `--root` non valida mostra un dialog ed esce con codice 2, in `--selftest-start` solo stderr. Il bundle contiene solo `_template.json`, escluso dal selettore: i profili di prova stanno in `%LOCALAPPDATA%\TAIGUI\providers`. Test a fine 5.8: 290 (`TAIGUI.Tests.exe`).
```

### 3.2 File TurboAI framework (`5.5.2`, `5.6.1`) — in carico a `6.1`

Questi due file puntavano a `5.16` (annullato); il relativo allineamento di `TurboAI.md` e `Documentation/Changelog.md` confluisce nel task `6.1` di `M6`:

#### `.ai-context/propagated/zebra-verde-5.5.2.md`
```markdown
tid: 5.5.2
plan: zebra-verde
## TO 5.16
- Le voci di 5.5.1 e 5.5.2 sotto `## [Unreleased]` del changelog di TurboAI confluiscono nella sezione `## [1.6.0]`.
- La nota `.ai-context/doc-notes/5.5.1.md` (watcher di Downloads: `aistudio-rename.py`, marker per il nome file, whitelist `FromC-*.py` e `context-request-*.md`) alimenta `TurboAI.md`.
```

#### `.ai-context/propagated/zebra-verde-5.6.1.md`
```markdown
tid: 5.6.1
plan: zebra-verde
## TO 5.16
- La voce di 5.6.1 sotto `## [Unreleased]` del changelog di TurboAI (propagazione automatica dei valori tra task, TDM 1.5) e la voce sui percorsi espliciti `.turbo-ai/artifacts/tai-state.py` e `.turbo-ai/artifacts/extract-next-task.py` nelle skill dei canali `B`, `AB`, `C` e `default` confluiscono nella sezione `## [1.6.0]`.
- Il TDM passa da 1.4 a 1.5: l'azione 1 di 5.16 ("Il TDM resta 1.4 salvo che il documento indichi altro") va letta come TDM 1.5. Descrizione in `.turbo-ai/docs/TurboAI.md` §7.1.6, decisioni in `.ai-context/spec/tdm-1.5-propagazione.md`.
- `TDM-version` nel front matter di `TurboAI.md` è la versione del metodo: 1.5 dopo 5.6.1 (si incrementa solo per modifiche funzionali del metodo).
```

## 4. Ripresa futura (modelli locali o provider con permesso esplicito)

Se in futuro si riaprisse lo sviluppo di `TAIGUI` per **LLM locali** (es. Ollama, LM Studio, Open WebUI, vLLM su `localhost` / LAN senza vincoli ToS consumer né `robots.txt`) o per endpoint/UI espressamente autorizzati:

1. Verificare per prima cosa termini d'uso e `robots.txt` del target (regola `plan-definer`).
2. Creare un profilo JSON schema v1 in `providers/` per l'interfaccia locale target usando `Sonda DOM` + `Prova profilo` (già implementati in `5.9` e `5.9.1`).
3. Riprendere l'implementazione partendo dai contratti già pronti sopra (`5.3`–`5.8` + `5.9.1`):
   - `ContextOutGuard`, `AutomationStep`, `ReadOnlyChannel` (`ex 5.10`);
   - `AuxSkillCatalog` + menu pannello (`ex 5.11`);
   - `WriteChannel` + ritorno `ToLlm` (`ex 5.12`);
   - `Full Autopilot` con guardie su `RISULTATO: OK` (`ex 5.13`);
   - plug-in `documenter:shell-desktop` e `Documentation/TAIGUI.md` (`ex 5.14`–`5.15`).
