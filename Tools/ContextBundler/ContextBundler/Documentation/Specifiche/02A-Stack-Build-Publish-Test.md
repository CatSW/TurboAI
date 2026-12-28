---
title: Allegato 02A — Stack, Build, Publish, Test e Convenzioni CRLF/LF/UTF-8
copyright: "© 2026 Stefano Vesco (IK0VCK) - CatSW. All rights reserved."
author: IK0VCK
type: technical-specs-attachment
product: Turbo-AI Tools
solution: ContextBundler
project: ContextBundler
version: 1.6
updated: 2026-12-28
---
# Allegato 02A — Stack, Build, Publish, Test e Convenzioni CRLF/LF/UTF-8

Documento tecnico allegato a [02-Specifiche-Tecniche.md](./02-Specifiche-Tecniche.md). Raccoglie le specifiche verificate sui file di soluzione, build, publish, test, dipendenze e convenzioni di encoding/terminatori di riga (tutti i percorsi sono relativi alla radice della solution `Tools/ContextBundler/`).

---

## 1. Configurazione della solution e di MSBuild condivisa

### 1.1 Solution (`ContextBundler.slnx`)

La solution adotta il formato XML `.slnx` e dichiara due progetti:

```xml
<Solution>
  <Project Path="ContextBundler/ContextBundler.csproj" />
  <Project Path="ContextBundler.Tests/ContextBundler.Tests.csproj" />
</Solution>
```

### 1.2 Proprietà condivise (`Directory.Build.props`)

