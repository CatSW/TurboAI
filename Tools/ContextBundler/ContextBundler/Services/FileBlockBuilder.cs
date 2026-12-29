using System.Security.Cryptography;
using System.Text;
using ContextBundler.Models;

namespace ContextBundler.Services;

internal static class FileBlockBuilder
{
    /// <summary>Elabora una singola entry: legge il file, applica gli estratti a
    /// range se richiesti, esegue le diagnostiche (secret/mojibake/control/json/
    /// fence) e costruisce il blocco &lt;&lt;&lt;FILE...&gt;&gt;&gt; da inserire nel
    /// bundle. Ritorna null se la entry esce da rootPath, o se il file e'
    /// mancante o binario (gia' registrato in warnings), senza produrre alcun
    /// blocco per quella entry.</summary>
    public static ProcessedFile? Build(string rootPath, string rawEntry, BundleWarnings warnings, Action<string> log)
    {
        var (rel, ranges) = EntryParser.Parse(rawEntry);

        // Unico controllo di contenimento, prima di qualsiasi accesso al file.
        if (!TryResolveInsideRoot(rootPath, rel, out var fullPath))
        {
            warnings.OutsideRoot.Add(rawEntry);
            if (Path.IsPathRooted(rel))
                warnings.Rooted.Add(rawEntry);
            return null;
        }

        if (!File.Exists(fullPath))
        {
            warnings.Missing.Add(rawEntry);
            return null;
        }

        var bytes = File.ReadAllBytes(fullPath);
        if (FileTypeClassifier.IsLikelyBinary(bytes))
        {
            warnings.SkippedBinary.Add(rawEntry);
            return null;
        }

        var ext = Path.GetExtension(fullPath);
        _ = FileTypeClassifier.GetLanguage(ext); // calcolato per parita' col codice originale, non ancora usato nel blocco

        var pathAttr = rel.Replace('\\', '/');
        var label = pathAttr;

        // Lettura sempre in UTF-8 esplicito, stesso path sia per file interi sia per estratti a
        // range: nessuna doppia conversione tra lettura del sorgente e scrittura del bundle
        // (sezione 2.3).
        var (sourceBytes, hasBom) = EncodingDiagnostics.StripBom(bytes);
        var fullText = Encoding.UTF8.GetString(sourceBytes);

        string content;
        string? rangeLabel = null;

        if (ranges.Count > 0)
        {
            // Ogni elemento porta con se' il terminatore originale ("" solo per l'ultimo).
            var (allLines, terminators) = SplitLines(fullText);
            var clamped = new List<(int From, int To)>();

            foreach (var r in ranges)
            {
                var from = Math.Max(1, r.Start);
                var to = Math.Min(allLines.Count, r.End);
                if (from != r.Start || to != r.End)
                    log($"Attenzione: range richiesto {r.Start}-{r.End} per {label} troncato a {from}-{to} (file di {allLines.Count} righe)");
                if (from > to)
                    continue; // fuori dai limiti del file, salto questo segmento
                clamped.Add((from, to));
            }

            var builder = new StringBuilder();
            (int From, int To)? prev = null;
            foreach (var (from, to) in clamped)
            {
                if (prev is (int pFrom, int pTo))
                {
                    // Separatore tra segmenti: il terminatore originale dell'ultima riga emessa.
                    var separator = terminators[pTo - 1].Length > 0 ? terminators[pTo - 1] : Environment.NewLine;
                    builder.Append(separator);
                    if (from > pTo + 1)
                        builder.Append($">>>> [righe {pTo + 1}-{from - 1} omesse] <<<<").Append(separator);
                }

                var segment = new StringBuilder();
                for (var i = from - 1; i < to; i++)
                {
                    segment.Append(allLines[i]);
                    if (i < to - 1)
                        segment.Append(terminators[i]);
                }

                var segmentText = segment.ToString();
                SecretScanner.Scan(pathAttr, segmentText, from, warnings);
                builder.Append(segmentText);
                prev = (from, to);
            }

            content = builder.ToString();
            rangeLabel = string.Join(", ", clamped.Select(r => $"{r.From}-{r.To}"));
            label += $" (righe {rangeLabel} di {allLines.Count})";
        }
        else
        {
            content = fullText;
            SecretScanner.Scan(pathAttr, content, 1, warnings);
        }

        if (EncodingDiagnostics.HasMojibake(content))
            warnings.Mojibake.Add(label);

        if (LiteralControlSequenceScanner.HasLiteralControlSequences(content))
            warnings.LiteralControl.Add(label);

        // T2.2: validazione JSON prima/dopo l'inclusione nel bundle, solo per file
        // .json. "Prima" e' il testo sorgente cosi' come letto dal file (fullText);
        // "dopo" e' esattamente il contenuto che finira' tra i delimitatori
        // <<<FILE ...>>> / <<<END FILE>>> (content, identico a quanto usato per
        // l'hash subito sotto).
        string? jsonParseBefore = null;
        string? jsonParseAfter = null;
        var isJsonFile = FileTypeClassifier.IsJsonFile(ext);
        if (isJsonFile)
        {
            jsonParseBefore = JsonValidator.TryParse(fullText, out var beforeError) ? "ok" : $"invalid ({beforeError})";
            // Senza range content e' fullText: il secondo parse darebbe lo stesso esito.
            jsonParseAfter = ranges.Count == 0
                ? jsonParseBefore
                : JsonValidator.TryParse(content, out var afterError) ? "ok" : $"invalid ({afterError})";
            if (jsonParseBefore != "ok" || jsonParseAfter != "ok")
                warnings.Json.Add($"{label}: json_parse_before={jsonParseBefore}, json_parse_after={jsonParseAfter}");
        }

        // T2.3: conteggio dei marcatori di fence Markdown, solo per file .md.
        if (FileTypeClassifier.IsMarkdownFile(ext))
        {
            var fenceCount = MarkdownFenceScanner.CountFenceMarkers(content);
            if (fenceCount % 2 != 0)
                warnings.MdFence.Add($"{label}: {fenceCount} marcatori fence trovati (numero dispari, possibile fence non chiuso)");
        }

        // Hash e lunghezza sono calcolati sul contenuto UTF-8 effettivamente inserito nel bundle.
        var contentBytes = Encoding.UTF8.GetBytes(content);
        var sha256 = Convert.ToHexString(SHA256.HashData(contentBytes)).ToLowerInvariant();

        var linesAttr = rangeLabel is null ? "" : $" lines=\"{rangeLabel}\"";
        var jsonAttr = isJsonFile
            ? $" json_parse_before=\"{jsonParseBefore}\" json_parse_after=\"{jsonParseAfter}\""
            : "";

        var fileBlock = new StringBuilder();
        fileBlock.Append($"<<<FILE path=\"{pathAttr}\" bytes=\"{contentBytes.Length}\" sha256=\"{sha256}\"{linesAttr}{jsonAttr}>>>");
        fileBlock.Append(Environment.NewLine);
        fileBlock.Append(content);
        fileBlock.Append(Environment.NewLine);
        fileBlock.Append("<<<END FILE>>>");
        fileBlock.Append(Environment.NewLine);
        fileBlock.Append(Environment.NewLine);

        return new ProcessedFile
        {
            Rel = rel,
            FileBlockText = fileBlock.ToString(),
            ContentBytesLength = contentBytes.Length,
            HadBom = hasBom,
        };
    }

