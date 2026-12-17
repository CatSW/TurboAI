// © 2026 Stefano Vesco (IK0VCK) - CatSW. All rights reserved.
#nullable enable
using System;
using System.Collections.Generic;
using System.IO;
using System.Linq;
using System.Text;
using System.Threading;

namespace TAIGUI.Core;

/// <summary>
/// Loads provider profiles (JSON, schema v1) from the bundled and the user folder and reloads them on change.
/// On equal file name the user profile wins; if that user file is invalid, the bundled one stays in use and the
/// error is reported. One broken file never blocks the others.
/// </summary>
public sealed class ProviderProfileLoader : IDisposable
{
    /// <summary>Quiet time after the last file system event before reloading.</summary>
    public static readonly TimeSpan DefaultDebounce = TimeSpan.FromMilliseconds(500);

    private readonly string _bundledDir;
    private readonly string _userDir;
    private readonly TimeSpan _debounce;
    private readonly object _gate = new();
    private readonly List<FileSystemWatcher> _watchers = new();
    private Timer? _timer;
    private ProviderProfileLoadResult _current = ProviderProfileLoadResult.Empty;
    private bool _disposed;

    public ProviderProfileLoader(string bundledDir, string userDir, TimeSpan? debounce = null)
    {
        ArgumentException.ThrowIfNullOrWhiteSpace(bundledDir);
        ArgumentException.ThrowIfNullOrWhiteSpace(userDir);

        _bundledDir = bundledDir;
        _userDir = userDir;
        _debounce = debounce ?? DefaultDebounce;
    }

    /// <summary>Loader on the profile folders of <paramref name="options"/>.</summary>
    public static ProviderProfileLoader Create(ShellOptions options)
    {
        ArgumentNullException.ThrowIfNull(options);
        return new ProviderProfileLoader(options.BundledProvidersDir, options.UserProvidersDir);
    }

    /// <summary>Raised on a thread-pool thread after each hot reload. Handlers must not throw.</summary>
    public event EventHandler<ProfilesChangedEventArgs>? ProfilesChanged;

    /// <summary>Result of the latest load (initially empty).</summary>
    public ProviderProfileLoadResult Current
    {
        get
        {
            lock (_gate)
            {
                return _current;
            }
        }
    }

    /// <summary>Loads both folders now and makes the result <see cref="Current"/>. Raises no event.</summary>
    public ProviderProfileLoadResult Load()
    {
        lock (_gate)
        {
            _current = LoadCore();
            return _current;
        }
    }

    /// <summary>
    /// Starts watching the two folders (debounced reload, then <see cref="ProfilesChanged"/>). Creates the user
    /// folder when missing so profiles can be dropped in later; a missing bundled folder is not watched.
    /// </summary>
    public void StartWatching()
    {
        lock (_gate)
        {
            ObjectDisposedException.ThrowIf(_disposed, this);
            if (_timer is not null)
            {
                return;
            }

            _timer = new Timer(OnDebounced, null, Timeout.InfiniteTimeSpan, Timeout.InfiniteTimeSpan);

            try
            {
                Directory.CreateDirectory(_userDir);
            }
            catch (Exception ex) when (ex is IOException or UnauthorizedAccessException)
            {
            }

            AddWatcher(_bundledDir);
            AddWatcher(_userDir);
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
            foreach (FileSystemWatcher watcher in _watchers)
            {
                watcher.Dispose();
            }

            _watchers.Clear();
            _timer?.Dispose();
            _timer = null;
        }
    }

    private void AddWatcher(string directory)
    {
        if (!Directory.Exists(directory))
        {
            return;
        }

        try
        {
            var watcher = new FileSystemWatcher(directory)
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
            _watchers.Add(watcher);
        }
        catch (Exception ex) when (ex is IOException or ArgumentException or UnauthorizedAccessException)
        {
        }
    }

    private void OnWatcherEvent(object sender, FileSystemEventArgs e)
    {
        if (IsJson(e.Name) || (e is RenamedEventArgs renamed && IsJson(renamed.OldName)))
        {
            ScheduleReload();
        }
    }

    private void OnWatcherError(object sender, ErrorEventArgs e) => ScheduleReload();

    private void ScheduleReload()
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
        ProviderProfileLoadResult result;
        lock (_gate)
        {
            if (_disposed)
            {
                return;
            }

            result = LoadCore();
            _current = result;
        }

        ProfilesChanged?.Invoke(this, new ProfilesChangedEventArgs(result));
    }

    private ProviderProfileLoadResult LoadCore()
    {
        var errors = new List<ProviderProfileError>();
        var byFileName = new Dictionary<string, ProviderProfile>(StringComparer.OrdinalIgnoreCase);

        // The user folder is loaded last, so a valid user profile replaces the bundled one of the same file name.
        LoadDirectory(_bundledDir, ProviderProfileSource.Bundled, byFileName, errors);
        LoadDirectory(_userDir, ProviderProfileSource.User, byFileName, errors);

        ProviderProfile[] profiles = byFileName.Values
            .OrderBy(p => p.FileName, StringComparer.OrdinalIgnoreCase)
            .ToArray();

        return new ProviderProfileLoadResult(profiles, errors);
    }

    private static void LoadDirectory(
        string directory,
        ProviderProfileSource source,
        Dictionary<string, ProviderProfile> byFileName,
        List<ProviderProfileError> errors)
    {
        string[] files;
        try
        {
            if (!Directory.Exists(directory))
            {
                return;
            }

            files = Directory.EnumerateFiles(directory, "*.json", SearchOption.TopDirectoryOnly)
                .Where(f => IsJson(f))
                .OrderBy(f => f, StringComparer.OrdinalIgnoreCase)
                .ToArray();
        }
        catch (Exception ex) when (ex is IOException or UnauthorizedAccessException)
        {
            errors.Add(new ProviderProfileError(directory, "$", "Cannot list the folder: " + ex.Message));
            return;
        }

        foreach (string file in files)
        {
            string text;
            try
            {
                text = ReadAllTextShared(file);
            }
            catch (Exception ex) when (ex is IOException or UnauthorizedAccessException)
            {
                errors.Add(new ProviderProfileError(file, "$", "Cannot read the file: " + ex.Message));
                continue;
            }

            ProviderProfile? profile = ProviderProfileParser.Parse(text, file, source, errors);
            if (profile is not null)
            {
                byFileName[profile.FileName] = profile;
            }
        }
    }

    // Shared read: an editor may still hold the file open while it is being saved.
    private static string ReadAllTextShared(string path)
    {
        using var stream = new FileStream(path, FileMode.Open, FileAccess.Read, FileShare.ReadWrite | FileShare.Delete);
        using var reader = new StreamReader(stream, Encoding.UTF8, detectEncodingFromByteOrderMarks: true);
        return reader.ReadToEnd();
    }

    private static bool IsJson(string? name) =>
        name is not null && name.EndsWith(".json", StringComparison.OrdinalIgnoreCase);
}
