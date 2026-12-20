// © 2026 Stefano Vesco (IK0VCK) - CatSW. All rights reserved.
#nullable enable
using System;
using System.Diagnostics.CodeAnalysis;
using System.Text.Json;

namespace TAIGUI.Core;

/// <summary>Kind of message posted by the injected bridge script with <c>window.chrome.webview.postMessage</c>.</summary>
public enum BridgeMessageKind
{
    /// <summary><c>{type:"state", streaming:true|false}</c>.</summary>
    StreamingState = 0,

    /// <summary><c>{type:"user-submit"}</c>.</summary>
    UserSubmit,
}

/// <summary>A validated message of the bridge script. <see cref="Streaming"/> is meaningful only for <see cref="BridgeMessageKind.StreamingState"/>.</summary>
public sealed record BridgeMessage(BridgeMessageKind Kind, bool Streaming);

/// <summary>Parsed result of a one-shot script (fill, send state, click). Missing fields are false / null.</summary>
public sealed record DomScriptResult(bool Ok, string? Error, bool Found, bool Enabled);

/// <summary>
/// Builds the scripts the shell runs in the provider page and parses what they return. Pure and testable: selectors and text
/// reach the page only as a JSON configuration object (<see cref="JsonSerializer"/>), never concatenated into script code.
/// </summary>
public static class DomScripts
{
    /// <summary>Throttle of the streaming observer, in milliseconds.</summary>
    public const int DefaultThrottleMs = 250;

    public const string StateMessageType = "state";
    public const string UserSubmitMessageType = "user-submit";

    public const string ErrorInvalidSelector = "invalid-selector";
    public const string ErrorNotFound = "not-found";
    public const string ErrorUnsupportedElement = "unsupported-element";
    public const string ErrorInsertFailed = "insert-failed";
    public const string ErrorDisabled = "disabled";

    private const string BridgeBody = """
        if (window.top !== window) { return; }
        if (window.__taiguiBridge && typeof window.__taiguiBridge.dispose === "function") {
          window.__taiguiBridge.dispose();
        }
        var disposed = false;
        var last = null;
        var scheduled = false;
        var post = function (message) {
          try { window.chrome.webview.postMessage(message); } catch (e) { }
        };
        var readStreaming = function () {
          if (!CFG.streaming) { return null; }
          try { return document.querySelector(CFG.streaming) !== null; } catch (e) { return null; }
        };
        var report = function () {
          if (disposed) { return; }
          var current = readStreaming();
          if (current === null || current === last) { return; }
          last = current;
          post({ type: CFG.stateType, streaming: current });
        };
        var schedule = function () {
          if (scheduled || disposed) { return; }
          scheduled = true;
          setTimeout(function () { scheduled = false; report(); }, CFG.throttleMs);
        };
        var closestMatch = function (target, selector) {
          try { return (target && target.closest) ? target.closest(selector) : null; } catch (e) { return null; }
        };
        var textOf = function (element) {
          var value = (typeof element.value === "string") ? element.value : element.textContent;
          return (value || "").trim();
        };
        var onClick = function (event) {
          var button = closestMatch(event.target, CFG.send);
          if (button && button.getAttribute("aria-disabled") !== "true") {
            post({ type: CFG.submitType });
          }
        };
        var onKeyDown = function (event) {
          if (event.key !== "Enter" || event.shiftKey || event.isComposing) { return; }
          var input = closestMatch(event.target, CFG.input);
          if (input && textOf(input).length > 0) {
            post({ type: CFG.submitType });
          }
        };
        document.addEventListener("click", onClick, true);
        document.addEventListener("keydown", onKeyDown, true);
        var observer = new MutationObserver(schedule);
        observer.observe(document, { childList: true, subtree: true, attributes: true });
        window.__taiguiBridge = {
          dispose: function () {
            disposed = true;
            observer.disconnect();
            document.removeEventListener("click", onClick, true);
            document.removeEventListener("keydown", onKeyDown, true);
          }
        };
        schedule();
        """;

