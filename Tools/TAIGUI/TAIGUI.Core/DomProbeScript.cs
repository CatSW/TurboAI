// © 2026 Stefano Vesco (IK0VCK) - CatSW. All rights reserved.
#nullable enable
using System;
using System.Diagnostics.CodeAnalysis;
using System.Globalization;
using System.Text;
using System.Text.Encodings.Web;
using System.Text.Json;

namespace TAIGUI.Core;

/// <summary>
/// Calibration probe: a one-shot script that lists, in the page the user is looking at, the elements a provider profile needs
/// (file inputs, prompt inputs, buttons, download links, stop buttons, streaming hints) with a proposed stable CSS selector for each, plus the
/// helpers that turn its result into the JSON file saved by the shell. Pure and testable: the script never receives text from
/// outside, only a JSON configuration object.
/// </summary>
public static class DomProbeScript
{
    /// <summary>Value of the <c>schema</c> field of the probe result.</summary>
    public const string Schema = "taigui-probe-v1";

    /// <summary>Maximum length of the text of an element in the result.</summary>
    public const int TextMax = 80;

    /// <summary>Maximum number of elements reported per category (the real total is in <c>counts</c>).</summary>
    public const int MaxItemsPerCategory = 200;

    /// <summary>Top-level array fields of the result, in the order the summary reports them.</summary>
    public static readonly string[] Categories = ["fileInputs", "inputs", "buttons", "downloads", "stopButtons", "streamHints"];

