using System.Text.Json;
using System.Text.Json.Serialization;
using AdditionalCheese.Generator.Catalog;

namespace AdditionalCheese.Generator.Modules.Items;

/// <summary>
/// Contenu de <c>effets.json</c>. Les valeurs y sont définitives, variante par variante : le générateur et la planche les
/// lisent sans rien recalculer.
/// </summary>
internal sealed record FoodCatalog(
    [property: JsonPropertyName("familles")] IReadOnlyDictionary<string, string> Families,
    [property: JsonPropertyName("sante")] string RestoreHealth,
    [property: JsonPropertyName("satiete")] IReadOnlyDictionary<string, string> Hunger,
    [property: JsonPropertyName("effets")] IReadOnlyDictionary<string, EffectSheet> Effects,
    [property: JsonPropertyName("fromages")] IReadOnlyDictionary<string, FoodSheet> Foods)
{
    private static readonly JsonSerializerOptions Format = new() { UnmappedMemberHandling = JsonUnmappedMemberHandling.Disallow };

    public static FoodCatalog Load(RepoPaths paths)
    {
        var path = Path.Combine(paths.Catalog, "effets.json");
        return JsonSerializer.Deserialize<FoodCatalog>(File.ReadAllText(path), Format)
            ?? throw new GeneratorException($"{path} est vide.");
    }

    public ServingSheet Serving(Cheese cheese, CheeseVariant variant) =>
        Foods.TryGetValue(cheese.Id, out var food) && food.Servings.TryGetValue(variant, out var serving)
            ? serving
            : throw new GeneratorException($"effets.json ne décrit pas {cheese.EditorId(variant)}.");
}

/// <summary>
/// Un effet du mod. Sa mécanique est l'une des cinq : effet vanilla repris tel quel, valeur d'acteur modifiée, perk
/// temporaire, lumière ou vision nocturne.
/// </summary>
internal sealed record EffectSheet(
    [property: JsonPropertyName("famille")] string Family,
    [property: JsonPropertyName("libelle")] string Label,
    [property: JsonPropertyName("affichage")] string Display,
    [property: JsonPropertyName("nom")] string Name,
    [property: JsonPropertyName("description")] string Description,
    [property: JsonPropertyName("editorId")] string? EditorId = null,
    [property: JsonPropertyName("vanilla")] string? Vanilla = null,
    [property: JsonPropertyName("valeur")] string? ActorValue = null,
    [property: JsonPropertyName("motCle")] string? Keyword = null,
    [property: JsonPropertyName("malus")] bool Detrimental = false,
    [property: JsonPropertyName("pourcent")] bool Fraction = false,
    [property: JsonPropertyName("perk")] PerkSheet? Perk = null,
    [property: JsonPropertyName("lumiere")] LightSheet? Light = null,
    [property: JsonPropertyName("vision")] VisionSheet? Vision = null);

/// <summary>Perk accordé le temps de l'effet. <c>Tab</c> est l'onglet de conditions qui porte sur l'adversaire.</summary>
internal sealed record PerkSheet(
    [property: JsonPropertyName("editorId")] string EditorId,
    [property: JsonPropertyName("point")] string EntryPoint,
    [property: JsonPropertyName("facteur")] float Factor,
    [property: JsonPropertyName("onglets")] byte TabCount,
    [property: JsonPropertyName("onglet")] byte Tab = 0,
    [property: JsonPropertyName("motCle")] string? Keyword = null);

/// <summary>Lumière portée et l'art qui la suit, comme le sort Lueur de bougie.</summary>
internal sealed record LightSheet(
    [property: JsonPropertyName("source")] string Source,
    [property: JsonPropertyName("art")] string Art);

/// <summary>Vision nocturne tenue par un script. <c>State</c> est la variable où les pouvoirs du jeu notent la leur.</summary>
internal sealed record VisionSheet(
    [property: JsonPropertyName("script")] string Script,
    [property: JsonPropertyName("image")] string Image,
    [property: JsonPropertyName("etat")] string State);

internal sealed record FoodSheet(
    [property: JsonPropertyName("clin")] string Wink,
    [property: JsonPropertyName("variantes")] IReadOnlyDictionary<string, ServingSheet> RawServings)
{
    [JsonIgnore]
    public IReadOnlyDictionary<CheeseVariant, ServingSheet> Servings { get; } =
        RawServings.ToDictionary(p => Enum.Parse<CheeseVariant>(p.Key, ignoreCase: true), p => p.Value);
}

internal sealed record ServingSheet(
    [property: JsonPropertyName("nom")] string Name,
    [property: JsonPropertyName("poids")] float Weight,
    [property: JsonPropertyName("prix")] uint Value,
    [property: JsonPropertyName("sante")] int Health,
    [property: JsonPropertyName("satiete")] string Hunger,
    [property: JsonPropertyName("effets")] IReadOnlyList<DoseSheet> Doses);

/// <summary>Durée en secondes. Un effet à perk n'a pas de magnitude ; un effet instantané n'a ni l'une ni l'autre.</summary>
internal sealed record DoseSheet(
    [property: JsonPropertyName("effet")] string Effect,
    [property: JsonPropertyName("magnitude")] int Magnitude = 0,
    [property: JsonPropertyName("duree")] int Duration = 0);
