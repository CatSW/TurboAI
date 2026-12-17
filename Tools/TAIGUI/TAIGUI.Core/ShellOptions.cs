// © 2026 Stefano Vesco (IK0VCK) - CatSW. All rights reserved.
#nullable enable
using System;
using System.Collections.Generic;
using System.Diagnostics.CodeAnalysis;
using System.IO;
using System.Security;
using Microsoft.Win32;

namespace TAIGUI.Core;

/// <summary>
/// Command-line options of the TAIGUI shell and the paths derived from them.
/// </summary>
public sealed class ShellOptions
{
    private const string RootOption = "--root";
    private const string DownloadsOption = "--downloads";
    private const string SelfTestOption = "--selftest";

    private const string TurboAiDirName = ".turbo-ai";
    private const string AiContextDirName = ".ai-context";
    private const string AppFolderName = "TAIGUI";
    private const string ProvidersDirName = "providers";

    // Same key and value that process-from-llm.py reads to find Downloads.
    private const string ShellFoldersKeyPath = @"Software\Microsoft\Windows\CurrentVersion\Explorer\Shell Folders";
    private const string DownloadsKnownFolderValueName = "{374DE290-123F-4565-9164-39C4925E467B}";

    private ShellOptions(string root, string downloadsDir, string? selfTest, string localAppData)
    {
        Root = root;
        DownloadsDir = downloadsDir;
        SelfTest = selfTest;

        TurboAiDir = Path.Combine(root, TurboAiDirName);
        AuxSkillsDir = Path.Combine(TurboAiDir, "aux-skills");
        HistoryDir = Path.Combine(TurboAiDir, "history");
        StatePath = Path.Combine(root, AiContextDirName, "tai-state.json");

        PendingDir = Path.Combine(localAppData, AppFolderName, "pending");
        UserDataDir = Path.Combine(localAppData, AppFolderName, "WebView2");
        BundledProvidersDir = Path.Combine(AppContext.BaseDirectory, ProvidersDirName);
        UserProvidersDir = Path.Combine(localAppData, AppFolderName, ProvidersDirName);
    }

    /// <summary>TurboAiWorkingRoot (absolute, without trailing separator).</summary>
    public string Root { get; }

    /// <summary>Folder watched for artifacts: <c>--downloads</c> or the resolved default.</summary>
    public string DownloadsDir { get; }

    /// <summary>Value of <c>--selftest</c>, or null when absent.</summary>
    public string? SelfTest { get; }

    public string TurboAiDir { get; }

    public string AuxSkillsDir { get; }

    public string HistoryDir { get; }

    public string StatePath { get; }

    /// <summary>%LOCALAPPDATA%\TAIGUI\pending</summary>
    public string PendingDir { get; }

    /// <summary>%LOCALAPPDATA%\TAIGUI\WebView2</summary>
    public string UserDataDir { get; }

    /// <summary>Provider profiles shipped next to the executable: <c>&lt;app folder&gt;\providers</c></summary>
    public string BundledProvidersDir { get; }

    /// <summary>User provider profiles (override the bundled ones by file name): %LOCALAPPDATA%\TAIGUI\providers</summary>
    public string UserProvidersDir { get; }

    /// <summary>Largest artifact accepted (25 MiB).</summary>
    public long MaxArtifactBytes { get; } = 25L * 1024 * 1024;

    /// <summary>
    /// Parses <c>--root &lt;path&gt;</c> (required), <c>--downloads &lt;path&gt;</c> (tests and selftest only)
    /// and <c>--selftest &lt;name&gt;</c>. Option names are case-insensitive, values are space-separated.
    /// </summary>
    public static bool TryParse(
        IReadOnlyList<string> args,
        [NotNullWhen(true)] out ShellOptions? options,
        [NotNullWhen(false)] out string? error)
    {
        ArgumentNullException.ThrowIfNull(args);

        var (parsed, failure) = ParseCore(args);
        if (parsed is null)
        {
            options = null;
            error = failure ?? "Invalid arguments.";
            return false;
        }

        options = parsed;
        error = null;
        return true;
    }

    /// <summary>Like <see cref="TryParse"/> but throws <see cref="ArgumentException"/> on invalid input.</summary>
    public static ShellOptions Parse(IReadOnlyList<string> args)
    {
        if (!TryParse(args, out ShellOptions? options, out string? error))
        {
            throw new ArgumentException(error, nameof(args));
        }

        return options;
    }

    /// <summary>
    /// Downloads folder as process-from-llm.py resolves it: the Shell Folders registry value
    /// (environment variables expanded) when that folder exists, else <c>&lt;user profile&gt;\Downloads</c>.
    /// </summary>
    public static string ResolveDownloadsFolder()
    {
        string profile = Environment.GetFolderPath(Environment.SpecialFolder.UserProfile);
        return ResolveDownloadsFolder(ReadDownloadsFromRegistry(), profile);
    }

