using System.Text.Json;

namespace AdditionalCheese.Generator.Catalog;

/// <summary>Lit <c>cheeses.json</c>, <c>terroir.json</c>, <c>exclus.json</c> et <c>mesures.json</c>.</summary>
internal sealed record CheeseCatalog(IReadOnlyList<Cheese> Cheeses, IReadOnlyDictionary<string, Hold> Holds)
{
    public Cheese this[string id] => Cheeses.FirstOrDefault(c => c.Id == id) ?? throw new GeneratorException($"Fromage inconnu : {id}");

    public bool Contains(string id) => Cheeses.Any(c => c.Id == id);

    public static CheeseCatalog Load(RepoPaths paths)
    {
        using var sheets = Read(paths, "cheeses.json");
        using var terroir = Read(paths, "terroir.json");
        using var excluded = Read(paths, "exclus.json");
        using var measures = Read(paths, "mesures.json");
        var skipped = excluded.RootElement.EnumerateObject().Select(p => p.Name).ToHashSet();
        var holds = terroir.RootElement.GetProperty("holds").EnumerateObject().ToDictionary(p => p.Name, p => new Hold(
            p.Name,
            Text(p.Value, "nom"),
            Text(p.Value, "climat"),
            [.. p.Value.GetProperty("voisins").EnumerateArray().Select(v => v.GetString()!)]));

        var cheeses = new List<Cheese>();
        foreach (var sheet in sheets.RootElement.EnumerateArray().Where(s => !skipped.Contains(Text(s, "id"))))
        {
            var id = Text(sheet, "id");
            var origin = terroir.RootElement.GetProperty("cheeses").GetProperty(id);
            var measure = measures.RootElement.GetProperty(id);
            cheeses.Add(new Cheese(
                id,
                Text(sheet, "nom_jeu"),
                Text(sheet, "reel"),
                holds[Text(origin, "hold")],
                ParseRarity(Text(origin, "rarete")),
                [.. measure.GetProperty("units").EnumerateArray().Select(u => u.GetDouble())],
                measure.GetProperty("mass").EnumerateObject()
                    .ToDictionary(m => Enum.Parse<CheeseVariant>(m.Name, ignoreCase: true), m => m.Value.GetDouble())));
        }

        return new CheeseCatalog(cheeses, holds);
    }

    private static JsonDocument Read(RepoPaths paths, string name) => JsonDocument.Parse(File.ReadAllText(Path.Combine(paths.Catalog, name)));

    private static string Text(JsonElement element, string name) => element.GetProperty(name).GetString()!;

    private static Rarity ParseRarity(string value) => value switch
    {
        "commun" => Rarity.Commun,
        "peu_commun" => Rarity.PeuCommun,
        "rare" => Rarity.Rare,
        _ => throw new GeneratorException($"Rareté inconnue : {value}"),
    };
}
