// © 2026 Stefano Vesco (IK0VCK) - CatSW. All rights reserved.
#nullable enable
using System;
using System.Collections.Generic;
using System.IO;
using System.Threading;

namespace TAIGUI.Core;

/// <summary>
/// Watches one folder (no subfolders) and calls <see cref="OnSettled"/> once per file that matches
/// <see cref="Matches"/> and has stopped changing (<see cref="FileStabilityTracker"/>). Created, changed and renamed
/// files restart the stability clock; deleted files are forgotten. <see cref="OnSettled"/> runs on a thread-pool thread
/// and exceptions it throws are swallowed, so a faulty handler cannot end the process.
/// </summary>
public abstract class SettledFileWatcher : IDisposable
{
    private readonly string _watchedDirectory;
    private readonly WatcherTiming _timing;
    private readonly TimeProvider _time;
    private readonly FileStabilityTracker _tracker;
    private readonly object _gate = new();
    private readonly Dictionary<string, FileSignature> _emitted = new(StringComparer.OrdinalIgnoreCase);
    private FileSystemWatcher? _watcher;
    private Timer? _timer;
    private bool _disposed;

    protected SettledFileWatcher(string directory, WatcherTiming? timing, TimeProvider? timeProvider)
    {
        ArgumentException.ThrowIfNullOrWhiteSpace(directory);

        _watchedDirectory = directory;
        _timing = timing ?? WatcherTiming.Default;
        _time = timeProvider ?? TimeProvider.System;
        _tracker = new FileStabilityTracker(_timing.StableDelay);
    }

    /// <summary>Folder being watched.</summary>
    public string WatchedDirectory => _watchedDirectory;

    /// <summary>
    /// Starts watching. Throws when the folder does not exist: the caller decides what to do about it. Calling it again
    /// is a no-op.
    /// </summary>
    public void StartWatching()
    {
        lock (_gate)
        {
            ObjectDisposedException.ThrowIf(_disposed, this);
            if (_watcher is not null)
            {
                return;
            }

            var watcher = new FileSystemWatcher(_watchedDirectory)
            {
                IncludeSubdirectories = false,
                NotifyFilter = NotifyFilters.FileName | NotifyFilters.LastWrite | NotifyFilters.Size,
            };

            watcher.Created += OnFileEvent;
            watcher.Changed += OnFileEvent;
            watcher.Deleted += OnFileEvent;
            watcher.Renamed += OnRenamed;
            watcher.Error += OnError;
            watcher.EnableRaisingEvents = true;

            _watcher = watcher;
            _timer = new Timer(OnTick, null, _timing.PollInterval, _timing.PollInterval);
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

    /// <summary>True for the file names this watcher cares about (name only, no folder).</summary>
    protected abstract bool Matches(string fileName);

    /// <summary>Called once for a matching file that has settled. Not called while a file keeps changing.</summary>
    protected abstract void OnSettled(string path);

    /// <summary>Asks for <paramref name="path"/> to be reported again after the next stable period (e.g. it could not be read yet).</summary>
    protected void Retry(string path)
    {
        lock (_gate)
        {
            if (_disposed)
            {
                return;
            }

            _emitted.Remove(path);
            _tracker.Restart(path);
        }
    }

    private void Restart(string path)
    {
        lock (_gate)
        {
            if (!_disposed)
            {
                _tracker.Restart(path);
            }
        }
    }

    private void Forget(string path)
    {
        lock (_gate)
        {
            _tracker.Drop(path);
            _emitted.Remove(path);
        }
    }

    private void OnFileEvent(object sender, FileSystemEventArgs e)
    {
        if (e.ChangeType == WatcherChangeTypes.Deleted)
        {
            Forget(e.FullPath);
            return;
        }

        if (e.Name is not null && Matches(e.Name))
        {
            Restart(e.FullPath);
        }
    }

    private void OnRenamed(object sender, RenamedEventArgs e)
    {
        if (e.OldName is not null && Matches(e.OldName))
        {
            Forget(e.OldFullPath);
        }

        if (e.Name is not null && Matches(e.Name))
        {
            Restart(e.FullPath);
        }
    }

    // Buffer overflow or lost folder: events were missed, so every matching file present is looked at again.
    private void OnError(object sender, ErrorEventArgs e)
    {
        try
        {
            foreach (string file in Directory.EnumerateFiles(_watchedDirectory))
            {
                if (Matches(Path.GetFileName(file)))
                {
                    Restart(file);
                }
            }
        }
        catch (Exception ex) when (ex is IOException or UnauthorizedAccessException)
        {
        }
    }

    private void OnTick(object? state)
    {
        List<string>? settled = null;

        lock (_gate)
        {
            if (_disposed)
            {
                return;
            }

            DateTimeOffset now = _time.GetUtcNow();
            foreach (string path in _tracker.Snapshot())
            {
                switch (FileSignature.TryRead(path, out FileSignature signature))
                {
                    case FileSignatureReadResult.Missing:
                        _tracker.Drop(path);
                        break;

                    case FileSignatureReadResult.Busy:
                        break;

                    default:
                        if (_tracker.Observe(path, signature, now)
                            && (!_emitted.TryGetValue(path, out FileSignature last) || last != signature))
                        {
                            _emitted[path] = signature;
                            (settled ??= new List<string>()).Add(path);
                        }

                        break;
                }
            }
        }

        if (settled is null)
        {
            return;
        }

        foreach (string path in settled)
        {
            try
            {
                OnSettled(path);
            }
            catch (Exception)
            {
                // Subscribers must not throw; if one does, it must not take the timer thread (and the process) down.
            }
        }
    }
}
