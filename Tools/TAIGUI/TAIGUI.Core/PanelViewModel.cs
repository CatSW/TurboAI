// © 2026 Stefano Vesco (IK0VCK) - CatSW. All rights reserved.
#nullable enable
using System;
using System.Collections.Generic;
using System.Collections.ObjectModel;
using System.ComponentModel;
using System.IO;
using System.Linq;
using System.Runtime.CompilerServices;
using System.Threading;
using System.Threading.Tasks;

namespace TAIGUI.Core;

/// <summary>
/// State and commands of the side panel: provider selector, TurboAI state, watcher indicator, approval mode,
/// pending artifacts, "awaiting user decision" alert and log. It has no WPF dependency; every mutating member
/// goes through the <c>post</c> delegate given to the constructor (the shell passes a dispatcher call, tests run inline).
/// </summary>
public sealed class PanelViewModel : INotifyPropertyChanged
{
    /// <summary>Lines kept in <see cref="Log"/>; the oldest are dropped first.</summary>
    public const int LogCapacity = 500;

    public const string NoValue = "—";

    public const string AwaitingUserDecisionText = "In attesa di risposta utente";

    public const string AutopilotUnavailableText = "disponibile dal task 5.13";

    private readonly Func<PendingArtifact, string> _approve;
    private readonly Action<PendingArtifact> _reject;
    private readonly IWatcherProbe _watcherProbe;
    private readonly Action<Action> _post;
    private readonly TimeProvider _time;

    private ProviderProfile? _selectedProfile;
    private bool _applyingProfiles;
    private string _stateChannel = NoValue;
    private string _stateRole = NoValue;
    private string _stateTid = NoValue;
    private string _stateStatusText = string.Empty;
    private string? _lastStateSummary;
    private WatcherStatus _watcherStatus = WatcherStatus.Unknown;
    private bool _watcherChecked;
    private string _watcherText = "watcher: verifica in corso";
    private bool _isAwaitingUserDecision;

    /// <param name="approve">Moves a pending artifact to Downloads and returns the final path (throws <see cref="InvalidOperationException"/> when it is no longer pending).</param>
    /// <param name="reject">Deletes a pending artifact.</param>
    /// <param name="watcherProbe">Tells whether <c>from-llm-watcher.py</c> runs.</param>
    /// <param name="post">Runs an action on the UI thread; defaults to running it inline.</param>
    /// <param name="timeProvider">Clock of the log time stamps; defaults to the system clock.</param>
    public PanelViewModel(
        Func<PendingArtifact, string> approve,
        Action<PendingArtifact> reject,
        IWatcherProbe watcherProbe,
        Action<Action>? post = null,
        TimeProvider? timeProvider = null)
    {
        _approve = approve ?? throw new ArgumentNullException(nameof(approve));
        _reject = reject ?? throw new ArgumentNullException(nameof(reject));
        _watcherProbe = watcherProbe ?? throw new ArgumentNullException(nameof(watcherProbe));
        _post = post ?? (static action => action());
        _time = timeProvider ?? TimeProvider.System;

        Pending.CollectionChanged += (_, _) => OnPropertyChanged(nameof(PendingCount));
    }

    public event PropertyChangedEventHandler? PropertyChanged;

    /// <summary>The selected provider changed (see <see cref="SelectedProfileChangedEventArgs"/>).</summary>
    public event EventHandler<SelectedProfileChangedEventArgs>? SelectedProfileChanged;

    /// <summary>The turn entered <see cref="TurnState.AwaitingUserDecision"/>: the shell plays a sound and flashes the window.</summary>
    public event EventHandler? AwaitingUserDecisionEntered;

    /// <summary>Selectable profiles (templates, i.e. file names starting with an underscore, are left out).</summary>
    public ObservableCollection<ProviderProfile> Profiles { get; } = new();

    public ObservableCollection<PendingItem> Pending { get; } = new();

    /// <summary>Latest <see cref="LogCapacity"/> lines, oldest first.</summary>
    public ObservableCollection<LogEntry> Log { get; } = new();

    public ProviderProfile? SelectedProfile
    {
        get => _selectedProfile;
        set
        {
            // The combo box clears its selection while the list is rebuilt: that is not a user choice.
            if (_applyingProfiles || Equals(_selectedProfile, value))
            {
                return;
            }

            _selectedProfile = value;
            OnPropertyChanged();
            if (value is not null)
            {
                AppendLog("profilo", "selezionato " + value.ProviderName);
            }

            SelectedProfileChanged?.Invoke(this, new SelectedProfileChangedEventArgs(value, Navigate: true));
        }
    }

    public string StateChannel => _stateChannel;

    public string StateRole => _stateRole;

    public string StateTid => _stateTid;

    /// <summary>Empty when the state file was read; otherwise why it was not.</summary>
    public string StateStatusText => _stateStatusText;

    public WatcherStatus WatcherStatus => _watcherStatus;

    public string WatcherText => _watcherText;

    public int PendingCount => Pending.Count;

    /// <summary>Only <see cref="ApprovalMode.OneClick"/> is available until the Full Autopilot task (5.13).</summary>
    public ApprovalMode Mode { get; private set; } = ApprovalMode.OneClick;