    private const string SetTextBody = """
        var element;
        try { element = document.querySelector(CFG.input); }
        catch (e) { return JSON.stringify({ ok: false, error: "invalid-selector" }); }
        if (!element) { return JSON.stringify({ ok: false, error: "not-found" }); }
        var tag = element.tagName;
        if (tag === "TEXTAREA" || tag === "INPUT") {
          var prototype = (tag === "TEXTAREA") ? window.HTMLTextAreaElement.prototype : window.HTMLInputElement.prototype;
          var descriptor = Object.getOwnPropertyDescriptor(prototype, "value");
          element.focus();
          if (descriptor && descriptor.set) { descriptor.set.call(element, CFG.text); }
          else { element.value = CFG.text; }
          element.dispatchEvent(new Event("input", { bubbles: true }));
          return JSON.stringify({ ok: true });
        }
        if (element.isContentEditable) {
          element.focus();
          document.execCommand("selectAll", false, null);
          var inserted = document.execCommand("insertText", false, CFG.text);
          return JSON.stringify({ ok: inserted, error: inserted ? null : "insert-failed" });
        }
        return JSON.stringify({ ok: false, error: "unsupported-element" });
        """;

    private const string SendStateBody = """
        var button;
        try { button = document.querySelector(CFG.send); }
        catch (e) { return JSON.stringify({ found: false, enabled: false, error: "invalid-selector" }); }
        if (!button) { return JSON.stringify({ found: false, enabled: false, error: "not-found" }); }
        var enabled = !button.disabled && button.getAttribute("aria-disabled") !== "true";
        return JSON.stringify({ found: true, enabled: enabled });
        """;

    private const string ClickBody = """
        var button;
        try { button = document.querySelector(CFG.send); }
        catch (e) { return JSON.stringify({ ok: false, error: "invalid-selector" }); }
        if (!button) { return JSON.stringify({ ok: false, error: "not-found" }); }
        if (button.disabled || button.getAttribute("aria-disabled") === "true") {
          return JSON.stringify({ ok: false, error: "disabled" });
        }
        button.click();
        return JSON.stringify({ ok: true });
        """;

    /// <summary>
    /// Script for <c>AddScriptToExecuteOnDocumentCreatedAsync</c>: a <c>MutationObserver</c> (throttled) that posts
    /// <c>{type:"state", streaming}</c> when the streaming indicator appears or disappears (nothing is posted without an indicator
    /// selector), and capture-phase listeners that post <c>{type:"user-submit"}</c> on a click on the send selector or on Enter
    /// (without Shift, not during IME composition, non-empty input) in the prompt input. Runs in the top frame only; a second
    /// installation disposes the previous one.
    /// </summary>
    public static string BuildBridgeScript(PromptControls controls, int throttleMs = DefaultThrottleMs)
    {
        ArgumentNullException.ThrowIfNull(controls);
        ArgumentOutOfRangeException.ThrowIfLessThanOrEqual(throttleMs, 0);

        string config = JsonSerializer.Serialize(new
        {
            input = controls.InputSelector,
            send = controls.SendSelector,
            streaming = controls.StreamingIndicatorSelector,
            throttleMs,
            stateType = StateMessageType,
            submitType = UserSubmitMessageType,
        });

        return Wrap(config, BridgeBody);
    }

    /// <summary>
    /// One-shot script that replaces the content of the prompt input with <paramref name="text"/>: native value setter plus an
    /// <c>input</c> event for <c>textarea</c>/<c>input</c>; focus plus <c>execCommand('insertText')</c> for <c>contenteditable</c>.
    /// Returns JSON <c>{ok, error?}</c> (see <see cref="ParseResult"/>).
    /// </summary>
    public static string BuildSetTextScript(string inputSelector, string text)
    {
        ArgumentException.ThrowIfNullOrWhiteSpace(inputSelector);
        ArgumentNullException.ThrowIfNull(text);

        return Wrap(JsonSerializer.Serialize(new { input = inputSelector, text }), SetTextBody);
    }

