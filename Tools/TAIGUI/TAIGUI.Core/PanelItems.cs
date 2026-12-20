// © 2026 Stefano Vesco (IK0VCK) - CatSW. All rights reserved.
#nullable enable
using System;
using System.Collections.Generic;
using System.Globalization;
using System.IO;
using System.Windows.Input;

namespace TAIGUI.Core;

/// <summary>One line of the panel log.</summary>
public sealed record LogEntry(DateTimeOffset Time, string Source, string Message)
{
    public string Display =>
        Time.ToString("HH:mm:ss", CultureInfo.InvariantCulture) + " [" + Source + "] " + Message;
}

/// <summary>What the last probe found out about <c>from-llm-watcher.py</c>.</summary>
public enum WatcherStatus
{
    /// <summary>Not probed yet, or the probe could not tell.</summary>
    Unknown = 0,

    Running,

    Stopped,
}

/// <summary>The selected provider profile changed.</summary>
/// <param name="Profile">The new profile, or null when none is selected any more.</param>
/// <param name="Navigate">True when the user picked it (the browser must go to its chat URL); false after a hot reload.</param>
public sealed record SelectedProfileChangedEventArgs(ProviderProfile? Profile, bool Navigate);

/// <summary>A downloaded artifact waiting for the user's decision, with the commands of its two buttons.</summary>
public sealed class PendingItem
{
    private const long KiB = 1024;
    private const long MiB = 1024 * KiB;

    public PendingItem(PendingArtifact artifact, Action<PendingItem> onApprove, Action<PendingItem> onReject)
    {
        Artifact = artifact ?? throw new ArgumentNullException(nameof(artifact));
        ArgumentNullException.ThrowIfNull(onApprove);
        ArgumentNullException.ThrowIfNull(onReject);

        ApproveCommand = new RelayCommand(() => onApprove(this));
        RejectCommand = new RelayCommand(() => onReject(this));
    }

    public PendingArtifact Artifact { get; }

    public string Name => Path.GetFileName(Artifact.Path);

    public string KindText => Artifact.Kind.ToString();

    public string SizeText => FormatSize(Artifact.SizeBytes);

    /// <summary>Kind and size on one line.</summary>
    public string Summary => KindText + " · " + SizeText;

    /// <summary>ZIP entry names (never extracted); empty for other kinds.</summary>
    public IReadOnlyList<string> Entries => Artifact.Entries;

    public ICommand ApproveCommand { get; }

    public ICommand RejectCommand { get; }

    public static string FormatSize(long bytes)
    {
        if (bytes < 0)
        {
            return "dimensione ignota";
        }

        if (bytes < KiB)
        {
            return bytes.ToString(CultureInfo.InvariantCulture) + " B";
        }

        return bytes < MiB
            ? ((double)bytes / KiB).ToString("0.#", CultureInfo.InvariantCulture) + " KiB"
            : ((double)bytes / MiB).ToString("0.#", CultureInfo.InvariantCulture) + " MiB";
    }
}
