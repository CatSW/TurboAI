using System.Text.RegularExpressions;
using ContextBundler.Constants;
using ContextBundler.Models;

namespace ContextBundler.Services;

internal static class SecretScanner
{
    /// <summary>Aggiunge a warnings.Secret un avviso per ogni pattern di possibile
    /// dato sensibile e per ogni riga in cui compare. firstLine e' il numero, nel
    /// file sorgente, della prima riga di content. Avvisi euristici, non redazione
    /// automatica: falsi negativi darebbero un falso senso di sicurezza.</summary>
    public static void Scan(string path, string content, int firstLine, BundleWarnings warnings)
    {
        foreach (var (secLabel, pattern) in BundleFormatConstants.SecretPatterns)
            foreach (Match match in pattern.Matches(content))
            {
                var line = firstLine + LineBreak.Count(content.AsSpan(0, match.Index));
                var hit = new SecretHit(path, secLabel, line);
                if (!warnings.Secret.Contains(hit))
                    warnings.Secret.Add(hit);
            }
    }

    private static readonly Regex LineBreak = new(@"\r\n|\r|\n");
}
