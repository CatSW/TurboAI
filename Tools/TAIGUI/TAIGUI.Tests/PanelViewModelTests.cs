// © 2026 Stefano Vesco (IK0VCK) - CatSW. All rights reserved.
#nullable enable
using System;
using System.Collections.Generic;
using System.IO;
using System.Linq;
using System.Threading;
using System.Threading.Tasks;
using TAIGUI.Core;
using Xunit;

namespace TAIGUI.Tests;

public sealed class PanelViewModelTests
{
    private readonly List<PendingArtifact> _approved = new();
    private readonly List<PendingArtifact> _rejected = new();
    private Func<PendingArtifact, string> _approveBehavior;
    private Action<PendingArtifact> _rejectBehavior;

    public PanelViewModelTests()
    {
        _approveBehavior = artifact =>
        {
            _approved.Add(artifact);
            return Path.Combine("C:\\Downloads", Path.GetFileName(artifact.Path));
        };
        _rejectBehavior = artifact => _rejected.Add(artifact);
    }

    private PanelViewModel Create(IWatcherProbe? probe = null) =>
        new(a => _approveBehavior(a), a => _rejectBehavior(a), probe ?? new FakeProbe(true));

    private static ProviderProfile Profile(string fileName, string name, int stepMs = ProviderProfileDefaults.StepMs) =>
        new(
            FileName: fileName,
            FilePath: fileName,
            Source: ProviderProfileSource.User,
            SchemaVersion: ProviderProfileDefaults.SchemaVersion,
            ProviderName: name,
            ChatUrl: new Uri("https://" + name.ToLowerInvariant() + ".example.com/"),
            AllowedHosts: new[] { name.ToLowerInvariant() + ".example.com" },
            DownloadDetection: new DownloadDetection(Array.Empty<string>(), Array.Empty<string>()),
            UploadMechanism: new UploadMechanism(ProviderProfileDefaults.FileInputSelector, null),
            PromptControls: new PromptControls(ProviderProfileDefaults.InputSelector, ProviderProfileDefaults.SendSelector, null, null),
            AutoSendText: ProviderProfileDefaults.AutoSendText,
            Timeouts: new ProviderTimeouts(stepMs, ProviderProfileDefaults.StreamEndDebounceMs, ProviderProfileDefaults.ArtifactGraceMs));

    private static ProviderProfileLoadResult Loaded(params ProviderProfile[] profiles) =>
        new(profiles, Array.Empty<ProviderProfileError>());

    private static PendingArtifact Zip(string name = "FromLlm-x.zip") =>
        new(Path.Combine("C:\\pending", name), ArtifactKind.FromLlmZip, 2048, new[] { "a/one.txt", "a/two.txt" });

    private static bool LogContains(PanelViewModel panel, string text) =>
        panel.Log.Any(l => l.Display.Contains(text, StringComparison.Ordinal));

    // ---- Profiles ---------------------------------------------------------------------------

    [Fact]
    public void Templates_are_not_selectable()
    {
        PanelViewModel panel = Create();

        panel.ApplyProfiles(Loaded(Profile("_template.json", "TEMPLATE"), Profile("alpha.json", "Alpha")));

        ProviderProfile only = Assert.Single(panel.Profiles);
        Assert.Equal("alpha.json", only.FileName);
    }

    [Fact]
    public void Selecting_a_profile_asks_the_shell_to_navigate()
    {
        PanelViewModel panel = Create();
        var events = new List<SelectedProfileChangedEventArgs>();
        panel.SelectedProfileChanged += (_, e) => events.Add(e);
        ProviderProfile alpha = Profile("alpha.json", "Alpha");
        panel.ApplyProfiles(Loaded(alpha));

        panel.SelectedProfile = alpha;

        SelectedProfileChangedEventArgs raised = Assert.Single(events);
        Assert.Equal(alpha, raised.Profile);
        Assert.True(raised.Navigate);
    }

