using System.Globalization;
using AdditionalCheese.Generator.Plugin;
using Mutagen.Bethesda.Plugins;
using Mutagen.Bethesda.Skyrim;

namespace AdditionalCheese.Generator.Modules.Merchants;

/// <summary>Marchands classés par châtellerie, type et lieu, et jetons des marchands d'autres mods.</summary>
internal sealed record MerchantIndexes(FormList ByHold, FormList ByType, IReadOnlyDictionary<string, FormList> ByPlace, FormList Foreign);

/// <summary>
/// Une même liste mêle factions et coffres : la faction identifie le marchand ouvert, le coffre sert au repli sans SKSE. Un marchand
/// d'un autre mod y est représenté par un jeton nommé d'après son plugin, dont la valeur est le FormID local de sa faction.
/// </summary>
internal sealed class MerchantLists(PluginContext context, MerchantCatalog catalog)
{
    private readonly RecordFactory _records = new(context);

    public MerchantIndexes Create()
    {
        var tokens = catalog.Merchants.Where(m => m.IsForeign).ToDictionary(m => m.Faction, Token);
        var markets = context.Catalog.Holds.Keys.Where(h => h != TerroirRules.Caravan).Append(Merchant.Itinerant);
        return new MerchantIndexes(
            _records.FormList("ACE_MerchantsByHold", markets.Select(h => Group($"ACE_Merchants_{h}", m => m.Terroir == h).FormKey)),
            _records.FormList("ACE_MerchantsByType", catalog.Types.Select(t => Group($"ACE_Merchants_{t.Id}", m => m.Type == t.Id).FormKey)),
            catalog.Places.ToDictionary(p => p.Id, p => Group($"ACE_Merchants_{p.Id}", m => p.Towns.Contains(m.Town))),
            _records.FormList("ACE_MerchantsForeign", tokens.Values));

        FormList Group(string editorId, Func<Merchant, bool> belongs) =>
            _records.FormList(editorId, catalog.Merchants.Where(belongs).SelectMany(Forms).Distinct());

        IEnumerable<FormKey> Forms(Merchant merchant) => merchant.IsForeign ? [tokens[merchant.Faction]] : [merchant.Faction, .. merchant.Chests];
    }

    private FormKey Token(Merchant merchant)
    {
        var mod = merchant.Faction.ModKey;
        var key = $"ACE_Foreign_{string.Concat(mod.Name.Where(char.IsLetterOrDigit))}_{merchant.Faction.ID.ToString("X6", CultureInfo.InvariantCulture)}";
        return _records.Token(key, mod.FileName, merchant.Faction.ID).FormKey;
    }
}
