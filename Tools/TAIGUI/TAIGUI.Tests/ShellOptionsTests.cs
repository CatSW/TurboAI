// © 2026 Stefano Vesco (IK0VCK) - CatSW. All rights reserved.
#nullable enable
using System;
using System.IO;
using TAIGUI.Core;
using Xunit;

namespace TAIGUI.Tests;

public sealed class ShellOptionsTests : IDisposable
{
    private readonly string _tempDir;
    private readonly string _root;
    private readonly string _downloads;

    public ShellOptionsTests()
    {
        _tempDir = Directory.CreateTempSubdirectory("taigui-opts-").FullName;
        _root = Path.Combine(_tempDir, "root");
        _downloads = Path.Combine(_tempDir, "dl");

        Directory.CreateDirectory(Path.Combine(_root, ".turbo-ai"));
        Directory.CreateDirectory(Path.Combine(_root, ".ai-context"));
        Directory.CreateDirectory(_downloads);
    }

    public void Dispose()
    {
        try
        {
            Directory.Delete(_tempDir, recursive: true);
        }
        catch (IOException)
        {
        }
        catch (UnauthorizedAccessException)
        {
        }
    }

    private string Fail(params string[] args)
    {
        bool ok = ShellOptions.TryParse(args, out ShellOptions? options, out string? error);
        Assert.False(ok);
        Assert.Null(options);
        Assert.False(string.IsNullOrWhiteSpace(error));
        return error ?? string.Empty;
    }

    private ShellOptions Succeed(params string[] args)
    {
        bool ok = ShellOptions.TryParse(args, out ShellOptions? options, out string? error);
        Assert.True(ok, error);
        Assert.NotNull(options);
        return options;
    }

    [Fact]
    public void Valid_options_expose_derived_paths()
    {
        ShellOptions options = Succeed("--root", _root, "--downloads", _downloads);

        Assert.Equal(_root, options.Root);
        Assert.Equal(_downloads, options.DownloadsDir);
        Assert.Null(options.SelfTest);
        Assert.Equal(Path.Combine(_root, ".turbo-ai"), options.TurboAiDir);
        Assert.Equal(Path.Combine(_root, ".turbo-ai", "aux-skills"), options.AuxSkillsDir);
        Assert.Equal(Path.Combine(_root, ".turbo-ai", "history"), options.HistoryDir);
        Assert.Equal(Path.Combine(_root, ".ai-context", "tai-state.json"), options.StatePath);
        Assert.Equal(25L * 1024 * 1024, options.MaxArtifactBytes);
    }

    [Fact]
    public void Local_app_data_paths_are_rooted_and_outside_the_repo()
    {
        ShellOptions options = Succeed("--root", _root, "--downloads", _downloads);

        Assert.True(Path.IsPathRooted(options.PendingDir));
        Assert.True(Path.IsPathRooted(options.UserDataDir));
        Assert.EndsWith(Path.Combine("TAIGUI", "pending"), options.PendingDir);
        Assert.EndsWith(Path.Combine("TAIGUI", "WebView2"), options.UserDataDir);
        Assert.Equal(Path.GetDirectoryName(options.PendingDir), Path.GetDirectoryName(options.UserDataDir));
        Assert.EndsWith(Path.Combine("TAIGUI", "providers"), options.UserProvidersDir);
        Assert.Equal(Path.GetDirectoryName(options.PendingDir), Path.GetDirectoryName(options.UserProvidersDir));
        Assert.Equal(Path.Combine(AppContext.BaseDirectory, "providers"), options.BundledProvidersDir);
    }

    [Fact]
    public void Selftest_name_is_captured()
    {
        ShellOptions options = Succeed("--root", _root, "--selftest", "classifier", "--downloads", _downloads);

        Assert.Equal("classifier", options.SelfTest);
    }

    [Fact]
    public void Option_names_are_case_insensitive()
    {
        ShellOptions options = Succeed("--ROOT", _root, "--Downloads", _downloads, "--SelfTest", "x");

        Assert.Equal(_root, options.Root);
        Assert.Equal("x", options.SelfTest);
    }

