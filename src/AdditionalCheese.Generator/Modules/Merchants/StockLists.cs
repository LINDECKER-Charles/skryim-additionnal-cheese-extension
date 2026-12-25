using AdditionalCheese.Generator.Catalog;
using AdditionalCheese.Generator.Plugin;
using Mutagen.Bethesda.Plugins;
using Mutagen.Bethesda.Skyrim;

namespace AdditionalCheese.Generator.Modules.Merchants;

/// <summary>Index des listes tirées par le script : <c>terroir × Tier.Count + palier</c>, ou le terroir seul pour les herbes.</summary>
internal sealed record StockIndexes(FormList Local, FormList Near, FormList Far, FormList Herbs);

/// <summary>Listes de tirage. Un poids est un nombre de répétitions, le moteur tirant les entrées à égalité.</summary>
internal sealed class StockLists(PluginContext context, MerchantCatalog merchants)
{
    /// <summary>Limite du moteur pour une liste à niveaux.</summary>
    public const int MaxEntries = 255;

    private static readonly (string Name, bool Whole, bool Fine)[] Tiers =
    [
        ("Whole_Common", true, false),
        ("Whole_Fine", true, true),
        ("Portion_Common", false, false),
        ("Portion_Fine", false, true),
    ];

    private readonly RecordFactory _records = new(context);

    public StockIndexes Create()
    {
        var terroirs = context.Catalog.Holds.Values.ToList();
        var regions = terroirs.Where(h => h.Id != TerroirRules.Caravan).ToList();
        var herbs = context.Catalog.Cheeses.Where(c => merchants.Herbs.Contains(c.Id)).ToList();
        return new StockIndexes(
            Index("Local", terroirs.SelectMany(h => ByTier($"Local_{h.Id}", c => c.Hold == h ? 1 : 0))),
            Index("Near", regions.SelectMany(h => ByTier($"Near_{h.Id}", c => TerroirRules.FromAround(c, h)))),
            Index("Far", ByTier("Far", _ => 1)),
            Index("Herbs", [
                .. regions.Select(h => List($"Herbs_{h.Id}", herbs, whole: false, c => TerroirRules.ForHerbalist(c, h) * TerroirRules.AcrossTiers(c))),
                List("Herbs_Far", herbs, whole: false, TerroirRules.AcrossTiers)]));
    }

    private FormList Index(string name, IEnumerable<FormKey> lists) => _records.FormList($"ACE_StockIndex_{name}", lists);

    private IEnumerable<FormKey> ByTier(string name, Func<Cheese, int> proximity) => Tiers.Select(tier => List(
        $"{name}_{tier.Name}",
        context.Catalog.Cheeses.Where(c => TerroirRules.IsFine(c) == tier.Fine),
        tier.Whole,
        c => proximity(c) * TerroirRules.WithinTier(c)));

    private FormKey List(string name, IEnumerable<Cheese> cheeses, bool whole, Func<Cheese, int> weight)
    {
        var entries = cheeses.SelectMany(c => Entries(c, whole, weight(c))).ToList();
        if (entries.Count is 0 or > MaxEntries)
        {
            throw new GeneratorException($"Liste {name} : {entries.Count} entrées, attendu 1 à {MaxEntries}.");
        }

        var list = new LeveledItem(context.Registry.For($"ACE_Stock_{name}"), SkyrimRelease.SkyrimSE)
        {
            EditorID = $"ACE_Stock_{name}",
            Flags = LeveledItem.Flag.CalculateForEachItemInCount | LeveledItem.Flag.CalculateFromAllLevelsLessThanOrEqualPlayer,
            Entries = [.. entries.Select(Entry)],
        };
        context.Mod.LeveledItems.Add(list);
        return list.FormKey;
    }

    /// <summary>Un fromage pèse autant qu'il ait une ou deux coupes : le poids se partage entre elles.</summary>
    private IEnumerable<FormKey> Entries(Cheese cheese, bool whole, int weight)
    {
        CheeseVariant[] cuts = whole ? [] : [.. cheese.Variants.Where(v => v != CheeseVariant.Whole)];
        return cuts.Length switch
        {
            0 when !whole => Enumerable.Repeat(context.Item(cheese.Id, CheeseVariant.Whole), 2 * weight),
            0 => Enumerable.Repeat(context.Item(cheese.Id, CheeseVariant.Whole), weight),
            1 => Enumerable.Repeat(context.Item(cheese.Id, cuts[0]), 2 * weight),
            _ => Enumerable.Repeat(cuts, weight).SelectMany(c => c).Select(v => context.Item(cheese.Id, v)),
        };
    }

    private static LeveledItemEntry Entry(FormKey item)
    {
        var data = new LeveledItemEntryData { Level = 1, Count = 1 };
        data.Reference.SetTo(item);
        return new LeveledItemEntry { Data = data };
    }
}
