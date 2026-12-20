// © 2026 Stefano Vesco (IK0VCK) - CatSW. All rights reserved.
#nullable enable
using System;
using System.IO;
using System.Text;
using System.Threading.Tasks;
using TAIGUI.Core;
using Xunit;

namespace TAIGUI.Tests;

public sealed class TaiStateTests : IDisposable
{
    private readonly string _tempDir;
    private readonly string _statePath;

    public TaiStateTests()
    {
        _tempDir = Directory.CreateTempSubdirectory("taigui-state-").FullName;
        _statePath = Path.Combine(_tempDir, "tai-state.json");
    }

    public void Dispose()
    {
        try
        {
            Directory.Delete(_tempDir, recursive: true);
        }
        catch (IOException)
        {
        }
        catch (UnauthorizedAccessException)
        {
        }
    }

    [Fact]
    public void Parse_reads_channel_role_and_tid()
    {
        TaiStateReadResult result = TaiStateReader.Parse("""{ "channel": "B", "role": "plan-executor", "tid": "5.8" }""");

        Assert.Equal(TaiStateStatus.Ok, result.Status);
        Assert.Equal(new TaiState("B", "plan-executor", "5.8"), result.State);
    }

    [Fact]
    public void Parse_accepts_a_numeric_tid_and_ignores_unknown_fields()
    {
        TaiStateReadResult result = TaiStateReader.Parse("""{ "tid": 58, "other": { "x": 1 } }""");

        Assert.Equal(TaiStateStatus.Ok, result.Status);
        Assert.Equal(new TaiState(null, null, "58"), result.State);
    }

    [Fact]
    public void Parse_of_an_object_without_the_fields_is_ok_but_empty()
    {
        TaiStateReadResult result = TaiStateReader.Parse("{}");

        Assert.Equal(TaiStateStatus.Ok, result.Status);
        Assert.Equal(new TaiState(null, null, null), result.State);
    }

    [Theory]
    [InlineData(null)]
    [InlineData("")]
    [InlineData("   ")]
    [InlineData("{ \"channel\": \"B\", \"ro")]
    [InlineData("[1, 2]")]
    [InlineData("null")]
    [InlineData("not json")]
    public void Parse_of_empty_truncated_or_non_object_content_is_unreadable(string? text)
    {
        TaiStateReadResult result = TaiStateReader.Parse(text);

        Assert.Equal(TaiStateStatus.Unreadable, result.Status);
        Assert.Null(result.State);
    }

    [Fact]
    public void Read_of_a_missing_file_is_missing()
    {
        TaiStateReadResult result = TaiStateReader.Read(_statePath);

        Assert.Equal(TaiStateStatus.Missing, result.Status);
        Assert.Null(result.State);
    }

    [Fact]
    public void Read_of_a_missing_folder_is_missing()
    {
        TaiStateReadResult result = TaiStateReader.Read(Path.Combine(_tempDir, "nope", "tai-state.json"));

        Assert.Equal(TaiStateStatus.Missing, result.Status);
    }

    [Fact]
    public void Read_of_a_file_that_is_still_open_for_writing_sees_the_partial_then_the_full_content()
    {
        using var writer = new FileStream(_statePath, FileMode.Create, FileAccess.Write, FileShare.ReadWrite | FileShare.Delete);

        WriteAndFlush(writer, "{ \"channel\": \"B\", \"ro");
        Assert.Equal(TaiStateStatus.Unreadable, TaiStateReader.Read(_statePath).Status);

        WriteAndFlush(writer, "le\": \"plan-executor\", \"tid\": \"5.8\" }");
        TaiStateReadResult result = TaiStateReader.Read(_statePath);

        Assert.Equal(TaiStateStatus.Ok, result.Status);
        Assert.Equal(new TaiState("B", "plan-executor", "5.8"), result.State);
    }

    [Fact]
    public void Read_of_an_empty_file_is_unreadable()
    {
        File.WriteAllText(_statePath, string.Empty);

        Assert.Equal(TaiStateStatus.Unreadable, TaiStateReader.Read(_statePath).Status);
    }

    [Fact]
    public async Task Monitor_reports_a_modified_file()
    {
        File.WriteAllText(_statePath, """{ "channel": "A", "role": "r", "tid": "1" }""");
        using var monitor = new TaiStateMonitor(_statePath, TimeSpan.FromMilliseconds(50));
        Assert.Equal("A", monitor.ReadNow().State?.Channel);
        monitor.Start();

        bool notified = await WaitForChange(
            monitor,
            r => r.Status == TaiStateStatus.Ok && r.State?.Channel == "B",
            () => File.WriteAllText(_statePath, """{ "channel": "B", "role": "r", "tid": "2" }"""));

        Assert.True(notified);
    }

    [Fact]
    public async Task Monitor_reports_a_deleted_file_as_missing()
    {
        File.WriteAllText(_statePath, """{ "channel": "A" }""");
        using var monitor = new TaiStateMonitor(_statePath, TimeSpan.FromMilliseconds(50));
        monitor.Start();

        bool notified = await WaitForChange(
            monitor,
            r => r.Status == TaiStateStatus.Missing,
            () => File.Delete(_statePath));

        Assert.True(notified);
    }

    [Fact]
    public void Monitor_on_a_missing_folder_starts_without_failing()
    {
        using var monitor = new TaiStateMonitor(Path.Combine(_tempDir, "nope", "tai-state.json"));

        monitor.Start();

        Assert.Equal(TaiStateStatus.Missing, monitor.ReadNow().Status);
    }

    private static void WriteAndFlush(FileStream stream, string text)
    {
        byte[] bytes = new UTF8Encoding(false).GetBytes(text);
        stream.Write(bytes, 0, bytes.Length);
        stream.Flush();
    }

    private static async Task<bool> WaitForChange(
        TaiStateMonitor monitor,
        Func<TaiStateReadResult, bool> predicate,
        Action trigger)
    {
        var completion = new TaskCompletionSource<bool>(TaskCreationOptions.RunContinuationsAsynchronously);

        void Handler(object? sender, TaiStateChangedEventArgs e)
        {
            if (predicate(e.Result))
            {
                completion.TrySetResult(true);
            }
        }

        monitor.StateChanged += Handler;
        try
        {
            trigger();
            Task finished = await Task.WhenAny(
                completion.Task,
                Task.Delay(TimeSpan.FromSeconds(15), TestContext.Current.CancellationToken));
            return finished == completion.Task;
        }
        finally
        {
            monitor.StateChanged -= Handler;
        }
    }
}
