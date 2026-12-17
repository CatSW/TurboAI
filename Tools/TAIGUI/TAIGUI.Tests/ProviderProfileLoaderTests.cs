// © 2026 Stefano Vesco (IK0VCK) - CatSW. All rights reserved.
#nullable enable
using System;
using System.IO;
using System.Linq;
using System.Threading.Tasks;
using TAIGUI.Core;
using Xunit;

namespace TAIGUI.Tests;

public sealed class ProviderProfileLoaderTests : IDisposable
{
    private readonly string _tempDir;
    private readonly string _bundled;
    private readonly string _user;

    public ProviderProfileLoaderTests()
    {
        _tempDir = Directory.CreateTempSubdirectory("taigui-prov-").FullName;
        _bundled = Path.Combine(_tempDir, "bundled");
        _user = Path.Combine(_tempDir, "user");

        Directory.CreateDirectory(_bundled);
        Directory.CreateDirectory(_user);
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

    // Single quotes stand for JSON double quotes, to keep the test data readable.
    private static string Json(string text) => text.Replace('\'', '"');

    private static string Minimal(string name) =>
        Json("{ 'schemaVersion': 1, 'providerName': '" + name + "', 'chatUrl': 'https://chat.example.com/' }");

    private static string WithExtra(string extra) =>
        Json("{ 'schemaVersion': 1, 'providerName': 'X', 'chatUrl': 'https://chat.example.com/', " + extra + " }");

    private static string Write(string directory, string fileName, string content)
    {
        string path = Path.Combine(directory, fileName);
        File.WriteAllText(path, content);
        return path;
    }

    private ProviderProfileLoadResult Load()
    {
        using var loader = new ProviderProfileLoader(_bundled, _user);
        return loader.Load();
    }

    private ProviderProfile LoadSingle(string json)
    {
        Write(_bundled, "p.json", json);
        ProviderProfileLoadResult result = Load();
        Assert.Empty(result.Errors);
        return Assert.Single(result.Profiles);
    }

    private ProviderProfileError RejectedWithSingleError(string json)
    {
        Write(_bundled, "p.json", json);
        ProviderProfileLoadResult result = Load();
        Assert.Empty(result.Profiles);
        return Assert.Single(result.Errors);
    }

    [Fact]
    public void Full_profile_is_loaded_with_every_value()
    {
        ProviderProfile profile = LoadSingle("""
            {
              "schemaVersion": 1,
              "providerName": "Full",
              "chatUrl": "https://chat.example.com/app",
              "allowedHosts": ["Chat.Example.com", "cdn.example.com"],
              "downloadDetection": { "selectors": ["a.dl", "button[data-dl]"], "attributePatterns": ["^blob:", "\\.zip$"] },
              "uploadMechanism": { "fileInputSelector": "#file", "openUploadSelector": "#attach" },
              "promptControls": { "inputSelector": "#prompt", "sendSelector": "#send", "streamingIndicatorSelector": "#stop", "completedIndicatorSelector": "#done" },
              "autoSendText": "Ecco.",
              "timeouts": { "stepMs": 1000, "streamEndDebounceMs": 200, "artifactGraceMs": 300 }
            }
            """);

        Assert.Equal("p.json", profile.FileName);
        Assert.Equal(ProviderProfileSource.Bundled, profile.Source);
        Assert.Equal(1, profile.SchemaVersion);
        Assert.Equal("Full", profile.ProviderName);
        Assert.Equal(new Uri("https://chat.example.com/app"), profile.ChatUrl);
        Assert.Equal(new[] { "chat.example.com", "cdn.example.com" }, profile.AllowedHosts);
        Assert.Equal(new[] { "a.dl", "button[data-dl]" }, profile.DownloadDetection.Selectors);
        Assert.Equal(new[] { "^blob:", "\\.zip$" }, profile.DownloadDetection.AttributePatterns);
        Assert.Equal("#file", profile.UploadMechanism.FileInputSelector);
        Assert.Equal("#attach", profile.UploadMechanism.OpenUploadSelector);
        Assert.Equal("#prompt", profile.PromptControls.InputSelector);
        Assert.Equal("#send", profile.PromptControls.SendSelector);
        Assert.Equal("#stop", profile.PromptControls.StreamingIndicatorSelector);
        Assert.Equal("#done", profile.PromptControls.CompletedIndicatorSelector);
        Assert.Equal("Ecco.", profile.AutoSendText);
        Assert.Equal(new ProviderTimeouts(1000, 200, 300), profile.Timeouts);
        Assert.False(profile.IsTemplate);
    }

    [Fact]
    public void Missing_optional_keys_use_the_defaults()
    {
        ProviderProfile profile = LoadSingle(Minimal("Min"));

        Assert.Equal(new[] { "chat.example.com" }, profile.AllowedHosts);
        Assert.Empty(profile.DownloadDetection.Selectors);
        Assert.Empty(profile.DownloadDetection.AttributePatterns);
        Assert.Equal(ProviderProfileDefaults.FileInputSelector, profile.UploadMechanism.FileInputSelector);
        Assert.Null(profile.UploadMechanism.OpenUploadSelector);
        Assert.Equal(ProviderProfileDefaults.InputSelector, profile.PromptControls.InputSelector);
        Assert.Equal(ProviderProfileDefaults.SendSelector, profile.PromptControls.SendSelector);
        Assert.Null(profile.PromptControls.StreamingIndicatorSelector);
        Assert.Null(profile.PromptControls.CompletedIndicatorSelector);
        Assert.Equal("Allegato.", profile.AutoSendText);
        Assert.Equal(new ProviderTimeouts(8000, 1200, 4000), profile.Timeouts);
    }

    [Fact]
    public void Partial_sections_keep_defaults_for_the_other_keys()
    {
        ProviderProfile profile = LoadSingle(WithExtra("'timeouts': { 'stepMs': 5 }, 'uploadMechanism': { 'openUploadSelector': '#plus' }"));

        Assert.Equal(new ProviderTimeouts(5, 1200, 4000), profile.Timeouts);
        Assert.Equal(ProviderProfileDefaults.FileInputSelector, profile.UploadMechanism.FileInputSelector);
        Assert.Equal("#plus", profile.UploadMechanism.OpenUploadSelector);
    }

    [Fact]
    public void Comments_and_trailing_commas_are_tolerated()
    {
        ProviderProfile profile = LoadSingle(Json("{ // note\n 'schemaVersion': 1, 'providerName': 'C', 'chatUrl': 'https://chat.example.com/', }"));

        Assert.Equal("C", profile.ProviderName);
    }

    [Fact]
    public void Missing_required_keys_are_reported_one_by_one()
    {
        Write(_bundled, "p.json", Json("{ 'schemaVersion': 1 }"));
        Write(_bundled, "q.json", "{}");

        ProviderProfileLoadResult result = Load();

        Assert.Empty(result.Profiles);
        string[] p = result.Errors.Where(e => e.File.EndsWith("p.json")).Select(e => e.Key).ToArray();
        string[] q = result.Errors.Where(e => e.File.EndsWith("q.json")).Select(e => e.Key).ToArray();
        Assert.Equal(new[] { "providerName", "chatUrl" }, p);
        Assert.Equal(new[] { "schemaVersion", "providerName", "chatUrl" }, q);
    }

    [Fact]
    public void Invalid_regex_is_reported_with_its_key_and_index()
    {
        ProviderProfileError error = RejectedWithSingleError(
            WithExtra("'downloadDetection': { 'attributePatterns': ['(', '^ok$'] }"));

        Assert.Equal("downloadDetection.attributePatterns[0]", error.Key);
        Assert.EndsWith("p.json", error.File);
        Assert.Contains("regular expression", error.Message);
    }

    [Theory]
    [InlineData("'foo': 1", "foo")]
    [InlineData("'autoSendText': ''", "autoSendText")]
    [InlineData("'allowedHosts': []", "allowedHosts")]
    [InlineData("'allowedHosts': ['https://x.com']", "allowedHosts[0]")]
    [InlineData("'allowedHosts': ['x.com:8080']", "allowedHosts[0]")]
    [InlineData("'allowedHosts': 'x.com'", "allowedHosts")]
    [InlineData("'downloadDetection': []", "downloadDetection")]
    [InlineData("'downloadDetection': { 'selectors': [''] }", "downloadDetection.selectors[0]")]
    [InlineData("'uploadMechanism': { 'openUploadSelector': 5 }", "uploadMechanism.openUploadSelector")]
    [InlineData("'uploadMechanism': { 'fileInputSelector': null }", "uploadMechanism.fileInputSelector")]
    [InlineData("'promptControls': { 'inputSelector': '' }", "promptControls.inputSelector")]
    [InlineData("'promptControls': { 'bogus': 'x' }", "promptControls.bogus")]
    [InlineData("'timeouts': { 'stepMs': 0 }", "timeouts.stepMs")]
    [InlineData("'timeouts': { 'artifactGraceMs': 1.5 }", "timeouts.artifactGraceMs")]
    [InlineData("'timeouts': { 'streamEndDebounceMs': '10' }", "timeouts.streamEndDebounceMs")]
    [InlineData("'timeouts': { 'bogus': 1 }", "timeouts.bogus")]
    public void Invalid_values_are_reported_with_the_offending_key(string extra, string expectedKey)
    {
        ProviderProfileError error = RejectedWithSingleError(WithExtra(extra));

        Assert.Equal(expectedKey, error.Key);
    }

    [Fact]
    public void Chat_url_must_be_an_absolute_https_url()
    {
        Write(_bundled, "http.json", Json("{ 'schemaVersion': 1, 'providerName': 'A', 'chatUrl': 'http://chat.example.com/' }"));
        Write(_bundled, "rel.json", Json("{ 'schemaVersion': 1, 'providerName': 'B', 'chatUrl': '/chat' }"));
        Write(_bundled, "num.json", Json("{ 'schemaVersion': 1, 'providerName': 'C', 'chatUrl': 5 }"));

        ProviderProfileLoadResult result = Load();

        Assert.Empty(result.Profiles);
        Assert.Equal(3, result.Errors.Count);
        Assert.All(result.Errors, e => Assert.Equal("chatUrl", e.Key));
    }

    [Theory]
    [InlineData("2")]
    [InlineData("'1'")]
    [InlineData("1.5")]
    public void Unsupported_schema_version_is_rejected(string version)
    {
        ProviderProfileError error = RejectedWithSingleError(
            Json("{ 'schemaVersion': " + version + ", 'providerName': 'X', 'chatUrl': 'https://chat.example.com/' }"));

        Assert.Equal("schemaVersion", error.Key);
    }

    [Theory]
    [InlineData("")]
    [InlineData("   ")]
    [InlineData("{ 'schemaVersion': ")]
    [InlineData("[]")]
    [InlineData("42")]
    public void Malformed_files_are_reported_for_the_whole_file(string content)
    {
        ProviderProfileError error = RejectedWithSingleError(content.Replace('\'', '"'));

        Assert.Equal("$", error.Key);
    }

    [Fact]
    public void A_broken_profile_does_not_block_the_others()
    {
        Write(_bundled, "a.json", Minimal("Alpha"));
        Write(_bundled, "b.json", "{ not json");
        Write(_bundled, "c.json", Minimal("Gamma"));

        ProviderProfileLoadResult result = Load();

        Assert.Equal(new[] { "Alpha", "Gamma" }, result.Profiles.Select(p => p.ProviderName).ToArray());
        ProviderProfileError error = Assert.Single(result.Errors);
        Assert.EndsWith("b.json", error.File);
        Assert.Equal("$", error.Key);
    }

    [Fact]
    public void User_profile_overrides_the_bundled_one_with_the_same_file_name()
    {
        Write(_bundled, "alpha.json", Minimal("Bundled-Alpha"));
        Write(_bundled, "beta.json", Minimal("Beta"));
        Write(_user, "ALPHA.json", Minimal("User-Alpha"));
        Write(_user, "gamma.json", Minimal("Gamma"));

        ProviderProfileLoadResult result = Load();

        Assert.Empty(result.Errors);
        Assert.Equal(new[] { "User-Alpha", "Beta", "Gamma" }, result.Profiles.Select(p => p.ProviderName).ToArray());
        Assert.Equal(ProviderProfileSource.User, result.Profiles[0].Source);
        Assert.Equal(ProviderProfileSource.Bundled, result.Profiles[1].Source);
        Assert.Equal(ProviderProfileSource.User, result.Profiles[2].Source);
    }

    [Fact]
    public void Invalid_user_override_reports_the_error_and_keeps_the_bundled_profile()
    {
        Write(_bundled, "alpha.json", Minimal("Bundled-Alpha"));
        string userFile = Write(_user, "alpha.json", "{ broken");

        ProviderProfileLoadResult result = Load();

        ProviderProfile profile = Assert.Single(result.Profiles);
        Assert.Equal("Bundled-Alpha", profile.ProviderName);
        Assert.Equal(ProviderProfileSource.Bundled, profile.Source);
        ProviderProfileError error = Assert.Single(result.Errors);
        Assert.Equal(userFile, error.File);
    }

    [Fact]
    public void Missing_folders_non_json_files_and_subfolders_are_ignored()
    {
        Write(_bundled, "notes.txt", "x");
        Write(_bundled, "profile.json.bak", "x");
        Directory.CreateDirectory(Path.Combine(_bundled, "sub"));
        Write(Path.Combine(_bundled, "sub"), "inner.json", Minimal("Inner"));

        ProviderProfileLoadResult result;
        using (var loader = new ProviderProfileLoader(_bundled, Path.Combine(_tempDir, "missing")))
        {
            result = loader.Load();
            Assert.Same(result, loader.Current);
        }

        Assert.Empty(result.Profiles);
        Assert.Empty(result.Errors);
    }

    [Fact]
    public void Underscore_prefix_marks_a_template()
    {
        Write(_bundled, "_draft.json", Minimal("Draft"));

        ProviderProfile profile = Assert.Single(Load().Profiles);

        Assert.True(profile.IsTemplate);
    }

    [Fact]
    public void Shipped_template_is_valid_and_flagged_as_template()
    {
        string providersDir = FindShippedProvidersDir();

        using var loader = new ProviderProfileLoader(providersDir, Path.Combine(_tempDir, "missing"));
        ProviderProfileLoadResult result = loader.Load();

        Assert.Empty(result.Errors);
        ProviderProfile template = Assert.Single(result.Profiles, p => p.FileName == "_template.json");
        Assert.True(template.IsTemplate);
        Assert.Equal("TEMPLATE", template.ProviderName);
        Assert.Equal(new Uri("https://example.invalid/"), template.ChatUrl);
        Assert.Contains("PLACEHOLDER", template.PromptControls.InputSelector);
    }

    [Fact]
    public void Default_debounce_is_500_milliseconds()
    {
        Assert.Equal(500, ProviderProfileLoader.DefaultDebounce.TotalMilliseconds);
    }

    [Fact]
    public void Create_uses_the_folders_of_the_shell_options()
    {
        string root = Path.Combine(_tempDir, "root");
        Directory.CreateDirectory(Path.Combine(root, ".turbo-ai"));
        Directory.CreateDirectory(Path.Combine(root, ".ai-context"));
        ShellOptions options = ShellOptions.Parse(new[] { "--root", root, "--downloads", _tempDir });

        using ProviderProfileLoader loader = ProviderProfileLoader.Create(options);

        Assert.NotNull(loader);
        Assert.NotEqual(options.BundledProvidersDir, options.UserProvidersDir);
    }

    [Fact]
    public async Task Modified_file_is_reloaded_and_notified()
    {
        string path = Write(_user, "alpha.json", Minimal("First"));
        using var loader = new ProviderProfileLoader(_bundled, _user);
        Assert.Equal("First", Assert.Single(loader.Load().Profiles).ProviderName);
        loader.StartWatching();

        bool notified = await WaitForChange(
            loader,
            r => r.Profiles.Any(p => p.ProviderName == "Second"),
            () => File.WriteAllText(path, Minimal("Second")));

        Assert.True(notified);
        Assert.Equal("Second", Assert.Single(loader.Current.Profiles).ProviderName);
    }

    [Fact]
    public async Task New_file_is_picked_up_even_when_the_user_folder_did_not_exist()
    {
        Directory.Delete(_user, recursive: true);
        using var loader = new ProviderProfileLoader(_bundled, _user);
        loader.Load();
        loader.StartWatching();
        Assert.True(Directory.Exists(_user));

        bool notified = await WaitForChange(
            loader,
            r => r.Profiles.Any(p => p.ProviderName == "Added"),
            () => Write(_user, "added.json", Minimal("Added")));

        Assert.True(notified);
    }

    [Fact]
    public async Task Broken_edit_is_reported_and_fixing_it_recovers_the_profile()
    {
        string path = Write(_user, "alpha.json", Minimal("Good"));
        using var loader = new ProviderProfileLoader(_bundled, _user);
        loader.Load();
        loader.StartWatching();

        bool broken = await WaitForChange(
            loader,
            r => r.Errors.Any(e => e.File == path) && r.Profiles.Count == 0,
            () => File.WriteAllText(path, "{ oops"));
        Assert.True(broken);

        bool fixedAgain = await WaitForChange(
            loader,
            r => r.Errors.Count == 0 && r.Profiles.Any(p => p.ProviderName == "Fixed"),
            () => File.WriteAllText(path, Minimal("Fixed")));
        Assert.True(fixedAgain);
    }

    private static async Task<bool> WaitForChange(
        ProviderProfileLoader loader,
        Func<ProviderProfileLoadResult, bool> predicate,
        Action trigger)
    {
        var completion = new TaskCompletionSource<bool>(TaskCreationOptions.RunContinuationsAsynchronously);

        void Handler(object? sender, ProfilesChangedEventArgs e)
        {
            if (predicate(e.Result))
            {
                completion.TrySetResult(true);
            }
        }

        loader.ProfilesChanged += Handler;
        try
        {
            trigger();
            Task finished = await Task.WhenAny(
                completion.Task,
                Task.Delay(TimeSpan.FromSeconds(15), TestContext.Current.CancellationToken));
            return finished == completion.Task;
        }
        finally
        {
            loader.ProfilesChanged -= Handler;
        }
    }

    // Walks up from the test binaries to the folder holding TAIGUI.slnx; the template lives in TAIGUI/providers.
    private static string FindShippedProvidersDir()
    {
        string? directory = AppContext.BaseDirectory;
        while (directory is not null)
        {
            if (File.Exists(Path.Combine(directory, "TAIGUI.slnx")))
            {
                return Path.Combine(directory, "TAIGUI", "providers");
            }

            directory = Path.GetDirectoryName(directory);
        }

        throw new InvalidOperationException("TAIGUI.slnx not found above " + AppContext.BaseDirectory);
    }
}
