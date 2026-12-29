using System.Reflection;
using System.Text;
using ContextBundler.Constants;
using ContextBundler.Models;

namespace ContextBundler.Services;

internal static class BundleHeaderBuilder
{
    public static string Build(string rootPath, string sourceListName, List<string> bomFiles, BundleWarnings warnings)
    {
        string ver = Assembly.GetExecutingAssembly().GetName().Version?.ToString() ?? "N/A";
        var header = new StringBuilder();
        header.AppendLine("# CONTEXT BUNDLE");
        header.AppendLine($"# BundleFormatVersion: {BundleFormatConstants.BundleFormatVersion}");
        header.AppendLine($"# ContextBundler V{ver} by IK0VCK @ CatSW");
        header.AppendLine($"# TurboAiWorkingRoot: {rootPath}");
        header.AppendLine($"# Generated: {DateTime.Now:yyyy-MM-dd HH:mm:ss}");
        header.AppendLine($"# Source list: {sourceListName}");
        header.AppendLine($"# MarkdownEscaping: {BundleFormatConstants.MarkdownEscaping}");
        header.AppendLine("# ContentEncoding: UTF-8");
        header.AppendLine($"# NewlineRepresentation: {BundleFormatConstants.NewlineRepresentation}");
        header.AppendLine(bomFiles.Count == 0
            ? "# SourceBOM: nessun file sorgente aveva BOM"
            : $"# SourceBOM: BOM rilevato e rimosso in {bomFiles.Count} file: {string.Join(", ", bomFiles.Select(f => f.Replace('\\', '/')))}");
        header.AppendLine(warnings.LiteralControl.Count == 0
            ? "# LiteralControlSequences: nessuna sequenza di controllo letterale (\\r \\n \\t) rilevata in code span"
            : $"# LiteralControlSequences: rilevate in {warnings.LiteralControl.Count} file (contenuto non alterato, verifica manuale consigliata): {string.Join(", ", warnings.LiteralControl)}");
        AppendWarnings(header, warnings);
        const string logArgs = "log -1 --oneline";
        const string statusArgs = "status --short";
        var log = GitInfoProvider.RunGitAsync(rootPath, logArgs);
        var status = GitInfoProvider.RunGitAsync(rootPath, statusArgs);
        GitInfoProvider.AppendGitBlock(header, logArgs, log.GetAwaiter().GetResult());
        GitInfoProvider.AppendGitBlock(header, statusArgs, status.GetAwaiter().GetResult());
        header.AppendLine();

        return header.ToString();
    }

    /// <summary>Righe additive per chi riceve il bundle: entry escluse e avvisi
    /// sui segreti. Nessuna riga se non c'e' nulla da segnalare.</summary>
    private static void AppendWarnings(StringBuilder header, BundleWarnings warnings)
    {
        if (warnings.ExcludedCount > 0)
        {
            header.AppendLine($"# ExcludedEntries: {warnings.ExcludedCount}");
            foreach (var e in warnings.OutsideRoot)
                header.AppendLine($"#   {e} | {(warnings.Rooted.Contains(e) ? "assoluto" : "fuori root")}");
            foreach (var e in warnings.Missing)
                header.AppendLine($"#   {e} | mancante");
            foreach (var e in warnings.SkippedBinary)
                header.AppendLine($"#   {e} | binario");
        }

        if (warnings.Secret.Count > 0)
        {
            header.AppendLine($"# SecretWarnings: {warnings.Secret.Count}");
            foreach (var s in warnings.Secret)
                header.AppendLine($"#   {s.Path} | {s.Type} | riga {s.Line}");
        }
    }
}
