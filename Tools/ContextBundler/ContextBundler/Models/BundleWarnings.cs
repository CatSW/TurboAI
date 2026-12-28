namespace ContextBundler.Models;

internal sealed class BundleWarnings
{
    public List<string> Missing { get; } = [];
    public List<string> OutsideRoot { get; } = [];
    public List<string> SkippedBinary { get; } = [];
    /// <summary>Sottoinsieme di OutsideRoot: entry con path assoluto o radicato.</summary>
    public HashSet<string> Rooted { get; } = [];
    public List<SecretHit> Secret { get; } = [];
    public List<string> Mojibake { get; } = [];
    public List<string> LiteralControl { get; } = [];
    public List<string> Json { get; } = [];
    public List<string> MdFence { get; } = [];

    public int ExcludedCount => OutsideRoot.Count + Missing.Count + SkippedBinary.Count;

    /// <summary>Exit code della CLI: 2 se almeno una entry e' stata esclusa.</summary>
    public int ExitCode => ExcludedCount > 0 ? 2 : 0;
}

/// <summary>Avviso di possibile segreto. Non contiene mai il valore trovato.</summary>
internal sealed record SecretHit(string Path, string Type, int Line)
{
    public override string ToString() => $"{Path}: possibile {Type} (riga {Line})";
}
