// © 2026 Stefano Vesco (IK0VCK) - CatSW. All rights reserved.
#nullable enable
using System;
using System.Collections.Generic;
using System.IO;
using System.Linq;
using System.Text.Json;
using System.Text.RegularExpressions;

namespace TAIGUI.Core;

/// <summary>
/// Validates one provider profile JSON (schema v1). Unknown keys are errors: a new key means a new schemaVersion.
/// CSS selectors are only checked to be non-empty strings; regular expressions are compiled with .NET <see cref="Regex"/>.
/// </summary>
internal static class ProviderProfileParser
{
    private static readonly string[] RootKeys =
    {
        "schemaVersion", "providerName", "chatUrl", "allowedHosts", "downloadDetection",
        "uploadMechanism", "promptControls", "autoSendText", "timeouts",
    };

    private static readonly string[] DownloadDetectionKeys = { "selectors", "attributePatterns" };
    private static readonly string[] UploadMechanismKeys = { "fileInputSelector", "openUploadSelector" };

    private static readonly string[] PromptControlsKeys =
    {
        "inputSelector", "sendSelector", "streamingIndicatorSelector", "completedIndicatorSelector",
    };

    private static readonly string[] TimeoutsKeys = { "stepMs", "streamEndDebounceMs", "artifactGraceMs" };

    private static readonly JsonDocumentOptions DocumentOptions = new()
    {
        CommentHandling = JsonCommentHandling.Skip,
        AllowTrailingCommas = true,
    };

    private static readonly JsonElement EmptyObject = JsonDocument.Parse("{}").RootElement;
    private static readonly Uri InvalidUrl = new("https://invalid.invalid/");

    /// <summary>Returns the profile, or null after adding at least one error to <paramref name="errors"/>.</summary>
    public static ProviderProfile? Parse(
        string json,
        string filePath,
        ProviderProfileSource source,
        List<ProviderProfileError> errors)
    {
        var context = new Context(filePath, errors);
        int before = errors.Count;

        JsonDocument document;
        try
        {
            document = JsonDocument.Parse(json, DocumentOptions);
        }
        catch (JsonException ex)
        {
            context.Error("$", "Invalid JSON: " + ex.Message);
            return null;
        }

        using (document)
        {
            JsonElement root = document.RootElement;
            if (root.ValueKind != JsonValueKind.Object)
            {
                context.Error("$", "The root must be a JSON object.");
                return null;
            }

            ProviderProfile profile = Build(context, root, filePath, source);
            return errors.Count == before ? profile : null;
        }
    }

    private static ProviderProfile Build(Context c, JsonElement root, string filePath, ProviderProfileSource source)
    {
        RejectUnknownKeys(c, root, string.Empty, RootKeys);

        int schemaVersion = ReadSchemaVersion(c, root);
        string providerName = ReadString(c, root, string.Empty, "providerName", null, required: true) ?? string.Empty;
        Uri? chatUrl = ReadChatUrl(c, root);

        IReadOnlyList<string> defaultHosts = chatUrl is null ? Array.Empty<string>() : new[] { chatUrl.Host };
        IReadOnlyList<string> hosts = ReadStringList(c, root, string.Empty, "allowedHosts", defaultHosts, ValidateHost, nonEmpty: true)
            .Select(h => h.ToLowerInvariant())
            .Distinct()
            .ToArray();

        JsonElement download = ReadObject(c, root, "downloadDetection", DownloadDetectionKeys);
        var downloadDetection = new DownloadDetection(
            ReadStringList(c, download, "downloadDetection.", "selectors", Array.Empty<string>(), null, nonEmpty: false),
            ReadStringList(c, download, "downloadDetection.", "attributePatterns", Array.Empty<string>(), ValidateRegex, nonEmpty: false));

        JsonElement upload = ReadObject(c, root, "uploadMechanism", UploadMechanismKeys);
        var uploadMechanism = new UploadMechanism(
            ReadString(c, upload, "uploadMechanism.", "fileInputSelector", ProviderProfileDefaults.FileInputSelector) ?? ProviderProfileDefaults.FileInputSelector,
            ReadString(c, upload, "uploadMechanism.", "openUploadSelector", null, allowNull: true));

        JsonElement prompt = ReadObject(c, root, "promptControls", PromptControlsKeys);
        var promptControls = new PromptControls(
            ReadString(c, prompt, "promptControls.", "inputSelector", ProviderProfileDefaults.InputSelector) ?? ProviderProfileDefaults.InputSelector,
            ReadString(c, prompt, "promptControls.", "sendSelector", ProviderProfileDefaults.SendSelector) ?? ProviderProfileDefaults.SendSelector,
            ReadString(c, prompt, "promptControls.", "streamingIndicatorSelector", null, allowNull: true),
            ReadString(c, prompt, "promptControls.", "completedIndicatorSelector", null, allowNull: true));

        string autoSendText = ReadString(c, root, string.Empty, "autoSendText", ProviderProfileDefaults.AutoSendText) ?? ProviderProfileDefaults.AutoSendText;

        JsonElement timeoutsElement = ReadObject(c, root, "timeouts", TimeoutsKeys);
        var timeouts = new ProviderTimeouts(
            ReadPositiveInt(c, timeoutsElement, "timeouts.", "stepMs", ProviderProfileDefaults.StepMs),
            ReadPositiveInt(c, timeoutsElement, "timeouts.", "streamEndDebounceMs", ProviderProfileDefaults.StreamEndDebounceMs),
            ReadPositiveInt(c, timeoutsElement, "timeouts.", "artifactGraceMs", ProviderProfileDefaults.ArtifactGraceMs));

        return new ProviderProfile(
            Path.GetFileName(filePath),
            filePath,
            source,
            schemaVersion,
            providerName,
            chatUrl ?? InvalidUrl,
            hosts,
            downloadDetection,
            uploadMechanism,
            promptControls,
            autoSendText,
            timeouts);
    }

