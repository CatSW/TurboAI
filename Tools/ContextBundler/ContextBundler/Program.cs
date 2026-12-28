// dotnet run -- <rootPath> <inputFile.md> [outputFile.md] [--stdout] [--base64]
//
// inputFile.md: elenco righe, una per entry:
//   src/MyLibrary/Class1.cs                     -> intero file
//   src/MyLibrary/Class1.cs:120-180             -> solo le righe 120-180
//   src/MyLibrary/Class1.cs:63-82,133-152       -> piu' estratti non contigui dallo stesso file
// Righe vuote, righe che iniziano con '#' e bullet ('-', '*') vengono ignorati/normalizzati.
//
// --stdout: scrive il bundle su stdout invece che su file (utile per pipe, es. | Set-Clipboard).
//           I messaggi di stato vanno su stderr per non sporcare l'output.
//
// --base64: scrive l'output finale (file o stdout) come stringa base64 del bundle invece del testo UTF-8.
//           Compatibile con --stdout.
//
// Env session override (T4.2):
//   TURBOAI_CONTEXTBUNDLER_OUTPUT_BASE64=true|false
//   Precedence: CLI --base64 > env session > default false.
//   Propagated to child processes via process environment (no persistence).
//
// smart-ass mode: se lanciato senza argomenti posizionali, seleziona il file
// context-request*.md piu' recente nella directory corrente e genera automaticamente
// context-out-<desc>.md, dove <desc> e' la parte del nome successiva a "context-request-".
//
// Exit code: 0 ok; 1 errore d'uso o input non trovato; 2 bundle scritto ma con
// entry escluse (fuori root, assolute, mancanti, binarie).
//
// T3.2-prep: logica applicativa spostata in Cli/, Constants/, Models/, Services/
// (vedi Services/BundleGenerator.cs per l'orchestrazione); questo file resta
// l'unico con top-level statements, limitato a parsing CLI e I/O.
//
// T8.1_Estemporaneo: se il file di request e' una richiesta start-session
// (context-request-start-session-*.md), il bundle riceve in coda un blocco
// <session_directive> con testo e enable/disable letti da appsettings.json
// (creato con default se assente; fallback cablato solo se config invalida).
using ContextBundler.Cli;
using ContextBundler.Constants;
using ContextBundler.Services;

bool toStdout = args.Contains("--stdout");
bool cliBase64 = args.Contains("--base64");
var positional = args.Where(a => a is not "--stdout" and not "--base64").ToArray();

// T4.2: resolve effective base64 mode with precedence CLI > env > default
bool toBase64;
string base64Source;
if (cliBase64)
{
    toBase64 = true;
    base64Source = "cli";
}
else
{
    var envVal = Environment.GetEnvironmentVariable("TURBOAI_CONTEXTBUNDLER_OUTPUT_BASE64");
    if (!string.IsNullOrWhiteSpace(envVal) &&
        bool.TryParse(envVal.Trim(), out var envBool))
    {
        toBase64 = envBool;
        base64Source = "env";
    }
    else
    {
        toBase64 = false;
        base64Source = "default";
    }
}

if (positional.Length == 0)
{
    var resolved = SmartAssFileResolver.TryResolve(Console.Error.WriteLine);
    if (resolved is null)
        return 1;
    positional = resolved;
}

if (positional.Length < 2)
{
    Console.Error.WriteLine("Uso: dotnet run -- <rootPath> <inputFile.md> [outputFile.md] [--stdout] [--base64]");
    return 1;
}

var rootPath = Path.GetFullPath(positional[0]);
var inputFile = positional[1];
var outputFile = positional.Length > 2 ? positional[2] : Path.Combine(rootPath, "context_bundle.md");

void Log(string msg)
{
    // se il bundle esce su stdout, i messaggi di stato vanno su stderr per non sporcare la pipe
    if (toStdout)
        Console.Error.WriteLine(msg);
    else
        Console.WriteLine(msg);
}

Log($"ContextBundler output mode: base64={toBase64} (source={base64Source})");

if (!File.Exists(inputFile))
{
    Console.Error.WriteLine($"File di input non trovato: {inputFile}");
    return 1;
}

var entries = File.ReadAllLines(inputFile)
    .Select(l => l.Trim())
    .Where(l => l.Length > 0 && !l.StartsWith('#'))
    .Select(l => l.TrimStart('-', '*', ' ').Trim())
    .Where(l => l.Length > 0)
    .Distinct()
    .ToList();

// T8.1_Estemporaneo: Enabled + DirectiveLines da appsettings.json (creato con default se assente).
// Fallback testo cablato solo se config manca/malformata/vuota.
var (sessionDirectiveEnabled, sessionDirectiveLines) = SessionDirectiveConfig.Load(Log);

var result = BundleGenerator.Generate(
    rootPath,
    Path.GetFileName(inputFile),
    entries,
    Log,
    toBase64,
    sessionDirectiveEnabled,
    sessionDirectiveLines);

if (toStdout)
    Console.Out.Write(result.BundleText);
else
    File.WriteAllText(outputFile, result.BundleText, new System.Text.UTF8Encoding(false));

Log($"Bundle generato{(toStdout ? " (stdout)" : $": {outputFile}")} ({result.IncludedCount}/{result.TotalEntries} entry incluse, {result.TotalBytes / 1024.0:F1} KB){(result.ToBase64 ? " [base64]" : "")}");

if (result.TotalBytes > BundleFormatConstants.SizeWarningBytes)
    Log($"Attenzione: bundle sopra {BundleFormatConstants.SizeWarningBytes / 1024} KB, valuta di ridurre la lista o usare estratti mirati.");

var w = result.Warnings;

if (w.OutsideRoot.Count > 0)
{
    Log("Entry rifiutate perché fuori da rootPath (file non aperti):");
    foreach (var o in w.OutsideRoot)
        Log($"  - {o}");
}

if (w.Missing.Count > 0)
{
    Log("File non trovati (verifica i path relativi a rootPath):");
    foreach (var m in w.Missing)
        Log($"  - {m}");
}

if (w.SkippedBinary.Count > 0)
{
    Log("File binari esclusi automaticamente:");
    foreach (var b in w.SkippedBinary)
        Log($"  - {b}");
}

if (w.Secret.Count > 0)
{
    Log("Possibili dati sensibili nel bundle (verifica prima di incollarlo in chat):");
    foreach (var s in w.Secret)
        Log($"  - {s}");
}

if (w.Mojibake.Count > 0)
{
    Log("Possibili sequenze di mojibake rilevate (UTF-8 riletto con encoding errato), verifica manuale consigliata:");
    foreach (var m in w.Mojibake)
        Log($"  - {m}");
}

if (w.LiteralControl.Count > 0)
{
    Log("Sequenze di controllo letterali (\\r \\n \\t) rilevate in code span, contenuto non alterato:");
    foreach (var l in w.LiteralControl)
        Log($"  - {l}");
}

if (w.Json.Count > 0)
{
    Log("File .json con validazione JSON fallita (prima e/o dopo l'inclusione nel bundle):");
    foreach (var j in w.Json)
        Log($"  - {j}");
}

if (w.MdFence.Count > 0)
{
    Log("File .md con possibile fence Markdown non chiuso (numero dispari di marcatori):");
    foreach (var f in w.MdFence)
        Log($"  - {f}");
}

return w.ExitCode;
