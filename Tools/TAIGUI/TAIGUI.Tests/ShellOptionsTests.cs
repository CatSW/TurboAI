// © 2026 Stefano Vesco (IK0VCK) - CatSW. All rights reserved.
#nullable enable
using System;
using System.IO;
using TAIGUI.Core;
using Xunit;

namespace TAIGUI.Tests;

public class ShellOptionsTests : IDisposable
{
    private const string DefaultDownloadsMarker = "DEFAULT-DOWNLOADS";

    private readonly string _temp = Path.Combine(Path.GetTempPath(), "taigui-tests-" + Guid.NewGuid().ToString("N"));
    private int _counter;

    public ShellOptionsTests()
    {
        Directory.CreateDirectory(_temp);
    }

    public void Dispose()
    {
        try
        {
            Directory.Delete(_temp, true);
        }
        catch (IOException)
        {
        }
        catch (UnauthorizedAccessException)
        {
        }
    }

    private string LocalAppData => Path.Combine(_temp, "local");

    private ShellEnvironment Env() => new(LocalAppData, () => DefaultDownloadsMarker);

    private string MakeRoot(bool turboAi = true, bool aiContext = true)
    {
        string root = Path.Combine(_temp, "root-" + (++_counter));
        Directory.CreateDirectory(root);
        if (turboAi)
        {
            Directory.CreateDirectory(Path.Combine(root, ".turbo-ai"));
        }

        if (aiContext)
        {
            Directory.CreateDirectory(Path.Combine(root, ".ai-context"));
        }

        return root;
    }

    private string MakeDir(string name)
    {
        string dir = Path.Combine(_temp, name);
        Directory.CreateDirectory(dir);
        return dir;
    }

    private void AssertFails(string expectedFragment, params string[] args)
    {
        bool ok = ShellOptions.TryParse(args, Env(), out ShellOptions? options, out string? error);
        Assert.False(ok);
        Assert.Null(options);
        Assert.NotNull(error);
        Assert.Contains(expectedFragment, error);
    }

    [Fact]
    public void TryParse_ArgomentiValidi_PopolaOpzioniEDerivati()
    {
        string root = MakeRoot();
        string downloads = MakeDir("dl");

        bool ok = ShellOptions.TryParse(
            new[] { "--root", root, "--downloads", downloads, "--selftest", "smoke" },
            Env(),
            out ShellOptions? options,
            out string? error);

        Assert.True(ok);
        Assert.Null(error);
        Assert.NotNull(options);
        Assert.Equal(root, options.Root);
        Assert.Equal(Path.Combine(root, ".turbo-ai"), options.TurboAiDir);
        Assert.Equal(Path.Combine(root, ".turbo-ai", "aux-skills"), options.AuxSkillsDir);
        Assert.Equal(Path.Combine(root, ".turbo-ai", "history"), options.HistoryDir);
        Assert.Equal(Path.Combine(root, ".ai-context", "tai-state.json"), options.StatePath);
        Assert.Equal(downloads, options.DownloadsDir);
        Assert.Equal("smoke", options.SelfTestName);
        Assert.Equal(Path.Combine(LocalAppData, "TAIGUI", "pending"), options.PendingDir);
        Assert.Equal(Path.Combine(LocalAppData, "TAIGUI", "WebView2"), options.UserDataDir);
        Assert.Equal(25L * 1024 * 1024, options.MaxArtifactBytes);
    }

    [Fact]
    public void TryParse_SoloRoot_UsaDownloadsDiDefaultESenzaSelftest()
    {
        string root = MakeRoot();

        bool ok = ShellOptions.TryParse(new[] { "--root", root }, Env(), out ShellOptions? options, out string? error);

        Assert.True(ok);
        Assert.Null(error);
        Assert.NotNull(options);
        Assert.Equal(DefaultDownloadsMarker, options.DownloadsDir);
        Assert.Null(options.SelfTestName);
    }

    [Fact]
    public void TryParse_OrdineQualsiasi_Accettato()
    {
        string root = MakeRoot();

        bool ok = ShellOptions.TryParse(new[] { "--selftest", "x", "--root", root }, Env(), out ShellOptions? options, out _);

        Assert.True(ok);
        Assert.NotNull(options);
        Assert.Equal("x", options.SelfTestName);
    }

    [Fact]
    public void TryParse_RootConSeparatoreFinaleEDotDot_Normalizza()
    {
        string root = MakeRoot();
        string messy = Path.Combine(root, "sub", "..") + Path.DirectorySeparatorChar;

        bool ok = ShellOptions.TryParse(new[] { "--root", messy }, Env(), out ShellOptions? options, out _);

        Assert.True(ok);
        Assert.NotNull(options);
        Assert.Equal(root, options.Root);
    }

