// © 2026 Stefano Vesco (IK0VCK) - CatSW. All rights reserved.
using System.IO;
using Microsoft.Web.WebView2.Core;
using TAIGUI.Core;

namespace TAIGUI;

/// <summary>Why a download was refused.</summary>
internal sealed record ArtifactRejection(string FileName, string Reason);

/// <summary>
/// Intercepts <c>CoreWebView2.DownloadStarting</c> and routes artifacts through <see cref="ApprovalPolicy"/>.
/// It never extracts nor runs anything: approved files land in the Downloads folder, where the Python watcher takes over.
/// Must be used from the UI thread (WebView2 events and the pending bookkeeping are not synchronised).
/// </summary>
internal sealed class DownloadInterceptor : IDisposable
{
    private readonly CoreWebView2 _core;
    private readonly ShellOptions _options;
    private readonly Dictionary<string, string> _pending = new(StringComparer.OrdinalIgnoreCase);

    public DownloadInterceptor(CoreWebView2 core, ShellOptions options)
    {
        _core = core ?? throw new ArgumentNullException(nameof(core));
        _options = options ?? throw new ArgumentNullException(nameof(options));
        _core.DownloadStarting += OnDownloadStarting;
    }

    /// <summary>Gate mode; <see cref="ApprovalMode.OneClick"/> by default.</summary>
    public ApprovalMode Mode { get; set; } = ApprovalMode.OneClick;

    /// <summary>Active provider profile; without one no host is allowed and recognised artifacts are rejected.</summary>
    public ProviderProfile? ActiveProfile { get; set; }

    /// <summary>Raised when an artifact is complete in the pending folder and waits for <see cref="Approve"/> or <see cref="Reject"/>.</summary>
    public event EventHandler<PendingArtifact>? ArtifactPending;

    /// <summary>Raised when a recognised artifact is refused (host not allowed or too large).</summary>
    public event EventHandler<ArtifactRejection>? ArtifactRejected;

    /// <summary>Moves a pending artifact to the Downloads folder (name kept; <c>-N</c> before the extension if taken). Returns the final path.</summary>
    public string Approve(PendingArtifact artifact)
    {
        ArgumentNullException.ThrowIfNull(artifact);

        if (!_pending.Remove(artifact.Path, out string? directory))
        {
            throw new InvalidOperationException("Unknown or already handled pending artifact: " + artifact.Path);
        }

        Directory.CreateDirectory(_options.DownloadsDir);
        string destination = ArtifactFiles.GetUniquePath(_options.DownloadsDir, Path.GetFileName(artifact.Path));
        File.Move(artifact.Path, destination);
        TryDeleteDirectory(directory);
        return destination;
    }

    /// <summary>Deletes a pending artifact.</summary>
    public void Reject(PendingArtifact artifact)
    {
        ArgumentNullException.ThrowIfNull(artifact);

        if (!_pending.Remove(artifact.Path, out string? directory))
        {
            throw new InvalidOperationException("Unknown or already handled pending artifact: " + artifact.Path);
        }

        TryDeleteFile(artifact.Path);
        TryDeleteDirectory(directory);
    }

    public void Dispose()
    {
        _core.DownloadStarting -= OnDownloadStarting;
    }

    private void OnDownloadStarting(object? sender, CoreWebView2DownloadStartingEventArgs e)
    {
        string fileName = Path.GetFileName(e.ResultFilePath);
        ArtifactKind kind = ArtifactClassifier.Classify(fileName);

        ulong? total = e.DownloadOperation.TotalBytesToReceive;
        long size = total.HasValue && total.Value > 0 && total.Value <= long.MaxValue ? (long)total.Value : -1;
        bool hostAllowed = ApprovalPolicy.IsHostAllowed(_core.Source, ActiveProfile?.AllowedHosts);

        ApprovalDecision decision = ApprovalPolicy.Decide(kind, Mode, hostAllowed, size, _options.MaxArtifactBytes);
        switch (decision)
        {
            case ApprovalDecision.PassThrough:
                // Default browser behaviour: e is left untouched.
                return;

            case ApprovalDecision.Reject:
                e.Cancel = true;
                ArtifactRejected?.Invoke(this, new ArtifactRejection(fileName, hostAllowed ? "too large" : "host not allowed"));
                return;

            case ApprovalDecision.AutoApprove:
                Directory.CreateDirectory(_options.DownloadsDir);
                string target = ArtifactFiles.GetUniquePath(_options.DownloadsDir, fileName);
                e.ResultFilePath = target;
                e.Handled = true;
                WatchAutoApproved(e.DownloadOperation, target, fileName);
                return;

            default:
                string directory = Path.Combine(_options.PendingDir, Guid.NewGuid().ToString("N"));
                Directory.CreateDirectory(directory);
                string pendingPath = Path.Combine(directory, fileName);
                e.ResultFilePath = pendingPath;
                e.Handled = true;
                WatchPending(e.DownloadOperation, pendingPath, directory, kind, fileName);
                return;
        }
    }

    // The size can be unknown at start: on completion an auto-approved file over the limit is removed.
    private void WatchAutoApproved(CoreWebView2DownloadOperation operation, string path, string fileName)
    {
        void OnStateChanged(object? sender, object args)
        {
            if (operation.State == CoreWebView2DownloadState.InProgress)
            {
                return;
            }

            operation.StateChanged -= OnStateChanged;
            if (operation.State == CoreWebView2DownloadState.Completed && IsOverLimit(path))
            {
                TryDeleteFile(path);
                ArtifactRejected?.Invoke(this, new ArtifactRejection(fileName, "too large"));
            }
        }

        operation.StateChanged += OnStateChanged;
    }

    private void WatchPending(CoreWebView2DownloadOperation operation, string path, string directory, ArtifactKind kind, string fileName)
    {
        void OnStateChanged(object? sender, object args)
        {
            if (operation.State == CoreWebView2DownloadState.InProgress)
            {
                return;
            }

            operation.StateChanged -= OnStateChanged;

            if (operation.State != CoreWebView2DownloadState.Completed)
            {
                TryDeleteFile(path);
                TryDeleteDirectory(directory);
                return;
            }

            long length = new FileInfo(path).Length;
            if (length > _options.MaxArtifactBytes)
            {
                TryDeleteFile(path);
                TryDeleteDirectory(directory);
                ArtifactRejected?.Invoke(this, new ArtifactRejection(fileName, "too large"));
                return;
            }

            IReadOnlyList<string> entries = kind == ArtifactKind.FromLlmZip
                ? ArtifactFiles.ReadZipEntryNames(path)
                : Array.Empty<string>();

            _pending[path] = directory;
            ArtifactPending?.Invoke(this, new PendingArtifact(path, kind, length, entries));
        }

        operation.StateChanged += OnStateChanged;
    }

    private bool IsOverLimit(string path)
    {
        try
        {
            return new FileInfo(path).Length > _options.MaxArtifactBytes;
        }
        catch (IOException)
        {
            return false;
        }
    }

    private static void TryDeleteFile(string path)
    {
        try
        {
            File.Delete(path);
        }
        catch (IOException)
        {
            // Best effort cleanup.
        }
        catch (UnauthorizedAccessException)
        {
            // Best effort cleanup.
        }
    }

    private static void TryDeleteDirectory(string path)
    {
        try
        {
            Directory.Delete(path, recursive: false);
        }
        catch (IOException)
        {
            // Not empty or in use: leave it.
        }
        catch (UnauthorizedAccessException)
        {
            // Best effort cleanup.
        }
    }
}
