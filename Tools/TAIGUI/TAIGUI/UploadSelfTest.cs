// © 2026 Stefano Vesco (IK0VCK) - CatSW. All rights reserved.
using System.IO;
using System.Text.Json;
using Microsoft.Web.WebView2.Core;
using TAIGUI.Core;

namespace TAIGUI;

/// <summary>
/// <c>--selftest upload</c>: loads selftest/upload-test.html, uploads a generated temp file through
/// <see cref="Uploader"/> and checks the result from the page. Output is ASCII only (stdout of a WinExe).
/// </summary>
internal static class UploadSelfTest
{
    public const string Name = "upload";

    private const string InputSelector = "#f";
    private const long SmallFileBytes = 1024;
    private const int TitlePollAttempts = 30;
    private const int TitlePollDelayMilliseconds = 100;

    private sealed record InputState(int Count, string? Name, long? Size, string? Title);

    /// <returns>0 when the small-file case fully matches, 1 otherwise.</returns>
    public static async Task<int> RunAsync(CoreWebView2 core, ShellOptions options, TextWriter output)
    {
        output.WriteLine("SELFTEST upload");
        output.WriteLine("webview2-runtime: " + core.Environment.BrowserVersionString);

        string pagePath = Path.Combine(AppContext.BaseDirectory, "selftest", "upload-test.html");
        if (!File.Exists(pagePath))
        {
            output.WriteLine("FAIL: page not found: " + pagePath);
            return 1;
        }

        CoreWebView2NavigationCompletedEventArgs navigation = await NavigateAsync(core, new Uri(pagePath).AbsoluteUri);
        if (!navigation.IsSuccess)
        {
            output.WriteLine("FAIL: navigation error " + navigation.WebErrorStatus);
            return 1;
        }

        var uploader = new Uploader(core);

        // The first case runs on a clean CDP session: its variant is the one to propagate.
        // DOM.enable is sticky for the session, so later cases may succeed with an earlier variant.
        bool smallOk = await RunCaseAsync(core, uploader, output, "small", SmallFileBytes);
        bool largeOk = await RunCaseAsync(core, uploader, output, "large", options.MaxArtifactBytes);

        output.WriteLine($"LIMIT-PROBE large ({options.MaxArtifactBytes} bytes, informational): {(largeOk ? "OK" : "FAIL")}");
        output.WriteLine(smallOk ? "RESULT: GO (exit 0)" : "RESULT: NO-GO (exit 1)");
        return smallOk ? 0 : 1;
    }

    private static async Task<CoreWebView2NavigationCompletedEventArgs> NavigateAsync(CoreWebView2 core, string uri)
    {
        var completion = new TaskCompletionSource<CoreWebView2NavigationCompletedEventArgs>(
            TaskCreationOptions.RunContinuationsAsynchronously);

        void OnCompleted(object? sender, CoreWebView2NavigationCompletedEventArgs e)
        {
            if (!e.IsSuccess || core.Source.StartsWith("file:", StringComparison.OrdinalIgnoreCase))
            {
                completion.TrySetResult(e);
            }
        }

        core.NavigationCompleted += OnCompleted;
        try
        {
            core.Navigate(uri);
            return await completion.Task;
        }
        finally
        {
            core.NavigationCompleted -= OnCompleted;
        }
    }

    private static async Task<bool> RunCaseAsync(
        CoreWebView2 core,
        Uploader uploader,
        TextWriter output,
        string label,
        long sizeBytes)
    {
        string path = Path.Combine(Path.GetTempPath(), $"taigui-upload-{label}-{Guid.NewGuid():N}.txt");
        try
        {
            using (var stream = new FileStream(path, FileMode.CreateNew, FileAccess.Write))
            {
                stream.SetLength(sizeBytes);
            }

            string expectedName = Path.GetFileName(path);
            output.WriteLine($"[{label}] file={expectedName} size={sizeBytes}");

            UploadResult result = await uploader.UploadAsync(InputSelector, path);
            output.WriteLine($"[{label}] variant={result.Variant ?? "none"}");
            foreach (string attempt in result.Attempts)
            {
                output.WriteLine($"[{label}]   attempt {attempt}");
            }

            if (!result.Success)
            {
                output.WriteLine($"[{label}] FAIL: no CDP variant populated the input");
                return false;
            }

            // Independent check: the change listener runs asynchronously, so poll the title briefly.
            string expectedTitle = "1|" + expectedName;
            InputState state = await ReadStateAsync(core);
            for (int i = 0; i < TitlePollAttempts && state.Title != expectedTitle; i++)
            {
                await Task.Delay(TitlePollDelayMilliseconds);
                state = await ReadStateAsync(core);
            }

            output.WriteLine($"[{label}] input: files.length={state.Count} name={state.Name ?? "null"} size={state.Size?.ToString() ?? "null"}");
            output.WriteLine($"[{label}] title: {state.Title ?? "null"}");

            var problems = new List<string>();
            if (state.Count != 1)
            {
                problems.Add($"files.length={state.Count}");
            }

            if (!string.Equals(state.Name, expectedName, StringComparison.OrdinalIgnoreCase))
            {
                problems.Add("name mismatch");
            }

            if (state.Size != sizeBytes)
            {
                problems.Add("size mismatch");
            }

            if (state.Title != expectedTitle)
            {
                problems.Add("title not updated by change event");
            }

            output.WriteLine(problems.Count == 0
                ? $"[{label}] PASS"
                : $"[{label}] FAIL: {string.Join("; ", problems)}");
            return problems.Count == 0;
        }
        finally
        {
            try
            {
                File.Delete(path);
            }
            catch (IOException)
            {
                // Temp file cleanup is best effort.
            }
        }
    }

    private static async Task<InputState> ReadStateAsync(CoreWebView2 core)
    {
        const string script = """
            (function () {
              var e = document.querySelector('#f');
              var f = e && e.files;
              return JSON.stringify({
                count: f ? f.length : -1,
                name: (f && f.length) ? f[0].name : null,
                size: (f && f.length) ? f[0].size : null,
                title: document.title
              });
            })()
            """;

        string raw = await core.ExecuteScriptAsync(script);
        string json = JsonSerializer.Deserialize<string>(raw) ?? "{}";
        using JsonDocument document = JsonDocument.Parse(json);
        JsonElement root = document.RootElement;

        return new InputState(
            root.GetProperty("count").GetInt32(),
            root.GetProperty("name").ValueKind == JsonValueKind.String ? root.GetProperty("name").GetString() : null,
            root.GetProperty("size").ValueKind == JsonValueKind.Number ? root.GetProperty("size").GetInt64() : null,
            root.GetProperty("title").GetString());
    }
}
