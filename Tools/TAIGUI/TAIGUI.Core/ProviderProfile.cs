// © 2026 Stefano Vesco (IK0VCK) - CatSW. All rights reserved.
#nullable enable
using System;
using System.Collections.Generic;

namespace TAIGUI.Core;

/// <summary>Where a provider profile was loaded from.</summary>
public enum ProviderProfileSource
{
    /// <summary><c>providers</c> folder next to the executable.</summary>
    Bundled = 0,

    /// <summary><c>%LOCALAPPDATA%\TAIGUI\providers</c>; wins over <see cref="Bundled"/> on equal file name.</summary>
    User,
}

/// <summary>Generic defaults for the optional keys of provider profile schema v1.</summary>
public static class ProviderProfileDefaults
{
    public const int SchemaVersion = 1;
    public const string FileInputSelector = "input[type=\"file\"]";
    public const string InputSelector = "textarea";
    public const string SendSelector = "button[type=\"submit\"]";
    public const string AutoSendText = "Allegato.";
    public const int StepMs = 8000;
    public const int StreamEndDebounceMs = 1200;
    public const int ArtifactGraceMs = 4000;
}

/// <summary>Timeouts of a provider profile, in milliseconds (all greater than zero).</summary>
public sealed record ProviderTimeouts(int StepMs, int StreamEndDebounceMs, int ArtifactGraceMs);

/// <summary>How generated artifacts are detected in the page.</summary>
public sealed record DownloadDetection(
    IReadOnlyList<string> Selectors,
    IReadOnlyList<string> AttributePatterns);

/// <summary>How files are attached to the prompt.</summary>
public sealed record UploadMechanism(string FileInputSelector, string? OpenUploadSelector);

/// <summary>Selectors of the prompt box and of the generation state indicators.</summary>
public sealed record PromptControls(
    string InputSelector,
    string SendSelector,
    string? StreamingIndicatorSelector,
    string? CompletedIndicatorSelector);

/// <summary>A validated provider profile (schema v1), as loaded from one JSON file.</summary>
public sealed record ProviderProfile(
    string FileName,
    string FilePath,
    ProviderProfileSource Source,
    int SchemaVersion,
    string ProviderName,
    Uri ChatUrl,
    IReadOnlyList<string> AllowedHosts,
    DownloadDetection DownloadDetection,
    UploadMechanism UploadMechanism,
    PromptControls PromptControls,
    string AutoSendText,
    ProviderTimeouts Timeouts)
{
    /// <summary>True for files whose name starts with an underscore (e.g. <c>_template.json</c>): not meant to be selectable.</summary>
    public bool IsTemplate => FileName.StartsWith('_');
}

/// <summary>A validation or read error of one profile file, pointing at the offending key.</summary>
/// <param name="File">Full path of the file.</param>
/// <param name="Key">JSON key path (e.g. <c>timeouts.stepMs</c>, <c>allowedHosts[0]</c>) or <c>$</c> for the whole file.</param>
/// <param name="Message">What is wrong.</param>
public sealed record ProviderProfileError(string File, string Key, string Message)
{
    public override string ToString() => $"{File} [{Key}] {Message}";
}

/// <summary>Outcome of loading all profile folders: valid profiles plus the errors of the files that were rejected.</summary>
public sealed record ProviderProfileLoadResult(
    IReadOnlyList<ProviderProfile> Profiles,
    IReadOnlyList<ProviderProfileError> Errors)
{
    public static ProviderProfileLoadResult Empty { get; } =
        new(Array.Empty<ProviderProfile>(), Array.Empty<ProviderProfileError>());
}

/// <summary>Raised by <see cref="ProviderProfileLoader"/> after a hot reload.</summary>
public sealed class ProfilesChangedEventArgs : EventArgs
{
    public ProfilesChangedEventArgs(ProviderProfileLoadResult result)
    {
        Result = result ?? throw new ArgumentNullException(nameof(result));
    }

    public ProviderProfileLoadResult Result { get; }
}