    [Fact]
    public void Reload_keeps_the_selection_by_file_name_without_navigating()
    {
        PanelViewModel panel = Create();
        panel.ApplyProfiles(Loaded(Profile("alpha.json", "Alpha"), Profile("beta.json", "Beta")));
        panel.SelectedProfile = panel.Profiles[1];
        var events = new List<SelectedProfileChangedEventArgs>();
        panel.SelectedProfileChanged += (_, e) => events.Add(e);

        ProviderProfile reloaded = Profile("beta.json", "Beta", stepMs: 1234);
        panel.ApplyProfiles(Loaded(Profile("alpha.json", "Alpha"), reloaded));

        Assert.Equal(reloaded, panel.SelectedProfile);
        SelectedProfileChangedEventArgs raised = Assert.Single(events);
        Assert.Equal(reloaded, raised.Profile);
        Assert.False(raised.Navigate);
    }

    [Fact]
    public void Reload_without_the_selected_file_clears_the_selection()
    {
        PanelViewModel panel = Create();
        panel.ApplyProfiles(Loaded(Profile("alpha.json", "Alpha")));
        panel.SelectedProfile = panel.Profiles[0];
        var events = new List<SelectedProfileChangedEventArgs>();
        panel.SelectedProfileChanged += (_, e) => events.Add(e);

        panel.ApplyProfiles(Loaded(Profile("beta.json", "Beta")));

        Assert.Null(panel.SelectedProfile);
        SelectedProfileChangedEventArgs raised = Assert.Single(events);
        Assert.Null(raised.Profile);
        Assert.False(raised.Navigate);
    }

    [Fact]
    public void A_cleared_selection_from_the_combo_box_during_a_reload_is_ignored()
    {
        PanelViewModel panel = Create();
        ProviderProfile alpha = Profile("alpha.json", "Alpha");
        panel.ApplyProfiles(Loaded(alpha));
        panel.SelectedProfile = alpha;
        var changes = new List<string?>();
        panel.PropertyChanged += (_, e) => changes.Add(e.PropertyName);
        panel.Profiles.CollectionChanged += (_, _) => panel.SelectedProfile = null;

        panel.ApplyProfiles(Loaded(Profile("alpha.json", "Alpha")));

        Assert.NotNull(panel.SelectedProfile);
        Assert.Contains(nameof(PanelViewModel.SelectedProfile), changes);
    }

    [Fact]
    public void Profile_errors_are_written_to_the_log()
    {
        PanelViewModel panel = Create();
        var errors = new[] { new ProviderProfileError("x.json", "timeouts.stepMs", "must be greater than zero") };

        panel.ApplyProfiles(new ProviderProfileLoadResult(Array.Empty<ProviderProfile>(), errors));

        Assert.True(LogContains(panel, "timeouts.stepMs"));
    }

    // ---- TurboAI state ------------------------------------------------------------------------

    [Fact]
    public void State_shows_channel_role_and_tid()
    {
        PanelViewModel panel = Create();

        panel.ApplyState(new TaiStateReadResult(TaiStateStatus.Ok, new TaiState("B", "plan-executor", "5.8")));

        Assert.Equal("B", panel.StateChannel);
        Assert.Equal("plan-executor", panel.StateRole);
        Assert.Equal("5.8", panel.StateTid);
        Assert.Equal(string.Empty, panel.StateStatusText);
    }

    [Fact]
    public void Missing_state_file_shows_placeholders_and_says_so()
    {
        PanelViewModel panel = Create();
        panel.ApplyState(new TaiStateReadResult(TaiStateStatus.Ok, new TaiState("B", "r", "1")));

        panel.ApplyState(TaiStateReadResult.Missing);

        Assert.Equal(PanelViewModel.NoValue, panel.StateChannel);
        Assert.Equal(PanelViewModel.NoValue, panel.StateRole);
        Assert.Equal(PanelViewModel.NoValue, panel.StateTid);
        Assert.Contains("assente", panel.StateStatusText);
    }

    [Fact]
    public void Unreadable_state_file_keeps_the_last_values_and_says_so()
    {
        PanelViewModel panel = Create();
        panel.ApplyState(new TaiStateReadResult(TaiStateStatus.Ok, new TaiState("B", "r", "1")));

        panel.ApplyState(TaiStateReadResult.Unreadable);

        Assert.Equal("B", panel.StateChannel);
        Assert.Contains("non leggibile", panel.StateStatusText);

        panel.ApplyState(new TaiStateReadResult(TaiStateStatus.Ok, new TaiState("B", "r", "2")));

        Assert.Equal("2", panel.StateTid);
        Assert.Equal(string.Empty, panel.StateStatusText);
    }

