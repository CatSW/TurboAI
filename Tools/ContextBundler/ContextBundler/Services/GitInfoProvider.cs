using System.Diagnostics;
using System.Text;

namespace ContextBundler.Services;

internal static class GitInfoProvider
{
    public static void AppendGitBlock(StringBuilder sb, string gitArgs, string? output)
    {
        if (output is null) return; // non e' un repo git o comando fallito: nessun blocco, nessun errore

        sb.AppendLine($"# git {gitArgs}");
        if (output.Length == 0)
            sb.AppendLine("# (nessun output)");
        else
            foreach (var line in output.Split('\n'))
                sb.AppendLine($"# {line.TrimEnd('\r')}");
    }

    /// <summary>Il processo git parte prima del primo await: piu' chiamate
    /// consecutive vengono eseguite in parallelo.</summary>
    public static async Task<string?> RunGitAsync(string rootPath, string gitArgs)
    {
        try
        {
            var psi = new ProcessStartInfo("git", gitArgs)
            {
                WorkingDirectory = rootPath,
                RedirectStandardOutput = true,
                RedirectStandardError = true,
                UseShellExecute = false,
            };
            using var p = Process.Start(psi)!;
            // stderr va drenato insieme a stdout: un buffer pieno bloccherebbe git.
            var stderr = p.StandardError.ReadToEndAsync();
            var output = (await p.StandardOutput.ReadToEndAsync()).TrimEnd();
            await stderr;
            await p.WaitForExitAsync();
            return p.ExitCode == 0 ? output : null;
        }
        catch
        {
            return null;
        }
    }
}
