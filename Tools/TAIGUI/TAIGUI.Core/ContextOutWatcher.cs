// © 2026 Stefano Vesco (IK0VCK) - CatSW. All rights reserved.
#nullable enable
using System;
using System.Diagnostics.CodeAnalysis;
using System.IO;

namespace TAIGUI.Core;

/// <summary>A <c>context-out-&lt;X&gt;.md</c> file is complete.</summary>
public sealed class ContextOutReadyEventArgs : EventArgs
{
    public ContextOutReadyEventArgs(string filePath, string requestName)
    {
        FilePath = filePath;
        RequestName = requestName;
    }

    /// <summary>Full path of the <c>context-out-&lt;X&gt;.md</c> file.</summary>
    public string FilePath { get; }

    /// <summary>Name of the matching request, <c>context-request-&lt;X&gt;.md</c>.</summary>
    public string RequestName { get; }
}

/// <summary>
/// Watches <c>&lt;root&gt;/.turbo-ai</c> for <c>context-out-*.md</c> and raises <see cref="ContextOutReady"/> once each
/// file has stopped growing. Only live events: files already present at start are not reported.
/// </summary>
public sealed class ContextOutWatcher : SettledFileWatcher
{
    private const string OutPrefix = "context-out-";
    private const string RequestPrefix = "context-request-";
    private const string Extension = ".md";

    public ContextOutWatcher(string turboAiDir, WatcherTiming? timing = null, TimeProvider? timeProvider = null)
        : base(turboAiDir, timing, timeProvider)
    {
    }

    /// <summary>Raised on a thread-pool thread. Handlers must not throw.</summary>
    public event EventHandler<ContextOutReadyEventArgs>? ContextOutReady;

    /// <summary>Watcher on the <c>.turbo-ai</c> folder of <paramref name="options"/>.</summary>
    public static ContextOutWatcher Create(ShellOptions options)
    {
        ArgumentNullException.ThrowIfNull(options);
        return new ContextOutWatcher(options.TurboAiDir);
    }

    /// <summary>
    /// <c>context-out-&lt;X&gt;.md</c> (case-insensitive, <c>X</c> not empty) gives <c>context-request-&lt;X&gt;.md</c>.
    /// </summary>
    public static bool TryGetRequestName(string? fileName, [NotNullWhen(true)] out string? requestName)
    {
        requestName = null;
        if (fileName is null
            || !fileName.StartsWith(OutPrefix, StringComparison.OrdinalIgnoreCase)
            || !fileName.EndsWith(Extension, StringComparison.OrdinalIgnoreCase))
        {
            return false;
        }

        string x = fileName.Substring(OutPrefix.Length, fileName.Length - OutPrefix.Length - Extension.Length);
        if (x.Length == 0)
        {
            return false;
        }

        requestName = RequestPrefix + x + Extension;
        return true;
    }

    protected override bool Matches(string fileName) => TryGetRequestName(fileName, out _);

    protected override void OnSettled(string path)
    {
        if (TryGetRequestName(Path.GetFileName(path), out string? requestName))
        {
            ContextOutReady?.Invoke(this, new ContextOutReadyEventArgs(path, requestName));
        }
    }
}
