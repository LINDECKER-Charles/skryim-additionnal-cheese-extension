using AdditionalCheese.Generator.Catalog;
using Mutagen.Bethesda.Plugins;

namespace AdditionalCheese.Generator.Modules.Merchants;

/// <summary>Lieu du jeu de chaque châtellerie, dans l'ordre de <c>terroir.json</c>.</summary>
internal static class HoldLocations
{
    public static readonly IReadOnlyDictionary<string, FormKey> ByHold = new Dictionary<string, string>
    {
        ["whiterun"] = "016772:Skyrim.esm",
        ["rift"] = "01676C:Skyrim.esm",
        ["falkreath"] = "01676F:Skyrim.esm",
        ["reach"] = "016769:Skyrim.esm",
        ["haafingar"] = "016770:Skyrim.esm",
        ["hjaalmarch"] = "01676E:Skyrim.esm",
        ["pale"] = "01676D:Skyrim.esm",
        ["winterhold"] = "01676B:Skyrim.esm",
        ["eastmarch"] = "01676A:Skyrim.esm",
        ["solstheim"] = "016E2A:Dragonborn.esm",
    }.ToDictionary(p => p.Key, p => FormKey.Factory(p.Value));

    public static IEnumerable<FormKey> InOrder(CheeseCatalog catalog) =>
        catalog.Holds.Keys.Where(h => h != TerroirRules.Caravan).Select(h => ByHold[h]);
}
