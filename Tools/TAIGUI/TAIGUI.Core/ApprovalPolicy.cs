// © 2026 Stefano Vesco (IK0VCK) - CatSW. All rights reserved.
#nullable enable
using System;
using System.Collections.Generic;

namespace TAIGUI.Core;

/// <summary>How artifacts that need a decision are handled.</summary>
public enum ApprovalMode
{
    /// <summary>The user approves each script or ZIP (default).</summary>
    OneClick = 0,

    /// <summary>Scripts and ZIPs are approved automatically (selectable from 5.13).</summary>
    Autopilot,
}

/// <summary>What the shell does with a download.</summary>
public enum ApprovalDecision
{
    AutoApprove = 0,
    AskUser,
    Reject,
    PassThrough,
}

/// <summary>Pure gate rules for downloads started from the chat page.</summary>
public static class ApprovalPolicy
{
    /// <summary>Default size limit (25 MiB), same value as <see cref="ShellOptions.MaxArtifactBytes"/>.</summary>
    public const long MaxArtifactBytes = 25L * 1024 * 1024;

    /// <summary>
    /// Decides what to do with a download. <paramref name="sizeBytes"/> below zero means "unknown" and is never
    /// rejected by size here (the interceptor re-checks the real size on completion).
    /// </summary>
    public static ApprovalDecision Decide(
        ArtifactKind kind,
        ApprovalMode mode,
        bool hostAllowed,
        long sizeBytes,
        long maxArtifactBytes = MaxArtifactBytes)
    {
        if (kind == ArtifactKind.Unknown)
        {
            return ApprovalDecision.PassThrough;
        }

        if (!hostAllowed || sizeBytes > maxArtifactBytes)
        {
            return ApprovalDecision.Reject;
        }

        if (kind == ArtifactKind.ContextRequest)
        {
            return ApprovalDecision.AutoApprove;
        }

        return mode == ApprovalMode.Autopilot ? ApprovalDecision.AutoApprove : ApprovalDecision.AskUser;
    }

    /// <summary>True when the host of <paramref name="sourceUri"/> is in <paramref name="allowedHosts"/> (exact, case-insensitive).</summary>
    public static bool IsHostAllowed(string? sourceUri, IEnumerable<string>? allowedHosts)
    {
        if (allowedHosts is null
            || !Uri.TryCreate(sourceUri, UriKind.Absolute, out Uri? uri)
            || string.IsNullOrEmpty(uri.Host))
        {
            return false;
        }

        foreach (string host in allowedHosts)
        {
            if (string.Equals(host, uri.Host, StringComparison.OrdinalIgnoreCase))
            {
                return true;
            }
        }

        return false;
    }
}