    [Fact]
    public void TryParse_ArgomentiVuoti_Fallisce()
    {
        AssertFails("--root");
    }

    [Fact]
    public void TryParse_SenzaRoot_Fallisce()
    {
        AssertFails("--root", "--selftest", "x");
    }

    [Fact]
    public void TryParse_RootSenzaValore_Fallisce()
    {
        AssertFails("--root", "--root");
    }

    [Fact]
    public void TryParse_RootSeguitoDaUnaOpzione_Fallisce()
    {
        AssertFails("--root", "--root", "--selftest", "x");
    }

    [Fact]
    public void TryParse_RootInesistente_Fallisce()
    {
        AssertFails("non esiste", "--root", Path.Combine(_temp, "manca"));
    }

    [Fact]
    public void TryParse_RootSenzaTurboAi_Fallisce()
    {
        AssertFails(".turbo-ai", "--root", MakeRoot(turboAi: false));
    }

    [Fact]
    public void TryParse_RootSenzaAiContext_Fallisce()
    {
        AssertFails(".ai-context", "--root", MakeRoot(aiContext: false));
    }

    [Fact]
    public void TryParse_RootDuplicato_Fallisce()
    {
        string root = MakeRoot();
        AssertFails("più di una volta", "--root", root, "--root", root);
    }

    [Fact]
    public void TryParse_ArgomentoSconosciuto_Fallisce()
    {
        string root = MakeRoot();
        AssertFails("--foo", "--root", root, "--foo", "x");
    }

    [Fact]
    public void TryParse_ArgomentoPosizionale_Fallisce()
    {
        AssertFails("non riconosciuto", "x");
    }

    [Fact]
    public void TryParse_DownloadsInesistente_Fallisce()
    {
        string root = MakeRoot();
        AssertFails("--downloads", "--root", root, "--downloads", Path.Combine(_temp, "manca"));
    }

    [Fact]
    public void TryParse_DownloadsSenzaValore_Fallisce()
    {
        string root = MakeRoot();
        AssertFails("--downloads", "--root", root, "--downloads");
    }

    [Fact]
    public void TryParse_SelftestVuoto_Fallisce()
    {
        string root = MakeRoot();
        AssertFails("--selftest", "--root", root, "--selftest", "  ");
    }

    [Fact]
    public void ResolveDefaultDownloadsDir_ValoreDiRegistroEsistente_LoUsa()
    {
        string dl = MakeDir("reg-dl");

        string result = ShellOptions.ResolveDefaultDownloadsDir(() => dl, Path.Combine(_temp, "profile"));

        Assert.Equal(dl, result);
    }

    [Fact]
    public void ResolveDefaultDownloadsDir_ValoreConVariabile_EspandeLeVariabili()
    {
        string dl = MakeDir("reg-dl-env");
        string varName = "TAIGUI_TEST_DL_" + Guid.NewGuid().ToString("N");
        Environment.SetEnvironmentVariable(varName, dl);
        try
        {
            string result = ShellOptions.ResolveDefaultDownloadsDir(() => "%" + varName + "%", Path.Combine(_temp, "profile"));

            Assert.Equal(dl, result);
        }
        finally
        {
            Environment.SetEnvironmentVariable(varName, null);
        }
    }

    [Fact]
    public void ResolveDefaultDownloadsDir_CartellaDiRegistroInesistente_UsaProfilo()
    {
        string profile = Path.Combine(_temp, "profile");

        string result = ShellOptions.ResolveDefaultDownloadsDir(() => Path.Combine(_temp, "manca"), profile);

        Assert.Equal(Path.Combine(profile, "Downloads"), result);
    }

    [Fact]
    public void ResolveDefaultDownloadsDir_RegistroAssenteOVuoto_UsaProfilo()
    {
        string profile = Path.Combine(_temp, "profile");

        Assert.Equal(Path.Combine(profile, "Downloads"), ShellOptions.ResolveDefaultDownloadsDir(() => null, profile));
        Assert.Equal(Path.Combine(profile, "Downloads"), ShellOptions.ResolveDefaultDownloadsDir(() => string.Empty, profile));
    }

    [Fact]
    public void ResolveDefaultDownloadsDir_ErroreDiLetturaRegistro_UsaProfilo()
    {
        string profile = Path.Combine(_temp, "profile");

        string result = ShellOptions.ResolveDefaultDownloadsDir(() => throw new IOException("registro"), profile);

        Assert.Equal(Path.Combine(profile, "Downloads"), result);
    }
}
