// © 2026 Stefano Vesco (IK0VCK) - CatSW. All rights reserved.
#nullable enable
using System;
using System.Collections.Generic;
using TAIGUI.Core;
using Xunit;

namespace TAIGUI.Tests;

public sealed class TurnStateMachineTests
{
    private const int Debounce = 1200;
    private const int Grace = 4000;

    private static readonly ProviderTimeouts Timeouts = new(8000, Debounce, Grace);

    private sealed class FakeClock : TimeProvider
    {
        private DateTimeOffset _now = new(2026, 12, 19, 12, 0, 0, TimeSpan.Zero);

        public DateTimeOffset Now => _now;

        public void Advance(int milliseconds) => _now = _now.AddMilliseconds(milliseconds);

        public override DateTimeOffset GetUtcNow() => _now;
    }

    private static (TurnStateMachine Machine, FakeClock Clock) Create()
    {
        FakeClock clock = new();
        return (new TurnStateMachine(Timeouts, clock), clock);
    }

    [Fact]
    public void Starts_idle()
    {
        var (machine, _) = Create();

        Assert.Equal(TurnState.Idle, machine.State);
        Assert.False(machine.IsSettling);
        Assert.Null(machine.NextDeadline);
    }

    [Fact]
    public void Turn_with_an_artifact_returns_to_idle_as_soon_as_it_is_seen_during_the_grace()
    {
        var (machine, clock) = Create();

        Assert.Equal(TurnState.Streaming, machine.Raise(TurnEvent.StreamingStarted));
        machine.Raise(TurnEvent.StreamingEnded);
        clock.Advance(Debounce);
        Assert.Equal(TurnState.Streaming, machine.Tick());

        clock.Advance(1000);
        Assert.Equal(TurnState.Idle, machine.Raise(TurnEvent.ArtifactDetected));
        Assert.Null(machine.NextDeadline);
    }

    [Fact]
    public void Artifact_seen_before_the_end_gives_idle_once_the_end_is_confirmed_without_waiting_for_the_grace()
    {
        var (machine, clock) = Create();

        machine.Raise(TurnEvent.StreamingStarted);
        Assert.Equal(TurnState.Streaming, machine.Raise(TurnEvent.ArtifactDetected));
        machine.Raise(TurnEvent.StreamingEnded);

        clock.Advance(Debounce - 1);
        Assert.Equal(TurnState.Streaming, machine.Tick());

        clock.Advance(1);
        Assert.Equal(TurnState.Idle, machine.Tick());
    }

    [Fact]
    public void Turn_without_an_artifact_waits_for_the_user_when_debounce_and_grace_expire()
    {
        var (machine, clock) = Create();

        machine.Raise(TurnEvent.StreamingStarted);
        DateTimeOffset ended = clock.Now;
        machine.Raise(TurnEvent.StreamingEnded);
        Assert.True(machine.IsSettling);
        Assert.Equal<DateTimeOffset?>(ended.AddMilliseconds(Debounce + Grace), machine.NextDeadline);

        clock.Advance(Debounce + Grace - 1);
        Assert.Equal(TurnState.Streaming, machine.Tick());

        clock.Advance(1);
        Assert.Equal(TurnState.AwaitingUserDecision, machine.Tick());
        Assert.Null(machine.NextDeadline);
    }

    [Fact]
    public void Next_deadline_is_the_end_confirmation_once_an_artifact_was_seen()
    {
        var (machine, clock) = Create();

        machine.Raise(TurnEvent.StreamingStarted);
        DateTimeOffset ended = clock.Now;
        machine.Raise(TurnEvent.StreamingEnded);
        machine.Raise(TurnEvent.ArtifactDetected);

        Assert.Equal<DateTimeOffset?>(ended.AddMilliseconds(Debounce), machine.NextDeadline);
    }

