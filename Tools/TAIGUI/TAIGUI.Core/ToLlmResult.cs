// © 2026 Stefano Vesco (IK0VCK) - CatSW. All rights reserved.
#nullable enable
using System;

namespace TAIGUI.Core;

/// <summary>Outcome reported by a ToLlm file. <see cref="Unknown"/> is the default value on purpose: only an explicit result counts as success.</summary>
public enum ToLlmResult
{
    /// <summary>No standard result line, or an unrecognized one.</summary>
    Unknown = 0,

    /// <summary>The last result line is <c>RISULTATO: OK</c>.</summary>
    Ok,

    /// <summary>The last result line is <c>RISULTATO: FAIL ...</c>.</summary>
    Failed,
}

/// <summary>
/// Reads the standard result line that <c>plan-apply.py</c> writes at the end of its ToLlm:
/// <c>RISULTATO: OK</c>, <c>RISULTATO: FAIL (&lt;message&gt;)</c>. The last such line wins; any other ToLlm is
/// <see cref="ToLlmResult.Unknown"/>.
/// </summary>
public static class ToLlmResultParser
{
    private const string Marker = "RISULTATO:";

    public static ToLlmResult Parse(string? text)
    {
        if (string.IsNullOrEmpty(text))
        {
            return ToLlmResult.Unknown;
        }

        string[] lines = text.Split('\n');
        for (int i = lines.Length - 1; i >= 0; i--)
        {
            string line = lines[i].Trim();
            if (!line.StartsWith(Marker, StringComparison.Ordinal))
            {
                continue;
            }

            string value = line.Substring(Marker.Length).Trim();
            if (value == "OK")
            {
                return ToLlmResult.Ok;
            }

            if (value == "FAIL" || value.StartsWith("FAIL ", StringComparison.Ordinal) || value.StartsWith("FAIL(", StringComparison.Ordinal))
            {
                return ToLlmResult.Failed;
            }

            return ToLlmResult.Unknown;
        }

        return ToLlmResult.Unknown;
    }
}
