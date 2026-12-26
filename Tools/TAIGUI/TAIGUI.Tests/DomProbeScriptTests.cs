// © 2026 Stefano Vesco (IK0VCK) - CatSW. All rights reserved.
#nullable enable
using System;
using System.Linq;
using System.Text.Json;
using TAIGUI.Core;
using Xunit;

namespace TAIGUI.Tests;

public sealed class DomProbeScriptTests
{
    private static readonly DateTimeOffset Moment = new(2026, 12, 20, 15, 36, 31, TimeSpan.Zero);

    private static string Items(int items, string item = "{}") =>
        "[" + string.Join(",", Enumerable.Repeat(item, items)) + "]";

    private static string ProbeJson(
        string schema = DomProbeScript.Schema,
        string? buttons = null,
        string? omit = null)
    {
        var parts = new[]
        {
            ("fileInputs", Items(1)),
            ("inputs", Items(2)),
            ("buttons", buttons ?? Items(3)),
            ("downloads", Items(4)),
            ("stopButtons", Items(5)),
            ("streamHints", Items(6)),
        };

        string fields = string.Join(",", parts.Where(p => p.Item1 != omit).Select(p => "\"" + p.Item1 + "\":" + p.Item2));
        return "{\"schema\":\"" + schema + "\"," + fields + "}";
    }

    [Fact]
    public void Build_script_is_a_self_contained_function_that_returns_json()
    {
        string script = DomProbeScript.Build();

        Assert.StartsWith("(function () {", script);
        Assert.EndsWith("})();", script);
        Assert.Contains("return JSON.stringify(", script);
    }

    [Fact]
    public void Build_script_carries_schema_and_limits_as_json_configuration()
    {
        string script = DomProbeScript.Build();

        Assert.Contains("\"schema\":\"" + DomProbeScript.Schema + "\"", script);
        Assert.Contains("\"textMax\":" + DomProbeScript.TextMax, script);
        Assert.Contains("\"maxItems\":" + DomProbeScript.MaxItemsPerCategory, script);
    }

    [Fact]
    public void Build_script_emits_every_category_the_summary_reports()
    {
        string script = DomProbeScript.Build();

        foreach (string category in DomProbeScript.Categories)
        {
            Assert.Contains(category + ":", script);
        }
    }

    [Fact]
    public void Build_script_replaces_email_addresses_in_selectors_and_texts()
    {
        string script = DomProbeScript.Build();

        Assert.Contains("\"<email>\"", script);
        Assert.Contains("redact(sel.selector)", script);
    }

    [Theory]
    [InlineData(null)]
    [InlineData("")]
    [InlineData("   ")]
    [InlineData("null")]
    [InlineData("\"unterminated")]
    public void UnwrapResult_gives_null_when_there_is_nothing_usable(string? raw)
    {
        Assert.Null(DomProbeScript.UnwrapResult(raw));
    }

    [Fact]
    public void UnwrapResult_decodes_the_string_literal_returned_by_ExecuteScriptAsync()
    {
        string raw = JsonSerializer.Serialize("{\"schema\":\"x\",\"a\":\"più\"}");

        Assert.Equal("{\"schema\":\"x\",\"a\":\"più\"}", DomProbeScript.UnwrapResult(raw));
    }

    [Fact]
    public void UnwrapResult_passes_an_unquoted_value_through()
    {
        Assert.Equal("{\"a\":1}", DomProbeScript.UnwrapResult("  {\"a\":1}  "));
    }

    [Fact]
    public void TryFormat_accepts_a_probe_and_summarizes_the_counts()
    {
        Assert.True(DomProbeScript.TryFormat(ProbeJson(), out string? formatted, out string? summary));

        Assert.Equal("input file 1, campi di testo 2, pulsanti 3, download 4, stop 5, indizi streaming 6", summary);
        Assert.Contains("\"schema\": \"" + DomProbeScript.Schema + "\"", formatted);
    }

    [Fact]
    public void TryFormat_indents_with_LF_and_keeps_accented_characters()
    {
        string buttons = "[{\"text\":\"Più è <b>\"}]";

        Assert.True(DomProbeScript.TryFormat(ProbeJson(buttons: buttons), out string? formatted, out _));

        Assert.DoesNotContain("\r", formatted);
        Assert.Contains("\n", formatted);
        Assert.Contains("Più è", formatted);
        Assert.DoesNotContain("\\u00F9", formatted);
    }

    [Theory]
    [InlineData(null)]
    [InlineData("")]
    [InlineData("not json")]
    [InlineData("[]")]
    [InlineData("\"taigui-probe-v1\"")]
    [InlineData("{}")]
    [InlineData("{\"schema\":5}")]
    public void TryFormat_rejects_what_is_not_a_probe(string? json)
    {
        Assert.False(DomProbeScript.TryFormat(json, out string? formatted, out string? summary));
        Assert.Null(formatted);
        Assert.Null(summary);
    }

    [Fact]
    public void TryFormat_rejects_another_schema()
    {
        Assert.False(DomProbeScript.TryFormat(ProbeJson(schema: "taigui-probe-v2"), out _, out _));
    }

    [Theory]
    [InlineData("fileInputs")]
    [InlineData("inputs")]
    [InlineData("buttons")]
    [InlineData("downloads")]
    [InlineData("stopButtons")]
    [InlineData("streamHints")]
    public void TryFormat_requires_every_category(string missing)
    {
        Assert.False(DomProbeScript.TryFormat(ProbeJson(omit: missing), out _, out _));
    }

    [Fact]
    public void TryFormat_requires_the_categories_to_be_arrays()
    {
        Assert.False(DomProbeScript.TryFormat(ProbeJson(buttons: "{}"), out _, out _));
    }

    [Theory]
    [InlineData("Claude", "Claude-20261220-153631.json")]
    [InlineData("Gemini AI Studio", "Gemini-AI-Studio-20261220-153631.json")]
    [InlineData("my_provider.v2", "my_provider.v2-20261220-153631.json")]
    [InlineData("  ../weird:name*?  ", "weird-name-20261220-153631.json")]
    [InlineData("Più veloce", "Pi-veloce-20261220-153631.json")]
    [InlineData("", "no-profile-20261220-153631.json")]
    [InlineData("???", "no-profile-20261220-153631.json")]
    [InlineData(null, "no-profile-20261220-153631.json")]
    public void BuildFileName_is_a_safe_profile_name_plus_the_timestamp(string? profile, string expected)
    {
        Assert.Equal(expected, DomProbeScript.BuildFileName(profile, Moment));
    }

    [Fact]
    public void BuildFileName_never_contains_a_path_separator_or_an_invalid_character()
    {
        string name = DomProbeScript.BuildFileName("a/b\\c:d*e?f\"g<h>i|j", Moment);

        Assert.Equal(-1, name.IndexOfAny(System.IO.Path.GetInvalidFileNameChars()));
    }
}
