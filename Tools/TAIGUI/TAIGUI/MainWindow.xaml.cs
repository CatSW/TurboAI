// © 2026 Stefano Vesco (IK0VCK) - CatSW. All rights reserved.
using System.Collections.Specialized;
using System.IO;
using System.Media;
using System.Windows;
using System.Windows.Threading;
using Microsoft.Web.WebView2.Core;
using Microsoft.Web.WebView2.Wpf;
using TAIGUI.Core;

namespace TAIGUI;

public partial class MainWindow : Window
{
    private const int SelfTestTimeoutSeconds = 20;
    private const int NamedSelfTestTimeoutSeconds = 90;
    private static readonly TimeSpan WatcherProbeInterval = TimeSpan.FromSeconds(15);

    private readonly bool _selfTestStart;
    private readonly ShellOptions? _shell;
    private readonly DispatcherTimer? _selfTestTimer;

    // Side panel services. Not created for named selftests: those own their DownloadInterceptor.
    private PanelViewModel? _panel;
    private ProviderProfileLoader? _profiles;
    private TaiStateMonitor? _stateMonitor;
    private DispatcherTimer? _probeTimer;
    private CancellationTokenSource? _probeCts;
    private DownloadInterceptor? _interceptor;
    private Uri? _startUrl;
    private bool _probing;
    private bool _probeRunning;
    private ProfileTrial? _trial;
    private bool _trialRunning;

