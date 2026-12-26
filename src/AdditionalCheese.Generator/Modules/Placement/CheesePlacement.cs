using System.Text.Encodings.Web;
using System.Text.Json;
using System.Text.Json.Serialization;
using AdditionalCheese.Generator.Catalog;
using Mutagen.Bethesda.Plugins;

namespace AdditionalCheese.Generator.Modules.Placement;

/// <summary>Un fromage posé dans le monde. Position en unités de jeu, rotation en radians, comme dans une référence.</summary>
/// <param name="Id">Clé stable du registre de FormID : cellule, objet voisin qui a servi de repère, rang autour de lui.</param>
/// <param name="Owner">Propriétaire repris des objets voisins ; nul quand la cellule décide.</param>
/// <param name="Hold">Châtellerie où le fromage est posé.</param>
/// <param name="Place">Type de lieu : auberge, ferme, palais…</param>
/// <param name="Support">EditorID du meuble qui porte le fromage.</param>
internal sealed record CheesePlacement(
    string Id,
    string Cheese,
    CheeseVariant Variant,
    string Cell,
    float[] Position,
    float[] Rotation,
    string? Owner,
    int? OwnerRank,
    string Hold,
    string Place,
    string Support)
{
    [JsonIgnore]
    public FormKey CellKey => FormKey.Factory(Cell);

    [JsonIgnore]
    public FormKey? OwnerKey => Owner is null ? null : FormKey.Factory(Owner);
}

/// <summary>Lit et écrit une liste de placements : une ligne par fromage, pour des différences lisibles.</summary>
internal static class PlacementFile
{
    private static readonly JsonSerializerOptions Format = new()
    {
        PropertyNamingPolicy = JsonNamingPolicy.SnakeCaseLower,
        DefaultIgnoreCondition = JsonIgnoreCondition.WhenWritingNull,
        Encoder = JavaScriptEncoder.UnsafeRelaxedJsonEscaping,
        Converters = { new JsonStringEnumConverter(JsonNamingPolicy.SnakeCaseLower) },
    };

    public static IReadOnlyList<CheesePlacement> Read(string path) =>
        File.Exists(path)
            ? JsonSerializer.Deserialize<List<CheesePlacement>>(File.ReadAllText(path), Format)!
            : throw new GeneratorException($"Placements absents : {path}");

    public static void Write(string path, IEnumerable<CheesePlacement> placements) =>
        File.WriteAllText(path, $"[\n{string.Join(",\n", placements.Select(p => JsonSerializer.Serialize(p, Format)))}\n]\n");
}
