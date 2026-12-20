// © 2026 Stefano Vesco (IK0VCK) - CatSW. All rights reserved.
using Microsoft.Web.WebView2.Core;
using TAIGUI.Core;

namespace TAIGUI;

/// <summary>
/// Injects the bridge script of the active provider profile and turns the messages it posts into events.
/// Messages are accepted only from pages whose host is in <see cref="ProviderProfile.AllowedHosts"/>
/// (<see cref="ApprovalPolicy.IsHostAllowed"/>). The shell maps the events to <see cref="TurnEvent"/>:
/// <c>StreamingChanged(true)</c> to <see cref="TurnEvent.StreamingStarted"/>, <c>StreamingChanged(false)</c> to
/// <see cref="TurnEvent.StreamingEnded"/>, <c>UserSubmitted</c> to <see cref="TurnEvent.UserSubmitted"/>.
/// Must be used from the UI thread.
/// </summary>
internal sealed class DomBridge : IDisposable
{
    private readonly CoreWebView2 _core;
    private IReadOnlyList<string> _allowedHosts = Array.Empty<string>();
    private string? _scriptId;
    private bool _disposed;

    public DomBridge(CoreWebView2 core)
    {
        _core = core ?? throw new ArgumentNullException(nameof(core));
        _core.WebMessageReceived += OnWebMessageReceived;
    }

    /// <summary>Raised when the streaming indicator appears (true) or disappears (false).</summary>
    public event EventHandler<bool>? StreamingChanged;

    /// <summary>Raised when a prompt is sent from the page (click on send, Enter in the input), including the shell's own sends.</summary>
    public event EventHandler? UserSubmitted;

    /// <summary>
    /// Installs the bridge for <paramref name="profile"/>: registered for every future document and run now in the current one.
    /// Calling it again (profile change or hot reload) replaces the previous bridge.
    /// </summary>
    public async Task InstallAsync(ProviderProfile profile)
    {
        ArgumentNullException.ThrowIfNull(profile);
        ObjectDisposedException.ThrowIf(_disposed, this);

        string script = DomScripts.BuildBridgeScript(profile.PromptControls);
        string newId = await _core.AddScriptToExecuteOnDocumentCreatedAsync(script);
        RemoveInstalledScript();
        _scriptId = newId;
        _allowedHosts = profile.AllowedHosts;
        await _core.ExecuteScriptAsync(script);
    }

    public void Dispose()
    {
        if (_disposed)
        {
            return;
        }

        _disposed = true;
        _core.WebMessageReceived -= OnWebMessageReceived;
        RemoveInstalledScript();
    }

    private void OnWebMessageReceived(object? sender, CoreWebView2WebMessageReceivedEventArgs e)
    {
        if (!ApprovalPolicy.IsHostAllowed(e.Source, _allowedHosts))
        {
            return;
        }

        string json;
        try
        {
            json = e.WebMessageAsJson;
        }
        catch (ArgumentException)
        {
            return;
        }

        if (!DomScripts.TryParseBridgeMessage(json, out BridgeMessage? message))
        {
            return;
        }

        switch (message.Kind)
        {
            case BridgeMessageKind.StreamingState:
                StreamingChanged?.Invoke(this, message.Streaming);
                break;

            case BridgeMessageKind.UserSubmit:
                UserSubmitted?.Invoke(this, EventArgs.Empty);
                break;
        }
    }

    private void RemoveInstalledScript()
    {
        if (_scriptId is null)
        {
            return;
        }

        _core.RemoveScriptToExecuteOnDocumentCreated(_scriptId);
        _scriptId = null;
    }
}
