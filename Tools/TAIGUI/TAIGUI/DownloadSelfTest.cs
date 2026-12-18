// © 2026 Stefano Vesco (IK0VCK) - CatSW. All rights reserved.
using System.IO;
using System.IO.Compression;
using System.Net;
using System.Net.Sockets;
using System.Text;
using Microsoft.Web.WebView2.Core;
using TAIGUI.Core;

namespace TAIGUI;

/// <summary>
/// <c>--selftest download</c>: serves two attachments from a loopback <see cref="HttpListener"/>, clicks their links
/// in the page and checks the gate. Requires <c>--downloads &lt;temp folder&gt;</c>; the real Downloads folder is
/// compared before and after. Output is ASCII only (stdout of a WinExe).
/// </summary>
internal static class DownloadSelfTest
{
    public const string Name = "download";

    private const string ContextName = "context-request-selftest.md";
    private const string ZipName = "FromLlm-selftest.zip";
    private const string ZipEntryName = "selftest/hello.txt";
    private const int WaitMilliseconds = 15000;
    private const int PollMilliseconds = 100;

    private const string PageHtml =
        "<!doctype html><html><head><meta charset=\"utf-8\"><title>download selftest</title></head><body>"
        + "<a id=\"ctx\" href=\"/" + ContextName + "\">context</a> "
        + "<a id=\"zip\" href=\"/" + ZipName + "\">zip</a></body></html>";

    /// <returns>0 when every check passes, 1 otherwise.</returns>
    public static async Task<int> RunAsync(CoreWebView2 core, ShellOptions options, TextWriter output)
    {
        output.WriteLine("SELFTEST download");

        string realDownloads = ShellOptions.ResolveDownloadsFolder();
        if (SamePath(realDownloads, options.DownloadsDir))
        {
            output.WriteLine("FAIL: --downloads must be a temporary folder, not the real Downloads folder");
            return 1;
        }

        Directory.CreateDirectory(options.DownloadsDir);
        HashSet<string> realBefore = Snapshot(realDownloads);

        int port = GetFreePort();
        string baseUrl = $"http://127.0.0.1:{port}/";
        using var listener = new HttpListener();
        listener.Prefixes.Add(baseUrl);
        listener.Start();
        Task serving = ServeAsync(listener);

        using var interceptor = new DownloadInterceptor(core, options)
        {
            ActiveProfile = BuildTestProfile(baseUrl),
        };

        var pending = new TaskCompletionSource<PendingArtifact>(TaskCreationOptions.RunContinuationsAsynchronously);
        interceptor.ArtifactPending += (_, artifact) => pending.TrySetResult(artifact);
        var rejections = new List<ArtifactRejection>();
        interceptor.ArtifactRejected += (_, rejection) => rejections.Add(rejection);

        var problems = new List<string>();
        try
        {
            CoreWebView2NavigationCompletedEventArgs navigation = await NavigateAsync(core, baseUrl);
            if (!navigation.IsSuccess)
            {
                output.WriteLine("FAIL: navigation error " + navigation.WebErrorStatus);
                return 1;
            }

            // 1. context-request: auto-approved in every mode, no interaction.
            await core.ExecuteScriptAsync("document.getElementById('ctx').click()");
            string contextTarget = Path.Combine(options.DownloadsDir, ContextName);
            bool arrived = await WaitForAsync(() => File.Exists(contextTarget) && new FileInfo(contextTarget).Length > 0);
            output.WriteLine("[context-request] in temp downloads: " + (arrived ? "PASS" : "FAIL"));
            if (!arrived)
            {
                problems.Add("context-request not delivered");
            }

            if (pending.Task.IsCompleted)
            {
                problems.Add("context-request went through pending");
            }

            // 2. ZIP: pending first, then Approve().
            await core.ExecuteScriptAsync("document.getElementById('zip').click()");
            Task finished = await Task.WhenAny(pending.Task, Task.Delay(WaitMilliseconds));
            if (finished != pending.Task)
            {
                output.WriteLine("[zip] FAIL: no PendingArtifact within " + WaitMilliseconds + " ms");
                problems.Add("zip not pending");
            }
            else
            {
                PendingArtifact artifact = await pending.Task;
                output.WriteLine($"[zip] pending: kind={artifact.Kind} size={artifact.SizeBytes} entries={string.Join(",", artifact.Entries)}");

                if (artifact.Kind != ArtifactKind.FromLlmZip)
                {
                    problems.Add("zip kind");
                }

                if (!artifact.Path.StartsWith(options.PendingDir, StringComparison.OrdinalIgnoreCase))
                {
                    problems.Add("zip not in PendingDir");
                }

                if (!artifact.Entries.SequenceEqual(new[] { ZipEntryName }))
                {
                    problems.Add("zip entries");
                }

                string zipTarget = Path.Combine(options.DownloadsDir, ZipName);
                if (File.Exists(zipTarget))
                {
                    problems.Add("zip reached Downloads before Approve");
                }

                string approved = interceptor.Approve(artifact);
                bool ok = string.Equals(approved, zipTarget, StringComparison.OrdinalIgnoreCase)
                    && File.Exists(zipTarget)
                    && !File.Exists(artifact.Path);
                output.WriteLine("[zip] after Approve: " + (ok ? "PASS" : "FAIL"));
                if (!ok)
                {
                    problems.Add("zip not approved");
                }
            }

            if (rejections.Count > 0)
            {
                problems.Add("unexpected rejection: " + string.Join("; ", rejections.Select(r => r.FileName + " (" + r.Reason + ")")));
            }

            HashSet<string> realAfter = Snapshot(realDownloads);
            bool untouched = realAfter.SetEquals(realBefore);
            output.WriteLine("[real downloads] unchanged: " + (untouched ? "PASS" : "FAIL"));
            if (!untouched)
            {
                problems.Add("real Downloads folder changed");
            }
        }
        finally
        {
            listener.Stop();
            try
            {
                await serving;
            }
            catch (Exception ex) when (ex is HttpListenerException or ObjectDisposedException or InvalidOperationException)
            {
                // The listener is stopped on purpose.
            }
        }

        foreach (string problem in problems)
        {
            output.WriteLine("PROBLEM: " + problem);
        }

        output.WriteLine(problems.Count == 0 ? "RESULT: PASS (exit 0)" : "RESULT: FAIL (exit 1)");
        return problems.Count == 0 ? 0 : 1;
    }