    private const string ProbeBody = """
        var textMax = CFG.textMax;
        var maxItems = CFG.maxItems;
        var UUID = /[0-9a-f]{8}-[0-9a-f]{4}-[0-9a-f]{4}-[0-9a-f]{4}-[0-9a-f]{12}/ig;
        var TEST_ATTRS = ["data-testid", "data-test-id", "data-qa", "data-cy"];
        var KNOWN_ATTRS = ["id", "name", "type", "role", "aria-label", "aria-disabled", "aria-pressed", "aria-haspopup",
          "title", "placeholder", "accept", "multiple", "download", "contenteditable", "href"].concat(TEST_ATTRS);
        var HINTS = [
          ["stop", /\b(stop|interrupt|cancel|abort|ferma|interrompi|annulla)/i],
          ["download", /(download|scarica|export|esporta|save|salva)/i],
          ["send", /\b(send|submit|invia|invio)/i],
          ["attach", /\b(attach|upload|allega|carica|aggiungi)/i]
        ];

        var EMAIL = /[A-Za-z0-9._%+-]+@[A-Za-z0-9.-]+\.[A-Za-z]{2,}/g;
        var redact = function (value) { return String(value).replace(EMAIL, "<email>"); };
        var trunc = function (value, max) {
          var s = redact(String(value == null ? "" : value).replace(/\s+/g, " ").trim());
          return s.length > max ? s.slice(0, max - 1) + "\u2026" : s;
        };
        var tagOf = function (el) { return el.tagName.toLowerCase(); };
        var quote = function (value) {
          return "\"" + String(value).replace(/\\/g, "\\\\").replace(/"/g, "\\\"").replace(/\n/g, "\\a ") + "\"";
        };
        var looksGenerated = function (value) {
          if (!value) { return true; }
          if (/[0-9a-f]{8,}/i.test(value)) { return true; }
          if (/\d{4,}/.test(value)) { return true; }
          if (/^(radix-|headlessui-|react-|mui-|base-ui-|_r_)/i.test(value)) { return true; }
          return /[:\u00ab\u00bb]/.test(value);
        };
        var count = function (selector, el) {
          try {
            var found = document.querySelectorAll(selector);
            return { n: found.length, hit: found.length === 1 && found[0] === el };
          } catch (e) { return { n: -1, hit: false }; }
        };
        var idSelector = function (value) {
          return /^[A-Za-z][\w-]*$/.test(value) ? "#" + value : "[id=" + quote(value) + "]";
        };
        var cleanHref = function (href) {
          if (!href) { return ""; }
          if (/^blob:/i.test(href)) { return trunc(href.replace(UUID, ":uuid"), 120); }
          try {
            var u = new URL(href, document.baseURI);
            return trunc((u.origin === "null" ? u.protocol : u.origin) + u.pathname.replace(UUID, ":uuid"), 120);
          } catch (e) { return trunc(String(href).split(/[?#]/)[0], 120); }
        };
        var isVisible = function (el) {
          try {
            var style = window.getComputedStyle(el);
            if (style.display === "none" || style.visibility === "hidden") { return false; }
            return el.getClientRects().length > 0;
          } catch (e) { return false; }
        };
        var anchorSelector = function (node) {
          for (var i = 0; i < TEST_ATTRS.length; i++) {
            var v = node.getAttribute(TEST_ATTRS[i]);
            if (v && !looksGenerated(v)) { return "[" + TEST_ATTRS[i] + "=" + quote(v) + "]"; }
          }
          var id = node.getAttribute("id");
          return (id && !looksGenerated(id)) ? idSelector(id) : null;
        };
        var scoped = function (el, own) {
          var node = el.parentElement;
          for (var depth = 0; node && node !== document.documentElement && depth < 8; depth++) {
            var anchor = anchorSelector(node);
            if (anchor) {
              var combined = anchor + " " + own;
              if (count(combined, el).hit) { return combined; }
            }
            node = node.parentElement;
          }
          return null;
        };
        var structuralSelector = function (el) {
          var s = tagOf(el);
          var type = el.getAttribute("type");
          var role = el.getAttribute("role");
          if (type) { s += "[type=" + quote(type) + "]"; }
          if (role) { s += "[role=" + quote(role) + "]"; }
          if (el.hasAttribute("contenteditable")) { s += "[contenteditable=" + quote(el.getAttribute("contenteditable")) + "]"; }
          if (el.hasAttribute("download")) { s += "[download]"; }
          var href = el.getAttribute("href");
          if (href && /^blob:/i.test(href)) { s += "[href^=\"blob:\"]"; }
          return s;
        };
        var candidatesOf = function (el) {
          var list = [];
          var tag = tagOf(el);
          for (var i = 0; i < TEST_ATTRS.length; i++) {
            var t = el.getAttribute(TEST_ATTRS[i]);
            if (t) {
              list.push({ kind: TEST_ATTRS[i], selector: tag + "[" + TEST_ATTRS[i] + "=" + quote(t) + "]",
                fragile: looksGenerated(t) ? ["generated-value"] : [] });
            }
          }
          var id = el.getAttribute("id");
          if (id) { list.push({ kind: "id", selector: idSelector(id), fragile: looksGenerated(id) ? ["generated-id"] : [] }); }
          var label = el.getAttribute("aria-label");
          if (label) { list.push({ kind: "aria-label", selector: tag + "[aria-label=" + quote(label) + "]", fragile: ["localized-text"] }); }
          var name = el.getAttribute("name");
          if (name) { list.push({ kind: "name", selector: tag + "[name=" + quote(name) + "]", fragile: looksGenerated(name) ? ["generated-value"] : [] }); }
          list.push({ kind: "structural", selector: structuralSelector(el), fragile: ["structural"] });
          return list;
        };
        var proposeSelector = function (el) {
          var candidates = candidatesOf(el);
          var measured = [];
          for (var i = 0; i < candidates.length; i++) {
            var c = candidates[i];
            var m = count(c.selector, el);
            measured.push({ kind: c.kind, selector: c.selector, fragile: c.fragile, matches: m.n, hit: m.hit });
          }
          var chosen = null;
          for (var a = 0; a < measured.length && !chosen; a++) {
            if (measured[a].hit && measured[a].fragile.indexOf("generated-id") < 0 && measured[a].fragile.indexOf("generated-value") < 0) { chosen = measured[a]; }
          }
          if (!chosen) {
            for (var b = 0; b < measured.length && !chosen; b++) {
              if (measured[b].fragile.indexOf("generated-id") >= 0 || measured[b].fragile.indexOf("generated-value") >= 0) { continue; }
              var s = scoped(el, measured[b].selector);
              if (s) {
                chosen = { kind: measured[b].kind + "+scope", selector: s, fragile: measured[b].fragile.slice(), matches: 1, hit: true };
              }
            }
          }
          if (!chosen) {
            for (var d = 0; d < measured.length && !chosen; d++) {
              if (measured[d].fragile.indexOf("generated-id") < 0 && measured[d].fragile.indexOf("generated-value") < 0) { chosen = measured[d]; }
            }
          }
          if (!chosen) { chosen = measured[measured.length - 1]; }
          var fragile = chosen.fragile.slice();
          if (!chosen.hit) { fragile.push("not-unique"); }
          var alternatives = [];
          for (var k = 0; k < measured.length && alternatives.length < 4; k++) {
            if (measured[k].selector !== chosen.selector) {
              alternatives.push({ kind: measured[k].kind, selector: redact(measured[k].selector), matches: measured[k].matches });
            }
          }
          return { kind: chosen.kind, selector: chosen.selector, matches: chosen.matches, unique: chosen.hit, fragile: fragile, alternatives: alternatives };
        };
        var collectAttrs = function (el) {
          var attrs = {};
          for (var i = 0; i < KNOWN_ATTRS.length; i++) {
            var name = KNOWN_ATTRS[i];
            if (el.hasAttribute(name)) {
              var raw = el.getAttribute(name);
              attrs[name] = (name === "href") ? cleanHref(raw) : trunc(raw, 60);
            }
          }
          var extra = 0;
          for (var j = 0; j < el.attributes.length && extra < 6; j++) {
            var attr = el.attributes[j];
            if (attr.name.indexOf("data-") === 0 && !(attr.name in attrs)) {
              attrs[attr.name] = looksGenerated(attr.value) ? "<generated>" : trunc(attr.value, 60);
              extra++;
            }
          }
          return attrs;
        };
        var textOf = function (el) {
          var raw = (typeof el.innerText === "string") ? el.innerText : el.textContent;
          return trunc(raw, textMax);
        };
        var hintsOf = function (el) {
          var probe = [el.getAttribute("aria-label"), el.getAttribute("title"), el.getAttribute("data-testid"), textOf(el)].join(" ");
          var found = [];
          for (var i = 0; i < HINTS.length; i++) {
            if (HINTS[i][1].test(probe)) { found.push(HINTS[i][0]); }
          }
          return found;
        };
        var describe = function (el, withText) {
          var sel = proposeSelector(el);
          var rect = el.getBoundingClientRect();
          var rec = {
            tag: tagOf(el),
            selector: redact(sel.selector),
            selectorKind: sel.kind,
            matches: sel.matches,
            unique: sel.unique,
            fragile: sel.fragile,
            attrs: collectAttrs(el),
            visible: isVisible(el),
            disabled: !!el.disabled || el.getAttribute("aria-disabled") === "true",
            size: [Math.round(rect.width), Math.round(rect.height)]
          };
          if (sel.alternatives.length > 0) { rec.alternatives = sel.alternatives; }
          if (withText) {
            rec.text = textOf(el);
            var hints = hintsOf(el);
            if (hints.length > 0) { rec.hints = hints; }
          }
          return rec;
        };
        var queryAll = function (selector) {
          try { return Array.prototype.slice.call(document.querySelectorAll(selector)); } catch (e) { return []; }
        };
        var visibleFirst = function (elements) {
          var shown = [];
          var hidden = [];
          for (var i = 0; i < elements.length; i++) { (isVisible(elements[i]) ? shown : hidden).push(elements[i]); }
          return shown.concat(hidden);
        };
        var report = function (elements, withText, decorate) {
          var ordered = visibleFirst(elements);
          var items = [];
          for (var i = 0; i < ordered.length && items.length < maxItems; i++) {
            var rec = describe(ordered[i], withText);
            if (decorate) { decorate(rec, ordered[i]); }
            items.push(rec);
          }
          return items;
        };

        var fileInputs = queryAll("input[type=\"file\"]");
        var inputs = queryAll("textarea, [contenteditable=\"\"], [contenteditable=\"true\"], [contenteditable=\"plaintext-only\"], [role=\"textbox\"]")
          .filter(function (el) { return !(el.parentElement && el.parentElement.closest("[contenteditable=\"true\"]")); });
        var allButtons = queryAll("button, [role=\"button\"], input[type=\"submit\"], input[type=\"button\"]");
        var buttons = allButtons.filter(function (el) {
          return el.hasAttribute("aria-label") || el.hasAttribute("type") || el.hasAttribute("id") ||
            TEST_ATTRS.some(function (name) { return el.hasAttribute(name); });
        });
        var stopButtons = allButtons.filter(function (el) { return hintsOf(el).indexOf("stop") >= 0; });
        var downloads = queryAll("a[download], a[href^=\"blob:\"]");
        var STREAM_NAME = /(stream|busy|generat|loading|progress|pending|thinking)/i;
        var STREAM_VALUE = /^(stream|streaming|loading|busy|generating|thinking|pending|in-progress)$/i;
        var streamHintEls = [];
        var streamMatches = [];
        var streamPairs = [];
        var everything = document.querySelectorAll("*");
        for (var e = 0; e < everything.length && streamHintEls.length < 60; e++) {
          var node = everything[e];
          var matched = [];
          var pairs = [];
          for (var a = 0; a < node.attributes.length; a++) {
            var an = node.attributes[a].name;
            var av = node.attributes[a].value;
            if (an === "class" || an === "style" || an === "d" || an === "viewBox") { continue; }
            if (STREAM_NAME.test(an) || ((an.indexOf("data-") === 0 || an.indexOf("aria-") === 0) && STREAM_VALUE.test(av))) {
              matched.push(an + "=" + trunc(av, 40));
              pairs.push({ name: an, value: av });
            }
          }
          if (matched.length > 0) { streamHintEls.push(node); streamMatches.push(matched); streamPairs.push(pairs); }
        }

        var inputItems = report(inputs, false, function (rec, el) {
          rec.kind = (tagOf(el) === "textarea") ? "textarea" : (el.hasAttribute("contenteditable") ? "contenteditable" : "role-textbox");
        });

        var stopItems = report(stopButtons, true);
        var anyStopVisible = false;
        for (var s = 0; s < stopItems.length; s++) { if (stopItems[s].visible) { anyStopVisible = true; } }

        var active = document.activeElement;
        return JSON.stringify({
          schema: CFG.schema,
          meta: {
            url: cleanHref(location.href),
            readyState: document.readyState,
            timestamp: new Date().toISOString(),
            viewport: [window.innerWidth, window.innerHeight],
            frames: window.frames.length,
            activeElement: active ? tagOf(active) : null,
            visibleStopButton: anyStopVisible,
            userAgent: navigator.userAgent
          },
          counts: {
            fileInputs: fileInputs.length,
            inputs: inputs.length,
            buttons: buttons.length,
            downloads: downloads.length,
            stopButtons: stopButtons.length,
            streamHints: streamHintEls.length
          },
          fileInputs: report(fileInputs, false),
          inputs: inputItems,
          buttons: report(buttons, true),
          downloads: report(downloads, true),
          stopButtons: stopItems,
          streamHints: streamHintEls.map(function (el, i) {
            var rec = describe(el, false);
            rec.matchedAttrs = streamMatches[i];
            rec.attrSelectors = streamPairs[i].slice(0, 3).map(function (pair) {
              var attrSelector = "[" + pair.name + "=" + quote(pair.value) + "]";
              return { selector: redact(attrSelector), matches: count(attrSelector, el).n };
            });
            return rec;
          })
        });
        """;