    /// <summary>One-shot script that reports whether the send control exists and is enabled. Returns JSON <c>{found, enabled, error?}</c>.</summary>
    public static string BuildSendStateScript(string sendSelector)
    {
        ArgumentException.ThrowIfNullOrWhiteSpace(sendSelector);
        return Wrap(JsonSerializer.Serialize(new { send = sendSelector }), SendStateBody);
    }

    /// <summary>One-shot script that clicks the send control if it is enabled. Returns JSON <c>{ok, error?}</c>.</summary>
    public static string BuildClickScript(string sendSelector)
    {
        ArgumentException.ThrowIfNullOrWhiteSpace(sendSelector);
        return Wrap(JsonSerializer.Serialize(new { send = sendSelector }), ClickBody);
    }

    /// <summary>True for errors that retrying cannot fix (bad selector, element that cannot take text).</summary>
    public static bool IsPermanentError(string? error) =>
        error is ErrorInvalidSelector or ErrorUnsupportedElement;

    /// <summary>Parses the JSON returned by a one-shot script (already unwrapped from the <c>ExecuteScriptAsync</c> string literal).</summary>
    public static DomScriptResult ParseResult(string? json)
    {
        if (string.IsNullOrWhiteSpace(json))
        {
            return new DomScriptResult(false, "empty-result", false, false);
        }

        try
        {
            using JsonDocument document = JsonDocument.Parse(json);
            JsonElement root = document.RootElement;
            if (root.ValueKind != JsonValueKind.Object)
            {
                return new DomScriptResult(false, "invalid-result", false, false);
            }

            return new DomScriptResult(
                ReadBool(root, "ok"),
                root.TryGetProperty("error", out JsonElement error) && error.ValueKind == JsonValueKind.String
                    ? error.GetString()
                    : null,
                ReadBool(root, "found"),
                ReadBool(root, "enabled"));
        }
        catch (JsonException)
        {
            return new DomScriptResult(false, "invalid-result", false, false);
        }
    }

    /// <summary>Parses a message posted by the bridge script (the JSON of <c>WebMessageAsJson</c>). Unknown or malformed messages give false.</summary>
    public static bool TryParseBridgeMessage(string? json, [NotNullWhen(true)] out BridgeMessage? message)
    {
        message = null;
        if (string.IsNullOrWhiteSpace(json))
        {
            return false;
        }

        try
        {
            using JsonDocument document = JsonDocument.Parse(json);
            JsonElement root = document.RootElement;
            if (root.ValueKind != JsonValueKind.Object
                || !root.TryGetProperty("type", out JsonElement type)
                || type.ValueKind != JsonValueKind.String)
            {
                return false;
            }

            switch (type.GetString())
            {
                case StateMessageType:
                    if (!root.TryGetProperty("streaming", out JsonElement streaming)
                        || (streaming.ValueKind != JsonValueKind.True && streaming.ValueKind != JsonValueKind.False))
                    {
                        return false;
                    }

                    message = new BridgeMessage(BridgeMessageKind.StreamingState, streaming.ValueKind == JsonValueKind.True);
                    return true;

                case UserSubmitMessageType:
                    message = new BridgeMessage(BridgeMessageKind.UserSubmit, false);
                    return true;

                default:
                    return false;
            }
        }
        catch (JsonException)
        {
            return false;
        }
    }

    private static string Wrap(string configJson, string body) =>
        "(function () {\nvar CFG = " + configJson + ";\n" + body + "\n})();";

    private static bool ReadBool(JsonElement root, string name) =>
        root.TryGetProperty(name, out JsonElement value) && value.ValueKind == JsonValueKind.True;
}
