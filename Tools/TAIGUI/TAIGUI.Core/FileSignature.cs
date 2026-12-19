// © 2026 Stefano Vesco (IK0VCK) - CatSW. All rights reserved.
#nullable enable
using System;
using System.IO;

namespace TAIGUI.Core;

/// <summary>Outcome of <see cref="FileSignature.TryRead"/>.</summary>
public enum FileSignatureReadResult
{
    /// <summary>The signature was read.</summary>
    Ok,

    /// <summary>The file does not exist (any more).</summary>
    Missing,

    /// <summary>The file exists but cannot be inspected right now (locked, access denied): try again later.</summary>
    Busy,
}

/// <summary>Size and last write time of a file: when both stay the same, nobody is writing to it.</summary>
public readonly record struct FileSignature(long Length, DateTime LastWriteUtc)
{
    public static FileSignatureReadResult TryRead(string path, out FileSignature signature)
    {
        signature = default;
        try
        {
            var info = new FileInfo(path);
            if (!info.Exists)
            {
                return FileSignatureReadResult.Missing;
            }

            signature = new FileSignature(info.Length, info.LastWriteTimeUtc);
            return FileSignatureReadResult.Ok;
        }
        catch (Exception ex) when (ex is IOException or UnauthorizedAccessException)
        {
            return FileSignatureReadResult.Busy;
        }
    }
}
