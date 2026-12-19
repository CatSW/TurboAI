// © 2026 Stefano Vesco (IK0VCK) - CatSW. All rights reserved.
#nullable enable
using System;

namespace TAIGUI.Core;

/// <summary>Timing of the file watchers. The defaults mirror <c>from-llm-watcher.py</c> (2 s stable, polled twice a second at most).</summary>
public sealed record WatcherTiming(TimeSpan StableDelay, TimeSpan PollInterval)
{
    public static readonly WatcherTiming Default = new(TimeSpan.FromSeconds(2), TimeSpan.FromMilliseconds(250));
}
