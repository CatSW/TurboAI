// © 2026 Stefano Vesco (IK0VCK) - CatSW. All rights reserved.
#nullable enable
using System.Collections.Generic;

namespace TAIGUI.Core;

/// <summary>A downloaded artifact waiting in the pending folder for the user's decision.</summary>
/// <param name="Path">Full path of the file in the pending folder (its file name is the original one).</param>
/// <param name="Kind">Kind recognised by <see cref="ArtifactClassifier"/>.</param>
/// <param name="SizeBytes">Size of the downloaded file.</param>
/// <param name="Entries">Entry names of a ZIP (names only, never extracted); empty for other kinds.</param>
public sealed record PendingArtifact(
    string Path,
    ArtifactKind Kind,
    long SizeBytes,
    IReadOnlyList<string> Entries);
