// © 2026 Stefano Vesco (IK0VCK) - CatSW. All rights reserved.
#nullable enable
using System;
using System.IO;
using System.Threading;
using System.Threading.Tasks;
using Xunit;
using System.Diagnostics;
using System.Threading.Channels;
using TAIGUI.Core;

namespace TAIGUI.Tests;

public sealed class ContextOutWatcherTests : IDisposable
{
    private static readonly WatcherTiming Fast = new(TimeSpan.FromMilliseconds(200), TimeSpan.FromMilliseconds(25));

    private readonly string _dir = Directory.CreateTempSubdirectory("taigui-ctxout-").FullName;

    public void Dispose()
    {
        try
        {
            Directory.Delete(_dir, recursive: true);
        }
        catch (IOException)
        {
        }
    }

    [Theory]
    [InlineData("context-out-start-session-20261219-0031.md", "context-request-start-session-20261219-0031.md")]
    [InlineData("context-out-x.md", "context-request-x.md")]
    [InlineData("CONTEXT-OUT-Demo.MD", "context-request-Demo.md")]
    public void Valid_names_give_the_request_name(string fileName, string expected)
    {
        Assert.True(ContextOutWatcher.TryGetRequestName(fileName, out string? requestName));
        Assert.Equal(expected, requestName);
    }

    [Theory]
    [InlineData(null)]
    [InlineData("")]
    [InlineData("context-out-.md")]
    [InlineData("context-out.md")]
    [InlineData("context-out-x.txt")]
    [InlineData("context-out-x.md.crdownload")]
    [InlineData("notes-context-out-x.md")]
    [InlineData("context-request-x.md")]
    public void Other_names_do_not_match(string? fileName)
    {
        Assert.False(ContextOutWatcher.TryGetRequestName(fileName, out string? requestName));
        Assert.Null(requestName);
    }

    [Fact]
    public async Task Created_file_raises_the_event_once_after_it_is_stable()
    {
        using var watcher = new ContextOutWatcher(_dir, Fast);
        Channel<ContextOutReadyEventArgs> events = Subscribe(watcher);
        watcher.StartWatching();

        string path = Path.Combine(_dir, "context-out-demo.md");
        File.WriteAllText(path, "bundle");

        ContextOutReadyEventArgs args = await ReadAsync(events);
        Assert.Equal("context-out-demo.md", Path.GetFileName(args.FilePath));
        Assert.Equal("context-request-demo.md", args.RequestName);

        await Task.Delay(500, TestContext.Current.CancellationToken);
        Assert.False(events.Reader.TryRead(out _));
    }

    [Fact]
    public async Task File_still_being_written_raises_the_event_only_after_the_last_write()
    {
        using var watcher = new ContextOutWatcher(_dir, Fast);
        long eventAt = 0;
        var raised = new TaskCompletionSource(TaskCreationOptions.RunContinuationsAsynchronously);
        watcher.ContextOutReady += (_, _) =>
        {
            Interlocked.CompareExchange(ref eventAt, Stopwatch.GetTimestamp(), 0);
            raised.TrySetResult();
        };
        watcher.StartWatching();

        long lastWriteAt;
        string path = Path.Combine(_dir, "context-out-slow.md");
        using (var stream = new FileStream(path, FileMode.Create, FileAccess.Write, FileShare.ReadWrite))
        {
            for (int i = 0; i < 10; i++)
            {
                stream.WriteByte((byte)'x');
                stream.Flush();
                await Task.Delay(40, TestContext.Current.CancellationToken);
            }

            lastWriteAt = Stopwatch.GetTimestamp();
        }

        await raised.Task.WaitAsync(TimeSpan.FromSeconds(10), TestContext.Current.CancellationToken);

        Assert.True(Interlocked.Read(ref eventAt) >= lastWriteAt, "event raised while the file was still being written");
    }

    [Fact]
    public async Task Names_that_do_not_match_raise_nothing()
    {
        using var watcher = new ContextOutWatcher(_dir, Fast);
        Channel<ContextOutReadyEventArgs> events = Subscribe(watcher);
        watcher.StartWatching();

        foreach (string name in new[] { "context-request-a.md", "context-out-a.txt", "notes.md", "context-out-.md" })
        {
            File.WriteAllText(Path.Combine(_dir, name), "x");
        }

        File.WriteAllText(Path.Combine(_dir, "context-out-z.md"), "x");

        ContextOutReadyEventArgs args = await ReadAsync(events);
        Assert.Equal("context-request-z.md", args.RequestName);

        await Task.Delay(500, TestContext.Current.CancellationToken);
        Assert.False(events.Reader.TryRead(out _));
    }

    [Fact]
    public async Task Rewriting_a_reported_file_raises_the_event_again()
    {
        using var watcher = new ContextOutWatcher(_dir, Fast);
        Channel<ContextOutReadyEventArgs> events = Subscribe(watcher);
        watcher.StartWatching();

        string path = Path.Combine(_dir, "context-out-again.md");
        File.WriteAllText(path, "x");
        await ReadAsync(events);

        File.WriteAllText(path, "xyz");
        ContextOutReadyEventArgs second = await ReadAsync(events);

        Assert.Equal("context-request-again.md", second.RequestName);
    }

    [Fact]
    public async Task File_deleted_before_it_is_stable_raises_nothing()
    {
        using var watcher = new ContextOutWatcher(_dir, Fast);
        Channel<ContextOutReadyEventArgs> events = Subscribe(watcher);
        watcher.StartWatching();

        string gone = Path.Combine(_dir, "context-out-gone.md");
        File.WriteAllText(gone, "x");
        File.Delete(gone);
        File.WriteAllText(Path.Combine(_dir, "context-out-kept.md"), "x");

        ContextOutReadyEventArgs args = await ReadAsync(events);
        Assert.Equal("context-request-kept.md", args.RequestName);

        await Task.Delay(500, TestContext.Current.CancellationToken);
        Assert.False(events.Reader.TryRead(out _));
    }

    [Fact]
    public async Task Disposed_watcher_raises_nothing_and_cannot_be_restarted()
    {
        var watcher = new ContextOutWatcher(_dir, Fast);
        Channel<ContextOutReadyEventArgs> events = Subscribe(watcher);
        watcher.StartWatching();
        watcher.Dispose();

        File.WriteAllText(Path.Combine(_dir, "context-out-late.md"), "x");
        await Task.Delay(500, TestContext.Current.CancellationToken);

        Assert.False(events.Reader.TryRead(out _));
        Assert.Throws<ObjectDisposedException>(() => watcher.StartWatching());
    }

    private static Channel<ContextOutReadyEventArgs> Subscribe(ContextOutWatcher watcher)
    {
        var channel = Channel.CreateUnbounded<ContextOutReadyEventArgs>();
        watcher.ContextOutReady += (_, e) => channel.Writer.TryWrite(e);
        return channel;
    }

    private static async Task<T> ReadAsync<T>(Channel<T> channel)
    {
        using var cts = CancellationTokenSource.CreateLinkedTokenSource(TestContext.Current.CancellationToken);
        cts.CancelAfter(TimeSpan.FromSeconds(10));
        return await channel.Reader.ReadAsync(cts.Token);
    }
}