Il file `Directory.Build.props` centralizza le cartelle di build e artefatti sotto `artifacts\` accanto alla solution:

| Proprietà MSBuild | Valore configurato | Effetto osservato |
|---|---|---|
| `ArtifactsRoot` | `$(MSBuildThisFileDirectory)artifacts\` | Radice condivisa per tutti gli output di build e pacchetti |
| `BaseOutputPath` | `$(ArtifactsRoot)bin\$(MSBuildProjectName)\` | Binari compilati per progetto |
| `BaseIntermediateOutputPath` | `$(ArtifactsRoot)obj\$(MSBuildProjectName)\` | File intermedi per progetto |
| `PublishDir` | `$(ArtifactsRoot)publish\` | Directory di publish predefinita (sovrascritta dal profilo `FolderProfile.pubxml`) |
| `PackageOutputPath` | `$(ArtifactsRoot)packages\` | Eventuale output pacchetti NuGet |
| `AppendTargetFrameworkToOutputPath` | `false` | Omette il segmento `net10.0` dal percorso output |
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
| `TargetFramework` | `net10.0` | `.NET 10` |
| `ImplicitUsings` | `enable` | Direttive `using` implicite di SDK |
| `Nullable` | `enable` | Analisi statica nullability attiva |
| `RootNamespace` | `ContextBundler` | Namespace radice dei moduli applicativi |
| `AssemblyVersion` / `FileVersion` | `1.6.0.0` | Letto a runtime da `BundleHeaderBuilder.Build` via `Assembly.GetExecutingAssembly().GetName().Version` |
| `PublishAot` | `True` | Abilita compilazione Native AOT |
| `InternalsVisibleTo` | `ContextBundler.Tests` | Espone i tipi `internal` al progetto di test per chiamate dirette senza processo esterno |
| `None Update="appsettings.json"` | `CopyToOutputDirectory=PreserveNewest`, `CopyToPublishDirectory=PreserveNewest` | Copia `appsettings.json` accanto all'eseguibile in build e publish (incluso `PublishAot`) |

### 2.2 Profilo di pubblicazione (`ContextBundler/Properties/PublishProfiles/FolderProfile.pubxml`)

| Proprietà | Valore | Note |
|---|---|---|
| `Configuration` | `Release` | Configurazione di rilascio |
| `Platform` | `Any CPU` | Piattaforma MSBuild |
| `PublishDir` | `<percorso locale assoluto>\artifacts\publish\win-x64\` | Percorso assoluto locale hardcoded sulla macchina di sviluppo; sovrascrive `$(PublishDir)` di `Directory.Build.props` |
| `PublishProtocol` / `_TargetId` | `FileSystem` / `Folder` | Pubblicazione su cartella locale |
| `TargetFramework` | `net10.0` | Target runtime `.NET 10` |
| `RuntimeIdentifier` | `win-x64` | Target esclusivo Windows x64 |
| `SelfContained` | `true` | Distribuzione autonoma senza runtime preinstallato |
| `PublishSingleFile` | `true` | Impostato nel profilo insieme a `PublishAot=True` nel `.csproj` (interazione effettiva `Da verificare` con esecuzione di `dotnet publish`) |
| `PublishReadyToRun` | `false` | ReadyToRun disabilitato |

---

## 3. Configurazione dei test (`ContextBundler.Tests`)

### 3.1 Proprietà e runner (`ContextBundler.Tests/ContextBundler.Tests.csproj`)

| Proprietà / Elemento | Valore | Note tecniche |
|---|---|---|
| `TargetFramework` | `net10.0` | `.NET 10` |
| `OutputType` | `Exe` | Eseguibile standalone per `Microsoft.Testing.Platform` |
| `IsPackable` | `false` | Non destinato a pacchettizzazione |
| `PlatformTarget` | `x64` | Architettura esplicita `x64` (non `PublishAot`) |
| `UseMicrosoftTestingPlatformRunner` | `true` | Attiva il runner nativo `Microsoft.Testing.Platform` di xUnit v3 |
| `TestingPlatformDotnetTestSupport` | `true` | Abilita il supporto per `dotnet test` oltre all'esecuzione diretta (`dotnet run --project ContextBundler.Tests`) |
| `ProjectReference` | `..\ContextBundler\ContextBundler.csproj` | Accesso diretto ai servizi `internal` (`BundleGenerator`) |
| `None Include="Golden\**\*"` | `CopyToOutputDirectory=PreserveNewest` | Copia le fixture golden accanto al binario in `AppContext.BaseDirectory/Golden/` |
| `None Update="Golden\testo-italiano.txt"` | `CopyToOutputDirectory=Never` | Esclude esplicitamente `testo-italiano.txt` dalla copia in output (anomalia rispetto a `GoldenFileBundleTests`, che ne verifica la presenza) |

### 3.2 Dipendenze NuGet e BCL

| Progetto | Dipendenza | Versione / Tipo | Scopo nel progetto |
|---|---|---|---|
| `ContextBundler` | Nessun `PackageReference` | BCL `.NET 10` | `System.Security.Cryptography` (`SHA256`), `System.Text.Json` / `Nodes` (`JsonDocument`, `JsonNode`), `System.Text.RegularExpressions` (`[GeneratedRegex]`), `System.Diagnostics` (`Process`), `System.Reflection` (`Assembly`) |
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

| Estensione / Scope | `.gitattributes` | `.editorconfig` |
|---|---|---|
| `*` (default globale) | `text=auto eol=crlf` | `charset = utf-8`, `end_of_line = crlf`, `insert_final_newline = true` |
| `*.cs` | `text eol=crlf` | Eredita `crlf` da `[*]`, indentazione 4 spazi |
| `*.props`, `*.targets`, `*.xml`, `*.config`, `*.ps1`, `*.txt`, `*.sln`, `*.slnx` | `text eol=crlf` | Eredita `crlf` da `[*]` |
| `*.md`, `*.json`, `*.py` | `text eol=lf` | `end_of_line = lf` esplicito |
| `*.yml`, `*.yaml` | `text eol=lf` | Eredita `crlf` in `.editorconfig` (non ha sezione dedicata; `.gitattributes` impone `lf`) |

### 5.2 Stato effettivo verificato su disco (file sorgenti e di configurazione)

| Gruppo di file | BOM UTF-8 | Terminatori di riga osservati | Conformità a `.gitattributes` / `.editorconfig` |
|---|---|---|---|
| `ContextBundler/Documentation/**/*.md`, `Readme.md`, `ContextBundler/Readme.md` | Assente | `LF` | Conforme |
| `ContextBundler/appsettings.json` | Assente | `LF` | Conforme |
| `ContextBundler.slnx`, `ContextBundler.csproj`, `ContextBundler.Tests.csproj` | Assente | `CRLF` | Conforme |
| `ContextBundler/Properties/PublishProfiles/FolderProfile.pubxml` | Presente (`UTF-8 BOM`) | `CRLF` | EOL conforme; presente BOM |
| `Directory.Build.props` | Presente (`UTF-8 BOM`) | `mixed` (`31 CRLF`, `1 CR`) | Non conforme (BOM e `1 CR` isolato) |
| `ContextBundler/Services/BundleHeaderBuilder.cs`, `FileBlockBuilder.cs`, `ContextBundler.Tests/BundleReportingTests.cs` | Assente | `CRLF` | Conforme |
| `ContextBundler/Constants/BundleFormatConstants.cs` | Assente | `mixed` (`CRLF` + `LF`) | Non conforme (EOL misti) |
| Altri `.cs` (`Program.cs`, `SmartAssFileResolver.cs`, `Models/*.cs`, restanti `Services/*.cs`, `GoldenFileBundleTests.cs`, `PathContainmentTests.cs`) | Assente | `LF` | Non conforme alla regola `CRLF` per `*.cs` |
