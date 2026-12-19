// © 2026 Stefano Vesco (IK0VCK) - CatSW. All rights reserved.
#nullable enable
using System;
using System.IO;
using System.Threading;
using System.Threading.Tasks;
using Xunit;
using TAIGUI.Core;

namespace TAIGUI.Tests;

public class WatcherProbeTests
{
    [Theory]
    [InlineData(@"""C:\Python313\python.exe"" C:\Repo\CatSW\TurboAI\.turbo-ai\artifacts\from-llm-watcher.py", true)]
    [InlineData(@"python.exe .\FROM-LLM-WATCHER.PY", true)]
    [InlineData(@"python.exe C:\x\tail-watch.py", false)]
    [InlineData(@"python.exe C:\x\from-llm-watcher", false)]
    [InlineData("", false)]
    [InlineData(null, false)]
    public void Matches_the_watcher_command_line(string? commandLine, bool expected)
    {
        Assert.Equal(expected, WatcherProbeRules.IsWatcherCommandLine(commandLine));
    }

    [Fact]
    public async Task Fake_probe_reports_what_it_is_told()
    {
        IWatcherProbe running = new FakeProbe(true);
        IWatcherProbe stopped = new FakeProbe(false);

        Assert.True(await running.IsWatcherRunningAsync(TestContext.Current.CancellationToken));
        Assert.False(await stopped.IsWatcherRunningAsync(TestContext.Current.CancellationToken));
    }

    [Fact]
    public async Task Fake_probe_can_fail_with_the_documented_exception()
    {
        IWatcherProbe broken = new FakeProbe(new WatcherProbeException("no WMI, no PowerShell"));

        await Assert.ThrowsAsync<WatcherProbeException>(() => broken.IsWatcherRunningAsync(TestContext.Current.CancellationToken));
    }

    [Fact]
    public async Task Fake_probe_honors_cancellation()
    {
        IWatcherProbe probe = new FakeProbe(true);
        using var cts = new CancellationTokenSource();
        await cts.CancelAsync();

        await Assert.ThrowsAnyAsync<OperationCanceledException>(() => probe.IsWatcherRunningAsync(cts.Token));
    }

    private sealed class FakeProbe : IWatcherProbe
    {
        private readonly bool _running;
        private readonly Exception? _failure;

        public FakeProbe(bool running) => _running = running;

        public FakeProbe(Exception failure) => _failure = failure;

        public Task<bool> IsWatcherRunningAsync(CancellationToken cancellationToken = default)
        {
            cancellationToken.ThrowIfCancellationRequested();
            return _failure is null ? Task.FromResult(_running) : Task.FromException<bool>(_failure);
        }
    }
}
