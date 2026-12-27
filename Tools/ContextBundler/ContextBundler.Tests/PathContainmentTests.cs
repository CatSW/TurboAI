using System.Text;
using ContextBundler.Models;
using ContextBundler.Services;
using Xunit;

namespace ContextBundler.Tests;

/// <summary>Contenimento delle entry dentro rootPath. I casi con unità e
/// backslash presuppongono Windows.</summary>
public sealed class PathContainmentTests : IDisposable
{
    private const string Outside = "CONTENUTO-ESTERNO";
    private const string Inside = "CONTENUTO-INTERNO";

    private readonly string _base = Path.Combine(Path.GetTempPath(), "cb-" + Guid.NewGuid().ToString("N"));
    private readonly string _root;

    public PathContainmentTests()
    {
        _root = Path.Combine(_base, "root");
        Directory.CreateDirectory(Path.Combine(_root, "sub"));
        File.WriteAllText(Path.Combine(_base, "secret.txt"), Outside);
        File.WriteAllText(Path.Combine(_root, "inside.txt"), Inside);
        File.WriteAllText(Path.Combine(_root, "..note.md"), Inside);
    }

    public void Dispose() => Directory.Delete(_base, recursive: true);

    private BundleResult Generate(string entry, bool toBase64 = false) =>
        BundleGenerator.Generate(_root, "entries.md", [entry], _ => { }, toBase64);

    private void AssertRejected(string entry)
    {
        var result = Generate(entry);

        Assert.Equal(entry, Assert.Single(result.Warnings.OutsideRoot));
        Assert.Empty(result.Warnings.Missing);
        Assert.Equal(0, result.IncludedCount);
        Assert.DoesNotContain(Outside, result.BundleText);
        Assert.DoesNotContain("<<<FILE ", result.BundleText);
    }

    [Theory]
    [InlineData("../secret.txt")]
    [InlineData(@"..\secret.txt")]
    [InlineData(@"sub\..\..\secret.txt")]
    [InlineData("../secret.txt:1-1")]
    [InlineData("C:secret.txt")]
    [InlineData(@"\secret.txt")]
    [InlineData("..")]
    public void EntryFuoriRootRifiutata(string entry) => AssertRejected(entry);

    [Fact]
    public void PathAssolutoRifiutato() => AssertRejected(Path.Combine(_base, "secret.txt"));

    [Fact]
    public void PathAssolutoConRangeRifiutato() => AssertRejected(Path.Combine(_base, "secret.txt") + ":1-1");

    [Fact]
    public void Base64NonContieneContenutoEsterno()
    {
        var result = Generate("../secret.txt", toBase64: true);
        var decoded = Encoding.UTF8.GetString(Convert.FromBase64String(result.BundleText));

        Assert.DoesNotContain(Outside, decoded);
    }

    [Theory]
    [InlineData("inside.txt")]
    [InlineData(@"sub\..\inside.txt")]
    [InlineData("..note.md")]
    public void EntryDentroRootInclusa(string entry)
    {
        var result = Generate(entry);

        Assert.Empty(result.Warnings.OutsideRoot);
        Assert.Equal(1, result.IncludedCount);
        Assert.Contains(Inside, result.BundleText);
    }
}