    /// <summary>Pure part of <see cref="ResolveDownloadsFolder()"/>, separated for tests.</summary>
    public static string ResolveDownloadsFolder(string? shellFoldersValue, string userProfile)
    {
        if (!string.IsNullOrWhiteSpace(shellFoldersValue))
        {
            string expanded = shellFoldersValue.Contains('%')
                ? Environment.ExpandEnvironmentVariables(shellFoldersValue)
                : shellFoldersValue;

            if (Directory.Exists(expanded))
            {
                return expanded;
            }
        }

        return Path.Combine(userProfile, "Downloads");
    }

    private static (ShellOptions? Options, string? Error) ParseCore(IReadOnlyList<string> args)
    {
        string? rootArg = null;
        string? downloadsArg = null;
        string? selfTest = null;

        for (int i = 0; i < args.Count; i++)
        {
            string arg = args[i];
            string? failure;

            if (IsOption(arg, RootOption))
            {
                failure = ReadValue(args, ref i, RootOption, rootArg, out rootArg);
            }
            else if (IsOption(arg, DownloadsOption))
            {
                failure = ReadValue(args, ref i, DownloadsOption, downloadsArg, out downloadsArg);
            }
            else if (IsOption(arg, SelfTestOption))
            {
                failure = ReadValue(args, ref i, SelfTestOption, selfTest, out selfTest);
            }
            else
            {
                failure = $"Unknown argument '{arg}'.";
            }

            if (failure is not null)
            {
                return (null, failure);
            }
        }

        if (rootArg is null)
        {
            return (null, "Missing required option --root <path>.");
        }

        if (!TryNormalize(rootArg, out string root, out string? rootError))
        {
            return (null, $"Invalid --root path '{rootArg}': {rootError}");
        }

        if (!Directory.Exists(root))
        {
            return (null, $"--root directory not found: {root}");
        }

        if (!Directory.Exists(Path.Combine(root, TurboAiDirName)))
        {
            return (null, $"--root is not a TurboAI working root: {TurboAiDirName} not found in {root}");
        }

        if (!Directory.Exists(Path.Combine(root, AiContextDirName)))
        {
            return (null, $"--root is not a TurboAI working root: {AiContextDirName} not found in {root}");
        }

        string downloads;
        if (downloadsArg is null)
        {
            downloads = ResolveDownloadsFolder();
        }
        else if (!TryNormalize(downloadsArg, out downloads, out string? downloadsError))
        {
            return (null, $"Invalid --downloads path '{downloadsArg}': {downloadsError}");
        }

        string localAppData = GetLocalAppData();
        if (string.IsNullOrWhiteSpace(localAppData))
        {
            return (null, "Cannot determine the %LOCALAPPDATA% folder.");
        }

        return (new ShellOptions(root, downloads, selfTest, localAppData), null);
    }

    private static bool IsOption(string arg, string name) =>
        string.Equals(arg, name, StringComparison.OrdinalIgnoreCase);

    private static string? ReadValue(
        IReadOnlyList<string> args,
        ref int index,
        string option,
        string? current,
        out string? value)
    {
        value = null;

        if (current is not null)
        {
            return $"Option {option} specified more than once.";
        }

        if (index + 1 >= args.Count)
        {
            return $"Option {option} requires a value.";
        }

        string candidate = args[index + 1];
        if (string.IsNullOrWhiteSpace(candidate) || candidate.StartsWith("--", StringComparison.Ordinal))
        {
            return $"Option {option} requires a value.";
        }

        index++;
        value = candidate;
        return null;
    }

    private static bool TryNormalize(string path, out string normalized, out string? error)
    {
        try
        {
            normalized = Path.TrimEndingDirectorySeparator(Path.GetFullPath(path));
            error = null;
            return true;
        }
        catch (Exception ex) when (ex is ArgumentException or NotSupportedException or PathTooLongException or SecurityException)
        {
            normalized = string.Empty;
            error = ex.Message;
            return false;
        }
    }

    private static string GetLocalAppData()
    {
        string? fromEnvironment = Environment.GetEnvironmentVariable("LOCALAPPDATA");
        return string.IsNullOrWhiteSpace(fromEnvironment)
            ? Environment.GetFolderPath(Environment.SpecialFolder.LocalApplicationData)
            : fromEnvironment;
    }

    private static string? ReadDownloadsFromRegistry()
    {
        if (!OperatingSystem.IsWindows())
        {
            return null;
        }

        try
        {
            using RegistryKey? key = Registry.CurrentUser.OpenSubKey(ShellFoldersKeyPath);
            return key?.GetValue(DownloadsKnownFolderValueName) as string;
        }
        catch (Exception ex) when (ex is IOException or UnauthorizedAccessException or SecurityException)
        {
            return null;
        }
    }
}
