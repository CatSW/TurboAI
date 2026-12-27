tid: 5.1
## Cosa cambia
Nuova solution TAIGUI in `Tools/TAIGUI` (Core senza UI, shell WPF con WebView2, test xunit.v3) e launcher `.turbo-ai/taigui.cmd`.
## Per chi
Sviluppatore.
## File e comandi toccati
`Tools/TAIGUI/` (Directory.Build.props, TAIGUI.Core, TAIGUI, TAIGUI.Tests, TAIGUI.slnx) e `.turbo-ai/taigui.cmd`, che inoltra alla shell gli argomenti extra (es. `--selftest-start`). `.gitignore` invariato: `artifacts/` era già ignorato.
Publish: `dotnet publish Tools\TAIGUI\TAIGUI\TAIGUI.csproj -c Release -r win-x64 --self-contained false`.
Test: `Tools\TAIGUI\artifacts\bin\TAIGUI.Tests\Release\TAIGUI.Tests.exe`; `dotnet test` non funziona con xunit.v3 su SDK 10+ senza opt-in a Microsoft.Testing.Platform.
## Decisioni e motivo
Artefatti in `Tools/TAIGUI/artifacts` (schema di ContextBundler). User data di WebView2 in `%LOCALAPPDATA%\TAIGUI\WebView2`, mai dentro il repo. `Microsoft.Web.WebView2` 1.0.4370.26 (ultima stabile), inizializzato esplicitamente in `Loaded` (senza chiamata esplicita il selftest andava in timeout). Niente Native AOT (WPF non lo supporta). ContextBundler invariato (net10.0).
## Documenti da aggiornare
Nessuno in questo task.
