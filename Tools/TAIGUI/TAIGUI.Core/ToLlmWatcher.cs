// © 2026 Stefano Vesco (IK0VCK) - CatSW. All rights reserved.
#nullable enable
using System;
using System.IO;
using System.Text;

namespace TAIGUI.Core;

/// <summary>A ToLlm file has been (re)written and has stopped changing.</summary>
public sealed class ToLlmUpdatedEventArgs : EventArgs
{
    public ToLlmUpdatedEventArgs(string filePath, string text, ToLlmResult result)
    {
        FilePath = filePath;
        Text = text;
        Result = result;
    }

    public string FilePath { get; }

    /// <summary>Whole content (UTF-8, or UTF-16 when the file starts with a byte order mark).</summary>
    public string Text { get; }

    public ToLlmResult Result { get; }
}

/// <summary>
/// Watches the Downloads folder for <c>ToLlm.txt</c> and raises <see cref="ToLlmUpdated"/> after each rewrite, once the
/// file has stopped changing. An empty file (the scripts truncate it before writing) raises nothing.
/// </summary>
public sealed class ToLlmWatcher : SettledFileWatcher
{
    /// <summary>The only name the scripts write in Downloads (<c>tick-tack.cmd</c> copies it elsewhere and never renames it).</summary>
    public const string FileName = "ToLlm.txt";

    public ToLlmWatcher(string downloadsDir, WatcherTiming? timing = null, TimeProvider? timeProvider = null)
        : base(downloadsDir, timing, timeProvider)
    {
    }

    /// <summary>Raised on a thread-pool thread. Handlers must not throw.</summary>
    public event EventHandler<ToLlmUpdatedEventArgs>? ToLlmUpdated;

    /// <summary>Watcher on the Downloads folder of <paramref name="options"/>.</summary>
    public static ToLlmWatcher Create(ShellOptions options)
    {
        ArgumentNullException.ThrowIfNull(options);
        return new ToLlmWatcher(options.DownloadsDir);
    }

    protected override bool Matches(string fileName) =>
        string.Equals(fileName, FileName, StringComparison.OrdinalIgnoreCase);

    protected override void OnSettled(string path)
    {
        string text;
        try
        {
            text = ReadAllTextShared(path);
        }
        catch (Exception ex) when (ex is IOException or UnauthorizedAccessException)
        {
            Retry(path);
            return;
        }

        if (text.Length == 0)
        {
            return;
        }

        ToLlmUpdated?.Invoke(this, new ToLlmUpdatedEventArgs(path, text, ToLlmResultParser.Parse(text)));
    }

    // Shared read: a script may still hold the file open. A byte order mark selects UTF-16 (Windows PowerShell 5.1 '>').
    private static string ReadAllTextShared(string path)
    {
        using var stream = new FileStream(path, FileMode.Open, FileAccess.Read, FileShare.ReadWrite | FileShare.Delete);
        using var reader = new StreamReader(stream, Encoding.UTF8, detectEncodingFromByteOrderMarks: true);
        return reader.ReadToEnd();
    }
}