    [Fact]
    public void Awaiting_user_decision_ends_only_with_user_submitted()
    {
        var (machine, clock) = Create();
        machine.Raise(TurnEvent.StreamingStarted);
        machine.Raise(TurnEvent.StreamingEnded);
        clock.Advance(Debounce + Grace);
        Assert.Equal(TurnState.AwaitingUserDecision, machine.Tick());

        Assert.Equal(TurnState.AwaitingUserDecision, machine.Raise(TurnEvent.StreamingStarted));
        Assert.Equal(TurnState.AwaitingUserDecision, machine.Raise(TurnEvent.StreamingEnded));
        Assert.Equal(TurnState.AwaitingUserDecision, machine.Raise(TurnEvent.ArtifactDetected));
        Assert.Equal(TurnState.AwaitingUserDecision, machine.Raise(TurnEvent.Recovered));
        clock.Advance(60_000);
        Assert.Equal(TurnState.AwaitingUserDecision, machine.Tick());

        Assert.Equal(TurnState.Idle, machine.Raise(TurnEvent.UserSubmitted));
    }

    [Fact]
    public void Second_streaming_ended_does_not_restart_the_clock()
    {
        var (machine, clock) = Create();
        machine.Raise(TurnEvent.StreamingStarted);
        machine.Raise(TurnEvent.StreamingEnded);

        clock.Advance(1000);
        Assert.Equal(TurnState.Streaming, machine.Raise(TurnEvent.StreamingEnded));

        // Measured from the first end: Debounce + Grace in total. A restarted clock would still be streaming here.
        clock.Advance(Debounce + Grace - 1000);
        Assert.Equal(TurnState.AwaitingUserDecision, machine.Tick());
    }

    [Fact]
    public void Streaming_resuming_within_the_debounce_cancels_the_end()
    {
        var (machine, clock) = Create();
        machine.Raise(TurnEvent.StreamingStarted);
        machine.Raise(TurnEvent.StreamingEnded);

        clock.Advance(500);
        Assert.Equal(TurnState.Streaming, machine.Raise(TurnEvent.StreamingStarted));
        Assert.False(machine.IsSettling);

        clock.Advance(10_000);
        Assert.Equal(TurnState.Streaming, machine.Tick());
    }

    [Fact]
    public void Grace_expiring_during_a_new_streaming_does_not_wait_for_the_user()
    {
        var (machine, clock) = Create();
        machine.Raise(TurnEvent.StreamingStarted);
        machine.Raise(TurnEvent.StreamingEnded);

        // Debounce passed, grace running (it would expire at Debounce + Grace)...
        clock.Advance(Debounce + 1000);
        Assert.Equal(TurnState.Streaming, machine.Tick());

        // ...but a new streaming starts before that.
        Assert.Equal(TurnState.Streaming, machine.Raise(TurnEvent.StreamingStarted));
        Assert.False(machine.IsSettling);
        Assert.Null(machine.NextDeadline);

        clock.Advance(Grace * 2);
        Assert.Equal(TurnState.Streaming, machine.Tick());

        // The next end gets a fresh debounce and grace.
        machine.Raise(TurnEvent.StreamingEnded);
        clock.Advance(Debounce + Grace - 1);
        Assert.Equal(TurnState.Streaming, machine.Tick());
        clock.Advance(1);
        Assert.Equal(TurnState.AwaitingUserDecision, machine.Tick());
    }

    [Fact]
    public void Artifact_after_the_grace_is_too_late()
    {
        var (machine, clock) = Create();
        machine.Raise(TurnEvent.StreamingStarted);
        machine.Raise(TurnEvent.StreamingEnded);
        clock.Advance(Debounce + Grace);

        Assert.Equal(TurnState.AwaitingUserDecision, machine.Raise(TurnEvent.ArtifactDetected));
    }

    [Fact]
    public void Artifact_flag_does_not_leak_into_the_next_turn()
    {
        var (machine, clock) = Create();
        machine.Raise(TurnEvent.StreamingStarted);
        machine.Raise(TurnEvent.ArtifactDetected);
        machine.Raise(TurnEvent.StreamingEnded);
        clock.Advance(Debounce);
        Assert.Equal(TurnState.Idle, machine.Tick());

        machine.Raise(TurnEvent.StreamingStarted);
        machine.Raise(TurnEvent.StreamingEnded);
        clock.Advance(Debounce + Grace);
        Assert.Equal(TurnState.AwaitingUserDecision, machine.Tick());
    }

