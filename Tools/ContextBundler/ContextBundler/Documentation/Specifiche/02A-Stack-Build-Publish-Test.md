---
title: Allegato 02A — Stack, Build, Publish, Test, Benchmark e Convenzioni CRLF/LF/UTF-8
copyright: "© 2026 Stefano Vesco (IK0VCK) - CatSW. All rights reserved."
author: IK0VCK
type: technical-specs-attachment
product: Turbo-AI Tools
solution: ContextBundler
project: ContextBundler
version: 1.7
updated: 2026-12-29
---
# Allegato 02A — Stack, Build, Publish, Test, Benchmark e Convenzioni CRLF/LF/UTF-8

Documento tecnico allegato a [02-Specifiche-Tecniche.md](./02-Specifiche-Tecniche.md). Raccoglie le specifiche verificate sui file di soluzione, build, publish, test, dipendenze, convenzioni di encoding/terminatori di riga e benchmark comparativi (tutti i percorsi sono relativi alla radice della solution `Tools/ContextBundler/`).

---

## 1. Configurazione della solution e di MSBuild condivisa

### 1.1 Solution (`ContextBundler.slnx`)

La solution adotta il formato XML `.slnx` con due progetti (`ContextBundler/ContextBundler.csproj` e `ContextBundler.Tests/ContextBundler.Tests.csproj`).

### 1.2 Proprietà condivise (`Directory.Build.props`)