    [Fact]
    public void Root_trailing_separator_is_trimmed()
    {
        ShellOptions options = Succeed("--root", _root + Path.DirectorySeparatorChar, "--downloads", _downloads);

        Assert.Equal(_root, options.Root);
    }

    [Fact]
    public void Missing_downloads_uses_the_resolved_default()
    {
        ShellOptions options = Succeed("--root", _root);

        Assert.Equal(ShellOptions.ResolveDownloadsFolder(), options.DownloadsDir);
        Assert.True(Path.IsPathRooted(options.DownloadsDir));
    }

    [Fact]
    public void Missing_root_is_rejected()
    {
        Assert.Contains("--root", Fail());
        Assert.Contains("--root", Fail("--downloads", _downloads));
    }

    [Fact]
    public void Missing_values_are_rejected()
    {
        Assert.Contains("--root", Fail("--root"));
        Assert.Contains("--root", Fail("--root", "--downloads", _downloads));
        Assert.Contains("--downloads", Fail("--root", _root, "--downloads"));
        Assert.Contains("--selftest", Fail("--root", _root, "--selftest"));
        Assert.Contains("--selftest", Fail("--root", _root, "--selftest", " "));
    }

    [Fact]
    public void Duplicate_options_are_rejected()
    {
        Assert.Contains("more than once", Fail("--root", _root, "--root", _root));
        Assert.Contains("more than once", Fail("--root", _root, "--downloads", _downloads, "--downloads", _downloads));
    }

    [Fact]
    public void Unknown_and_positional_arguments_are_rejected()
    {
        Assert.Contains("--foo", Fail("--root", _root, "--foo"));
        Assert.Contains("stray", Fail("--root", _root, "stray"));
    }

    [Fact]
    public void Root_must_exist_and_be_a_turboai_working_root()
    {
        string missing = Path.Combine(_tempDir, "missing");
        Assert.Contains("not found", Fail("--root", missing));

        string noTurboAi = Path.Combine(_tempDir, "no-turbo-ai");
        Directory.CreateDirectory(Path.Combine(noTurboAi, ".ai-context"));
        Assert.Contains(".turbo-ai", Fail("--root", noTurboAi));

        string noAiContext = Path.Combine(_tempDir, "no-ai-context");
        Directory.CreateDirectory(Path.Combine(noAiContext, ".turbo-ai"));
        Assert.Contains(".ai-context", Fail("--root", noAiContext));
    }

    [Fact]
    public void Parse_throws_on_invalid_input()
    {
        Assert.Throws<ArgumentException>(() => ShellOptions.Parse(Array.Empty<string>()));
        Assert.Equal(_root, ShellOptions.Parse(new[] { "--root", _root, "--downloads", _downloads }).Root);
    }

    [Fact]
    public void Downloads_resolution_prefers_an_existing_registry_folder()
    {
        string profile = Path.Combine(_tempDir, "profile");

        Assert.Equal(_downloads, ShellOptions.ResolveDownloadsFolder(_downloads, profile));
    }

    [Fact]
    public void Downloads_resolution_expands_environment_variables()
    {
        string variable = "TAIGUI_TEST_DL_" + Guid.NewGuid().ToString("N");
        Environment.SetEnvironmentVariable(variable, _downloads);
        try
        {
            string result = ShellOptions.ResolveDownloadsFolder("%" + variable + "%", Path.Combine(_tempDir, "profile"));

            Assert.Equal(_downloads, result);
        }
        finally
        {
            Environment.SetEnvironmentVariable(variable, null);
        }
    }

    [Fact]
    public void Downloads_resolution_falls_back_to_the_profile_downloads_folder()
    {
        string profile = Path.Combine(_tempDir, "profile");
        string expected = Path.Combine(profile, "Downloads");

        Assert.Equal(expected, ShellOptions.ResolveDownloadsFolder(null, profile));
        Assert.Equal(expected, ShellOptions.ResolveDownloadsFolder("", profile));
        Assert.Equal(expected, ShellOptions.ResolveDownloadsFolder(Path.Combine(_tempDir, "nope"), profile));
    }
}
