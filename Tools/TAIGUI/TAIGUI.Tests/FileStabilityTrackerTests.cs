// © 2026 Stefano Vesco (IK0VCK) - CatSW. All rights reserved.
#nullable enable
using System;
using System.IO;
using System.Threading;
using System.Threading.Tasks;
using Xunit;
using TAIGUI.Core;

namespace TAIGUI.Tests;

public class FileStabilityTrackerTests
{
    private static readonly TimeSpan Delay = TimeSpan.FromSeconds(2);
    private static readonly DateTimeOffset T0 = new(2026, 12, 19, 10, 0, 0, TimeSpan.Zero);
    private static readonly DateTime Written = new(2026, 12, 19, 9, 59, 0, DateTimeKind.Utc);
    private const string Target = @"C:\x\context-out-a.md";

    [Fact]
    public void Untracked_path_is_never_stable()
    {
        var tracker = new FileStabilityTracker(Delay);

        Assert.False(tracker.Observe(Target, new FileSignature(10, Written), T0 + TimeSpan.FromHours(1)));
    }

    [Fact]
    public void First_observation_starts_the_clock_and_stability_is_reported_once()
    {
        var tracker = new FileStabilityTracker(Delay);
        var signature = new FileSignature(10, Written);
        tracker.Restart(Target);

        Assert.False(tracker.Observe(Target, signature, T0));
        Assert.False(tracker.Observe(Target, signature, T0 + Delay - TimeSpan.FromMilliseconds(1)));
        Assert.True(tracker.Observe(Target, signature, T0 + Delay));
        Assert.Equal(0, tracker.Count);
        Assert.False(tracker.Observe(Target, signature, T0 + Delay + Delay));
    }

    [Fact]
    public void A_size_change_restarts_the_clock()
    {
        var tracker = new FileStabilityTracker(Delay);
        tracker.Restart(Target);
        tracker.Observe(Target, new FileSignature(10, Written), T0);

        DateTimeOffset grown = T0 + TimeSpan.FromSeconds(1.5);
        Assert.False(tracker.Observe(Target, new FileSignature(20, Written), grown));
        Assert.False(tracker.Observe(Target, new FileSignature(20, Written), grown + TimeSpan.FromSeconds(1.9)));
        Assert.True(tracker.Observe(Target, new FileSignature(20, Written), grown + Delay));
    }

    [Fact]
    public void A_rewrite_of_the_same_size_restarts_the_clock()
    {
        var tracker = new FileStabilityTracker(Delay);
        tracker.Restart(Target);
        tracker.Observe(Target, new FileSignature(10, Written), T0);

        DateTimeOffset later = T0 + TimeSpan.FromSeconds(1.5);
        Assert.False(tracker.Observe(Target, new FileSignature(10, Written.AddSeconds(1)), later));
        Assert.False(tracker.Observe(Target, new FileSignature(10, Written.AddSeconds(1)), later + TimeSpan.FromSeconds(1.9)));
    }

    [Fact]
    public void Restart_forgets_what_was_observed()
    {
        var tracker = new FileStabilityTracker(Delay);
        var signature = new FileSignature(10, Written);
        tracker.Restart(Target);
        tracker.Observe(Target, signature, T0);

        tracker.Restart(Target);

        Assert.False(tracker.Observe(Target, signature, T0 + Delay));
        Assert.True(tracker.Observe(Target, signature, T0 + Delay + Delay));
    }

    [Fact]
    public void Drop_stops_the_tracking_and_paths_compare_case_insensitively()
    {
        var tracker = new FileStabilityTracker(Delay);
        tracker.Restart(Target);
        Assert.Equal(new[] { Target }, tracker.Snapshot());

        tracker.Drop(Target.ToUpperInvariant());

        Assert.Equal(0, tracker.Count);
    }
}