Il file `Directory.Build.props` centralizza le cartelle di build e artefatti sotto `artifacts\` accanto alla solution:

| Proprietà MSBuild | Valore configurato | Effetto osservato |
|---|---|---|
| `ArtifactsRoot` | `$(MSBuildThisFileDirectory)artifacts\` | Radice condivisa per tutti gli output di build e pacchetti |
| `BaseOutputPath` | `$(ArtifactsRoot)bin\$(MSBuildProjectName)\` | Binari compilati per progetto |
| `BaseIntermediateOutputPath` | `$(ArtifactsRoot)obj\$(MSBuildProjectName)\` | File intermedi per progetto |
| `PublishDir` | `$(ArtifactsRoot)publish\` | Directory di publish predefinita (sovrascritta dal profilo `FolderProfile.pubxml`) |
| `PackageOutputPath` | `$(ArtifactsRoot)packages\` | Eventuale output pacchetti NuGet |
| `AppendTargetFrameworkToOutputPath` | `false` | Omette il segmento `net11.0` dal percorso output |
| `AppendRuntimeIdentifierToOutputPath` | `false` | Omette il segmento RID dal percorso output standard |
| `RepositoryPath` / `RestorePackagesPath` | `$(NuGetPackageRoot)` (condizionale se vuoto) | Riferimento al cache locale NuGet |

`Directory.Build.props` non definisce `TargetFramework` né `Nullable` / `ImplicitUsings`, che restano dichiarati nei singoli `.csproj`.

---

## 2. Configurazione dell'eseguibile (`ContextBundler`)

### 2.1 Proprietà di progetto (`ContextBundler/ContextBundler.csproj`)

| Proprietà / Elemento | Valore | Note tecniche |
|---|---|---|
| SDK | `Microsoft.NET.Sdk` | Progetto console standard .NET |
| `OutputType` | `Exe` | Eseguibile CLI |
| `TargetFramework` | `net11.0` | `.NET 11` (STS; `LangVersion` non impostato esplicitamente) |
| `ImplicitUsings` | `enable` | Direttive `using` implicite di SDK |
| `Nullable` | `enable` | Analisi statica nullability attiva |
| `RootNamespace` | `ContextBundler` | Namespace radice dei moduli applicativi |
| `AssemblyVersion` / `FileVersion` | `1.7.0.0` | Letto a runtime da `BundleHeaderBuilder.Build` via `Assembly.GetExecutingAssembly().GetName().Version` |
| `PublishAot` | `True` | Abilita compilazione Native AOT |
| `InternalsVisibleTo` | `ContextBundler.Tests` | Espone i tipi `internal` al progetto di test per chiamate dirette senza processo esterno |
| `None Update="appsettings.json"` | `CopyToOutputDirectory=PreserveNewest`, `CopyToPublishDirectory=PreserveNewest` | Copia `appsettings.json` accanto all'eseguibile in build e publish (incluso `PublishAot`) |

### 2.2 Profilo di pubblicazione (`ContextBundler/Properties/PublishProfiles/FolderProfile.pubxml`)

File di profilo locale non tracciato in Git:

| Proprietà | Valore | Note |
|---|---|---|
| `Configuration` | `Release` | Configurazione di rilascio |
| `Platform` | `Any CPU` | Piattaforma MSBuild |
| `PublishDir` | `<percorso locale assoluto>\artifacts\publish\win-x64\` | Percorso assoluto locale hardcoded sulla macchina di sviluppo; sovrascrive `$(PublishDir)` di `Directory.Build.props` |
| `PublishProtocol` / `_TargetId` | `FileSystem` / `Folder` | Pubblicazione su cartella locale |
| `TargetFramework` | `net11.0` | Target runtime `.NET 11` |
| `RuntimeIdentifier` | `win-x64` | Target esclusivo Windows x64 |
| `SelfContained` | `true` | Distribuzione autonoma senza runtime preinstallato |
| `PublishSingleFile` | `true` | Presente nel profilo insieme a `PublishAot=True` nel `.csproj`; build e publish su `net11.0` verificati senza warning |
| `PublishReadyToRun` | `false` | ReadyToRun disabilitato |

---

## 3. Configurazione dei test (`ContextBundler.Tests`)

### 3.1 Proprietà, runner e copertura (`ContextBundler.Tests/ContextBundler.Tests.csproj`)

| Proprietà / Elemento | Valore | Note tecniche |
|---|---|---|
| `TargetFramework` | `net11.0` | `.NET 11` |
| `OutputType` | `Exe` | Eseguibile standalone per `Microsoft.Testing.Platform` |
| `IsPackable` | `false` | Non destinato a pacchettizzazione |
| `PlatformTarget` | `x64` | Architettura esplicita `x64` (non `PublishAot`) |
| `UseMicrosoftTestingPlatformRunner` | `true` | Attiva il runner nativo `Microsoft.Testing.Platform` di xUnit v3 |
| `TestingPlatformDotnetTestSupport` | `true` | Abilita il supporto per `dotnet test` (richiede però opt-in MTP in `global.json` o `DOTNET_TEST_RUNNER`, non configurati nella solution) |
| `ProjectReference` | `..\ContextBundler\ContextBundler.csproj` | Accesso diretto ai servizi `internal` (`BundleGenerator`) |
| `None Include="Golden\**\*"` | `CopyToOutputDirectory=PreserveNewest` | Copia tutte le fixture golden (inclusa `testo-italiano.txt`, rimossa la precedente esclusione `Never`) accanto al binario in `AppContext.BaseDirectory/Golden/` |

- **Comando di esecuzione verificato su `.NET 11` SDK** (dalla radice `Tools/ContextBundler/`): `dotnet run --project ContextBundler.Tests`.
- **Conteggio casi di test verificato nei sorgenti (`46` casi totali, `46/46` verdi)**:
  - `ContextBundler.Tests/GoldenFileBundleTests.cs`: `15` `[Fact]`.
  - `ContextBundler.Tests/BundleReportingTests.cs`: `5` `[Fact]` + `13` `[InlineData]` = `18` casi (include i 2 test aggiunti per `<session_directive>` e JSON con range).
  - `ContextBundler.Tests/PathContainmentTests.cs`: `3` `[Fact]` + `10` `[InlineData]` = `13` casi.

### 3.2 Dipendenze NuGet e BCL

| Progetto | Dipendenza | Versione / Tipo | Scopo nel progetto |
|---|---|---|---|
| `ContextBundler` | Nessun `PackageReference` | BCL `.NET 11` | `System.Security.Cryptography` (`SHA256`), `System.Text.Json` / `Nodes` (`JsonDocument`, `JsonNode`), `System.Text.RegularExpressions` (`[GeneratedRegex]`), `System.Diagnostics` (`Process`), `System.Reflection` (`Assembly`) |
| `ContextBundler.Tests` | `xunit.v3` | `4.0.4` (NuGet) | Framework di unit/golden testing (`[Fact]`, `[Theory]`, `Assert`) |
| `ContextBundler.Tests` | `xunit.runner.visualstudio` | `4.0.2` (`PrivateAssets="all"`) | Integrazione runner Visual Studio / VSTest |
| `ContextBundler.Tests` | `Microsoft.NET.Test.Sdk` | `18.13.0` (NuGet) | Infrastruttura SDK di test .NET |

---

## 4. Schema tecnico di `appsettings.json` e configurazione ambiente

### 4.1 `ContextBundler/appsettings.json`

File copiato in `AppContext.BaseDirectory` e rigenerato da `SessionDirectiveConfig.Load` (con `\n` e UTF-8 senza BOM) se assente:

```json
{
  "SessionDirective": {
    "Enabled": true,
    "DirectiveLines": [
      "Read this bundle's governance, info_next_task.md, and the attached skill in full before asking for anything else.",
      "If the state is clear (no material contradiction), proceed directly per the skill contract - do not wait for a \"go\" or ask for confirmation.",
      "If something is missing or genuinely ambiguous, name the exact missing value or decision and request only that."
    ]
  }
}
```

### 4.2 Variabile d'ambiente e precedenza risoluzione Base64

| Sorgente | Tipo / Valore | Priorità | Note tecniche (`ContextBundler/Program.cs`) |
|---|---|---|---|
| Flag `--base64` | Flag CLI booleano | 1 (massima) | Imposta `toBase64 = true`, `base64Source = "cli"` |
| `TURBOAI_CONTEXTBUNDLER_OUTPUT_BASE64` | Env var stringa (`true` / `false`) | 2 | Letta con `Environment.GetEnvironmentVariable`, `Trim()` + `bool.TryParse`; valori diversi da booleano ricadono sul default senza log |
| Default applicativo | `false` | 3 (minima) | Imposta `toBase64 = false`, `base64Source = "default"` |

---

## 5. Convenzioni CRLF / LF / UTF-8: policy vs stato reale

### 5.1 Policy dichiarate in `.gitattributes` e `.editorconfig`

*(Regole acquisite dai file di repository e non re-ispezionate in questa revisione.)*

| Estensione / Scope | `.gitattributes` | `.editorconfig` |
|---|---|---|
| `*` (default globale) | `text=auto eol=crlf` | `charset = utf-8`, `end_of_line = crlf`, `insert_final_newline = true` |
| `*.cs` | `text eol=crlf` | Eredita `crlf` da `[*]`, indentazione 4 spazi |
| `*.props`, `*.targets`, `*.xml`, `*.config`, `*.ps1`, `*.txt`, `*.sln`, `*.slnx` | `text eol=crlf` | Eredita `crlf` da `[*]` |
| `*.md`, `*.json`, `*.py` | `text eol=lf` | `end_of_line = lf` esplicito |
| `*.yml`, `*.yaml` | `text eol=lf` | Eredita `crlf` in `.editorconfig` (non ha sezione dedicata; `.gitattributes` impone `lf`) |

### 5.2 Stato effettivo verificato su disco (file ispezionati nella revisione corrente)

| Gruppo di file | BOM UTF-8 | Terminatori di riga osservati | Conformità a `.gitattributes` / `.editorconfig` |
|---|---|---|---|
| `ContextBundler/Documentation/00-Indice-Documentazione.md`, `Documentation/Specifiche/02*.md`, `Benchmarks/bench_contextbundler.py` | Assente | `LF` | Conforme |
| `ContextBundler/ContextBundler.csproj`, `ContextBundler.Tests/ContextBundler.Tests.csproj` | Assente | `CRLF` | Conforme |
| `ContextBundler/Properties/PublishProfiles/FolderProfile.pubxml` | Presente (`UTF-8 BOM`) | `CRLF` | EOL conforme; presente BOM |
| `Directory.Build.props` | Presente (`UTF-8 BOM`) | `mixed` (`31 CRLF`, `1 CR`) | Non conforme (BOM e `1 CR` isolato) |
| `ContextBundler/Services/BundleHeaderBuilder.cs`, `FileBlockBuilder.cs`, `ContextBundler.Tests/BundleReportingTests.cs` | Assente | `CRLF` | Conforme |
| `ContextBundler/Constants/BundleFormatConstants.cs` | Assente | `mixed` (`42 CRLF`, `64 LF`) | Non conforme (EOL misti) |
| Altri `.cs` ispezionati (`Program.cs`, `SmartAssFileResolver.cs`, `GitInfoProvider.cs`, `BundleGenerator.cs`, `JsonValidator.cs`, `SessionDirectiveBuilder.cs`, `SessionDirectiveConfig.cs`, `SecretScanner.cs`, `FileTypeClassifier.cs`, `EncodingDiagnostics.cs`, `EntryParser.cs`, `BundleWarnings.cs`, `GoldenFileBundleTests.cs`, `PathContainmentTests.cs`) | Assente | `LF` | Non conforme alla regola `CRLF` per `*.cs` |

*(Non re-ispezionati su disco in questa revisione: `ContextBundler.slnx`, `ContextBundler/appsettings.json`, `ContextBundler/Models/BundleResult.cs`, `FileRange.cs`, `ProcessedFile.cs`, `ContextBundler/Services/LiteralControlSequenceScanner.cs`, `MarkdownFenceScanner.cs` e gli altri `.md`.)*

---

## 6. Suite di benchmark, tabelle comparative e verdetto sull'upgrade

### 6.1 Specifiche del benchmark riproducibile (`Benchmarks/bench_contextbundler.py`)

- **Invocazione**: `python Tools/ContextBundler/Benchmarks/bench_contextbundler.py <exe> [--runs 30] [--passes 2] [--report FILE.md] [--outputs DIR] [--reference DIR]` (vincoli CLI: `--runs >= 15`, `--passes >= 1`; rimuove `TURBOAI_CONTEXTBUNDLER_OUTPUT_BASE64` dall'ambiente).
- **Generazione dataset deterministica** (`SEED = 20261228`, radice temporanea fissa `%TEMP%\contextbundler-bench`):
  - `floor`: `1` file (`0` KB)
  - `small`: `10` file da `10` KB
  - `medium`: `50` file da `20` KB
  - `medium-git`: `50` file da `20` KB in repository Git dedicato (inizializzato con `git init` / `add` / `commit`)
  - `large`: `1000` file da `16` KB
  - Ciascun dataset viene eseguito sia in testo sia con `--base64` (`10` casi totali). Mix ciclico `.cs`/`.json`/`.md`/`.txt`, metà file con `CRLF`, file indice `2` con `UTF-8 BOM`, e ogni decimo file (`n % 10 == 4`) richiesto con doppio range `:2-20,30-40`. I casi non-git eseguono fuori repository Git pagando comunque il tentativo fallito di invocare `git`.
- **Criteri di misura e confronto**: per ogni caso e passata esegue `1` warmup scartato + `N` run misurati con `time.perf_counter()` (mediana, `p95`, scarto percentuale tra mediane con soglia rumore `10%`); su Windows rileva il picco working set (`peak_ws` tramite `GetProcessMemoryInfo` in `psapi.dll`) del solo processo eseguibile, figli `git` esclusi. La funzione `normalize` verifica l'identicità degli output (tra passate e rispetto a `--reference`) decodificando Base64 se attivo ed escludendo le sole righe dinamiche dell'header (`# Generated:`, `# ContextBundler V` e blocco `# git log -1` + righe `#` contigue).