    /// <summary>
    /// The probe script, for <c>ExecuteScriptAsync</c>. It returns a JSON string (<see cref="Schema"/>) with <c>meta</c>,
    /// <c>counts</c> and the arrays listed in <see cref="Categories"/>; every element carries tag, proposed selector (data-testid,
    /// id, aria-label, name, structural, with the number of matches and the fragility reasons), useful attributes, visibility and,
    /// for buttons and links, the text cut at <see cref="TextMax"/> characters. The content typed in the prompt input is never read, and e-mail addresses are replaced by <c>&lt;email&gt;</c> everywhere.
    /// </summary>
    public static string Build()
    {
        string config = JsonSerializer.Serialize(new
        {
            schema = Schema,
            textMax = TextMax,
            maxItems = MaxItemsPerCategory,
        });

        return "(function () {\nvar CFG = " + config + ";\n" + ProbeBody + "\n})();";
    }

    /// <summary>
    /// Turns the raw value returned by <c>ExecuteScriptAsync</c> (the JSON literal of the string the script returned) into the JSON
    /// text of the probe. Returns null for an empty or <c>null</c> result.
    /// </summary>
    public static string? UnwrapResult(string? raw)
    {
        if (string.IsNullOrWhiteSpace(raw))
        {
            return null;
        }

        string trimmed = raw.Trim();
        if (trimmed == "null")
        {
            return null;
        }

        if (trimmed[0] != '"')
        {
            return trimmed;
        }

        try
        {
            return JsonSerializer.Deserialize<string>(trimmed);
        }
        catch (JsonException)
        {
            return null;
        }
    }

