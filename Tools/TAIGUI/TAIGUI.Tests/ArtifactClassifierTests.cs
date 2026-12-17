// © 2026 Stefano Vesco (IK0VCK) - CatSW. All rights reserved.
#nullable enable
using TAIGUI.Core;
using Xunit;

namespace TAIGUI.Tests;

public sealed class ArtifactClassifierTests
{
    [Theory]
    [InlineData("FromLlm-x.zip", ArtifactKind.FromLlmZip)]
    [InlineData("fromllm-x.ZIP", ArtifactKind.FromLlmZip)]
    [InlineData("FromLlm-x (1).zip", ArtifactKind.FromLlmZip)]
    [InlineData("FromLlm-x.zip.crdownload", ArtifactKind.FromLlmZip)]
    [InlineData("Chat FromLlm-my-patch-1.zip", ArtifactKind.FromLlmZip)]
    [InlineData("FromLlm-fix.py", ArtifactKind.FromLlmScript)]
    [InlineData("FromLlm-fix.PS1", ArtifactKind.FromLlmScript)]
    [InlineData("FromLlm-fix (2).py", ArtifactKind.FromLlmScript)]
    [InlineData("FromC-task.py", ArtifactKind.FromCScript)]
    [InlineData("fromc-task (2).py", ArtifactKind.FromCScript)]
    [InlineData("FromC-task.py.crdownload", ArtifactKind.FromCScript)]
    [InlineData("context-request-start-session-20261217-1324.md", ArtifactKind.ContextRequest)]
    [InlineData("Context-Request_foo.md", ArtifactKind.ContextRequest)]
    [InlineData("context-request foo (1).md", ArtifactKind.ContextRequest)]
    [InlineData(@"C:\Users\me\Downloads\FromLlm-x.zip", ArtifactKind.FromLlmZip)]
    public void Classify_recognises_artifacts(string name, ArtifactKind expected)
    {
        Assert.Equal(expected, ArtifactClassifier.Classify(name));
    }

    [Theory]
    [InlineData("context-request.txt")]
    [InlineData("context-request.md")]
    [InlineData("context-request-.md")]
    [InlineData("notes-FromLlm.zip")]
    [InlineData("FromLlm-x.txt")]
    [InlineData("FromLlm-.zip")]
    [InlineData("FromLlm_x.zip")]
    [InlineData("FromLlm x.zip")]
    [InlineData("FromLlm-it's.zip")]
    [InlineData("FromLlm-x.zip (1)")]
    [InlineData("FromC-x.zip")]
    [InlineData("FromC_x.py")]
    [InlineData("readme.md")]
    [InlineData("")]
    [InlineData(null)]
    public void Classify_rejects_false_positives(string? name)
    {
        Assert.Equal(ArtifactKind.Unknown, ArtifactClassifier.Classify(name));
        Assert.Null(ArtifactClassifier.Normalize(name));
    }

    [Theory]
    [InlineData("FromLlm-x.zip", "FromLlm-x.zip")]
    [InlineData("FromLlm-x (1).zip", "FromLlm-x (1).zip")]
    [InlineData("fromllm-x.ZIP", "FromLlm-x.ZIP")]
    [InlineData("Chat FromLlm-x.zip", "FromLlm-x.zip")]
    [InlineData("FromLlm--x.zip", "FromLlm-x.zip")]
    [InlineData("FromLlm-x.zip.crdownload", "FromLlm-x.zip")]
    [InlineData("FromC-task.py", "FromLlm-task.py")]
    [InlineData("fromc-task (2).py", "FromLlm-task (2).py")]
    [InlineData("context-request_foo.md", "context-request-foo.md")]
    [InlineData("CONTEXT-REQUEST-foo.md", "context-request-foo.md")]
    [InlineData(@"C:\Users\me\Downloads\FromLlm-x.zip", "FromLlm-x.zip")]
    public void Normalize_returns_canonical_name(string name, string expected)
    {
        Assert.Equal(expected, ArtifactClassifier.Normalize(name));
    }
}
