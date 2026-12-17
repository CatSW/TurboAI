// © 2026 Stefano Vesco (IK0VCK) - CatSW. All rights reserved.
#nullable enable
using System;
using System.Text.RegularExpressions;

namespace TAIGUI.Core;

/// <summary>Kind of artifact recognised by name in the Downloads folder.</summary>
public enum ArtifactKind
{
    Unknown = 0,
    ContextRequest,
    FromLlmZip,
    FromLlmScript,
    FromCScript,
}

/// <summary>
/// Classifies file names the way the Python tooling does: a name is an artifact only if the watcher
/// (from-llm-watcher.py) would launch on it and process-from-llm.py can sanitize it.
/// </summary>
public static class ArtifactClassifier
{
    private const RegexOptions Options = RegexOptions.IgnoreCase | RegexOptions.CultureInvariant;

    // process-from-llm.py: RE_CONTEXT, RE_FROMLLM, RE_FROMC (searched, not anchored).
    private static readonly Regex ContextRegex = new(@"context-request[-_ ]+([^""'<>|?*]+\.md)", Options);
    private static readonly Regex FromLlmRegex = new(@"FromLlm[-_ ]+([^""'<>|?*]+\.(?:py|ps1|zip))", Options);
    private static readonly Regex FromCRegex = new(@"FromC[-_ ]+([^""'<>|?*]+\.py)", Options);

    // from-llm-watcher.py: _CONTEXT_REQUEST_RE.
    private static readonly Regex ContextGateRegex = new(@"context-request[-_ ]+", Options);

    /// <summary>Returns the artifact kind of <paramref name="fileName"/>, or <see cref="ArtifactKind.Unknown"/>.</summary>
    public static ArtifactKind Classify(string? fileName) =>
        Analyze(fileName)?.Kind ?? ArtifactKind.Unknown;

    /// <summary>
    /// Returns the canonical name process-from-llm.py renames the file to
    /// (<c>FromLlm-…</c>, <c>context-request-…</c>; FromC becomes FromLlm), or null if not an artifact.
    /// </summary>
    public static string? Normalize(string? fileName) =>
        Analyze(fileName)?.CanonicalName;

    private static (ArtifactKind Kind, string CanonicalName)? Analyze(string? fileName)
    {
        if (string.IsNullOrEmpty(fileName))
        {
            return null;
        }

        string name = LastSegment(fileName);
        if (name.Length == 0 || !WatcherAccepts(name))
        {
            return null;
        }

        // Same order as sanitize_name: FromC, FromLlm, context-request.
        Match match = FromCRegex.Match(name);
        if (match.Success)
        {
            return (ArtifactKind.FromCScript, "FromLlm-" + match.Groups[1].Value);
        }

        match = FromLlmRegex.Match(name);
        if (match.Success)
        {
            string tail = match.Groups[1].Value;
            ArtifactKind kind = tail.EndsWith(".zip", StringComparison.OrdinalIgnoreCase)
                ? ArtifactKind.FromLlmZip
                : ArtifactKind.FromLlmScript;
            return (kind, "FromLlm-" + tail);
        }

        match = ContextRegex.Match(name);
        if (match.Success)
        {
            return (ArtifactKind.ContextRequest, "context-request-" + match.Groups[1].Value);
        }

        return null;
    }

    // from-llm-watcher.py: is_fromllm() or is_context_request().
    private static bool WatcherAccepts(string name)
    {
        if (name.Contains("fromllm-", StringComparison.OrdinalIgnoreCase)
            && HasExtension(name, ".zip", ".py", ".ps1"))
        {
            return true;
        }

        if (name.Contains("fromc-", StringComparison.OrdinalIgnoreCase)
            && HasExtension(name, ".py"))
        {
            return true;
        }

        return ContextGateRegex.IsMatch(name) && HasExtension(name, ".md");
    }

    // Ends with the extension, or contains it followed by a dot (e.g. ".zip.crdownload").
    private static bool HasExtension(string name, params string[] extensions)
    {
        foreach (string extension in extensions)
        {
            if (name.EndsWith(extension, StringComparison.OrdinalIgnoreCase)
                || name.Contains(extension + ".", StringComparison.OrdinalIgnoreCase))
            {
                return true;
            }
        }

        return false;
    }

    private static string LastSegment(string path)
    {
        int index = Math.Max(path.LastIndexOf('\\'), path.LastIndexOf('/'));
        return index < 0 ? path : path[(index + 1)..];
    }
}
