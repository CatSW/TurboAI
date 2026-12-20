// © 2026 Stefano Vesco (IK0VCK) - CatSW. All rights reserved.
#nullable enable
using System;
using System.Text.Json;
using TAIGUI.Core;
using Xunit;

namespace TAIGUI.Tests;

public sealed class DomScriptsTests
{
    private const string TrickySelector = "div[data-x=\"a'b\"] > textarea";

    private static PromptControls Controls(string? streaming = ".streaming") =>
        new("textarea", "button[type=\"submit\"]", streaming, null);

    [Fact]
    public void Bridge_script_embeds_selectors_as_json_not_as_code()
    {
        string script = DomScripts.BuildBridgeScript(new PromptControls(TrickySelector, "button.send", ".streaming", null));

        Assert.Contains(JsonSerializer.Serialize(TrickySelector), script);
        Assert.DoesNotContain(TrickySelector, script);
        Assert.Contains("\"throttleMs\":" + DomScripts.DefaultThrottleMs, script);
        Assert.Contains(DomScripts.StateMessageType, script);
        Assert.Contains(DomScripts.UserSubmitMessageType, script);
    }

    [Fact]
    public void Bridge_script_without_streaming_selector_carries_a_null_selector()
    {
        string script = DomScripts.BuildBridgeScript(Controls(streaming: null));

        Assert.Contains("\"streaming\":null", script);
    }

    [Fact]
    public void Bridge_script_rejects_a_non_positive_throttle()
    {
        Assert.Throws<ArgumentOutOfRangeException>(() => DomScripts.BuildBridgeScript(Controls(), 0));
    }

    [Fact]
    public void Set_text_script_cannot_be_broken_out_of_by_the_text()
    {
        const string hostile = "\"; alert(1); //\n</script>";

        string script = DomScripts.BuildSetTextScript("textarea", hostile);

        Assert.Contains(JsonSerializer.Serialize(hostile), script);
        Assert.DoesNotContain("\"; alert(1);", script);
        Assert.DoesNotContain("</script>", script);
    }

    [Fact]
    public void One_shot_scripts_reference_the_error_codes_the_driver_understands()
    {
        string setText = DomScripts.BuildSetTextScript("textarea", "x");
        string click = DomScripts.BuildClickScript("button");

        Assert.Contains(DomScripts.ErrorInvalidSelector, setText);
        Assert.Contains(DomScripts.ErrorNotFound, setText);
        Assert.Contains(DomScripts.ErrorUnsupportedElement, setText);
        Assert.Contains(DomScripts.ErrorInsertFailed, setText);
        Assert.Contains(DomScripts.ErrorDisabled, click);
    }

    [Theory]
    [InlineData("")]
    [InlineData("   ")]
    public void One_shot_scripts_require_a_selector(string selector)
    {
        Assert.Throws<ArgumentException>(() => DomScripts.BuildSetTextScript(selector, "x"));
        Assert.Throws<ArgumentException>(() => DomScripts.BuildSendStateScript(selector));
        Assert.Throws<ArgumentException>(() => DomScripts.BuildClickScript(selector));
    }

    [Fact]
    public void Permanent_errors_are_the_ones_retrying_cannot_fix()
    {
        Assert.True(DomScripts.IsPermanentError(DomScripts.ErrorInvalidSelector));
        Assert.True(DomScripts.IsPermanentError(DomScripts.ErrorUnsupportedElement));
        Assert.False(DomScripts.IsPermanentError(DomScripts.ErrorNotFound));
        Assert.False(DomScripts.IsPermanentError(null));
    }

    [Fact]
    public void ParseResult_reads_the_known_fields()
    {
        Assert.Equal(new DomScriptResult(true, null, false, false), DomScripts.ParseResult("{\"ok\":true}"));
        Assert.Equal(new DomScriptResult(false, "not-found", false, false), DomScripts.ParseResult("{\"ok\":false,\"error\":\"not-found\"}"));
        Assert.Equal(new DomScriptResult(false, null, true, true), DomScripts.ParseResult("{\"found\":true,\"enabled\":true}"));
        Assert.Equal(new DomScriptResult(false, null, true, false), DomScripts.ParseResult("{\"found\":true,\"enabled\":false}"));
    }

    [Theory]
    [InlineData(null, "empty-result")]
    [InlineData("", "empty-result")]
    [InlineData("not json", "invalid-result")]
    [InlineData("[1]", "invalid-result")]
    public void ParseResult_turns_garbage_into_a_failure(string? json, string error)
    {
        Assert.Equal(new DomScriptResult(false, error, false, false), DomScripts.ParseResult(json));
    }

    [Theory]
    [InlineData("{\"type\":\"state\",\"streaming\":true}", BridgeMessageKind.StreamingState, true)]
    [InlineData("{\"type\":\"state\",\"streaming\":false}", BridgeMessageKind.StreamingState, false)]
    [InlineData("{\"type\":\"user-submit\"}", BridgeMessageKind.UserSubmit, false)]
    public void TryParseBridgeMessage_accepts_the_two_protocol_messages(string json, BridgeMessageKind kind, bool streaming)
    {
        Assert.True(DomScripts.TryParseBridgeMessage(json, out BridgeMessage? message));
        Assert.Equal(new BridgeMessage(kind, streaming), message);
    }

    [Theory]
    [InlineData(null)]
    [InlineData("")]
    [InlineData("not json")]
    [InlineData("\"state\"")]
    [InlineData("[]")]
    [InlineData("{}")]
    [InlineData("{\"type\":5}")]
    [InlineData("{\"type\":\"other\"}")]
    [InlineData("{\"type\":\"state\"}")]
    [InlineData("{\"type\":\"state\",\"streaming\":\"true\"}")]
    public void TryParseBridgeMessage_rejects_everything_else(string? json)
    {
        Assert.False(DomScripts.TryParseBridgeMessage(json, out BridgeMessage? message));
        Assert.Null(message);
    }
}