    [Fact]
    public void State_with_empty_fields_shows_placeholders()
    {
        PanelViewModel panel = Create();

        panel.ApplyState(new TaiStateReadResult(TaiStateStatus.Ok, new TaiState("B", null, " ")));

        Assert.Equal(PanelViewModel.NoValue, panel.StateRole);
        Assert.Equal(PanelViewModel.NoValue, panel.StateTid);
    }

    // ---- Watcher ------------------------------------------------------------------------------

    [Fact]
    public async Task Watcher_running_is_shown()
    {
        PanelViewModel panel = Create(new FakeProbe(true));

        await panel.RefreshWatcherAsync(TestContext.Current.CancellationToken);

        Assert.Equal(WatcherStatus.Running, panel.WatcherStatus);
        Assert.Equal("watcher attivo", panel.WatcherText);
    }

    [Fact]
    public async Task Watcher_stopped_is_shown()
    {
        PanelViewModel panel = Create(new FakeProbe(false));

        await panel.RefreshWatcherAsync(TestContext.Current.CancellationToken);

        Assert.Equal(WatcherStatus.Stopped, panel.WatcherStatus);
        Assert.Equal("watcher fermo", panel.WatcherText);
    }

    [Fact]
    public async Task Watcher_probe_failure_is_unknown_not_stopped()
    {
        PanelViewModel panel = Create(new FakeProbe(new WatcherProbeException("no WMI, no PowerShell")));

        await panel.RefreshWatcherAsync(TestContext.Current.CancellationToken);

        Assert.Equal(WatcherStatus.Unknown, panel.WatcherStatus);
        Assert.Equal("watcher non verificabile", panel.WatcherText);
        Assert.True(LogContains(panel, "no WMI, no PowerShell"));
    }

    [Fact]
    public async Task Watcher_is_logged_only_when_it_changes()
    {
        var probe = new FakeProbe(true);
        PanelViewModel panel = Create(probe);

        await panel.RefreshWatcherAsync(TestContext.Current.CancellationToken);
        await panel.RefreshWatcherAsync(TestContext.Current.CancellationToken);
        int afterSame = panel.Log.Count(l => l.Source == "watcher");
        probe.Running = false;
        await panel.RefreshWatcherAsync(TestContext.Current.CancellationToken);

        Assert.Equal(1, afterSame);
        Assert.Equal(2, panel.Log.Count(l => l.Source == "watcher"));
    }

    [Fact]
    public async Task Watcher_refresh_does_not_swallow_cancellation()
    {
        PanelViewModel panel = Create(new FakeProbe(true));
        using var cts = new CancellationTokenSource();
        await cts.CancelAsync();

        await Assert.ThrowsAnyAsync<OperationCanceledException>(() => panel.RefreshWatcherAsync(cts.Token));
    }

    // ---- Approval mode -------------------------------------------------------------------------

    [Fact]
    public void Mode_is_one_click_and_autopilot_is_refused_with_its_tooltip()
    {
        PanelViewModel panel = Create();

        Assert.Equal(ApprovalMode.OneClick, panel.Mode);
        Assert.True(panel.IsOneClickMode);
        Assert.False(panel.IsAutopilotMode);
        Assert.False(panel.IsAutopilotAvailable);
        Assert.Contains("5.13", panel.AutopilotTooltip);
        Assert.False(panel.TrySetMode(ApprovalMode.Autopilot));
        Assert.Equal(ApprovalMode.OneClick, panel.Mode);
        Assert.True(panel.TrySetMode(ApprovalMode.OneClick));
    }

    // ---- Pending artifacts ---------------------------------------------------------------------

    [Fact]
    public void Pending_item_shows_name_kind_size_and_entries()
    {
        PanelViewModel panel = Create();

        panel.AddPending(Zip("FromLlm-demo.zip"));

        PendingItem item = Assert.Single(panel.Pending);
        Assert.Equal("FromLlm-demo.zip", item.Name);
        Assert.Equal(ArtifactKind.FromLlmZip.ToString(), item.KindText);
        Assert.Equal("2 KiB", item.SizeText);
        Assert.Equal(new[] { "a/one.txt", "a/two.txt" }, item.Entries);
        Assert.Equal(1, panel.PendingCount);
    }