### 6.2 Confronto `net10.0` vs `net11.0` Native AOT

Ambiente di riferimento riportato nei benchmark (`Benchmarks/Baseline-net10.md` e `Benchmarks/Confronto-net11.md`): AMD Ryzen 9 5900X (12 core / 24 thread), RAM 63.9 GB, Windows 11 (`Windows-11-10.0.26300-SP0`), SDK `11.0.101`, Python `3.15.3`.

Sessione di confronto alternata (`net10, net11, net11, net10`, `30` run per caso e passata, rumore massimo tra passate `2.7%`, eseguibile `2825216 -> 2845696` byte, `+0.7%`, output testo/Base64 identici, test `net11.0` verdi):

| Caso | `net10.0` ms (P1 / P2) | `net11.0` ms (P1 / P2) | Delta mediana | `net10.0` MiB | `net11.0` MiB |
|---|---:|---:|---:|---:|---:|
| `floor` | 70.0 / 71.3 | 72.2 / 71.4 | +1.6% | 12.6 | 12.7 |
| `floor-b64` | 70.0 / 71.2 | 72.3 / 71.3 | +1.7% | 12.6 | 12.7 |
| `small` | 73.4 / 74.9 | 75.9 / 73.9 | +1.0% | 14.2 | 14.2 |
| `small-b64` | 73.8 / 75.0 | 74.9 / 74.3 | +0.3% | 14.5 | 14.6 |
| `medium` | 93.7 / 95.1 | 86.7 / 87.5 | -7.7% | 26.3 | 26.4 |
| `medium-b64` | 95.6 / 97.0 | 88.0 / 88.8 | -8.2% | 29.1 | 29.2 |
| `medium-git` | 101.6 / 102.8 | 96.0 / 95.4 | -6.4% | 26.3 | 26.4 |
| `medium-git-b64` | 103.3 / 104.4 | 96.7 / 96.4 | -7.0% | 29.1 | 29.2 |
| `large` | 416.7 / 421.1 | 296.0 / 296.0 | -29.3% | 111.4 | 111.5 |
| `large-b64` | 441.5 / 442.6 | 309.5 / 310.0 | -29.9% | 164.8 | 164.9 |

