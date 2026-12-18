// © 2026 Stefano Vesco (IK0VCK) - CatSW. All rights reserved.
using System.IO;
using System.Text.Json;
using Microsoft.Web.WebView2.Core;

namespace TAIGUI;

/// <summary>
/// Outcome of <see cref="Uploader.UploadAsync"/>: the first CDP variant that populated the input
/// (null when none did) and the log of every attempt, in order.
/// </summary>
internal sealed record UploadResult(bool Success, string? Variant, IReadOnlyList<string> Attempts);

/// <summary>
/// Populates an <c>&lt;input type="file"&gt;</c> with a local file through the Chrome DevTools Protocol
/// (<c>DOM.setFileInputFiles</c> via <see cref="CoreWebView2.CallDevToolsProtocolMethodAsync"/>).
/// Variants are tried in order and the first one that really populates the input wins:
/// nodeId, nodeId after DOM.enable, objectId, objectId after DOM.enable.
/// </summary>
internal sealed class Uploader
{
    private const string Verified = "OK";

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
    /// The path must be absolute and exist. A successful variant is verified by reading back
    /// <c>files.length</c> and the first file name from the page.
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

                string check = await VerifyAsync(cssSelector, absolutePath);
                if (check == Verified)
                {
                    attempts.Add($"{name}: OK");
                    return new UploadResult(true, name, attempts);
                }

                attempts.Add($"{name}: CDP call accepted but input not populated ({check})");
            }
            catch (Exception ex)
            {
                attempts.Add($"{name}: {ex.GetType().Name}: {ex.Message.ReplaceLineEndings(" ")}");
            }
        }

        return new UploadResult(false, null, attempts);
    }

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

    private async Task<string> VerifyAsync(string cssSelector, string absolutePath)
    {
        string selector = JsonSerializer.Serialize(cssSelector);
        string script = $$"""
            (function () {
              var e = document.querySelector({{selector}});
              if (!e) { return JSON.stringify({ found: false }); }
              var f = e.files;
              return JSON.stringify({
                found: true,
                count: f ? f.length : -1,
                name: (f && f.length) ? f[0].name : null
              });
            })()
            """;

        string raw = await _core.ExecuteScriptAsync(script);
        string? json = JsonSerializer.Deserialize<string>(raw);
        if (json is null)
        {
            return "verification script returned null";
        }

        using JsonDocument document = JsonDocument.Parse(json);
        JsonElement root = document.RootElement;
        if (!root.GetProperty("found").GetBoolean())
        {
            return "selector not found in page";
        }

        int count = root.GetProperty("count").GetInt32();
        string? name = root.TryGetProperty("name", out JsonElement nameElement) && nameElement.ValueKind == JsonValueKind.String
            ? nameElement.GetString()
            : null;

        if (count != 1)
        {
            return $"files.length={count}";
        }

        return string.Equals(name, Path.GetFileName(absolutePath), StringComparison.OrdinalIgnoreCase)
            ? Verified
            : $"first file name='{name}'";
    }
}