    [Theory]
    [InlineData(0L, "0 B")]
    [InlineData(512L, "512 B")]
    [InlineData(2048L, "2 KiB")]
    [InlineData(1536L, "1.5 KiB")]
    [InlineData(1572864L, "1.5 MiB")]
    [InlineData(26214400L, "25 MiB")]
    public void Size_is_formatted_in_binary_units(long bytes, string expected)
    {
        Assert.Equal(expected, PendingItem.FormatSize(bytes));
    }

    [Fact]
    public void Approve_calls_the_gate_removes_the_item_and_logs_the_target()
    {
        PanelViewModel panel = Create();
        PendingArtifact artifact = Zip();
        panel.AddPending(artifact);

        panel.Pending[0].ApproveCommand.Execute(null);

        Assert.Equal(artifact, Assert.Single(_approved));
        Assert.Empty(panel.Pending);
        Assert.Equal(0, panel.PendingCount);
        Assert.True(LogContains(panel, "C:\\Downloads"));
    }

    [Fact]
    public void Reject_calls_the_gate_and_removes_the_item()
    {
        PanelViewModel panel = Create();
        PendingArtifact artifact = Zip();
        panel.AddPending(artifact);

        panel.Pending[0].RejectCommand.Execute(null);

        Assert.Equal(artifact, Assert.Single(_rejected));
        Assert.Empty(panel.Pending);
        Assert.Empty(_approved);
    }

    [Fact]
    public void Approve_of_an_artifact_that_is_no_longer_pending_removes_it_and_logs_the_reason()
    {
        _approveBehavior = _ => throw new InvalidOperationException("already handled");
        PanelViewModel panel = Create();
        panel.AddPending(Zip());

        panel.Pending[0].ApproveCommand.Execute(null);

        Assert.Empty(panel.Pending);
        Assert.True(LogContains(panel, "already handled"));
    }

    [Fact]
    public void Approve_that_fails_on_io_keeps_the_item_pending()
    {
        _approveBehavior = _ => throw new IOException("disk full");
        PanelViewModel panel = Create();
        panel.AddPending(Zip());

        panel.Pending[0].ApproveCommand.Execute(null);

        Assert.Single(panel.Pending);
        Assert.True(LogContains(panel, "disk full"));
    }

    [Fact]
    public void Reject_that_fails_on_io_keeps_the_item_pending()
    {
        _rejectBehavior = _ => throw new UnauthorizedAccessException("locked");
        PanelViewModel panel = Create();
        panel.AddPending(Zip());

        panel.Pending[0].RejectCommand.Execute(null);

        Assert.Single(panel.Pending);
        Assert.True(LogContains(panel, "locked"));
    }

    [Fact]
    public void A_second_click_on_an_already_handled_item_does_nothing()
    {
        PanelViewModel panel = Create();
        panel.AddPending(Zip());
        PendingItem item = panel.Pending[0];

        item.ApproveCommand.Execute(null);
        item.ApproveCommand.Execute(null);

        Assert.Single(_approved);
    }

    // ---- Alert ---------------------------------------------------------------------------------

    [Fact]
    public void Entering_awaiting_user_decision_raises_the_alert_once()
    {
        PanelViewModel panel = Create();
        int raised = 0;
        panel.AwaitingUserDecisionEntered += (_, _) => raised++;

        panel.OnTurnStateChanged(TurnState.Streaming, TurnState.AwaitingUserDecision, null);
        panel.OnTurnStateChanged(TurnState.AwaitingUserDecision, TurnState.AwaitingUserDecision, null);

        Assert.True(panel.IsAwaitingUserDecision);
        Assert.Equal(1, raised);
        Assert.Equal("In attesa di risposta utente", panel.AlertText);
    }

    [Fact]
    public void Leaving_awaiting_user_decision_clears_the_alert()
    {
        PanelViewModel panel = Create();
        panel.OnTurnStateChanged(TurnState.Streaming, TurnState.AwaitingUserDecision, null);

        panel.OnTurnStateChanged(TurnState.AwaitingUserDecision, TurnState.Idle, TurnEvent.UserSubmitted);

        Assert.False(panel.IsAwaitingUserDecision);
    }

