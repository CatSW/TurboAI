// © 2026 Stefano Vesco (IK0VCK) - CatSW. All rights reserved.
#nullable enable
using System;
using System.Collections.Generic;
using System.IO;
using System.IO.Compression;

namespace TAIGUI.Core;

/// <summary>File-name and ZIP helpers of the download gate.</summary>
public static class ArtifactFiles
{
    /// <summary>
    /// Returns <c>directory\fileName</c>, or, when it exists, the first free <c>name-N.ext</c> (N from 1).
    /// <paramref name="exists"/> defaults to a file-system check and is replaceable for tests.
    /// </summary>
    public static string GetUniquePath(string directory, string fileName, Func<string, bool>? exists = null)
    {
        ArgumentException.ThrowIfNullOrEmpty(directory);
        ArgumentException.ThrowIfNullOrEmpty(fileName);

        exists ??= path => File.Exists(path) || Directory.Exists(path);

        string candidate = Path.Combine(directory, fileName);
        if (!exists(candidate))
        {
            return candidate;
        }

        string stem = Path.GetFileNameWithoutExtension(fileName);
        string extension = Path.GetExtension(fileName);
        for (int n = 1; ; n++)
        {
            candidate = Path.Combine(directory, $"{stem}-{n}{extension}");
            if (!exists(candidate))
            {
                return candidate;
            }
        }
    }

    /// <summary>Entry names of a ZIP, read with <see cref="ZipFile.OpenRead(string)"/>; nothing is extracted. Empty on an unreadable archive.</summary>
    public static IReadOnlyList<string> ReadZipEntryNames(string zipPath)
    {
        try
        {
            using ZipArchive archive = ZipFile.OpenRead(zipPath);
            var names = new List<string>(archive.Entries.Count);
            foreach (ZipArchiveEntry entry in archive.Entries)
            {
                names.Add(entry.FullName);
            }

            return names;
        }
        catch (Exception ex) when (ex is InvalidDataException or IOException or UnauthorizedAccessException)
        {
            return Array.Empty<string>();
        }
    }
}
