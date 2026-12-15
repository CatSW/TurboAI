// © 2026 Stefano Vesco (IK0VCK) - CatSW. All rights reserved.
using System.Windows;
using TAIGUI.Core;

namespace TAIGUI;

public partial class App : Application
{
    private const int ExitMissingRoot = 2;

    protected override void OnStartup(StartupEventArgs e)
    {
        base.OnStartup(e);

        var options = StartupOptions.Parse(e.Args);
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

internal sealed record StartupOptions(string? Root, bool SelfTestStart)
{
    public static StartupOptions Parse(string[] args)
    {
        string? root = null;
        var selfTestStart = false;

        for (var i = 0; i < args.Length; i++)
        {
            switch (args[i])
            {
                case "--root" when i + 1 < args.Length:
                    root = args[++i];
                    break;
                case "--selftest-start":
                    selfTestStart = true;
                    break;
            }
        }

        return new StartupOptions(string.IsNullOrWhiteSpace(root) ? null : root, selfTestStart);
    }
}
