// © 2026 Stefano Vesco (IK0VCK) - CatSW. All rights reserved.
#nullable enable
using System;
using System.Collections.Generic;
using System.Diagnostics.CodeAnalysis;
using System.IO;
using Microsoft.Win32;

namespace TAIGUI.Core;

/// <summary>
/// Dipendenze di ambiente di <see cref="ShellOptions"/> (cartella dati locale e Downloads di default),
/// iniettabili per i test.
/// </summary>
public sealed class ShellEnvironment
{
    public ShellEnvironment(string localAppDataDir, Func<string> resolveDefaultDownloadsDir)
    {
        ArgumentException.ThrowIfNullOrWhiteSpace(localAppDataDir);
        ArgumentNullException.ThrowIfNull(resolveDefaultDownloadsDir);
        LocalAppDataDir = localAppDataDir;
        ResolveDefaultDownloadsDir = resolveDefaultDownloadsDir;
    }

    /// <summary>Equivalente di <c>%LOCALAPPDATA%</c>.</summary>
    public string LocalAppDataDir { get; }

    /// <summary>Risoluzione della cartella Downloads quando manca <c>--downloads</c>.</summary>
    public Func<string> ResolveDefaultDownloadsDir { get; }

    /// <summary>Ambiente reale: <c>%LOCALAPPDATA%</c> e <see cref="ShellOptions.ResolveDefaultDownloadsDir"/>.</summary>
    public static ShellEnvironment FromSystem()
    {
        string? local = Environment.GetEnvironmentVariable("LOCALAPPDATA");
        if (string.IsNullOrWhiteSpace(local))
        {
            local = Environment.GetFolderPath(Environment.SpecialFolder.LocalApplicationData);
        }

        return new ShellEnvironment(local, () => ShellOptions.ResolveDefaultDownloadsDir());
    }
}

/// <summary>
/// Opzioni di avvio della shell TAIGUI: <c>--root &lt;path&gt;</c> (obbligatorio),
/// <c>--downloads &lt;path&gt;</c> (solo test e selftest), <c>--selftest &lt;nome&gt;</c>.
/// </summary>
public sealed class ShellOptions
{
    /// <summary>Limite di dimensione di un artefatto: 25 MiB.</summary>
    public const long MaxArtifactBytesValue = 25L * 1024 * 1024;

    private const string RootOption = "--root";
    private const string DownloadsOption = "--downloads";
    private const string SelfTestOption = "--selftest";

    // GUID di FOLDERID_Downloads, come in process-from-llm.py (get_downloads_path).
    private const string DownloadsShellFolderValueName = "{374DE290-123F-4565-9164-39C4925E467B}";
    private const string ShellFoldersKeyPath = @"Software\Microsoft\Windows\CurrentVersion\Explorer\Shell Folders";

    private ShellOptions(string root, string downloadsDir, string? selfTestName, string localAppDataDir)
    {
        Root = root;
        TurboAiDir = Path.Combine(root, ".turbo-ai");
        AuxSkillsDir = Path.Combine(TurboAiDir, "aux-skills");
        HistoryDir = Path.Combine(TurboAiDir, "history");
        StatePath = Path.Combine(root, ".ai-context", "tai-state.json");
        DownloadsDir = downloadsDir;
        SelfTestName = selfTestName;
        string appDir = Path.Combine(localAppDataDir, "TAIGUI");
        PendingDir = Path.Combine(appDir, "pending");
        UserDataDir = Path.Combine(appDir, "WebView2");
    }

    /// <summary>TurboAiWorkingRoot (contiene <c>.turbo-ai</c> e <c>.ai-context</c>).</summary>
    public string Root { get; }

    public string TurboAiDir { get; }

    public string AuxSkillsDir { get; }

    public string HistoryDir { get; }

    public string StatePath { get; }

    /// <summary>Cartella Downloads osservata: <c>--downloads</c> oppure la risoluzione di default.</summary>
    public string DownloadsDir { get; }

    /// <summary>Nome dell'autotest richiesto con <c>--selftest</c>, oppure <c>null</c>.</summary>
    public string? SelfTestName { get; }

    public string PendingDir { get; }

    public string UserDataDir { get; }

    public long MaxArtifactBytes => MaxArtifactBytesValue;

    /// <summary>Analizza gli argomenti con l'ambiente di sistema.</summary>
    public static bool TryParse(
        IReadOnlyList<string> args,
        [NotNullWhen(true)] out ShellOptions? options,
        [NotNullWhen(false)] out string? error)
    {
        return TryParse(args, ShellEnvironment.FromSystem(), out options, out error);
    }

