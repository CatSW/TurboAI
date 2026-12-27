// © 2026 Stefano Vesco (IK0VCK) - CatSW. All rights reserved.
using System.IO;
using System.Text.Json;
using Microsoft.Web.WebView2.Core;

namespace TAIGUI;

/// <summary>
/// Outcome of <see cref="Uploader.UploadAsync"/>: the CDP variant whose upload was observed in the page
/// (null when failed or uncertain) and the log of every attempt, in order.
/// </summary>
internal sealed record UploadResult(bool Success, string? Variant, IReadOnlyList<string> Attempts);

/// <summary>
/// Populates an <c>&lt;input type="file"&gt;</c> with a local file through the Chrome DevTools Protocol
/// (<c>DOM.setFileInputFiles</c> via <see cref="CoreWebView2.CallDevToolsProtocolMethodAsync"/>).
/// Variants are tried in order (nodeId, nodeId after DOM.enable, objectId, objectId after DOM.enable), moving to the next
/// one only when the CDP call itself fails: once a call is accepted no other variant runs, so the file is never attached twice.
/// </summary>
internal sealed class Uploader
{
    private const int PollMs = 250;
    private const int PollCount = 12; // 3 s

    private static readonly (string Name, bool EnableDom, bool UseObjectId)[] Variants =
    [
        ("nodeId", false, false),
        ("nodeId+DOM.enable", true, false),
        ("objectId", false, true),
        ("objectId+DOM.enable", true, true),
    ];

    private readonly CoreWebView2 _core;

    public Uploader(CoreWebView2 core)
    {
        ArgumentNullException.ThrowIfNull(core);
        _core = core;
    }

    /// <summary>
    /// Sets <paramref name="absolutePath"/> on the file input matched by <paramref name="cssSelector"/>.
    /// The path must be absolute and exist. Success is proven either by a captured <c>change</c> event carrying the file
    /// (the page may clear the input right after it) or by <c>input.files</c> still holding it. An accepted CDP call
    /// without either evidence is reported as uncertain and is not retried.
    /// </summary>
    public async Task<UploadResult> UploadAsync(string cssSelector, string absolutePath)
    {
        if (string.IsNullOrWhiteSpace(cssSelector))
        {
            throw new ArgumentException("CSS selector is required.", nameof(cssSelector));
        }

        if (string.IsNullOrWhiteSpace(absolutePath) || !Path.IsPathFullyQualified(absolutePath))
        {
            throw new ArgumentException($"Absolute path required: '{absolutePath}'.", nameof(absolutePath));
        }

        if (!File.Exists(absolutePath))
        {
            throw new FileNotFoundException("File to upload not found.", absolutePath);
        }

        var attempts = new List<string>();

        foreach (var (name, enableDom, useObjectId) in Variants)
        {
            try
            {
                await InstallListenerAsync(cssSelector);

                if (enableDom)
                {
                    await CallAsync("DOM.enable");
                }

                if (useObjectId)
                {
                    await SetFilesByObjectIdAsync(cssSelector, absolutePath);
                }
                else
                {
                    await SetFilesByNodeIdAsync(cssSelector, absolutePath);
                }
            }
            catch (Exception ex)
            {
                attempts.Add($"{name}: {Describe(ex)}");
                continue;
            }

            // The call was accepted: whatever happens from here on, retrying could duplicate the attachment.
            try
            {
                string? evidence = await WaitForEvidenceAsync(cssSelector, Path.GetFileName(absolutePath));
                if (evidence is not null)
                {
                    attempts.Add($"{name}: OK ({evidence})");
                    return new UploadResult(true, name, attempts);
                }

                attempts.Add($"{name}: uncertain, CDP call accepted but no evidence within {PollMs * PollCount} ms; not retried");
            }
            catch (Exception ex)
            {
                attempts.Add($"{name}: uncertain, CDP call accepted but verification failed ({Describe(ex)}); not retried");
            }

            break;
        }

        return new UploadResult(false, null, attempts);
    }

    private static string Describe(Exception ex) => $"{ex.GetType().Name}: {ex.Message.ReplaceLineEndings(" ")}";

    private Task<string> CallAsync(string method, Dictionary<string, object?>? parameters = null) =>
        _core.CallDevToolsProtocolMethodAsync(
            method,
            JsonSerializer.Serialize(parameters ?? new Dictionary<string, object?>()));