    public bool IsOneClickMode => Mode == ApprovalMode.OneClick;

    public bool IsAutopilotMode => Mode == ApprovalMode.Autopilot;

    public bool IsAutopilotAvailable => false;

    public string AutopilotTooltip => AutopilotUnavailableText;

    public bool IsAwaitingUserDecision => _isAwaitingUserDecision;

    public string AlertText => AwaitingUserDecisionText;

    /// <summary>Sets the approval mode; returns false (and changes nothing) for a mode that is not available yet.</summary>
    public bool TrySetMode(ApprovalMode mode)
    {
        if (mode == ApprovalMode.Autopilot)
        {
            return false;
        }

        if (Mode != mode)
        {
            Mode = mode;
            OnPropertyChanged(nameof(Mode));
            OnPropertyChanged(nameof(IsOneClickMode));
            OnPropertyChanged(nameof(IsAutopilotMode));
        }

        return true;
    }

    /// <summary>Replaces the selector content with a freshly (re)loaded set of profiles and logs the validation errors.</summary>
    public void ApplyProfiles(ProviderProfileLoadResult result)
    {
        ArgumentNullException.ThrowIfNull(result);
        _post(() => ApplyProfilesCore(result));
    }

    /// <summary>Shows the content of the TurboAI state file (or why it is not available).</summary>
    public void ApplyState(TaiStateReadResult result)
    {
        ArgumentNullException.ThrowIfNull(result);
        _post(() => ApplyStateCore(result));
    }

    /// <summary>Adds a downloaded artifact to the "awaiting approval" list.</summary>
    public void AddPending(PendingArtifact artifact)
    {
        ArgumentNullException.ThrowIfNull(artifact);
        _post(() => AddPendingCore(artifact));
    }

    public void AddLog(string source, string message)
    {
        ArgumentNullException.ThrowIfNull(source);
        ArgumentNullException.ThrowIfNull(message);
        _post(() => AppendLog(source, message));
    }

    /// <summary>Asks the probe whether the watcher runs and updates the indicator. Cancellation is not swallowed.</summary>
    public async Task RefreshWatcherAsync(CancellationToken cancellationToken = default)
    {
        WatcherStatus status;
        string? detail = null;
        try
        {
            status = await _watcherProbe.IsWatcherRunningAsync(cancellationToken).ConfigureAwait(false)
                ? WatcherStatus.Running
                : WatcherStatus.Stopped;
        }
        catch (WatcherProbeException ex)
        {
            status = WatcherStatus.Unknown;
            detail = ex.Message;
        }

        _post(() => ApplyWatcherCore(status, detail));
    }

    /// <summary>Feeds a turn state change into the panel (alert on entering and leaving <see cref="TurnState.AwaitingUserDecision"/>).</summary>
    /// <param name="trigger">The event that caused the change, or null when time alone did.</param>
    public void OnTurnStateChanged(TurnState previous, TurnState current, TurnEvent? trigger)
    {
        _post(() => TurnStateChangedCore(previous, current, trigger));
    }

    /// <summary>Follows <paramref name="machine"/> until the returned object is disposed.</summary>
    public IDisposable Attach(TurnStateMachine machine)
    {
        ArgumentNullException.ThrowIfNull(machine);
        return new TurnSubscription(this, machine);
    }

    private void ApplyProfilesCore(ProviderProfileLoadResult result)
    {
        var selectable = result.Profiles.Where(p => !p.IsTemplate).ToList();
        string? keep = _selectedProfile?.FileName;

        _applyingProfiles = true;
        try
        {
            Profiles.Clear();
            foreach (ProviderProfile profile in selectable)
            {
                Profiles.Add(profile);
            }
        }
        finally
        {
            _applyingProfiles = false;
        }

        ProviderProfile? next = keep is null
            ? null
            : selectable.FirstOrDefault(p => string.Equals(p.FileName, keep, StringComparison.OrdinalIgnoreCase));

        if (!Equals(next, _selectedProfile))
        {
            bool vanished = next is null;
            _selectedProfile = next;
            if (vanished)
            {
                AppendLog("profili", "il profilo selezionato non e' piu' disponibile");
            }

            SelectedProfileChanged?.Invoke(this, new SelectedProfileChangedEventArgs(next, Navigate: false));
        }

        // The combo box dropped its selection when the list was cleared: push the current one back.
        OnPropertyChanged(nameof(SelectedProfile));

        foreach (ProviderProfileError error in result.Errors)
        {
            AppendLog("profili", error.ToString());
        }

        AppendLog("profili", selectable.Count + " profili selezionabili");
    }

