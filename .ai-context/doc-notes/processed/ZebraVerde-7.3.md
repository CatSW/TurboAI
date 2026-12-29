tid: 7.3
## Cosa cambia
ContextBundler 1.7.0 passa da net10.0 a net11.0 (C# 15), Native AOT; nessun nuovo comportamento.
## Per chi
both
## File e comandi toccati
I due csproj, EXPERT_KB.md, Changelog.md; FolderProfile.pubxml solo in locale (ignorato da git).
Test: `dotnet run --project ContextBundler.Tests` (44/44); build e publish senza warning.
## Decisioni e motivo
Pacchetti di test invariati (compatibili); MTP per `dotnet test` non configurato (fuori scope).
## Documenti da aggiornare
Riferimenti a .NET 10 in Documentation/: 02-Architettura.md, Specifiche/02, 02A, 02B (se presenti).