    [Fact]
    public void Other_transitions_do_not_raise_the_alert()
    {
        PanelViewModel panel = Create();
        int raised = 0;
        panel.AwaitingUserDecisionEntered += (_, _) => raised++;

        panel.OnTurnStateChanged(TurnState.Idle, TurnState.Streaming, TurnEvent.StreamingStarted);

        Assert.False(panel.IsAwaitingUserDecision);
        Assert.Equal(0, raised);
    }

    [Fact]
    public void Alert_follows_a_real_state_machine_and_stops_after_detach()
    {
        PanelViewModel panel = Create();
        var clock = new FakeClock();
        var machine = new TurnStateMachine(new ProviderTimeouts(1000, 100, 200), clock);
        int raised = 0;
        panel.AwaitingUserDecisionEntered += (_, _) => raised++;

        IDisposable subscription = panel.Attach(machine);
        machine.Raise(TurnEvent.StreamingStarted);
        machine.Raise(TurnEvent.StreamingEnded);
        for (int i = 0; i < 10 && !panel.IsAwaitingUserDecision; i++)
        {
            clock.Advance(TimeSpan.FromMilliseconds(500));
            machine.Tick();
        }

        Assert.True(panel.IsAwaitingUserDecision);
        Assert.Equal(1, raised);

        machine.Raise(TurnEvent.UserSubmitted);
        Assert.False(panel.IsAwaitingUserDecision);

        subscription.Dispose();
        int logged = panel.Log.Count;
        machine.Raise(TurnEvent.StreamingStarted);
        Assert.Equal(logged, panel.Log.Count);
    }

    // ---- Log -----------------------------------------------------------------------------------

    [Fact]
    public void Log_keeps_only_the_latest_entries()
    {
        PanelViewModel panel = Create();

        for (int i = 0; i < PanelViewModel.LogCapacity + 100; i++)
        {
            panel.AddLog("test", "m" + i);
        }

        Assert.Equal(PanelViewModel.LogCapacity, panel.Log.Count);
        Assert.Equal("m100", panel.Log[0].Message);
        Assert.Equal("m" + (PanelViewModel.LogCapacity + 99), panel.Log[^1].Message);
    }

    [Fact]
    public void Log_line_has_time_source_and_message()
    {
        var entry = new LogEntry(new DateTimeOffset(2026, 12, 20, 9, 5, 7, TimeSpan.Zero), "shell", "pronto");

        Assert.Equal("09:05:07 [shell] pronto", entry.Display);
    }

    [Fact]
    public void Everything_goes_through_the_post_delegate()
    {
        var queued = new List<Action>();
        var panel = new PanelViewModel(_ => "x", _ => { }, new FakeProbe(true), post: queued.Add);

        panel.AddLog("t", "m");
        panel.ApplyState(TaiStateReadResult.Missing);
        panel.AddPending(Zip());

        Assert.Empty(panel.Log);
        Assert.Empty(panel.Pending);
        Assert.Equal(3, queued.Count);

        foreach (Action action in queued)
        {
            action();
        }

        Assert.Single(panel.Pending);
        Assert.NotEmpty(panel.Log);
    }

    // ---- Fakes ---------------------------------------------------------------------------------

    private sealed class FakeProbe : IWatcherProbe
    {
        private readonly Exception? _failure;

        public FakeProbe(bool running) => Running = running;

        public FakeProbe(Exception failure) => _failure = failure;

        public bool Running { get; set; }

        public Task<bool> IsWatcherRunningAsync(CancellationToken cancellationToken = default)
        {
            cancellationToken.ThrowIfCancellationRequested();
            return _failure is null ? Task.FromResult(Running) : Task.FromException<bool>(_failure);
        }
    }

    private sealed class FakeClock : TimeProvider
    {
        private DateTimeOffset _now = new(2026, 12, 20, 9, 0, 0, TimeSpan.Zero);
        private long _timestamp;

        public override long TimestampFrequency => TimeSpan.TicksPerSecond;

        public override DateTimeOffset GetUtcNow() => _now;

        public override long GetTimestamp() => _timestamp;

        public void Advance(TimeSpan delta)
        {
            _now += delta;
            _timestamp += delta.Ticks;
        }
    }
}
