// © 2026 Stefano Vesco (IK0VCK) - CatSW. All rights reserved.
#nullable enable
using System;
using System.IO;
using System.Text;
using System.Text.Json;

namespace TAIGUI.Core;

/// <summary>
/// Fields of <c>.ai-context/tai-state.json</c> that the side panel shows. The shell only reads the file:
/// it is written by <c>tai-state.py</c> and never by TAIGUI.
/// </summary>
public sealed record TaiState(string? Channel, string? Role, string? Tid);

/// <summary>Outcome of one attempt to read the state file.</summary>
public enum TaiStateStatus
{
    /// <summary>The file was read and holds a JSON object.</summary>
    Ok = 0,

    /// <summary>The file does not exist.</summary>
    Missing,

    /// <summary>The file exists but is empty, truncated (being rewritten), locked or not a JSON object.</summary>
    Unreadable,
}

/// <summary>Result of reading the state file; <see cref="State"/> is set only when <see cref="Status"/> is <see cref="TaiStateStatus.Ok"/>.</summary>
public sealed record TaiStateReadResult(TaiStateStatus Status, TaiState? State)
{
    public static TaiStateReadResult Missing { get; } = new(TaiStateStatus.Missing, null);

    public static TaiStateReadResult Unreadable { get; } = new(TaiStateStatus.Unreadable, null);
}

/// <summary>Reads <c>tai-state.json</c> without ever failing: a missing or half-written file is a result, not an error.</summary>
public static class TaiStateReader
{
    /// <summary>One attempt, with a shared read so a concurrent rewrite by <c>tai-state.py</c> is not blocked.</summary>
    public static TaiStateReadResult Read(string path)
    {
        ArgumentException.ThrowIfNullOrWhiteSpace(path);

        string text;
        try
        {
            using var stream = new FileStream(path, FileMode.Open, FileAccess.Read, FileShare.ReadWrite | FileShare.Delete);
            using var reader = new StreamReader(stream, Encoding.UTF8, detectEncodingFromByteOrderMarks: true);
            text = reader.ReadToEnd();
        }
        catch (Exception ex) when (ex is FileNotFoundException or DirectoryNotFoundException)
        {
            return TaiStateReadResult.Missing;
        }
        catch (Exception ex) when (ex is IOException or UnauthorizedAccessException)
        {
            return TaiStateReadResult.Unreadable;
        }

        return Parse(text);
    }

    /// <summary>Parses the content of the file; anything that is not a complete JSON object is <see cref="TaiStateStatus.Unreadable"/>.</summary>
    public static TaiStateReadResult Parse(string? json)
    {
        if (string.IsNullOrWhiteSpace(json))
        {
            return TaiStateReadResult.Unreadable;
        }

        try
        {
            using JsonDocument document = JsonDocument.Parse(json);
            JsonElement root = document.RootElement;
            if (root.ValueKind != JsonValueKind.Object)
            {
                return TaiStateReadResult.Unreadable;
            }

            var state = new TaiState(Field(root, "channel"), Field(root, "role"), Field(root, "tid"));
            return new TaiStateReadResult(TaiStateStatus.Ok, state);
        }
        catch (JsonException)
        {
            return TaiStateReadResult.Unreadable;
        }
    }

    private static string? Field(JsonElement root, string name)
    {
        if (!root.TryGetProperty(name, out JsonElement value))
        {
            return null;
        }

        return value.ValueKind switch
        {
            JsonValueKind.String => value.GetString(),
            JsonValueKind.Number => value.GetRawText(),
            _ => null,
        };
    }
}