*(La baseline estesa `net10.0` con i valori `p95` per tutti i 10 casi è conservata in `Benchmarks/Baseline-net10.md`.)*

### 6.3 Confronto `net11.0` Native AOT prima e dopo le micro-ottimizzazioni

Interventi verificati nei sorgenti (`GitInfoProvider.RunGitAsync` parallelo con drenaggio `stderr` in `BundleHeaderBuilder.Build`; parse JSON unico per `.json` senza range in `FileBlockBuilder.Build`; trim in-place di `fileBlocks` per `<session_directive>` in `BundleGenerator.Generate`). Misure finali su `net11.0` AOT (media delle mediane P1/P2 sui 6 casi misurati; `floor-b64`, `small`, `small-b64`, `medium-git-b64` non inclusi in questo set di misura):

| Caso | `net11.0` prima (ms) | `net11.0` dopo (ms) | Delta assoluto | Delta % |
|---|---:|---:|---:|---:|
| `floor` | 71.2 | 48.8 | -22.4 ms | -31.5% |
| `medium` | 85.7 | 63.9 | -21.8 ms | -25.4% |
| `medium-b64` | 87.0 | 65.2 | -21.8 ms | -25.1% |
| `medium-git` | 93.8 | 69.1 | -24.7 ms | -26.3% |
| `large` | 291.6 | 265.5 | -26.1 ms | -9.0% |
| `large-b64` | 304.2 | 278.0 | -26.2 ms | -8.6% |

