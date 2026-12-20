// © 2026 Stefano Vesco (IK0VCK) - CatSW. All rights reserved.
#nullable enable
using System;
using System.IO;
using System.Threading;

namespace TAIGUI.Core;

/// <summary>Raised by <see cref="TaiStateMonitor"/> after the state file changed.</summary>
public sealed class TaiStateChangedEventArgs : EventArgs
{
    public TaiStateChangedEventArgs(TaiStateReadResult result)
    {
        Result = result ?? throw new ArgumentNullException(nameof(result));
    }

    public TaiStateReadResult Result { get; }
}

/// <summary>
/// Watches <c>tai-state.json</c> (read only) and reports each change after a short quiet time. A file that is
/// missing, or caught half-written, is reported as such after a few quick retries; it never throws.
/// </summary>
public sealed class TaiStateMonitor : IDisposable
{
    /// <summary>Quiet time after the last file system event before reading.</summary>
    public static readonly TimeSpan DefaultDebounce = TimeSpan.FromMilliseconds(200);

    private const int UnreadableRetries = 3;
    private static readonly TimeSpan RetryDelay = TimeSpan.FromMilliseconds(100);

    private readonly string _path;
    private readonly string _directory;
    private readonly string _fileName;
    private readonly TimeSpan _debounce;
    private readonly object _gate = new();
    private FileSystemWatcher? _watcher;
    private Timer? _timer;
    private bool _disposed;

    public TaiStateMonitor(string statePath, TimeSpan? debounce = null)
    {
        ArgumentException.ThrowIfNullOrWhiteSpace(statePath);

        _path = Path.GetFullPath(statePath);
        _directory = Path.GetDirectoryName(_path) ?? throw new ArgumentException("The state path has no folder.", nameof(statePath));
        _fileName = Path.GetFileName(_path);
        _debounce = debounce ?? DefaultDebounce;
    }

    /// <summary>Raised on a thread-pool thread. Handlers must not throw.</summary>
    public event EventHandler<TaiStateChangedEventArgs>? StateChanged;

    /// <summary>Reads the file now (one attempt, no event).</summary>
    public TaiStateReadResult ReadNow() => TaiStateReader.Read(_path);

    /// <summary>Starts watching the folder of the state file. A missing folder is not watched.</summary>
    public void Start()
    {
        lock (_gate)
        {
            ObjectDisposedException.ThrowIf(_disposed, this);
            if (_timer is not null)
            {
                return;
            }

            _timer = new Timer(OnDebounced, null, Timeout.InfiniteTimeSpan, Timeout.InfiniteTimeSpan);

            if (!Directory.Exists(_directory))
            {
                return;
            }

            try
            {
                var watcher = new FileSystemWatcher(_directory)
                {
                    IncludeSubdirectories = false,
                    NotifyFilter = NotifyFilters.FileName | NotifyFilters.LastWrite | NotifyFilters.Size,
                };

                watcher.Created += OnWatcherEvent;
                watcher.Changed += OnWatcherEvent;
                watcher.Deleted += OnWatcherEvent;
                watcher.Renamed += OnWatcherEvent;
                watcher.Error += OnWatcherError;
                watcher.EnableRaisingEvents = true;
                _watcher = watcher;
            }
            catch (Exception ex) when (ex is IOException or ArgumentException or UnauthorizedAccessException)
            {
                // Not watching is acceptable: the panel keeps the last value it has.
            }
        }
    }

    public void Dispose()
    {
        lock (_gate)
        {
            if (_disposed)
            {
                return;
            }

            _disposed = true;
            _watcher?.Dispose();
            _watcher = null;
            _timer?.Dispose();
            _timer = null;
        }
    }

    private void OnWatcherEvent(object sender, FileSystemEventArgs e)
    {
        bool matches = IsStateFile(e.Name) || (e is RenamedEventArgs renamed && IsStateFile(renamed.OldName));
        if (matches)
        {
            ScheduleRead();
        }
    }

    private void OnWatcherError(object sender, ErrorEventArgs e) => ScheduleRead();

    private bool IsStateFile(string? name) =>
        name is not null && string.Equals(name, _fileName, StringComparison.OrdinalIgnoreCase);

    private void ScheduleRead()
    {
        lock (_gate)
        {
            if (!_disposed)
            {
                _timer?.Change(_debounce, Timeout.InfiniteTimeSpan);
            }
        }
    }

    private void OnDebounced(object? state)
    {
        lock (_gate)
        {
            if (_disposed)
            {
                return;
            }
        }

        TaiStateReadResult result = TaiStateReader.Read(_path);
        for (int attempt = 0; attempt < UnreadableRetries && result.Status == TaiStateStatus.Unreadable; attempt++)
        {
            Thread.Sleep(RetryDelay);
            result = TaiStateReader.Read(_path);
        }

        StateChanged?.Invoke(this, new TaiStateChangedEventArgs(result));
    }
}
