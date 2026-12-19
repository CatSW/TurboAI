// © 2026 Stefano Vesco (IK0VCK) - CatSW. All rights reserved.
#nullable enable
using System;
using System.IO;
using System.Threading;
using System.Threading.Tasks;
using Xunit;
using System.Text;
using System.Threading.Channels;
using TAIGUI.Core;

namespace TAIGUI.Tests;

public sealed class ToLlmWatcherTests : IDisposable
{
    private static readonly WatcherTiming Fast = new(TimeSpan.FromMilliseconds(200), TimeSpan.FromMilliseconds(25));

    private readonly string _dir = Directory.CreateTempSubdirectory("taigui-tollm-").FullName;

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
    [InlineData("RISULTATO: OK\n", ToLlmResult.Ok)]
    [InlineData("passo 1\r\nRISULTATO: FAIL (boom)\r\n", ToLlmResult.Failed)]
    [InlineData("RISULTATO: FAIL (errore inatteso)", ToLlmResult.Failed)]
    [InlineData("nessuna riga standard\n", ToLlmResult.Unknown)]
    public async Task Rewritten_file_raises_the_event_with_text_and_result(string content, ToLlmResult expected)
    {
        using var watcher = new ToLlmWatcher(_dir, Fast);
        Channel<ToLlmUpdatedEventArgs> events = Subscribe(watcher);
        watcher.StartWatching();

        File.WriteAllText(Path.Combine(_dir, "ToLlm.txt"), content);

        ToLlmUpdatedEventArgs args = await ReadAsync(events);
        Assert.Equal("ToLlm.txt", Path.GetFileName(args.FilePath));
        Assert.Equal(content, args.Text);
        Assert.Equal(expected, args.Result);
    }

    [Fact]
    public async Task Utf16_file_with_byte_order_mark_is_decoded()
    {
        using var watcher = new ToLlmWatcher(_dir, Fast);
        Channel<ToLlmUpdatedEventArgs> events = Subscribe(watcher);
        watcher.StartWatching();

        File.WriteAllText(Path.Combine(_dir, "ToLlm.txt"), "è fatto\r\nRISULTATO: OK\r\n", Encoding.Unicode);

        ToLlmUpdatedEventArgs args = await ReadAsync(events);
        Assert.Equal(ToLlmResult.Ok, args.Result);
        Assert.StartsWith("è fatto", args.Text);
    }

    [Fact]
    public async Task Empty_file_raises_nothing_until_it_has_content()
    {
        using var watcher = new ToLlmWatcher(_dir, Fast);
        Channel<ToLlmUpdatedEventArgs> events = Subscribe(watcher);
        watcher.StartWatching();

        string path = Path.Combine(_dir, "ToLlm.txt");
        File.WriteAllText(path, string.Empty);
        await Task.Delay(600, TestContext.Current.CancellationToken);
        Assert.False(events.Reader.TryRead(out _));

        File.WriteAllText(path, "RISULTATO: OK\n");
        ToLlmUpdatedEventArgs args = await ReadAsync(events);
        Assert.Equal(ToLlmResult.Ok, args.Result);
    }

    [Fact]
    public async Task Other_names_raise_nothing()
    {
        using var watcher = new ToLlmWatcher(_dir, Fast);
        Channel<ToLlmUpdatedEventArgs> events = Subscribe(watcher);
        watcher.StartWatching();

        foreach (string name in new[] { "ToLlm_1.txt", "ToLlm.md", "notes-ToLlm.txt", "20261219-ToLlm.txt" })
        {
            File.WriteAllText(Path.Combine(_dir, name), "RISULTATO: OK");
        }

        File.WriteAllText(Path.Combine(_dir, "ToLlm.txt"), "RISULTATO: FAIL (x)");

        ToLlmUpdatedEventArgs args = await ReadAsync(events);
        Assert.Equal("ToLlm.txt", Path.GetFileName(args.FilePath));
        Assert.Equal(ToLlmResult.Failed, args.Result);

        await Task.Delay(500, TestContext.Current.CancellationToken);
        Assert.False(events.Reader.TryRead(out _));
    }

    [Fact]
    public async Task Each_rewrite_raises_a_new_event_with_the_latest_content()
    {
        using var watcher = new ToLlmWatcher(_dir, Fast);
        Channel<ToLlmUpdatedEventArgs> events = Subscribe(watcher);
        watcher.StartWatching();

        string path = Path.Combine(_dir, "ToLlm.txt");
        File.WriteAllText(path, "RISULTATO: FAIL (x)");
        Assert.Equal(ToLlmResult.Failed, (await ReadAsync(events)).Result);

        File.WriteAllText(path, "RISULTATO: OK\n");
        Assert.Equal(ToLlmResult.Ok, (await ReadAsync(events)).Result);
    }

    private static Channel<ToLlmUpdatedEventArgs> Subscribe(ToLlmWatcher watcher)
    {
        var channel = Channel.CreateUnbounded<ToLlmUpdatedEventArgs>();
        watcher.ToLlmUpdated += (_, e) => channel.Writer.TryWrite(e);
        return channel;
    }

    private static async Task<T> ReadAsync<T>(Channel<T> channel)
    {
        using var cts = CancellationTokenSource.CreateLinkedTokenSource(TestContext.Current.CancellationToken);
        cts.CancelAfter(TimeSpan.FromSeconds(10));
        return await channel.Reader.ReadAsync(cts.Token);
    }
}