    [Fact]
    public void User_submitted_while_the_end_is_being_confirmed_gives_idle()
    {
        var (machine, clock) = Create();
        machine.Raise(TurnEvent.StreamingStarted);
        machine.Raise(TurnEvent.StreamingEnded);
        clock.Advance(Debounce);

        Assert.Equal(TurnState.Idle, machine.Raise(TurnEvent.UserSubmitted));
        clock.Advance(60_000);
        Assert.Equal(TurnState.Idle, machine.Tick());
    }

    [Fact]
    public void User_submitted_during_a_running_stream_is_ignored()
    {
        var (machine, _) = Create();
        machine.Raise(TurnEvent.StreamingStarted);

        Assert.Equal(TurnState.Streaming, machine.Raise(TurnEvent.UserSubmitted));
    }

    [Theory]
    [InlineData(TurnEvent.StreamingEnded)]
    [InlineData(TurnEvent.ArtifactDetected)]
    [InlineData(TurnEvent.UserSubmitted)]
    [InlineData(TurnEvent.Recovered)]
    public void Idle_ignores_events_that_need_a_turn(TurnEvent turnEvent)
    {
        var (machine, _) = Create();

        Assert.Equal(TurnState.Idle, machine.Raise(turnEvent));
    }

    [Fact]
    public void Degraded_blocks_automation_until_recovered()
    {
        var (machine, clock) = Create();
        machine.Raise(TurnEvent.StreamingStarted);
        machine.Raise(TurnEvent.StreamingEnded);

        Assert.Equal(TurnState.AutomationDegraded, machine.Raise(TurnEvent.Degraded));
        Assert.Null(machine.NextDeadline);

        foreach (TurnEvent turnEvent in new[]
        {
            TurnEvent.StreamingStarted,
            TurnEvent.StreamingEnded,
            TurnEvent.ArtifactDetected,
            TurnEvent.UserSubmitted,
            TurnEvent.Degraded,
        })
        {
            Assert.Equal(TurnState.AutomationDegraded, machine.Raise(turnEvent));
        }

        clock.Advance(60_000);
        Assert.Equal(TurnState.AutomationDegraded, machine.Tick());

        Assert.Equal(TurnState.Idle, machine.Raise(TurnEvent.Recovered));
        clock.Advance(60_000);
        Assert.Equal(TurnState.Idle, machine.Tick());
    }

    [Fact]
    public void Degraded_is_reachable_from_idle_and_from_awaiting_user_decision()
    {
        var (fromIdle, _) = Create();
        Assert.Equal(TurnState.AutomationDegraded, fromIdle.Raise(TurnEvent.Degraded));

        var (fromAwaiting, clock) = Create();
        fromAwaiting.Raise(TurnEvent.StreamingStarted);
        fromAwaiting.Raise(TurnEvent.StreamingEnded);
        clock.Advance(Debounce + Grace);
        Assert.Equal(TurnState.AwaitingUserDecision, fromAwaiting.Tick());
        Assert.Equal(TurnState.AutomationDegraded, fromAwaiting.Raise(TurnEvent.Degraded));
    }

    [Fact]
    public void State_changed_reports_each_real_change_with_its_trigger()
    {
        var (machine, clock) = Create();
        List<TurnStateChangedEventArgs> changes = new();
        machine.StateChanged += (_, e) => changes.Add(e);

        machine.Raise(TurnEvent.StreamingStarted);
        machine.Raise(TurnEvent.StreamingStarted);
        machine.Raise(TurnEvent.StreamingEnded);
        clock.Advance(Debounce + Grace);
        machine.Tick();
        machine.Tick();

        Assert.Collection(
            changes,
            change =>
            {
                Assert.Equal(TurnState.Idle, change.Previous);
                Assert.Equal(TurnState.Streaming, change.Current);
                Assert.Equal<TurnEvent?>(TurnEvent.StreamingStarted, change.Trigger);
            },
            change =>
            {
                Assert.Equal(TurnState.Streaming, change.Previous);
                Assert.Equal(TurnState.AwaitingUserDecision, change.Current);
                Assert.Null(change.Trigger);
            });
    }

    [Fact]
    public void Undefined_event_is_rejected()
    {
        var (machine, _) = Create();

        Assert.Throws<ArgumentOutOfRangeException>(() => machine.Raise((TurnEvent)99));
    }

    [Fact]
    public void Constructor_requires_timeouts()
    {
        Assert.Throws<ArgumentNullException>(() => new TurnStateMachine(null!));
    }
}