- **Effetti collaterali osservati**: eseguibile AOT `2845696 -> 3108864` byte (`+9.2%` rispetto a `net11.0` pre-ottimizzazioni; `+10.0%` rispetto a `net10.0`); picco memoria `+0.2` / `+0.3` MiB; output identici (`bench --reference` e casi `session_directive`); suite di test `46/46` verdi.

### 6.4 Verdetto sull'upgrade a `.NET 11`

- **Decisione**: **si mantiene `net11.0` (Native AOT)**.
- **Motivazione tecnica**: nessuna regressione funzionale (output identici su testo, Base64 e `<session_directive>`; `46/46` test verdi; build e publish senza warning); miglioramento netto sui carichi medi e grandi già col solo cambio di runtime (`-6.4%`..`-8.2%` su `medium`, `-29.3%`..`-29.9%` su `large`) e ulteriore riduzione delle latenze dopo le micro-ottimizzazioni (`-21.8`..`-26.2` ms sull'insieme dei casi misurati), a fronte di un aumento contenuto di binario (`3108864` byte) e memoria (`+0.2`..`+0.3` MiB).
- **Vincolo di supporto**: `.NET 11` è **STS** mentre `.NET 10` è **LTS**; l'upgrade non estende il periodo di supporto a lungo termine del runtime.
