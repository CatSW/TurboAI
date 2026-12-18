// © 2026 Stefano Vesco (IK0VCK) - CatSW. All rights reserved.
#nullable enable
using System.IO;
using System.IO.Compression;
using TAIGUI.Core;
using Xunit;

namespace TAIGUI.Tests;

public sealed class ArtifactFilesTests : IDisposable
{
    private readonly string _dir = Path.Combine(Path.GetTempPath(), "taigui-tests-" + Guid.NewGuid().ToString("N"));

    public ArtifactFilesTests()
    {
        Directory.CreateDirectory(_dir);
    }

    public void Dispose()
    {
        Directory.Delete(_dir, recursive: true);
    }

    [Fact]
    public void GetUniquePath_returns_the_original_name_when_free()
    {
        Assert.Equal(Path.Combine(_dir, "FromLlm-x.zip"), ArtifactFiles.GetUniquePath(_dir, "FromLlm-x.zip"));
    }

    [Fact]
    public void GetUniquePath_adds_a_numeric_suffix_before_the_extension()
    {
        File.WriteAllText(Path.Combine(_dir, "FromLlm-x.zip"), "a");
        Assert.Equal(Path.Combine(_dir, "FromLlm-x-1.zip"), ArtifactFiles.GetUniquePath(_dir, "FromLlm-x.zip"));

        File.WriteAllText(Path.Combine(_dir, "FromLlm-x-1.zip"), "b");
        Assert.Equal(Path.Combine(_dir, "FromLlm-x-2.zip"), ArtifactFiles.GetUniquePath(_dir, "FromLlm-x.zip"));
    }

    [Fact]
    public void GetUniquePath_handles_names_without_extension()
    {
        File.WriteAllText(Path.Combine(_dir, "notes"), "a");
        Assert.Equal(Path.Combine(_dir, "notes-1"), ArtifactFiles.GetUniquePath(_dir, "notes"));
    }

    [Fact]
    public void GetUniquePath_uses_the_injected_existence_check()
    {
        var taken = new HashSet<string>(StringComparer.OrdinalIgnoreCase)
        {
            Path.Combine("d", "a.md"),
            Path.Combine("d", "a-1.md"),
        };

        Assert.Equal(Path.Combine("d", "a-2.md"), ArtifactFiles.GetUniquePath("d", "a.md", taken.Contains));
    }

    [Fact]
    public void ReadZipEntryNames_returns_names_without_extracting()
    {
        string zip = Path.Combine(_dir, "FromLlm-t.zip");
        using (ZipArchive archive = ZipFile.Open(zip, ZipArchiveMode.Create))
        {
            archive.CreateEntry(".turbo-ai/temp/FromLlm-t.py");
            archive.CreateEntry("src/a.cs");
        }

        Assert.Equal(new[] { ".turbo-ai/temp/FromLlm-t.py", "src/a.cs" }, ArtifactFiles.ReadZipEntryNames(zip));
        Assert.Equal(new[] { "FromLlm-t.zip" }, Directory.GetFiles(_dir).Select(Path.GetFileName));
    }

    [Fact]
    public void ReadZipEntryNames_is_empty_for_a_corrupt_archive()
    {
        string bad = Path.Combine(_dir, "bad.zip");
        File.WriteAllText(bad, "not a zip");

        Assert.Empty(ArtifactFiles.ReadZipEntryNames(bad));
        Assert.Empty(ArtifactFiles.ReadZipEntryNames(Path.Combine(_dir, "missing.zip")));
    }
}
