// © 2026 Stefano Vesco (IK0VCK) - CatSW. All rights reserved.
using System.IO;
using System.Text.Json;
using Microsoft.Web.WebView2.Core;
using TAIGUI.Core;

namespace TAIGUI;

/// <summary>
/// Manual trial of a provider profile against the page shown by the WebView2, for the calibration of task 5.9: it counts the
/// elements each selector finds, installs a <see cref="DomBridge"/> that logs the streaming changes, uploads a small text file
/// with <see cref="Uploader"/> (and checks from the page itself whether the file really arrived: some pages clear the input right
/// after the <c>change</c> event, so <c>files.length</c> alone can report a false failure) and sends the profile's
/// <c>autoSendText</c> with <see cref="PromptDriver"/>. Every outcome goes to the log callback; the send runs even when the upload
/// failed, so each step is evidenced on its own. Nothing is raised as an artifact or a turn event.
/// </summary>
internal sealed class ProfileTrial : IDisposable
{
    private const string FilePrefix = "taigui-prova";

    private static readonly JsonSerializerOptions CaseInsensitive = new() { PropertyNameCaseInsensitive = true };

    private readonly CoreWebView2 _core;
    private readonly Action<string> _log;
    private DomBridge? _bridge;

    private sealed record ChangeSeen(int Count, string? Name);

    private sealed record UploadEvidence(List<ChangeSeen>? Changes, int NameInPage);

    internal ProfileTrial(CoreWebView2 core, Action<string> log)
    {
        ArgumentNullException.ThrowIfNull(core);
        ArgumentNullException.ThrowIfNull(log);
        _core = core;
        _log = log;
    }

    /// <summary>Runs the trial on the current page: selectors, bridge, upload, send. Stops after a failed upload.</summary>
    internal async Task RunAsync(ProviderProfile profile, CancellationToken cancellationToken = default)
    {
        ArgumentNullException.ThrowIfNull(profile);

        _log($"profilo {profile.ProviderName} ({profile.FileName}), pagina {HostOf(_core.Source)}");
        await CheckSelectorsAsync(profile);
        await InstallBridgeAsync(profile);

        await InstallChangeListenerAsync();

        // The page reads the file when the message is sent, so the temporary file is left in place.
        string path = Path.Combine(Path.GetTempPath(), $"{FilePrefix}-{DateTime.Now:yyyyMMdd-HHmmss}.txt");
        await File.WriteAllTextAsync(path, "File di prova TAIGUI (task 5.9).\n", cancellationToken);

        UploadResult upload = await new Uploader(_core).UploadAsync(profile.UploadMechanism.FileInputSelector, path);
        foreach (string attempt in upload.Attempts)
        {
            _log("upload: " + attempt);
        }

        UploadEvidence evidence = await ReadUploadEvidenceAsync(cancellationToken);
        List<ChangeSeen> changes = evidence.Changes ?? [];
        _log($"upload, vista dalla pagina: eventi change {changes.Count} (files.length al momento: " +
            $"{(changes.Count == 0 ? "-" : string.Join(",", changes.Select(c => c.Count)))}), nome del file nella pagina {evidence.NameInPage} volte");

        if (upload.Success)
        {
            _log($"upload riuscito (variante {upload.Variant}): controlla che l'allegato compaia nella pagina");
        }
        else if (changes.Any(c => c.Count >= 1) || evidence.NameInPage > 0)
        {
            _log("upload EFFETTIVO nonostante il verdetto negativo di Uploader: la pagina riceve il file ma azzera l'input, " +
                "quindi la verifica con files.length non e' affidabile su questo provider");
        }
        else
        {
            _log("upload NON riuscito: nessun evento change e nessun allegato nella pagina");
        }

        var driver = new PromptDriver(_core) { ActiveProfile = profile };
        PromptSendResult sent = await driver.SendAsync(profile.AutoSendText, cancellationToken);
        if (sent.Sent)
        {
            _log($"invio riuscito (testo \"{profile.AutoSendText}\"): osserva il log, attesi 'streaming iniziato' e 'streaming finito'");
        }
        else
        {
            _log($"invio NON riuscito al passo {sent.FailedStep}: {sent.Detail}");
        }
    }

    public void Dispose() => _bridge?.Dispose();