    private static int ReadSchemaVersion(Context c, JsonElement root)
    {
        if (!root.TryGetProperty("schemaVersion", out JsonElement element))
        {
            c.Error("schemaVersion", "Required key is missing.");
            return 0;
        }

        if (element.ValueKind != JsonValueKind.Number || !element.TryGetInt32(out int version))
        {
            c.Error("schemaVersion", "Must be an integer.");
            return 0;
        }

        if (version != ProviderProfileDefaults.SchemaVersion)
        {
            c.Error("schemaVersion", $"Unsupported schema version {version} (supported: {ProviderProfileDefaults.SchemaVersion}).");
            return 0;
        }

        return version;
    }

    private static Uri? ReadChatUrl(Context c, JsonElement root)
    {
        string? text = ReadString(c, root, string.Empty, "chatUrl", null, required: true);
        if (text is null)
        {
            return null;
        }

        if (!Uri.TryCreate(text, UriKind.Absolute, out Uri? url)
            || url.Scheme != Uri.UriSchemeHttps
            || url.Host.Length == 0)
        {
            c.Error("chatUrl", "Must be an absolute https URL.");
            return null;
        }

        return url;
    }

    private static void RejectUnknownKeys(Context c, JsonElement obj, string path, string[] known)
    {
        foreach (JsonProperty property in obj.EnumerateObject())
        {
            if (Array.IndexOf(known, property.Name) < 0)
            {
                c.Error(path + property.Name, "Unknown key.");
            }
        }
    }

    /// <summary>Returns the object, or an empty one when the key is missing or has the wrong type (error recorded).</summary>
    private static JsonElement ReadObject(Context c, JsonElement parent, string name, string[] known)
    {
        if (!parent.TryGetProperty(name, out JsonElement element))
        {
            return EmptyObject;
        }

        if (element.ValueKind != JsonValueKind.Object)
        {
            c.Error(name, "Must be an object.");
            return EmptyObject;
        }

        RejectUnknownKeys(c, element, name + ".", known);
        return element;
    }

    private static string? ReadString(
        Context c,
        JsonElement obj,
        string path,
        string name,
        string? fallback,
        bool required = false,
        bool allowNull = false)
    {
        string key = path + name;
        if (!obj.TryGetProperty(name, out JsonElement element))
        {
            if (required)
            {
                c.Error(key, "Required key is missing.");
            }

            return fallback;
        }

        if (element.ValueKind == JsonValueKind.Null)
        {
            if (allowNull)
            {
                return null;
            }

            c.Error(key, "Must not be null.");
            return fallback;
        }

        if (element.ValueKind != JsonValueKind.String)
        {
            c.Error(key, "Must be a string.");
            return fallback;
        }

        string? value = element.GetString();
        if (string.IsNullOrWhiteSpace(value))
        {
            c.Error(key, "Must not be empty.");
            return fallback;
        }

        return value;
    }

    private static IReadOnlyList<string> ReadStringList(
        Context c,
        JsonElement obj,
        string path,
        string name,
        IReadOnlyList<string> fallback,
        Func<string, string?>? validate,
        bool nonEmpty)
    {
        string key = path + name;
        if (!obj.TryGetProperty(name, out JsonElement element))
        {
            return fallback;
        }

        if (element.ValueKind != JsonValueKind.Array)
        {
            c.Error(key, "Must be an array of strings.");
            return fallback;
        }

        var items = new List<string>();
        bool ok = true;
        int index = 0;
        foreach (JsonElement item in element.EnumerateArray())
        {
            string itemKey = $"{key}[{index}]";
            index++;

            string? value = item.ValueKind == JsonValueKind.String ? item.GetString() : null;
            if (string.IsNullOrWhiteSpace(value))
            {
                c.Error(itemKey, "Must be a non-empty string.");
                ok = false;
                continue;
            }

            string? problem = validate?.Invoke(value);
            if (problem is not null)
            {
                c.Error(itemKey, problem);
                ok = false;
                continue;
            }

            items.Add(value);
        }

        if (ok && nonEmpty && items.Count == 0)
        {
            c.Error(key, "Must contain at least one entry.");
            ok = false;
        }

        return ok ? items : fallback;
    }

    private static int ReadPositiveInt(Context c, JsonElement obj, string path, string name, int fallback)
    {
        string key = path + name;
        if (!obj.TryGetProperty(name, out JsonElement element))
        {
            return fallback;
        }

        if (element.ValueKind != JsonValueKind.Number || !element.TryGetInt32(out int value))
        {
            c.Error(key, "Must be an integer number of milliseconds.");
            return fallback;
        }

        if (value <= 0)
        {
            c.Error(key, "Must be greater than zero.");
            return fallback;
        }

        return value;
    }

    private static string? ValidateHost(string host) =>
        Uri.CheckHostName(host) == UriHostNameType.Unknown
            ? "Must be a bare host name (no scheme, port, path or wildcard)."
            : null;

    private static string? ValidateRegex(string pattern)
    {
        try
        {
            _ = new Regex(pattern, RegexOptions.CultureInvariant, TimeSpan.FromSeconds(1));
            return null;
        }
        catch (ArgumentException ex)
        {
            return "Invalid regular expression: " + ex.Message;
        }
    }

    private sealed class Context
    {
        private readonly string _file;
        private readonly List<ProviderProfileError> _errors;

        public Context(string file, List<ProviderProfileError> errors)
        {
            _file = file;
            _errors = errors;
        }

        public void Error(string key, string message) =>
            _errors.Add(new ProviderProfileError(_file, key, message));
    }
}
