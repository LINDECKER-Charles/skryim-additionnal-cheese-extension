using Mutagen.Bethesda.Plugins;

namespace AdditionalCheese.Placement.World;

/// <summary>Cellule et son contexte. <paramref name="Grid"/> et <paramref name="Worldspace"/> sont nuls en intérieur.</summary>
internal sealed record CellInfo(FormKey Key, string? EditorId, FormKey? Worldspace, (int X, int Y)? Grid, FormKey? Location, FormKey? Owner)
{
    public const float Side = 4096;

    public List<PlacedThing> Things { get; } = [];

    /// <summary>Destinations des portes : cellules rejointes par un téléporteur.</summary>
    public HashSet<FormKey> DoorsTo { get; } = [];

    /// <summary>Hauteurs du relief, 33 × 33 points par lignes ; nul sans relief propre.</summary>
    public float[]? Heights { get; set; }

    public static (int X, int Y) GridOf(float x, float y) => ((int)MathF.Floor(x / Side), (int)MathF.Floor(y / Side));
}

/// <summary>Monde extérieur : une ville close a Bordeciel pour <paramref name="Parent"/>.</summary>
internal sealed record WorldInfo(string? EditorId, FormKey? Location, FormKey? Parent);

internal sealed record LocationInfo(string EditorId, FormKey? Parent, IReadOnlyList<FormKey> Keywords);
