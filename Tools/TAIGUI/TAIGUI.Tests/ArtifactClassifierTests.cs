// © 2026 Stefano Vesco (IK0VCK) - CatSW. All rights reserved.
#nullable enable
using System;
using System.IO;
using TAIGUI.Core;
using Xunit;

namespace TAIGUI.Tests;

public class ArtifactClassifierTests
{
    [Theory]
    [InlineData("context-request-start-session-20261217-0825.md", ArtifactKind.ContextRequest)]
    [InlineData("context-request-foo (1).md", ArtifactKind.ContextRequest)]
    [InlineData("Context-Request_foo.md", ArtifactKind.ContextRequest)]
    [InlineData("FromLlm-foo.zip", ArtifactKind.FromLlmZip)]
    [InlineData("fromllm-foo.ZIP", ArtifactKind.FromLlmZip)]
    [InlineData("FromLlm-foo.py", ArtifactKind.FromLlmScript)]
    [InlineData("FromLlm-foo.ps1", ArtifactKind.FromLlmScript)]
    [InlineData("FromC-foo.py", ArtifactKind.FromCScript)]
    [InlineData("fromc-foo.PY", ArtifactKind.FromCScript)]
    public void Classify_NomiCanonici_RiconosceIlTipo(string fileName, ArtifactKind expected)
    {
        Assert.Equal(expected, ArtifactClassifier.Classify(fileName));
    }

    [Theory]
    [InlineData("FromLlm-foo (1).zip", ArtifactKind.FromLlmZip)]
    [InlineData("FromLlm-foo (2).py", ArtifactKind.FromLlmScript)]
    [InlineData("FromC-foo (1).py", ArtifactKind.FromCScript)]
    [InlineData("context-request-foo (3).md", ArtifactKind.ContextRequest)]
    [InlineData("Download FromLlm-foo.zip", ArtifactKind.FromLlmZip)]
    [InlineData("FromLlm--foo.zip", ArtifactKind.FromLlmZip)]
    public void Classify_NomiAdornati_RiconosceIlTipo(string fileName, ArtifactKind expected)
    {
        Assert.Equal(expected, ArtifactClassifier.Classify(fileName));
    }

    [Theory]
    [InlineData("context-request.txt")]
    [InlineData("notes-FromLlm.zip")]
    [InlineData("FromLlm.zip")]
    [InlineData("FromLlm-foo.txt")]
    [InlineData("FromC-foo.zip")]
    [InlineData("FromC-foo.ps1")]
    [InlineData("readme.md")]
    [InlineData("")]
    public void Classify_FalsiPositivi_RestaUnknown(string fileName)
    {
        Assert.Equal(ArtifactKind.Unknown, ArtifactClassifier.Classify(fileName));
    }

    // Il watcher Python non lancia nomi con separatore diverso da '-' dopo FromLlm/FromC,
    // anche se process-from-llm.py li normalizzerebbe: il classificatore segue il watcher.
    [Theory]
    [InlineData("FromLlm_foo.zip")]
    [InlineData("FromLlm foo.zip")]
    [InlineData("FromC_foo.py")]
    public void Classify_SeparatoreNonTrattino_RestaUnknownComeIlWatcher(string fileName)
    {
        Assert.Equal(ArtifactKind.Unknown, ArtifactClassifier.Classify(fileName));
    }

    // Il watcher passa il nome, ma l'orchestratore non trova alcun nome dopo il separatore: errore.
    [Theory]
    [InlineData("FromLlm-.zip")]
    [InlineData("context-request-.md")]
    public void Classify_NomeVuotoDopoIlPrefisso_RestaUnknown(string fileName)
    {
        Assert.Equal(ArtifactKind.Unknown, ArtifactClassifier.Classify(fileName));
    }

    // Comportamento Python replicato: un suffisso dopo l'estensione (".zip.crdownload") supera il watcher
    // e viene normalizzato togliendolo.
    [Fact]
    public void Classify_SuffissoDopoEstensione_ReplicaLaPipelinePython()
    {
        Assert.Equal(ArtifactKind.FromLlmZip, ArtifactClassifier.Classify("FromLlm-foo.zip.crdownload"));
        Assert.Equal("FromLlm-foo.zip", ArtifactClassifier.Normalize("FromLlm-foo.zip.crdownload"));
    }

    [Fact]
    public void Classify_ConPercorso_UsaSoloIlNomeFile()
    {
        string path = Path.Combine("dir", "sub", "FromLlm-foo.zip");
        Assert.Equal(ArtifactKind.FromLlmZip, ArtifactClassifier.Classify(path));
        Assert.Equal("FromLlm-foo.zip", ArtifactClassifier.Normalize(path));
    }

    [Fact]
    public void Classify_Null_LanciaArgumentNullException()
    {
        Assert.Throws<ArgumentNullException>(() => ArtifactClassifier.Classify(null!));
        Assert.Throws<ArgumentNullException>(() => ArtifactClassifier.Normalize(null!));
    }

    [Theory]
    [InlineData("FromLlm-foo.zip", "FromLlm-foo.zip")]
    [InlineData("FromLlm-foo (1).zip", "FromLlm-foo (1).zip")]
    [InlineData("Download FromLlm-foo.zip", "FromLlm-foo.zip")]
    [InlineData("fromllm-foo.ZIP", "FromLlm-foo.ZIP")]
    [InlineData("FromLlm--foo.zip", "FromLlm-foo.zip")]
    [InlineData("FromC-foo.py", "FromLlm-foo.py")]
    [InlineData("FromC-foo (1).py", "FromLlm-foo (1).py")]
    [InlineData("Context-Request_foo.md", "context-request-foo.md")]
    [InlineData("notes-FromLlm.zip", null)]
    [InlineData("context-request.txt", null)]
    public void Normalize_NomiAdornati_RestituisceIlNomeCanonico(string fileName, string? expected)
    {
        Assert.Equal(expected, ArtifactClassifier.Normalize(fileName));
    }
}
