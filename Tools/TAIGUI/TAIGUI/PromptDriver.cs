// © 2026 Stefano Vesco (IK0VCK) - CatSW. All rights reserved.
using System.Text.Json;
using Microsoft.Web.WebView2.Core;
using TAIGUI.Core;

namespace TAIGUI;

/// <summary>Outcome of <see cref="PromptDriver.SendAsync"/>: sent, or the step that failed and why.</summary>
internal sealed record PromptSendResult(bool Sent, string? FailedStep, string? Detail)
{
    public static PromptSendResult Success { get; } = new(true, null, null);
}

/// <summary>
/// Writes a prompt into the provider page and sends it, using the selectors of the active profile.
/// Three steps, each retried every 100 ms until it succeeds or <c>timeouts.stepMs</c> expires:
/// <c>fill</c> (text into the input), <c>send-enabled</c> (the send control exists and is enabled), <c>click</c> (send).
/// A step that expires, or fails for a reason retrying cannot fix, raises <see cref="Degraded"/> and ends the call.
/// Must be used from the UI thread.
/// </summary>
internal sealed class PromptDriver
{
    private static readonly TimeSpan PollInterval = TimeSpan.FromMilliseconds(100);

    private readonly CoreWebView2 _core;

    public PromptDriver(CoreWebView2 core)
    {
        _core = core ?? throw new ArgumentNullException(nameof(core));
    }

    /// <summary>Active provider profile; required by <see cref="SendAsync"/>.</summary>
    public ProviderProfile? ActiveProfile { get; set; }

    /// <summary>Raised when a step fails; the shell maps it to <see cref="TurnEvent.Degraded"/>.</summary>
    public event EventHandler<PromptSendResult>? Degraded;

    /// <summary>
    /// Fills the prompt input with <paramref name="text"/> (replacing its content) and clicks send.
    /// Returns <see cref="PromptSendResult.Success"/> or the failure (also raised through <see cref="Degraded"/>).
    /// </summary>
    /// <exception cref="InvalidOperationException">No active profile.</exception>
    public async Task<PromptSendResult> SendAsync(string text, CancellationToken cancellationToken = default)
    {
        ArgumentException.ThrowIfNullOrEmpty(text);
        ProviderProfile profile = ActiveProfile ?? throw new InvalidOperationException("No active provider profile.");

        PromptControls controls = profile.PromptControls;
        TimeSpan timeout = TimeSpan.FromMilliseconds(profile.Timeouts.StepMs);

        string fillScript = DomScripts.BuildSetTextScript(controls.InputSelector, text);
        string stateScript = DomScripts.BuildSendStateScript(controls.SendSelector);
        string clickScript = DomScripts.BuildClickScript(controls.SendSelector);

        PromptSendResult? failure = await RunStepAsync(
            "fill",
            token => AttemptAsync(fillScript, r => r.Ok ? null : r.Error ?? "fill-failed", token),
            timeout,
            cancellationToken);
        if (failure is not null)
        {
            return failure;
        }

        failure = await RunStepAsync(
            "send-enabled",
            token => AttemptAsync(
                stateScript,
                r => !r.Found ? r.Error ?? "send-not-found" : r.Enabled ? null : "send-disabled",
                token),
            timeout,
            cancellationToken);
        if (failure is not null)
        {
            return failure;
        }

        failure = await RunStepAsync(
            "click",
            token => AttemptAsync(clickScript, r => r.Ok ? null : r.Error ?? "click-failed", token),
            timeout,
            cancellationToken);

        return failure ?? PromptSendResult.Success;
    }

    private async Task<PromptSendResult?> RunStepAsync(
        string step,
        Func<CancellationToken, Task<StepAttempt>> attempt,
        TimeSpan timeout,
        CancellationToken cancellationToken)
    {
        using CancellationTokenSource timeoutSource = CancellationTokenSource.CreateLinkedTokenSource(cancellationToken);
        timeoutSource.CancelAfter(timeout);

        string detail = "no attempt completed";
        try
        {
            while (true)
            {
                StepAttempt outcome = await attempt(timeoutSource.Token);
                if (outcome.Error is null)
                {
                    return null;
                }

                detail = outcome.Error;
                if (outcome.Fatal)
                {
                    break;
                }

                await Task.Delay(PollInterval, timeoutSource.Token);
            }
        }
        catch (OperationCanceledException) when (!cancellationToken.IsCancellationRequested)
        {
            detail = $"timeout after {timeout.TotalMilliseconds:0} ms ({detail})";
        }

        PromptSendResult failure = new(false, step, detail);
        Degraded?.Invoke(this, failure);
        return failure;
    }

    private async Task<StepAttempt> AttemptAsync(string script, Func<DomScriptResult, string?> evaluate, CancellationToken token)
    {
        try
        {
            string raw = await _core.ExecuteScriptAsync(script).WaitAsync(token);
            DomScriptResult result = DomScripts.ParseResult(JsonSerializer.Deserialize<string>(raw));
            string? error = evaluate(result);
            return error is null ? StepAttempt.Done : new StepAttempt(error, DomScripts.IsPermanentError(result.Error));
        }
        catch (Exception ex) when (ex is not OperationCanceledException)
        {
            return new StepAttempt($"{ex.GetType().Name}: {ex.Message.ReplaceLineEndings(" ")}", false);
        }
    }

    private readonly record struct StepAttempt(string? Error, bool Fatal)
    {
        public static StepAttempt Done => default;
    }
}
