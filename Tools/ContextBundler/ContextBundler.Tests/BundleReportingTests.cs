using System.Text;
using ContextBundler.Models;
using ContextBundler.Services;
using Xunit;

namespace ContextBundler.Tests;

/// <summary>Segnalazioni nell'header, exit code e terminatori di riga nei range.</summary>
public sealed class BundleReportingTests : IDisposable
{
    private const string SecretValue = "SuperSegreto123";

    private readonly string _root = Path.Combine(Path.GetTempPath(), "cb-" + Guid.NewGuid().ToString("N"));

    public BundleReportingTests()
    {
        Directory.CreateDirectory(_root);
        Write("ok.txt", "a\nb\n");
        Write("bin.dat", "a\0b\0c");
    }

    public void Dispose() => Directory.Delete(_root, recursive: true);

    private void Write(string name, string text) =>
        File.WriteAllBytes(Path.Combine(_root, name), Encoding.UTF8.GetBytes(text));

    private BundleResult Generate(bool toBase64, params string[] entries) =>
        BundleGenerator.Generate(_root, "entries.md", [.. entries], _ => { }, toBase64);

    private static string Decode(BundleResult r) =>
        r.ToBase64 ? Encoding.UTF8.GetString(Convert.FromBase64String(r.BundleText)) : r.BundleText;

    // Solo l'header: il contenuto dei file include per definizione i segreti.
    private static string Header(BundleResult r)
    {
        var text = Decode(r);
        var end = text.IndexOf("<<<FILE ", StringComparison.Ordinal);
        return end < 0 ? text : text[..end];
    }

    [Theory]
    [InlineData("../x.txt", "fuori root")]
    [InlineData("assente.txt", "mancante")]
    [InlineData("assente.txt:1-2", "mancante")]
    [InlineData("bin.dat", "binario")]
    [InlineData("bin.dat:1-1", "binario")]
    public void EntryEsclusaRiportataInHeader(string entry, string reason)
    {
        var result = Generate(false, "ok.txt", entry);

        Assert.Contains("# ExcludedEntries: 1", Header(result));
        Assert.Contains($"#   {entry} | {reason}", Header(result));
        Assert.Equal(2, result.Warnings.ExitCode);
        Assert.Equal(1, result.IncludedCount);
    }

    [Fact]
    public void PathAssolutoRiportatoComeAssoluto()
    {
        var entry = Path.Combine(_root, "ok.txt");
        var result = Generate(false, entry);

        Assert.Contains($"#   {entry} | assoluto", Header(result));
        Assert.Equal(2, result.Warnings.ExitCode);
    }

    [Fact]
    public void NessunaRigaSeNonCeNullaDaSegnalare()
    {
        var result = Generate(false, "ok.txt");

        Assert.DoesNotContain("# ExcludedEntries", Header(result));
        Assert.DoesNotContain("# SecretWarnings", Header(result));
        Assert.Equal(0, result.Warnings.ExitCode);
    }

    [Theory]
    [InlineData(false)]
    [InlineData(true)]
    public void SegretoSegnalatoSenzaValoreEConExitZero(bool toBase64)
    {
        Write("cfg.txt", $"uno\r\ndue\r\npassword={SecretValue}\r\n");
        var result = Generate(toBase64, "cfg.txt");

        Assert.Contains("# SecretWarnings: 1", Header(result));
        Assert.Contains("#   cfg.txt | password/pwd | riga 3", Header(result));
        Assert.DoesNotContain(SecretValue[..5], Header(result));
        Assert.Equal(0, result.Warnings.ExitCode);
    }

    [Fact]
    public void RigaDelSegretoRiferitaAlSorgenteNeiRange()
    {
        Write("cfg.txt", $"1\n2\n3\n4\npassword={SecretValue}\n6\n");
        var result = Generate(false, "cfg.txt:1-1,4-5");

        Assert.Contains("#   cfg.txt | password/pwd | riga 5", Header(result));
    }

    [Fact]
    public void SessionDirectiveSeparataDaUnaSolaRigaVuota()
    {
        var text = BundleGenerator.Generate(_root, "context-request-start-session-x.md", ["ok.txt"], _ => { }).BundleText;

        Assert.Contains("<<<END FILE>>>\n\n<session_directive>", text);
    }

    [Fact]
    public void JsonConRangeValidatoAncheDopoIlTaglio()
    {
        Write("r.json", "{\n\"a\": 1\n}\n");
        var result = Generate(false, "r.json:1-2");

        Assert.Contains(result.Warnings.Json, w => w.Contains("json_parse_before=ok, json_parse_after=invalid"));
    }

    [Theory]
    [InlineData("a\r\nb\r\nc\r\n", "1-2", "a\r\nb")]
    [InlineData("a\nb\nc\n", "1-2", "a\nb")]
    [InlineData("a\rb\rc\r", "1-2", "a\rb")]
    [InlineData("a\r\nb\nc\rd", "1-4", "a\r\nb\nc\rd")]
    [InlineData("a\nb\r\nc\nd\n", "1-2,4-4", "a\nb\r\n>>>> [righe 3-3 omesse] <<<<\r\nd")]
    [InlineData("a\r\nb\nc\n", "1-1,2-2", "a\r\nb")]
    public void RangeConservaITerminatoriOriginali(string source, string range, string expected)
    {
        Write("eol.txt", source);
        var text = Generate(false, $"eol.txt:{range}").BundleText;

        var start = text.IndexOf("<<<FILE ", StringComparison.Ordinal);
        start = text.IndexOf(">>>" + Environment.NewLine, start, StringComparison.Ordinal) + 3 + Environment.NewLine.Length;
        var end = text.IndexOf(Environment.NewLine + "<<<END FILE>>>", start, StringComparison.Ordinal);

        Assert.Equal(expected, text[start..end]);
    }
}
