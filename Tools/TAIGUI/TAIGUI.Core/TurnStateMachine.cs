// © 2026 Stefano Vesco (IK0VCK) - CatSW. All rights reserved.
#nullable enable
using System;

namespace TAIGUI.Core;

/// <summary>State of a chat turn as seen by the shell.</summary>
public enum TurnState
{
    /// <summary>No turn in progress (also the outcome of a turn that produced a protocol artifact).</summary>
    Idle = 0,

    /// <summary>The provider is generating a reply, or the end of the reply is still being confirmed (debounce and artifact grace).</summary>
    Streaming,

    /// <summary>The reply ended without a protocol artifact: the model is waiting for the user. Ends only with <see cref="TurnEvent.UserSubmitted"/>.</summary>
    AwaitingUserDecision,

    /// <summary>DOM automation failed: the shell is in manual pass-through until <see cref="TurnEvent.Recovered"/>.</summary>
    AutomationDegraded,
}

/// <summary>Input of <see cref="TurnStateMachine"/>.</summary>
public enum TurnEvent
{
    /// <summary>The streaming indicator appeared.</summary>
    StreamingStarted = 0,

    /// <summary>The streaming indicator disappeared (raw: confirmed after <c>streamEndDebounceMs</c>).</summary>
    StreamingEnded,

    /// <summary>A download classified as a protocol artifact, or matching <c>downloadDetection</c>, was seen.</summary>
    ArtifactDetected,

    /// <summary>The user (or the shell on their behalf) sent a prompt.</summary>
    UserSubmitted,

    /// <summary>A DOM automation step failed.</summary>
    Degraded,

    /// <summary>Automation works again.</summary>
    Recovered,
}

/// <summary>Raised by <see cref="TurnStateMachine.StateChanged"/>.</summary>
public sealed class TurnStateChangedEventArgs : EventArgs
{
    public TurnStateChangedEventArgs(TurnState previous, TurnState current, TurnEvent? trigger)
    {
        Previous = previous;
        Current = current;
        Trigger = trigger;
    }

    public TurnState Previous { get; }

    public TurnState Current { get; }

    /// <summary>The event that caused the change; null when it was caused by the passing of time (debounce / grace expiry).</summary>
    public TurnEvent? Trigger { get; }
}

/// <summary>
/// Turn state machine of the shell. Pure: it owns no timers; time is read from an injected <see cref="TimeProvider"/>
/// and expiries are evaluated lazily, on <see cref="Tick"/> and at the start of every <see cref="Raise"/>.
/// The shell calls <see cref="Tick"/> when <see cref="NextDeadline"/> is reached.
/// Rules: <see cref="TurnEvent.StreamingEnded"/> is confirmed after <c>streamEndDebounceMs</c> without
/// <see cref="TurnEvent.StreamingStarted"/>; the confirmation starts an <c>artifactGraceMs</c> wait. An artifact seen in the turn
/// (before the end, or during the grace) gives <see cref="TurnState.Idle"/>; when the grace expires without one the state is
/// <see cref="TurnState.AwaitingUserDecision"/>. Not thread-safe (use it from one thread, e.g. the UI thread).
/// </summary>
public sealed class TurnStateMachine
{
    private readonly ProviderTimeouts _timeouts;
    private readonly TimeProvider _clock;
    private DateTimeOffset? _endRequestedAt;
    private bool _artifactSeen;

    public TurnStateMachine(ProviderTimeouts timeouts, TimeProvider? timeProvider = null)
    {
        _timeouts = timeouts ?? throw new ArgumentNullException(nameof(timeouts));
        _clock = timeProvider ?? TimeProvider.System;
    }

    /// <summary>Raised after every real state change.</summary>
    public event EventHandler<TurnStateChangedEventArgs>? StateChanged;

    /// <summary>Last committed state. Time-based changes are committed by <see cref="Tick"/> or <see cref="Raise"/>.</summary>
    public TurnState State { get; private set; } = TurnState.Idle;

