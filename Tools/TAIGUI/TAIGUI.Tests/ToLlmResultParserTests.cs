// © 2026 Stefano Vesco (IK0VCK) - CatSW. All rights reserved.
#nullable enable
using System;
using System.IO;
using System.Threading;
using System.Threading.Tasks;
using Xunit;
using TAIGUI.Core;

namespace TAIGUI.Tests;

public class ToLlmResultParserTests
{
    [Theory]
    [InlineData("RISULTATO: OK", ToLlmResult.Ok)]
    [InlineData("12:00:01 RISULTATO: OK", ToLlmResult.Unknown)]
    [InlineData("  RISULTATO: OK  \r\n", ToLlmResult.Ok)]
    [InlineData("RISULTATO: FAIL", ToLlmResult.Failed)]
    [InlineData("RISULTATO: FAIL (messaggio)", ToLlmResult.Failed)]
    [InlineData("RISULTATO: FAIL(messaggio)", ToLlmResult.Failed)]
    [InlineData("RISULTATO: FAIL (errore inatteso)", ToLlmResult.Failed)]
    [InlineData("RISULTATO: FAILED", ToLlmResult.Unknown)]
    [InlineData("RISULTATO: BOH", ToLlmResult.Unknown)]
    [InlineData("RISULTATO:", ToLlmResult.Unknown)]
    [InlineData("risultato: ok", ToLlmResult.Unknown)]
    [InlineData("READY :)", ToLlmResult.Unknown)]
    [InlineData("", ToLlmResult.Unknown)]
    [InlineData(null, ToLlmResult.Unknown)]
    public void Parses_the_standard_result_line(string? text, ToLlmResult expected)
    {
        Assert.Equal(expected, ToLlmResultParser.Parse(text));
    }

    [Fact]
    public void Last_result_line_wins()
    {
        Assert.Equal(ToLlmResult.Ok, ToLlmResultParser.Parse("RISULTATO: FAIL (x)\nretry\nRISULTATO: OK\n"));
        Assert.Equal(ToLlmResult.Failed, ToLlmResultParser.Parse("RISULTATO: OK\nRISULTATO: FAIL (x)\ncoda\n"));
    }

    [Fact]
    public void Unknown_is_the_default_value_so_that_only_an_explicit_result_counts()
    {
        Assert.Equal(ToLlmResult.Unknown, default(ToLlmResult));
    }
}
