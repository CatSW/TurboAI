// © 2026 Stefano Vesco (IK0VCK) - CatSW. All rights reserved.
#nullable enable
using System;
using System.IO;
using System.Text.RegularExpressions;

namespace TAIGUI.Core;

/// <summary>Tipo di artefatto riconosciuto nella cartella Downloads.</summary>
public enum ArtifactKind
{
    Unknown = 0,
    ContextRequest,
    FromLlmZip,
    FromLlmScript,
    FromCScript,
}

/// <summary>
/// Classificatore dei nomi di file, allineato alla pipeline Python: filtro di lancio di
/// <c>from-llm-watcher.py</c> (rilevamento) seguito da <c>sanitize_name()</c> di
/// <c>process-from-llm.py</c> (normalizzazione, con precedenza FromC, FromLlm, context-request).
/// Un nome è riconosciuto solo se supera entrambi, cioè se la pipeline lo elaborerebbe davvero.
/// </summary>
public static class ArtifactClassifier
{
    private const RegexOptions Options = RegexOptions.IgnoreCase | RegexOptions.CultureInvariant;

    // from-llm-watcher.py: _CONTEXT_REQUEST_RE (applicata al nome in minuscolo).
    private static readonly Regex WatcherContextRequest = new(@"context-request[-_ ]+", Options);

    // process-from-llm.py: RE_CONTEXT, RE_FROMLLM, RE_FROMC (ricerca non ancorata).
    private static readonly Regex NameContextRequest = new(@"context-request[-_ ]+([^""'<>|?*]+\.md)", Options);

    private static readonly Regex NameFromLlm = new(@"FromLlm[-_ ]+([^""'<>|?*]+\.(?:py|ps1|zip))", Options);

    private static readonly Regex NameFromC = new(@"FromC[-_ ]+([^""'<>|?*]+\.py)", Options);

    /// <summary>Classifica un nome di file (se è un percorso, usa solo l'ultimo segmento).</summary>
    public static ArtifactKind Classify(string fileName)
    {
        return Analyze(fileName, out _);
    }

    /// <summary>
    /// Nome canonico (<c>FromLlm-…</c> o <c>context-request-…</c>) che l'orchestratore darebbe al file,
    /// oppure <c>null</c> se il nome non è riconosciuto.
    /// </summary>
    public static string? Normalize(string fileName)
    {
        return Analyze(fileName, out string? canonical) == ArtifactKind.Unknown ? null : canonical;
    }

    private static ArtifactKind Analyze(string fileName, out string? canonical)
    {
        ArgumentNullException.ThrowIfNull(fileName);
        canonical = null;

        string name = Path.GetFileName(fileName);
        if (name.Length == 0 || !PassesWatcherFilter(name))
        {
            return ArtifactKind.Unknown;
        }

        Match m = NameFromC.Match(name);
        if (m.Success)
        {
            canonical = "FromLlm-" + m.Groups[1].Value;
            return ArtifactKind.FromCScript;
        }

        m = NameFromLlm.Match(name);
        if (m.Success)
        {
            canonical = "FromLlm-" + m.Groups[1].Value;
            return canonical.EndsWith(".zip", StringComparison.OrdinalIgnoreCase)
                ? ArtifactKind.FromLlmZip
                : ArtifactKind.FromLlmScript;
        }

        m = NameContextRequest.Match(name);
        if (m.Success)
        {
            canonical = "context-request-" + m.Groups[1].Value;
            return ArtifactKind.ContextRequest;
        }

        return ArtifactKind.Unknown;
    }

    // from-llm-watcher.py: get_target_cmd() = is_fromllm() or is_context_request().
    private static bool PassesWatcherFilter(string name)
    {
        string lower = name.ToLowerInvariant();

        if (WatcherContextRequest.IsMatch(lower) && HasExtension(lower, ".md"))
        {
            return true;
        }

        if (lower.Contains("fromllm-", StringComparison.Ordinal)
            && (HasExtension(lower, ".zip") || HasExtension(lower, ".py") || HasExtension(lower, ".ps1")))
        {
            return true;
        }

        return lower.Contains("fromc-", StringComparison.Ordinal) && HasExtension(lower, ".py");
    }

    // Watcher: lower.endswith(ext) or f"{ext}." in lower.
    private static bool HasExtension(string lower, string ext)
    {
        return lower.EndsWith(ext, StringComparison.Ordinal)
            || lower.Contains(ext + ".", StringComparison.Ordinal);
    }
}
