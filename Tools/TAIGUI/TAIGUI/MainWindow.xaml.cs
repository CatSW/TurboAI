// © 2026 Stefano Vesco (IK0VCK) - CatSW. All rights reserved.
using System.IO;
using System.Windows;
using System.Windows.Threading;
using Microsoft.Web.WebView2.Core;
using Microsoft.Web.WebView2.Wpf;
using TAIGUI.Core;

namespace TAIGUI;

public partial class MainWindow : Window
{
    private const int SelfTestTimeoutSeconds = 20;

    private readonly bool _selfTestStart;
    private readonly DispatcherTimer? _selfTestTimer;

    internal MainWindow(StartupOptions options)
    {
        InitializeComponent();

        _selfTestStart = options.SelfTestStart;
        Title = $"{AppInfo.Name} - {options.Root}";

        // Impostato prima che il controllo crei il proprio HWND: l'inizializzazione implicita
        // userà questo user data folder (fuori dal repo).
        Browser.CreationProperties = new CoreWebView2CreationProperties
        {
            UserDataFolder = GetUserDataFolder(),
        };
        Browser.CoreWebView2InitializationCompleted += OnCoreWebView2InitializationCompleted;
        Loaded += OnLoaded;

        if (_selfTestStart)
        {
            _selfTestTimer = new DispatcherTimer { Interval = TimeSpan.FromSeconds(SelfTestTimeoutSeconds) };
            _selfTestTimer.Tick += OnSelfTestTimeout;
            _selfTestTimer.Start();
        }
    }

    private static string GetUserDataFolder() =>
        Path.Combine(
            Environment.GetFolderPath(Environment.SpecialFolder.LocalApplicationData),
            AppInfo.Name,
            "WebView2");

    private async void OnLoaded(object sender, RoutedEventArgs e)
    {
        // Senza Source impostato il controllo non si inizializza da solo: l'avvio e' esplicito.
        // CreationProperties (user data folder) viene usato dalla chiamata senza ambiente.
        try
        {
            await Browser.EnsureCoreWebView2Async();
        }
        catch (Exception)
        {
            // L'esito (anche negativo) e' gestito da CoreWebView2InitializationCompleted.
        }
    }

    private void OnCoreWebView2InitializationCompleted(object? sender, CoreWebView2InitializationCompletedEventArgs e)
    {
        _selfTestTimer?.Stop();

        if (e.IsSuccess)
        {
            Browser.CoreWebView2.Navigate("about:blank");
        }
        else if (!_selfTestStart)
        {
            MessageBox.Show(
                this,
                $"Inizializzazione di WebView2 non riuscita:{Environment.NewLine}{e.InitializationException?.Message}",
                AppInfo.Name,
                MessageBoxButton.OK,
                MessageBoxImage.Error);
        }

        if (_selfTestStart)
        {
            Application.Current.Shutdown(e.IsSuccess ? 0 : 1);
        }
    }

    private void OnSelfTestTimeout(object? sender, EventArgs e)
    {
        _selfTestTimer?.Stop();
        Application.Current.Shutdown(1);
    }
}