    private async Task CheckSelectorsAsync(ProviderProfile profile)
    {
        var selectors = new Dictionary<string, string>
        {
            ["input"] = profile.PromptControls.InputSelector,
            ["send"] = profile.PromptControls.SendSelector,
            ["fileInput"] = profile.UploadMechanism.FileInputSelector,
        };
        AddIfPresent(selectors, "streaming", profile.PromptControls.StreamingIndicatorSelector);
        AddIfPresent(selectors, "completed", profile.PromptControls.CompletedIndicatorSelector);
        AddIfPresent(selectors, "openUpload", profile.UploadMechanism.OpenUploadSelector);

        // Selectors enter the script only as a JSON object, never concatenated into code.
        string config = JsonSerializer.Serialize(selectors);
        string script =
            "(function () { var cfg = " + config + "; var out = {};" +
            " for (var k in cfg) { try { out[k] = document.querySelectorAll(cfg[k]).length; } catch (e) { out[k] = -1; } }" +
            " return JSON.stringify(out); })()";

        string raw = await _core.ExecuteScriptAsync(script);
        string? json = JsonSerializer.Deserialize<string>(raw);
        var counts = json is null ? null : JsonSerializer.Deserialize<Dictionary<string, int>>(json);
        if (counts is null)
        {
            _log("selettori: nessun risultato dalla pagina");
            return;
        }

        _log("selettori, elementi trovati (-1 = selettore non valido): " + string.Join(", ", counts.Select(c => $"{c.Key}={c.Value}")));
    }

    private async Task InstallBridgeAsync(ProviderProfile profile)
    {
        _bridge?.Dispose();
        _bridge = new DomBridge(_core);
        _bridge.StreamingChanged += (_, streaming) => _log(streaming ? "bridge: streaming iniziato" : "bridge: streaming finito");
        _bridge.UserSubmitted += (_, _) => _log("bridge: invio rilevato (user-submit)");
        await _bridge.InstallAsync(profile);

        if (profile.PromptControls.StreamingIndicatorSelector is null)
        {
            _log("attenzione: il profilo non ha streamingIndicatorSelector, nessuno stato di streaming");
        }
    }

    /// <summary>Records, in the capture phase (before the page's own handlers can clear the input), every change of a file input.</summary>
    private async Task InstallChangeListenerAsync()
    {
        const string script = """
            (function () {
              if (!window.__taiChanges) {
                window.__taiChanges = [];
                window.addEventListener("change", function (e) {
                  var t = e.target;
                  if (t && t.tagName === "INPUT" && t.type === "file") {
                    window.__taiChanges.push({ count: t.files ? t.files.length : -1, name: (t.files && t.files.length) ? t.files[0].name : null });
                  }
                }, true);
              }
              window.__taiChanges.length = 0;
              return "ok";
            })()
            """;
        await _core.ExecuteScriptAsync(script);
    }

    /// <summary>Reads the recorded change events and counts how many times the trial file name is visible in the page, polling for up to 3 s.</summary>
    private async Task<UploadEvidence> ReadUploadEvidenceAsync(CancellationToken cancellationToken)
    {
        string script =
            "(function () { var text = document.body ? document.body.innerText : \"\"; var n = 0; var i = -1;" +
            " while ((i = text.indexOf(" + JsonSerializer.Serialize(FilePrefix) + ", i + 1)) >= 0) { n++; }" +
            " return JSON.stringify({ changes: window.__taiChanges || [], nameInPage: n }); })()";

        var evidence = new UploadEvidence([], 0);
        for (int attempt = 0; attempt < 6; attempt++)
        {
            string raw = await _core.ExecuteScriptAsync(script);
            string? json = JsonSerializer.Deserialize<string>(raw);
            if (json is not null && JsonSerializer.Deserialize<UploadEvidence>(json, CaseInsensitive) is { } read)
            {
                evidence = read;
                if (evidence.NameInPage > 0 || evidence.Changes is { Count: > 0 })
                {
                    break;
                }
            }

            await Task.Delay(500, cancellationToken);
        }

        return evidence;
    }

    private static void AddIfPresent(Dictionary<string, string> selectors, string name, string? selector)
    {
        if (!string.IsNullOrWhiteSpace(selector))
        {
            selectors[name] = selector;
        }
    }

    private static string HostOf(string? source) =>
        Uri.TryCreate(source, UriKind.Absolute, out Uri? uri) ? uri.Host : "?";
}
