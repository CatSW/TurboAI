// © 2026 Stefano Vesco (IK0VCK) - CatSW. All rights reserved.
using System.IO;
using System.Text;
using Microsoft.Web.WebView2.Core;
using TAIGUI.Core;

namespace TAIGUI;

/// <summary>Outcome of a calibration probe: the saved file and a one-line summary of what the page contained.</summary>
internal sealed record DomProbeResult(string FilePath, string Summary);

/// <summary>
/// Runs <see cref="DomProbeScript"/> in the page currently shown by the WebView2 and saves its result in
/// <c>%LOCALAPPDATA%\TAIGUI\probe\&lt;profile&gt;-&lt;yyyyMMdd-HHmmss&gt;.json</c>. It reads the page, it never changes it.
/// </summary>
internal static class DomProbe
{
    internal static string ProbeDirectory =>
        Path.Combine(
            Environment.GetFolderPath(Environment.SpecialFolder.LocalApplicationData),
            AppInfo.Name,
            "probe");

    internal static async Task<DomProbeResult> RunAsync(
        CoreWebView2 core,
        string profileName,
        DateTimeOffset moment,
        CancellationToken cancellationToken = default)
    {
        ArgumentNullException.ThrowIfNull(core);

        string raw = await core.ExecuteScriptAsync(DomProbeScript.Build());
        string? json = DomProbeScript.UnwrapResult(raw);
        if (!DomProbeScript.TryFormat(json, out string? formatted, out string? summary))
        {
            throw new InvalidOperationException("la pagina non ha restituito un risultato valido (in caricamento o script non eseguito)");
        }

        Directory.CreateDirectory(ProbeDirectory);
        string path = UniquePath(Path.Combine(ProbeDirectory, DomProbeScript.BuildFileName(profileName, moment)));
        await File.WriteAllTextAsync(path, formatted, new UTF8Encoding(false), cancellationToken);
        return new DomProbeResult(path, summary);
    }

    /// <summary>Two probes in the same second must not overwrite each other: the second gets a <c>-2</c>, then <c>-3</c>, suffix.</summary>
    private static string UniquePath(string path)
    {
        if (!File.Exists(path))
        {
            return path;
        }

        string directory = Path.GetDirectoryName(path)!;
        string stem = Path.GetFileNameWithoutExtension(path);
        string extension = Path.GetExtension(path);
        for (int n = 2; ; n++)
        {
            string candidate = Path.Combine(directory, $"{stem}-{n}{extension}");
            if (!File.Exists(candidate))
            {
                return candidate;
            }
        }
    }
}