    /// <summary>
    /// Validates the probe JSON (object, right <see cref="Schema"/>, every category present as an array) and returns it
    /// indented (LF, accented characters kept) together with a one-line Italian summary of the counts.
    /// </summary>
    public static bool TryFormat(string? json, [NotNullWhen(true)] out string? formatted, [NotNullWhen(true)] out string? summary)
    {
        formatted = null;
        summary = null;
        if (string.IsNullOrWhiteSpace(json))
        {
            return false;
        }

        try
        {
            using JsonDocument document = JsonDocument.Parse(json);
            JsonElement root = document.RootElement;
            if (root.ValueKind != JsonValueKind.Object
                || !root.TryGetProperty("schema", out JsonElement schema)
                || schema.ValueKind != JsonValueKind.String
                || schema.GetString() != Schema)
            {
                return false;
            }

            int[] counts = new int[Categories.Length];
            for (int i = 0; i < Categories.Length; i++)
            {
                if (!root.TryGetProperty(Categories[i], out JsonElement array) || array.ValueKind != JsonValueKind.Array)
                {
                    return false;
                }

                counts[i] = array.GetArrayLength();
            }

            formatted = JsonSerializer.Serialize(root, new JsonSerializerOptions
            {
                WriteIndented = true,
                Encoder = JavaScriptEncoder.UnsafeRelaxedJsonEscaping,
            }).ReplaceLineEndings("\n");
            summary = string.Create(
                CultureInfo.InvariantCulture,
                $"input file {counts[0]}, campi di testo {counts[1]}, pulsanti {counts[2]}, download {counts[3]}, stop {counts[4]}, indizi streaming {counts[5]}");
            return true;
        }
        catch (JsonException)
        {
            return false;
        }
    }

    /// <summary>
    /// File name of a probe: <c>&lt;profile&gt;-&lt;yyyyMMdd-HHmmss&gt;.json</c>. Anything but letters, digits, '.', '_' and '-'
    /// in the profile name becomes '-' (runs collapsed, ends trimmed); an empty result gives <c>no-profile</c>.
    /// </summary>
    public static string BuildFileName(string? profileName, DateTimeOffset moment)
    {
        var name = new StringBuilder();
        foreach (char c in profileName ?? string.Empty)
        {
            bool keep = char.IsAsciiLetterOrDigit(c) || c is '.' or '_' or '-';
            char next = keep ? c : '-';
            if (next == '-' && name.Length > 0 && name[^1] == '-')
            {
                continue;
            }

            name.Append(next);
        }

        string safe = name.ToString().Trim('-', '.');
        if (safe.Length == 0)
        {
            safe = "no-profile";
        }

        return safe + "-" + moment.ToString("yyyyMMdd-HHmmss", CultureInfo.InvariantCulture) + ".json";
    }
}
