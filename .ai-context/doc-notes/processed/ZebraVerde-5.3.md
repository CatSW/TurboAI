tid: 5.3
## Cosa cambia
Il Core carica e valida i profili provider JSON (schema v1) da due cartelle e li ricarica a caldo (debounce 500 ms, evento ProfilesChanged), senza ricompilare né ripubblicare.
## Per chi
both
## File e comandi toccati
ProviderProfileLoader, ProviderProfileParser, ProviderProfile (Core); ShellOptions (BundledProvidersDir, UserProvidersDir); TAIGUI.csproj (copia providers/*.json in output); providers/_template.json; test ProviderProfileLoaderTests.
## Decisioni e motivo
Cartelle: providers accanto all'eseguibile e %LOCALAPPDATA%\TAIGUI\providers; a parità di nome file vince la seconda, ma se la copia utente è invalida resta la bundled e l'errore è riportato (nessun profilo sparisce a metà modifica). Chiavi sconosciute = errore (schema v1 chiuso, novità = schemaVersion 2). Selettori CSS solo non vuoti, regex validate con Regex .NET. Default dei selettori generici, da raffinare in 5.9. Nome file con prefisso "_" = template (IsTemplate), caricato ma non selezionabile. Un file rotto non blocca gli altri.
## Documenti da aggiornare
Changelog TAIGUI (delta già applicato); TDM e architettura shell se descrivono i profili provider.