    private void ApplyStateCore(TaiStateReadResult result)
    {
        string summary;
        switch (result.Status)
        {
            case TaiStateStatus.Ok:
                TaiState state = result.State ?? new TaiState(null, null, null);
                SetField(ref _stateChannel, Show(state.Channel), nameof(StateChannel));
                SetField(ref _stateRole, Show(state.Role), nameof(StateRole));
                SetField(ref _stateTid, Show(state.Tid), nameof(StateTid));
                SetField(ref _stateStatusText, string.Empty, nameof(StateStatusText));
                summary = "canale " + _stateChannel + ", ruolo " + _stateRole + ", task " + _stateTid;
                break;

            case TaiStateStatus.Missing:
                SetField(ref _stateChannel, NoValue, nameof(StateChannel));
                SetField(ref _stateRole, NoValue, nameof(StateRole));
                SetField(ref _stateTid, NoValue, nameof(StateTid));
                SetField(ref _stateStatusText, "tai-state.json assente", nameof(StateStatusText));
                summary = _stateStatusText;
                break;

            default:
                // Probably being rewritten: keep the last values and say so.
                SetField(ref _stateStatusText, "tai-state.json non leggibile (in riscrittura?)", nameof(StateStatusText));
                summary = _stateStatusText;
                break;
        }

        if (!string.Equals(summary, _lastStateSummary, StringComparison.Ordinal))
        {
            _lastStateSummary = summary;
            AppendLog("stato", summary);
        }
    }

    private void AddPendingCore(PendingArtifact artifact)
    {
        var item = new PendingItem(artifact, ApproveCore, RejectCore);
        Pending.Add(item);
        AppendLog("download", "in attesa: " + item.Name + " (" + item.Summary + ")");
    }

    private void ApproveCore(PendingItem item)
    {
        if (!Pending.Contains(item))
        {
            return;
        }

        try
        {
            string target = _approve(item.Artifact);
            Pending.Remove(item);
            AppendLog("approvazione", item.Name + " approvato: " + target);
        }
        catch (InvalidOperationException ex)
        {
            Pending.Remove(item);
            AppendLog("approvazione", item.Name + " non piu' disponibile: " + ex.Message);
        }
        catch (Exception ex) when (ex is IOException or UnauthorizedAccessException)
        {
            AppendLog("approvazione", item.Name + " non approvato, resta in attesa: " + ex.Message);
        }
    }

    private void RejectCore(PendingItem item)
    {
        if (!Pending.Contains(item))
        {
            return;
        }

        try
        {
            _reject(item.Artifact);
            Pending.Remove(item);
            AppendLog("approvazione", item.Name + " rifiutato");
        }
        catch (InvalidOperationException ex)
        {
            Pending.Remove(item);
            AppendLog("approvazione", item.Name + " non piu' disponibile: " + ex.Message);
        }
        catch (Exception ex) when (ex is IOException or UnauthorizedAccessException)
        {
            AppendLog("approvazione", item.Name + " non rifiutato, resta in attesa: " + ex.Message);
        }
    }

    private void ApplyWatcherCore(WatcherStatus status, string? detail)
    {
        bool changed = !_watcherChecked || status != _watcherStatus;
        _watcherChecked = true;

        string text = status switch
        {
            WatcherStatus.Running => "watcher attivo",
            WatcherStatus.Stopped => "watcher fermo",
            _ => "watcher non verificabile",
        };

        SetField(ref _watcherStatus, status, nameof(WatcherStatus));
        SetField(ref _watcherText, text, nameof(WatcherText));

        if (changed)
        {
            AppendLog("watcher", detail is null ? text : text + ": " + detail);
        }
    }

    private void TurnStateChangedCore(TurnState previous, TurnState current, TurnEvent? trigger)
    {
        string cause = trigger is null ? "tempo" : trigger.ToString()!;
        AppendLog("turno", previous + " -> " + current + " (" + cause + ")");

        bool awaiting = current == TurnState.AwaitingUserDecision;
        if (awaiting == _isAwaitingUserDecision)
        {
            return;
        }

        _isAwaitingUserDecision = awaiting;
        OnPropertyChanged(nameof(IsAwaitingUserDecision));

        if (awaiting)
        {
            AwaitingUserDecisionEntered?.Invoke(this, EventArgs.Empty);
        }
    }

    private void AppendLog(string source, string message)
    {
        Log.Add(new LogEntry(_time.GetLocalNow(), source, message));
        while (Log.Count > LogCapacity)
        {
            Log.RemoveAt(0);
        }
    }

    private static string Show(string? value) => string.IsNullOrWhiteSpace(value) ? NoValue : value;

    private void SetField<T>(ref T field, T value, string name)
    {
        if (EqualityComparer<T>.Default.Equals(field, value))
        {
            return;
        }

        field = value;
        OnPropertyChanged(name);
    }

    private void OnPropertyChanged([CallerMemberName] string? name = null) =>
        PropertyChanged?.Invoke(this, new PropertyChangedEventArgs(name));

    private sealed class TurnSubscription : IDisposable
    {
        private readonly TurnStateMachine _machine;
        private readonly EventHandler<TurnStateChangedEventArgs> _handler;

        public TurnSubscription(PanelViewModel panel, TurnStateMachine machine)
        {
            _machine = machine;
            _handler = (_, e) => panel.OnTurnStateChanged(e.Previous, e.Current, e.Trigger);
            _machine.StateChanged += _handler;
        }

        public void Dispose() => _machine.StateChanged -= _handler;
    }
}