    /// <summary>Divide il testo in righe conservando per ciascuna il terminatore
    /// originale. Il numero di righe coincide con quello di uno Split su CRLF/CR/LF.</summary>
    private static (List<string> Lines, List<string> Terminators) SplitLines(string text)
    {
        var lines = new List<string>();
        var terminators = new List<string>();
        var start = 0;

        for (var i = 0; i < text.Length; i++)
        {
            if (text[i] is not ('\r' or '\n'))
                continue;

            var length = text[i] == '\r' && i + 1 < text.Length && text[i + 1] == '\n' ? 2 : 1;
            lines.Add(text[start..i]);
            terminators.Add(text.Substring(i, length));
            i += length - 1;
            start = i + 1;
        }

        lines.Add(text[start..]);
        terminators.Add(string.Empty);
        return (lines, terminators);
    }

    /// <summary>Risolve rel rispetto a rootPath e rifiuta path radicati o che
    /// escono dalla root. Controllo solo lessicale: junction e symlink interni
    /// alla root non vengono risolti.</summary>
    private static bool TryResolveInsideRoot(string rootPath, string rel, out string fullPath)
    {
        fullPath = string.Empty;
        if (Path.IsPathRooted(rel))
            return false;

        var root = Path.GetFullPath(rootPath);
        var candidate = Path.GetFullPath(Path.Combine(root, rel));
        var relative = Path.GetRelativePath(root, candidate);

        if (Path.IsPathRooted(relative)
            || relative == ".."
            || relative.StartsWith(".." + Path.DirectorySeparatorChar, StringComparison.Ordinal))
            return false;

        fullPath = candidate;
        return true;
    }
}
