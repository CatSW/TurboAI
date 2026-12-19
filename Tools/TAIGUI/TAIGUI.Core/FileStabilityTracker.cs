// © 2026 Stefano Vesco (IK0VCK) - CatSW. All rights reserved.
#nullable enable
using System;
using System.Collections.Generic;
using System.Linq;

namespace TAIGUI.Core;

/// <summary>
/// File stability rule of <c>from-llm-watcher.py</c> (<c>check_stability</c>, <c>STABLE_SECONDS</c> = 2): a file is
/// complete once it has been observed unchanged for the stable delay; the first observation, and every observed change,
/// restart the clock. Stricter than the script in one point: the signature includes the last write time, so a rewrite
/// of the same size also restarts it. Pure and clock-agnostic; not thread-safe (the caller serializes access).
/// </summary>
public sealed class FileStabilityTracker
{
    private readonly TimeSpan _stableDelay;
    private readonly Dictionary<string, Entry> _entries = new(StringComparer.OrdinalIgnoreCase);

    public FileStabilityTracker(TimeSpan stableDelay)
    {
        ArgumentOutOfRangeException.ThrowIfLessThan(stableDelay, TimeSpan.Zero);
        _stableDelay = stableDelay;
    }

    /// <summary>Number of files being tracked.</summary>
    public int Count => _entries.Count;

    /// <summary>Starts (or restarts from scratch) the tracking of <paramref name="path"/>.</summary>
    public void Restart(string path)
    {
        ArgumentException.ThrowIfNullOrEmpty(path);
        _entries[path] = new Entry();
    }

    /// <summary>Stops tracking <paramref name="path"/> (deleted, renamed away).</summary>
    public void Drop(string path) => _entries.Remove(path);

    /// <summary>Copy of the tracked paths, safe to iterate while observing.</summary>
    public string[] Snapshot() => _entries.Keys.ToArray();

    /// <summary>
    /// Records an observation. Returns true once, when the file has been unchanged for the stable delay; the path is then
    /// no longer tracked. Paths that are not tracked are ignored.
    /// </summary>
    public bool Observe(string path, FileSignature signature, DateTimeOffset now)
    {
        if (!_entries.TryGetValue(path, out Entry? entry))
        {
            return false;
        }

        if (entry.Signature != signature)
        {
            entry.Signature = signature;
            entry.Since = now;
            return false;
        }

        if (now - entry.Since < _stableDelay)
        {
            return false;
        }

        _entries.Remove(path);
        return true;
    }

    private sealed class Entry
    {
        public FileSignature? Signature { get; set; }

        public DateTimeOffset Since { get; set; }
    }
}
