using System.Text.Json;
using AdditionalCheese.Generator.Catalog;
using AdditionalCheese.Generator.Plugin;
using Mutagen.Bethesda.Plugins;

namespace AdditionalCheese.Generator.Modules.Merchants;

/// <summary>Assortiment d'un commerce : nombre de tirages par niveau de quantité, puis parts en pourcentage.</summary>
internal sealed record MerchantType(
    string Id,
    IReadOnlyList<int> Draws,
    int WholeShare,
    int FineBonus,
    int ImportBonus,
    int HerbShare,
    bool FullTerroir);

/// <summary>Lieux qui importent davantage que les autres (port, capitales).</summary>
internal sealed record TradePlace(string Id, int ImportBonus, IReadOnlySet<string> Towns);

/// <summary>Valeurs de départ des réglages du menu.</summary>
internal sealed record MerchantDefaults(int Quantity, int Import, int Fine);

/// <summary>Un marchand, reconnu par sa faction. Les coffres sont ceux que cette faction ouvre, avec ou sans correctif.</summary>
internal sealed record Merchant(string Name, string Town, string Terroir, string Type, FormKey Faction, IReadOnlyList<FormKey> Chests)
{
    /// <summary>Terroir d'un marchand qui se déplace : celui de la châtellerie où il se trouve.</summary>
    public const string Itinerant = "itinerant";

    /// <summary>Vrai si le marchand vient d'un autre mod : il est résolu en jeu, sans master.</summary>
    public bool IsForeign => !PluginContext.OfficialMasters.Contains(Faction.ModKey);
}

internal sealed record ExcludedMerchants(IReadOnlyList<FormKey> Factions, string Reason);

/// <summary>Lit <c>catalog/marchands.json</c>.</summary>
internal sealed record MerchantCatalog(
    MerchantDefaults Defaults,
    IReadOnlyList<MerchantType> Types,
    IReadOnlyList<TradePlace> Places,
    IReadOnlySet<string> Herbs,
    IReadOnlyList<Merchant> Merchants,
    IReadOnlyList<ExcludedMerchants> Excluded)
{
    public static MerchantCatalog Load(RepoPaths paths, CheeseCatalog cheeses)
    {
        using var document = JsonDocument.Parse(File.ReadAllText(Path.Combine(paths.Catalog, "marchands.json")));
        var root = document.RootElement;
        var defaults = root.GetProperty("reglages");
        var catalog = new MerchantCatalog(
            new MerchantDefaults(Number(defaults, "quantite"), Number(defaults, "ailleurs"), Number(defaults, "fins")),
            [.. root.GetProperty("types").EnumerateObject().Select(t => new MerchantType(
                t.Name,
                [.. t.Value.GetProperty("tirages").EnumerateArray().Select(d => d.GetInt32())],
                Number(t.Value, "entiers"),
                Number(t.Value, "fins"),
                Number(t.Value, "ailleurs"),
                Number(t.Value, "herbes"),
                t.Value.GetProperty("terroir_complet").GetBoolean()))],
            [.. root.GetProperty("places").EnumerateObject().Select(p => new TradePlace(p.Name, Number(p.Value, "ailleurs"), Texts(p.Value, "lieux").ToHashSet()))],
            Texts(root, "herbes").ToHashSet(),
            [.. root.GetProperty("marchands").EnumerateArray().Select(m => new Merchant(
                Text(m, "nom"),
                Text(m, "lieu"),
                Text(m, "terroir"),
                Text(m, "type"),
                FormKey.Factory(Text(m, "faction")),
                [.. Texts(m, "coffres").Select(c => FormKey.Factory(c))]))],
            [.. root.GetProperty("exclus").EnumerateArray().Select(e => new ExcludedMerchants([.. Texts(e, "factions").Select(f => FormKey.Factory(f))], Text(e, "raison")))]);
        catalog.Validate(cheeses);
        return catalog;
    }

    private void Validate(CheeseCatalog cheeses)
    {
        var types = Types.Select(t => t.Id).ToHashSet();
        foreach (var merchant in Merchants)
        {
            if (!types.Contains(merchant.Type) || (merchant.Terroir != Merchant.Itinerant && !cheeses.Holds.ContainsKey(merchant.Terroir)))
            {
                throw new GeneratorException($"{merchant.Name} : type « {merchant.Type} » ou terroir « {merchant.Terroir} » inconnu.");
            }
        }

        if (Herbs.FirstOrDefault(h => cheeses.Cheeses.All(c => c.Id != h)) is { } missing)
        {
            throw new GeneratorException($"Fromage aux herbes inconnu : {missing}");
        }
    }

    private static string Text(JsonElement element, string name) => element.GetProperty(name).GetString()!;

    private static int Number(JsonElement element, string name) => element.GetProperty(name).GetInt32();

    private static IEnumerable<string> Texts(JsonElement element, string name) => element.GetProperty(name).EnumerateArray().Select(e => e.GetString()!);
}