    private static ProviderProfile BuildTestProfile(string baseUrl) =>
        new(
            FileName: "selftest.json",
            FilePath: "selftest.json",
            Source: ProviderProfileSource.User,
            SchemaVersion: ProviderProfileDefaults.SchemaVersion,
            ProviderName: "selftest",
            ChatUrl: new Uri(baseUrl),
            AllowedHosts: new[] { "127.0.0.1" },
            DownloadDetection: new DownloadDetection(Array.Empty<string>(), Array.Empty<string>()),
            UploadMechanism: new UploadMechanism(ProviderProfileDefaults.FileInputSelector, null),
            PromptControls: new PromptControls(
                ProviderProfileDefaults.InputSelector,
                ProviderProfileDefaults.SendSelector,
                null,
                null),
            AutoSendText: ProviderProfileDefaults.AutoSendText,
            Timeouts: new ProviderTimeouts(
                ProviderProfileDefaults.StepMs,
                ProviderProfileDefaults.StreamEndDebounceMs,
                ProviderProfileDefaults.ArtifactGraceMs));

    private static async Task ServeAsync(HttpListener listener)
    {
        while (listener.IsListening)
        {
            HttpListenerContext context;
            try
            {
                context = await listener.GetContextAsync();
            }
            catch (Exception ex) when (ex is HttpListenerException or ObjectDisposedException or InvalidOperationException)
            {
                return;
            }

            try
            {
                Respond(context);
            }
            catch (Exception ex) when (ex is HttpListenerException or ObjectDisposedException or IOException)
            {
                // The browser may drop the connection; the test checks results, not the transport.
            }
        }
    }

    private static void Respond(HttpListenerContext context)
    {
        string path = context.Request.Url?.AbsolutePath ?? "/";
        HttpListenerResponse response = context.Response;
        byte[] body;

        switch (path)
        {
            case "/":
                body = Encoding.UTF8.GetBytes(PageHtml);
                response.ContentType = "text/html; charset=utf-8";
                break;
            case "/" + ContextName:
                body = Encoding.UTF8.GetBytes("# selftest\n");
                response.ContentType = "application/octet-stream";
                response.AddHeader("Content-Disposition", $"attachment; filename=\"{ContextName}\"");
                break;
            case "/" + ZipName:
                body = BuildZip();
                response.ContentType = "application/octet-stream";
                response.AddHeader("Content-Disposition", $"attachment; filename=\"{ZipName}\"");
                break;
            default:
                response.StatusCode = 404;
                response.Close();
                return;
        }

        response.ContentLength64 = body.Length;
        response.OutputStream.Write(body, 0, body.Length);
        response.Close();
    }

    private static byte[] BuildZip()
    {
        using var memory = new MemoryStream();
        using (var archive = new ZipArchive(memory, ZipArchiveMode.Create, leaveOpen: true))
        {
            ZipArchiveEntry entry = archive.CreateEntry(ZipEntryName);
            using var writer = new StreamWriter(entry.Open(), new UTF8Encoding(false));
            writer.Write("hello");
        }

        return memory.ToArray();
    }

    private static int GetFreePort()
    {
        var probe = new TcpListener(IPAddress.Loopback, 0);
        probe.Start();
        try
        {
            return ((IPEndPoint)probe.LocalEndpoint).Port;
        }
        finally
        {
            probe.Stop();
        }
    }

    private static async Task<bool> WaitForAsync(Func<bool> condition)
    {
        for (int waited = 0; waited < WaitMilliseconds; waited += PollMilliseconds)
        {
            try
            {
                if (condition())
                {
                    return true;
                }
            }
            catch (IOException)
            {
                // File still being written.
            }

            await Task.Delay(PollMilliseconds);
        }

        return false;
    }

    private static HashSet<string> Snapshot(string directory) =>
        Directory.Exists(directory)
            ? new HashSet<string>(Directory.GetFileSystemEntries(directory), StringComparer.OrdinalIgnoreCase)
            : new HashSet<string>(StringComparer.OrdinalIgnoreCase);

    private static bool SamePath(string a, string b) =>
        string.Equals(
            Path.TrimEndingDirectorySeparator(Path.GetFullPath(a)),
            Path.TrimEndingDirectorySeparator(Path.GetFullPath(b)),
            StringComparison.OrdinalIgnoreCase);

    private static async Task<CoreWebView2NavigationCompletedEventArgs> NavigateAsync(CoreWebView2 core, string uri)
    {
        var completion = new TaskCompletionSource<CoreWebView2NavigationCompletedEventArgs>(
            TaskCreationOptions.RunContinuationsAsynchronously);

        void OnCompleted(object? sender, CoreWebView2NavigationCompletedEventArgs e) => completion.TrySetResult(e);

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
}