    /// <summary>Analizza gli argomenti con un ambiente esplicito (test).</summary>
    public static bool TryParse(
        IReadOnlyList<string> args,
        ShellEnvironment environment,
        [NotNullWhen(true)] out ShellOptions? options,
        [NotNullWhen(false)] out string? error)
    {
        ArgumentNullException.ThrowIfNull(args);
        ArgumentNullException.ThrowIfNull(environment);
        options = null;

        string? rootArg = null;
        string? downloadsArg = null;
        string? selfTestArg = null;

        int i = 0;
        while (i < args.Count)
        {
            string name = args[i];
            if (name != RootOption && name != DownloadsOption && name != SelfTestOption)
            {
                error = $"Argomento non riconosciuto: '{name}'.";
                return false;
            }

            if (i + 1 >= args.Count || args[i + 1].StartsWith("--", StringComparison.Ordinal))
            {
                error = $"Manca il valore di {name}.";
                return false;
            }

            string value = args[i + 1];
            if (string.IsNullOrWhiteSpace(value))
            {
                error = $"Il valore di {name} è vuoto.";
                return false;
            }

            ref string? slot = ref rootArg;
            if (name == DownloadsOption)
            {
                slot = ref downloadsArg;
            }
            else if (name == SelfTestOption)
            {
                slot = ref selfTestArg;
            }

            if (slot is not null)
            {
                error = $"{name} è stato indicato più di una volta.";
                return false;
            }

            slot = value;
            i += 2;
        }

        if (rootArg is null)
        {
            error = $"{RootOption} è obbligatorio.";
            return false;
        }

        string root = Path.TrimEndingDirectorySeparator(Path.GetFullPath(rootArg));
        if (!Directory.Exists(root))
        {
            error = $"{RootOption}: la cartella '{root}' non esiste.";
            return false;
        }

        foreach (string required in new[] { ".turbo-ai", ".ai-context" })
        {
            if (!Directory.Exists(Path.Combine(root, required)))
            {
                error = $"{RootOption}: in '{root}' manca la cartella {required}.";
                return false;
            }
        }

        string downloads;
        if (downloadsArg is not null)
        {
            downloads = Path.TrimEndingDirectorySeparator(Path.GetFullPath(downloadsArg));
            if (!Directory.Exists(downloads))
            {
                error = $"{DownloadsOption}: la cartella '{downloads}' non esiste.";
                return false;
            }
        }
        else
        {
            downloads = environment.ResolveDefaultDownloadsDir();
        }

        options = new ShellOptions(root, downloads, selfTestArg, environment.LocalAppDataDir);
        error = null;
        return true;
    }

    /// <summary>
    /// Replica <c>get_downloads_path()</c> di process-from-llm.py: valore del GUID Downloads in
    /// <c>HKCU\...\Explorer\Shell Folders</c> (variabili d'ambiente espanse se contiene '%'), usato solo se
    /// la cartella esiste; altrimenti <c>&lt;profilo utente&gt;\Downloads</c>.
    /// </summary>
    /// <param name="readShellFoldersValue">Lettore del valore di registro (iniettabile nei test).</param>
    /// <param name="userProfileDir">Profilo utente di fallback (default: <c>UserProfile</c>).</param>
    /// <param name="directoryExists">Verifica di esistenza cartella (default: <see cref="Directory.Exists(string)"/>).</param>
    public static string ResolveDefaultDownloadsDir(
        Func<string?>? readShellFoldersValue = null,
        string? userProfileDir = null,
        Func<string, bool>? directoryExists = null)
    {
        readShellFoldersValue ??= ReadShellFoldersDownloadsValue;
        directoryExists ??= Directory.Exists;

        string? raw = null;
        try
        {
            raw = readShellFoldersValue();
        }
        catch (Exception ex) when (ex is IOException or UnauthorizedAccessException or System.Security.SecurityException)
        {
            // come il watcher Python: errore di registro -> fallback
        }

        if (!string.IsNullOrEmpty(raw))
        {
            string expanded = raw.Contains('%') ? Environment.ExpandEnvironmentVariables(raw) : raw;
            if (directoryExists(expanded))
            {
                return expanded;
            }
        }

        string profile = userProfileDir ?? Environment.GetFolderPath(Environment.SpecialFolder.UserProfile);
        return Path.Combine(profile, "Downloads");
    }

    private static string? ReadShellFoldersDownloadsValue()
    {
        if (!OperatingSystem.IsWindows())
        {
            return null;
        }

        using RegistryKey? key = Registry.CurrentUser.OpenSubKey(ShellFoldersKeyPath);
        return key?.GetValue(DownloadsShellFolderValueName, null, RegistryValueOptions.DoNotExpandEnvironmentNames) as string;
    }
}
