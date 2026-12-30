using System.Text.Json;
using AdditionalCheese.Generator.Plugin;
using Mutagen.Bethesda.Plugins;

namespace AdditionalCheese.Generator.Modules.Loot;

/// <summary>Une liste de vivres du jeu où le script ajoute des fromages.</summary>
/// <param name="Share">Pour cent des tirages de la liste accompagnés d'un fromage.</param>
/// <param name="Assortment">Rayons où ce fromage est pris.</param>
internal sealed record LootTarget(string Name, FormKey List, int Share, string Assortment);

/// <summary>Lit <c>catalog/butin.json</c>.</summary>
/// <param name="Assortments">Poids de chaque rayon, par assortiment.</param>
internal sealed record LootCatalog(IReadOnlyDictionary<string, IReadOnlyDictionary<string, int>> Assortments, IReadOnlyList<LootTarget> Targets)
{
    public static LootCatalog Load(RepoPaths paths)
    {
        using var document = JsonDocument.Parse(File.ReadAllText(Path.Combine(paths.Catalog, "butin.json")));
        var root = document.RootElement;
        var catalog = new LootCatalog(
            root.GetProperty("assortiments").EnumerateObject().ToDictionary(
                a => a.Name,
                IReadOnlyDictionary<string, int> (a) => a.Value.EnumerateObject().ToDictionary(t => t.Name, t => t.Value.GetInt32())),
            [.. root.GetProperty("listes").EnumerateArray().Select(l => new LootTarget(
                l.GetProperty("nom").GetString()!,
                FormKey.Factory(l.GetProperty("liste").GetString()!),
                l.GetProperty("part").GetInt32(),
                l.GetProperty("assortiment").GetString()!))]);
        return catalog.Targets.FirstOrDefault(t => t.Share is <= 0 or >= 100 || !catalog.Assortments.ContainsKey(t.Assortment)) is { } wrong
            ? throw new GeneratorException($"butin.json : part ou assortiment invalide pour {wrong.Name}.")
            : catalog;
    }
}