    /// <summary>True while the end of the reply is being confirmed (debounce or artifact grace running).</summary>
    public bool IsSettling => State == TurnState.Streaming && _endRequestedAt.HasValue;

    /// <summary>When <see cref="Tick"/> will next change the state; null when no time-based change is pending.</summary>
    public DateTimeOffset? NextDeadline
    {
        get
        {
            if (State != TurnState.Streaming || _endRequestedAt is not { } requested)
            {
                return null;
            }

            DateTimeOffset effectiveEnd = requested.AddMilliseconds(_timeouts.StreamEndDebounceMs);
            return _artifactSeen ? effectiveEnd : effectiveEnd.AddMilliseconds(_timeouts.ArtifactGraceMs);
        }
    }

    /// <summary>Commits any expired debounce or grace and returns the resulting state.</summary>
    public TurnState Tick()
    {
        Evaluate(null);
        return State;
    }

    /// <summary>Applies <paramref name="turnEvent"/> (after committing any expiry) and returns the resulting state.</summary>
    public TurnState Raise(TurnEvent turnEvent)
    {
        if (!Enum.IsDefined(turnEvent))
        {
            throw new ArgumentOutOfRangeException(nameof(turnEvent), turnEvent, "Unknown turn event.");
        }

        Evaluate(null);

        switch (State)
        {
            case TurnState.Idle:
                if (turnEvent == TurnEvent.StreamingStarted)
                {
                    Transition(TurnState.Streaming, turnEvent);
                }
                else if (turnEvent == TurnEvent.Degraded)
                {
                    Transition(TurnState.AutomationDegraded, turnEvent);
                }

                break;

            case TurnState.Streaming:
                switch (turnEvent)
                {
                    case TurnEvent.StreamingStarted:
                        // The stream is (still) running: cancels a pending end and its grace.
                        _endRequestedAt = null;
                        break;

                    case TurnEvent.StreamingEnded:
                        // A second end while one is pending does not restart the clock.
                        _endRequestedAt ??= _clock.GetUtcNow();
                        break;

                    case TurnEvent.ArtifactDetected:
                        _artifactSeen = true;
                        Evaluate(turnEvent);
                        break;

                    case TurnEvent.UserSubmitted:
                        // The user already acted while the end was being confirmed: nothing left to decide.
                        if (_endRequestedAt.HasValue)
                        {
                            Transition(TurnState.Idle, turnEvent);
                        }

                        break;

                    case TurnEvent.Degraded:
                        Transition(TurnState.AutomationDegraded, turnEvent);
                        break;
                }

                break;

            case TurnState.AwaitingUserDecision:
                if (turnEvent == TurnEvent.UserSubmitted)
                {
                    Transition(TurnState.Idle, turnEvent);
                }
                else if (turnEvent == TurnEvent.Degraded)
                {
                    Transition(TurnState.AutomationDegraded, turnEvent);
                }

                break;

            case TurnState.AutomationDegraded:
                if (turnEvent == TurnEvent.Recovered)
                {
                    Transition(TurnState.Idle, turnEvent);
                }

                break;
        }

        return State;
    }

    private void Evaluate(TurnEvent? trigger)
    {
        if (State != TurnState.Streaming || _endRequestedAt is not { } requested)
        {
            return;
        }

        DateTimeOffset now = _clock.GetUtcNow();
        DateTimeOffset effectiveEnd = requested.AddMilliseconds(_timeouts.StreamEndDebounceMs);
        if (now < effectiveEnd)
        {
            return;
        }

        if (_artifactSeen)
        {
            Transition(TurnState.Idle, trigger);
            return;
        }

        if (now >= effectiveEnd.AddMilliseconds(_timeouts.ArtifactGraceMs))
        {
            Transition(TurnState.AwaitingUserDecision, trigger);
        }
    }

    private void Transition(TurnState next, TurnEvent? trigger)
    {
        TurnState previous = State;
        if (previous == next)
        {
            return;
        }

        State = next;
        _endRequestedAt = null;
        _artifactSeen = false;
        StateChanged?.Invoke(this, new TurnStateChangedEventArgs(previous, next, trigger));
    }
}