    internal MainWindow(StartupOptions options)
    {
        InitializeComponent();

        _selfTestStart = options.SelfTestStart;
        _shell = options.Shell;
        Title = $"{AppInfo.Name} - {options.Root}";

        // Impostato prima che il controllo crei il proprio HWND: l'inizializzazione implicita
        // userà questo user data folder (fuori dal repo).
        Browser.CreationProperties = new CoreWebView2CreationProperties
        {
            UserDataFolder = GetUserDataFolder(),
        };
        Browser.CoreWebView2InitializationCompleted += OnCoreWebView2InitializationCompleted;
        Loaded += OnLoaded;

        if (_shell is not null && _shell.SelfTest is null)
        {
            InitializePanel(_shell);
        }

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

    /// <summary>
    /// Registration point of the side panel: the <see cref="PanelViewModel"/> is the DataContext, and profiles,
    /// TurboAI state, watcher probe and (once WebView2 is ready) the download interceptor feed it.
    /// Later tasks that produce turn events call <c>_panel.Attach(turnStateMachine)</c> here.
    /// </summary>
    private void InitializePanel(ShellOptions shell)
    {
        _panel = new PanelViewModel(
            approve: artifact => RequireInterceptor().Approve(artifact),
            reject: artifact => RequireInterceptor().Reject(artifact),
            watcherProbe: new WmiWatcherProbe(),
            post: PostToUi);
        DataContext = _panel;

        _panel.SelectedProfileChanged += OnSelectedProfileChanged;
        _panel.AwaitingUserDecisionEntered += OnAwaitingUserDecisionEntered;
        _panel.Log.CollectionChanged += OnLogChanged;

        _profiles = ProviderProfileLoader.Create(shell);
        _panel.ApplyProfiles(_profiles.Load());
        _profiles.ProfilesChanged += (_, e) => _panel.ApplyProfiles(e.Result);
        _profiles.StartWatching();

        _stateMonitor = new TaiStateMonitor(shell.StatePath);
        _panel.ApplyState(_stateMonitor.ReadNow());
        _stateMonitor.StateChanged += (_, e) => _panel.ApplyState(e.Result);
        _stateMonitor.Start();

        _probeCts = new CancellationTokenSource();
        _probeTimer = new DispatcherTimer { Interval = WatcherProbeInterval };
        _probeTimer.Tick += OnProbeTick;
        _probeTimer.Start();
        OnProbeTick(null, EventArgs.Empty);
    }

    private DownloadInterceptor RequireInterceptor() =>
        _interceptor ?? throw new InvalidOperationException("Intercettore dei download non attivo.");

    private void PostToUi(Action action)
    {
        if (Dispatcher.CheckAccess())
        {
            action();
        }
        else
        {
            Dispatcher.BeginInvoke(action);
        }
    }

    private async void OnProbeTick(object? sender, EventArgs e)
    {
        if (_panel is null || _probeCts is null || _probing)
        {
            return;
        }

        _probing = true;
        try
        {
            await _panel.RefreshWatcherAsync(_probeCts.Token);
        }
        catch (OperationCanceledException)
        {
            // Window closing.
        }
        catch (Exception ex)
        {
            // async void: nothing must escape. WmiWatcherProbe reports its failures as WatcherProbeException,
            // which the view-model already turns into "non verificabile".
            _panel.AddLog("watcher", "sonda non riuscita: " + ex.Message);
        }
        finally
        {
            _probing = false;
        }
    }

    private void OnSelectedProfileChanged(object? sender, SelectedProfileChangedEventArgs e)
    {
        if (_interceptor is not null)
        {
            _interceptor.ActiveProfile = e.Profile;
        }

        if (e.Navigate && e.Profile is not null)
        {
            NavigateTo(e.Profile.ChatUrl);
        }
    }

    private void NavigateTo(Uri url)
    {
        if (Browser.CoreWebView2 is { } core)
        {
            core.Navigate(url.AbsoluteUri);
        }
        else
        {
            // WebView2 is still starting: go there as soon as it is ready.
            _startUrl = url;
        }
    }

    private void OnAwaitingUserDecisionEntered(object? sender, EventArgs e)
    {
        SystemSounds.Exclamation.Play();
        WindowAlert.Flash(this);
    }

    private void OnLogChanged(object? sender, NotifyCollectionChangedEventArgs e)
    {
        if (e.Action != NotifyCollectionChangedAction.Add || LogList.Items.Count == 0)
        {
            return;
        }

        Dispatcher.BeginInvoke(DispatcherPriority.Background, new Action(ScrollLogToEnd));
    }

    private void ScrollLogToEnd()
    {
        if (LogList.Items.Count > 0)
        {
            LogList.ScrollIntoView(LogList.Items[LogList.Items.Count - 1]);
        }
    }

    private void EnableCalibrationCommands()
    {
        // The commands need the side panel (log, selected profile): not available in the named selftests.
        bool available = _panel is not null;
        ProbeButton.IsEnabled = available;
        DevToolsButton.IsEnabled = available;
        TestProfileButton.IsEnabled = available;
    }

    private async void OnProbeClick(object sender, RoutedEventArgs e)
    {
        if (_panel is null || Browser.CoreWebView2 is not { } core || _probeRunning)
        {
            return;
        }

        _probeRunning = true;
        ProbeButton.IsEnabled = false;
        try
        {
            string profileName = _panel.SelectedProfile?.ProviderName ?? string.Empty;
            DomProbeResult result = await DomProbe.RunAsync(core, profileName, DateTimeOffset.Now);
            _panel.AddLog("sonda", $"{result.Summary} -> {result.FilePath}");

            try
            {
                Clipboard.SetText(result.FilePath);
                _panel.AddLog("sonda", "percorso copiato negli appunti");
            }
            catch (System.Runtime.InteropServices.ExternalException ex)
            {
                // The clipboard can be locked by another process for a moment.
                _panel.AddLog("sonda", "percorso non copiato negli appunti: " + ex.Message);
            }
        }
        catch (Exception ex)
        {
            // async void: nothing must escape.
            _panel.AddLog("sonda", "non riuscita: " + ex.Message);
        }
        finally
        {
            _probeRunning = false;
            ProbeButton.IsEnabled = true;
        }
    }

    private void OnDevToolsClick(object sender, RoutedEventArgs e)
    {
        if (Browser.CoreWebView2 is { } core)
        {
            core.OpenDevToolsWindow();
            _panel?.AddLog("devtools", "finestra DevTools aperta");
        }
    }

    private async void OnTestProfileClick(object sender, RoutedEventArgs e)
    {
        if (_panel is not { } panel || Browser.CoreWebView2 is not { } core || _trialRunning)
        {
            return;
        }

        if (panel.SelectedProfile is not { } profile)
        {
            panel.AddLog("prova", "seleziona prima un profilo");
            return;
        }

        _trialRunning = true;
        TestProfileButton.IsEnabled = false;
        try
        {
            _trial ??= new ProfileTrial(core, message => panel.AddLog("prova", message));
            await _trial.RunAsync(profile);
        }
        catch (Exception ex)
        {
            // async void: nothing must escape.
            panel.AddLog("prova", "non riuscita: " + ex.Message);
        }
        finally
        {
            _trialRunning = false;
            TestProfileButton.IsEnabled = true;
        }
    }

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

        if (_shell?.SelfTest is not null)
        {
            if (e.IsSuccess)
            {
                RunNamedSelfTestAsync(_shell);
            }
            else
            {
                Console.Out.WriteLine("FAIL: WebView2 initialization: " + e.InitializationException?.Message);
                Application.Current.Shutdown(1);
            }

            return;
        }

        if (e.IsSuccess)
        {
            EnableCalibrationCommands();
            AttachDownloadInterceptor();
            Browser.CoreWebView2.Navigate(_startUrl?.AbsoluteUri ?? "about:blank");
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

    private void AttachDownloadInterceptor()
    {
        if (_panel is null || _shell is null)
        {
            return;
        }

        PanelViewModel panel = _panel;
        _interceptor = new DownloadInterceptor(Browser.CoreWebView2, _shell)
        {
            ActiveProfile = panel.SelectedProfile,
        };
        _interceptor.ArtifactPending += (_, artifact) => panel.AddPending(artifact);
        _interceptor.ArtifactRejected += (_, rejection) =>
            panel.AddLog("download", $"{rejection.FileName} rifiutato: {rejection.Reason}");
        panel.AddLog("shell", "WebView2 pronto");
    }

    private async void RunNamedSelfTestAsync(ShellOptions shell)
    {
        int exitCode;
        try
        {
            Task<int> selfTest = string.Equals(shell.SelfTest, DownloadSelfTest.Name, StringComparison.OrdinalIgnoreCase)
                ? DownloadSelfTest.RunAsync(Browser.CoreWebView2, shell, Console.Out)
                : UploadSelfTest.RunAsync(Browser.CoreWebView2, shell, Console.Out);
            exitCode = await selfTest.WaitAsync(TimeSpan.FromSeconds(NamedSelfTestTimeoutSeconds));
        }
        catch (Exception ex)
        {
            Console.Out.WriteLine($"FAIL: {ex.GetType().Name}: {ex.Message.ReplaceLineEndings(" ")}");
            exitCode = 1;
        }

        Application.Current.Shutdown(exitCode);
    }

    private void OnSelfTestTimeout(object? sender, EventArgs e)
    {
        _selfTestTimer?.Stop();
        Application.Current.Shutdown(1);
    }

    protected override void OnClosed(EventArgs e)
    {
        _probeTimer?.Stop();
        _probeCts?.Cancel();
        _probeCts?.Dispose();
        _profiles?.Dispose();
        _stateMonitor?.Dispose();
        _interceptor?.Dispose();
        _trial?.Dispose();

        base.OnClosed(e);
    }
}