    private async Task SetFilesByNodeIdAsync(string cssSelector, string absolutePath)
    {
        using JsonDocument document = JsonDocument.Parse(await CallAsync("DOM.getDocument"));
        int rootNodeId = document.RootElement.GetProperty("root").GetProperty("nodeId").GetInt32();

        using JsonDocument query = JsonDocument.Parse(await CallAsync(
            "DOM.querySelector",
            new Dictionary<string, object?> { ["nodeId"] = rootNodeId, ["selector"] = cssSelector }));
        int nodeId = query.RootElement.GetProperty("nodeId").GetInt32();
        if (nodeId == 0)
        {
            throw new InvalidOperationException($"DOM.querySelector returned no node for '{cssSelector}'.");
        }

        await CallAsync(
            "DOM.setFileInputFiles",
            new Dictionary<string, object?> { ["files"] = new[] { absolutePath }, ["nodeId"] = nodeId });
    }

    private async Task SetFilesByObjectIdAsync(string cssSelector, string absolutePath)
    {
        using JsonDocument evaluation = JsonDocument.Parse(await CallAsync(
            "Runtime.evaluate",
            new Dictionary<string, object?>
            {
                ["expression"] = $"document.querySelector({JsonSerializer.Serialize(cssSelector)})",
                ["returnByValue"] = false,
            }));

        if (!evaluation.RootElement.TryGetProperty("result", out JsonElement result)
            || !result.TryGetProperty("objectId", out JsonElement objectIdElement)
            || objectIdElement.GetString() is not { Length: > 0 } objectId)
        {
            throw new InvalidOperationException($"Runtime.evaluate returned no objectId for '{cssSelector}'.");
        }

        await CallAsync(
            "DOM.setFileInputFiles",
            new Dictionary<string, object?> { ["files"] = new[] { absolutePath }, ["objectId"] = objectId });
    }

    /// <summary>
    /// Records, in the capture phase (before the target's handlers can clear the input), the <c>change</c> events of the
    /// matched file input. The listener is added once per document; the record is reset at every call.
    /// </summary>
    private async Task InstallListenerAsync(string cssSelector)
    {
        string selector = JsonSerializer.Serialize(cssSelector);
        string script = $$"""
            (function () {
              if (!window.__taiUpload) {
                window.__taiUpload = { selector: "", changes: [] };
                window.addEventListener("change", function (e) {
                  var t = e.target, s = window.__taiUpload;
                  if (t && t.tagName === "INPUT" && t.type === "file" && t.matches(s.selector)) {
                    var f = t.files;
                    s.changes.push({ count: f ? f.length : -1, name: (f && f.length) ? f[0].name : null });
                  }
                }, true);
              }
              window.__taiUpload.selector = {{selector}};
              window.__taiUpload.changes.length = 0;
              return "ok";
            })()
            """;

        if (await _core.ExecuteScriptAsync(script) != "\"ok\"")
        {
            throw new InvalidOperationException("Unable to install the change listener.");
        }
    }

    /// <summary>Polls the page until the file shows up; returns the kind of evidence found, or null on timeout.</summary>
    private async Task<string?> WaitForEvidenceAsync(string cssSelector, string fileName)
    {
        string selector = JsonSerializer.Serialize(cssSelector);
        string expected = JsonSerializer.Serialize(fileName);
        string script = $$"""
            (function () {
              var name = {{expected}}.toLowerCase();
              var seen = window.__taiUpload ? window.__taiUpload.changes : [];
              if (seen.some(function (c) { return c.count === 1 && c.name && c.name.toLowerCase() === name; })) {
                return "change event";
              }
              var e = document.querySelector({{selector}});
              var f = e ? e.files : null;
              return (f && f.length === 1 && f[0].name.toLowerCase() === name) ? "input.files" : "";
            })()
            """;

        for (int attempt = 0; ; attempt++)
        {
            string? evidence = JsonSerializer.Deserialize<string>(await _core.ExecuteScriptAsync(script));
            if (!string.IsNullOrEmpty(evidence))
            {
                return evidence;
            }

            if (attempt == PollCount)
            {
                return null;
            }

            await Task.Delay(PollMs);
        }
    }
}
