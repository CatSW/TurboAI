// © 2026 Stefano Vesco (IK0VCK) - CatSW. All rights reserved.
#nullable enable
using System;
using System.Threading;
using System.Threading.Tasks;

namespace TAIGUI.Core;

/// <summary>Tells whether <c>from-llm-watcher.py</c> is running. The real probe lives in the shell (Windows).</summary>
public interface IWatcherProbe
{
    /// <summary>
    /// True when a <c>python.exe</c> process runs <c>from-llm-watcher.py</c>, false when none does.
    /// Throws <see cref="WatcherProbeException"/> when the question cannot be answered (so "unknown" is not "not running").
    /// </summary>
    Task<bool> IsWatcherRunningAsync(CancellationToken cancellationToken = default);
}

/// <summary>What a probe looks for, as <c>aaa-startup-llm-session.cmd</c> does.</summary>
public static class WatcherProbeRules
{
    public const string ProcessImageName = "python.exe";

    public const string ScriptName = "from-llm-watcher.py";

    /// <summary>Command line contains the script name (case-insensitive, like PowerShell <c>-like '*from-llm-watcher.py*'</c>).</summary>
    public static bool IsWatcherCommandLine(string? commandLine) =>
        commandLine is not null && commandLine.Contains(ScriptName, StringComparison.OrdinalIgnoreCase);
}

/// <summary>The probe could not find out whether the watcher runs.</summary>
public sealed class WatcherProbeException : Exception
{
    public WatcherProbeException(string message, Exception? innerException = null)
        : base(message, innerException)
    {
    }
}
