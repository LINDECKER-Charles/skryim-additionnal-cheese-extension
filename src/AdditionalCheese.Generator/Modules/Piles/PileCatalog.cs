using System.Text.Json;
using AdditionalCheese.Generator.Catalog;
using AdditionalCheese.Generator.Plugin;
using Mutagen.Bethesda.Plugins;
using Mutagen.Bethesda.Strings;

namespace AdditionalCheese.Generator.Modules.Piles;

/// <summary>Mot laissé près d'un tas, par langue : titre et paragraphes.</summary>
internal sealed record PileNote(IReadOnlyDictionary<Language, string> Title, IReadOnlyDictionary<Language, IReadOnlyList<string>> Text);

/// <summary>Un tas voulu : où, de quels fromages, avec quel mot.</summary>
/// <param name="Foot">Point du sol au milieu du tas, en unités de jeu.</param>
internal sealed record Pile(string Id, FormKey Cell, float[] Foot, IReadOnlyDictionary<string, int> Cheeses, PileNote Note);

/// <summary>Objet d'un tas, une fois tombé. Position en unités de jeu, rotation en radians, comme dans une référence.</summary>
/// <param name="Cheese">Nul pour le mot.</param>
internal sealed record PilePose(string Pile, string? Cheese, CheeseVariant Variant, float[] Position, float[] Rotation);

/// <summary>Lit <c>catalog/tas.json</c>, écrit à la main, et <c>catalog/placements-tas.json</c>, calculé par <c>tools/tas</c>.</summary>
internal static class PileCatalog
{
    private const string NoteItem = "mot";

    private static readonly IReadOnlyDictionary<string, Language> Languages = new Dictionary<string, Language> { ["en"] = Language.English, ["fr"] = Language.French };

    public static IReadOnlyList<Pile> Load(RepoPaths paths)
    {
        using var document = Open(paths, "tas.json");
        return [.. document.RootElement.GetProperty("tas").EnumerateArray().Select(p => new Pile(
            p.GetProperty("id").GetString()!,
            FormKey.Factory(p.GetProperty("cellule").GetString()!),
            Numbers(p, "pied"),
            p.GetProperty("fromages").EnumerateObject().ToDictionary(c => c.Name, c => c.Value.GetInt32()),
            new PileNote(
                ByLanguage(p.GetProperty("mot").GetProperty("titre"), t => t.GetString()!),
                ByLanguage(p.GetProperty("mot").GetProperty("texte"), IReadOnlyList<string> (t) => [.. t.EnumerateArray().Select(l => l.GetString()!)]))))];
    }

    public static IReadOnlyList<PilePose> Poses(RepoPaths paths)
    {
        using var document = Open(paths, "placements-tas.json");
        return [.. document.RootElement.EnumerateArray().Select(p =>
        {
            var item = p.GetProperty("item").GetString()!.Split('/');
            return new PilePose(
                p.GetProperty("tas").GetString()!,
                item[0] == NoteItem ? null : item[0],
                item[0] == NoteItem ? default : Enum.Parse<CheeseVariant>(item[1], ignoreCase: true),
                Numbers(p, "position"),
                Numbers(p, "rotation"));
        })];
    }

    private static JsonDocument Open(RepoPaths paths, string file) => JsonDocument.Parse(File.ReadAllText(Path.Combine(paths.Catalog, file)));

    private static Dictionary<Language, T> ByLanguage<T>(JsonElement texts, Func<JsonElement, T> read) => texts.EnumerateObject().ToDictionary(t => Languages[t.Name], t => read(t.Value));

    private static float[] Numbers(JsonElement element, string name) => [.. element.GetProperty(name).EnumerateArray().Select(v => v.GetSingle())];
}
