// © 2026 Stefano Vesco (IK0VCK) - CatSW. All rights reserved.
using System.Windows;
using TAIGUI.Core;

namespace TAIGUI;

public partial class App : Application
{
    private const int ExitMissingRoot = 2;
    private const int ExitBadArguments = 2;

    protected override void OnStartup(StartupEventArgs e)
    {
        base.OnStartup(e);

        var options = StartupOptions.Parse(e.Args);

        // Named selftests (--selftest <name>) use the ShellOptions contract; errors go to stderr, never to a dialog.
        // A normal start with an unusable --root also reports to the user, except in --selftest-start.
        if (options.ShellError is not null)
        {
            Console.Error.WriteLine(options.ShellError);
            if (options.ShowErrorDialog && !options.SelfTestStart)
            {
                MessageBox.Show(options.ShellError, AppInfo.Name, MessageBoxButton.OK, MessageBoxImage.Error);
            }

            Shutdown(ExitBadArguments);
            return;
        }

        if (options.Shell?.SelfTest is { } selfTestName
            && !string.Equals(selfTestName, UploadSelfTest.Name, StringComparison.OrdinalIgnoreCase)
            && !string.Equals(selfTestName, DownloadSelfTest.Name, StringComparison.OrdinalIgnoreCase))
        {
            Console.Error.WriteLine($"Selftest sconosciuto: {selfTestName}");
            Shutdown(ExitBadArguments);
            return;
        }

        if (options.Root is null)
        {
            const string message = "Argomento obbligatorio mancante: --root <path>";
            if (options.SelfTestStart)
            {
                // In selftest niente dialog modale: il processo deve poter terminare senza intervento.
                Console.Error.WriteLine(message);
            }
            else
            {
                MessageBox.Show(message, AppInfo.Name, MessageBoxButton.OK, MessageBoxImage.Error);
            }

            Shutdown(ExitMissingRoot);
            return;
        }

        new MainWindow(options).Show();
    }
}

internal sealed record StartupOptions(
    string? Root,
    bool SelfTestStart,
    ShellOptions? Shell = null,
    string? ShellError = null,
    bool ShowErrorDialog = false)
{
    private const string SelfTestStartOption = "--selftest-start";

    public static StartupOptions Parse(string[] args)
    {
        string? root = null;
        var selfTestStart = false;
        var namedSelfTest = false;

        for (var i = 0; i < args.Length; i++)
        {
            switch (args[i])
            {
                case "--root" when i + 1 < args.Length:
                    root = args[++i];
                    break;
                case SelfTestStartOption:
                    selfTestStart = true;
                    break;
                case var arg when string.Equals(arg, "--selftest", StringComparison.OrdinalIgnoreCase):
                    namedSelfTest = true;
                    break;
            }
        }

        string? normalizedRoot = string.IsNullOrWhiteSpace(root) ? null : root;

        if (namedSelfTest)
        {
            return ShellOptions.TryParse(args, out ShellOptions? shell, out string? error)
                ? new StartupOptions(shell.Root, selfTestStart, shell)
                : new StartupOptions(normalizedRoot, selfTestStart, null, error);
        }

        if (normalizedRoot is null)
        {
            return new StartupOptions(null, selfTestStart);
        }

        // The side panel needs the folders derived by ShellOptions (profiles, TurboAI state, pending downloads).
        // --selftest-start is a flag of this executable only, unknown to ShellOptions.
        string[] shellArgs = args
            .Where(arg => !string.Equals(arg, SelfTestStartOption, StringComparison.Ordinal))
            .ToArray();

        return ShellOptions.TryParse(shellArgs, out ShellOptions? panelShell, out string? panelError)
            ? new StartupOptions(panelShell.Root, selfTestStart, panelShell)
            : new StartupOptions(normalizedRoot, selfTestStart, null, panelError, ShowErrorDialog: true);
    }
}
