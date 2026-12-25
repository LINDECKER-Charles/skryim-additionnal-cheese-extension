using AdditionalCheese.Generator.Modules.Merchants;
using Mutagen.Bethesda.Plugins;

namespace AdditionalCheese.Generator.Tests.Merchants;

internal sealed record StockSettings(int Quantity, int Import, int Fine);

/// <summary>
/// Rejoue ACE_MerchantController.Fill sur les listes du plugin généré. À tenir en phase avec le script : mêmes noms, même ordre.
/// </summary>
internal sealed class StockSimulator(MerchantFixture fixture, Random random)
{
    private const int Tiers = 4;

    private readonly List<string> _holds = [.. fixture.Context.Catalog.Holds.Keys];
    private readonly IReadOnlyList<FormKey> _local = fixture.List("ACE_StockIndex_Local");
    private readonly IReadOnlyList<FormKey> _near = fixture.List("ACE_StockIndex_Near");
    private readonly IReadOnlyList<FormKey> _far = fixture.List("ACE_StockIndex_Far");
    private readonly IReadOnlyList<FormKey> _herbs = fixture.List("ACE_StockIndex_Herbs");
    private readonly IReadOnlyList<FormKey> _terroirs = fixture.List("ACE_Terroirs");

    /// <summary>Consommables mis en rayon ; <paramref name="campedHold"/> est la châtellerie du joueur, utile aux itinérants.</summary>
    public List<FormKey> Fill(Merchant merchant, StockSettings settings, string campedHold)
    {
        var stock = new List<FormKey>();
        var type = fixture.Catalog.Types.Single(t => t.Id == merchant.Type);
        var home = _holds.IndexOf(merchant.Terroir == Merchant.Itinerant ? campedHold : merchant.Terroir);
        var outside = ImportShare(merchant, type, settings);
        var farShare = outside * outside / 100;
        var draws = type.Draws[settings.Quantity];

        var herbs = Portion(draws, type.HerbShare);
        var farHerbs = Portion(herbs, farShare);
        Draw(stock, _herbs[home], herbs - farHerbs);
        Draw(stock, _herbs[^1], farHerbs);

        var others = draws - herbs;
        var distant = Portion(others, farShare);
        var around = Portion(others - distant, farShare >= 100 ? 0 : (outside - farShare) * 100 / (100 - farShare));
        var own = others - distant - around;
        var caravan = type.Id == TerroirRules.Caravan;
        var origin = caravan ? _terroirs.Count - 1 : home;
        DrawTiers(stock, _local, origin, own, type, settings);
        DrawTiers(stock, caravan ? _local : _near, home, around, type, settings);
        DrawTiers(stock, _far, 0, distant, type, settings);
        if (settings.Quantity == type.Draws.Count - 1 && type.FullTerroir)
        {
            stock.AddRange(fixture.Context.Mod.FormLists[_terroirs[origin]].Items.Select(i => i.FormKey));
        }

        return stock;
    }

    private int ImportShare(Merchant merchant, MerchantType type, StockSettings settings) => settings.Import <= 0
        ? 0
        : Math.Min(100, settings.Import + type.ImportBonus + (fixture.Catalog.Places.FirstOrDefault(p => p.Towns.Contains(merchant.Town))?.ImportBonus ?? 0));

    private void DrawTiers(List<FormKey> stock, IReadOnlyList<FormKey> index, int terroir, int count, MerchantType type, StockSettings settings)
    {
        if (count <= 0)
        {
            return;
        }

        var fine = settings.Fine > 0 ? Math.Min(100, settings.Fine + type.FineBonus) : 0;
        var whole = Portion(count, type.WholeShare);
        var fineWhole = Portion(whole, fine);
        var finePortion = Portion(count - whole, fine);
        var row = terroir * Tiers;
        Draw(stock, index[row], whole - fineWhole);
        Draw(stock, index[row + 1], fineWhole);
        Draw(stock, index[row + 2], count - whole - finePortion);
        Draw(stock, index[row + 3], finePortion);
    }

    private void Draw(List<FormKey> stock, FormKey list, int count)
    {
        var entries = fixture.Entries(list);
        for (var i = 0; i < count; i++)
        {
            stock.Add(entries[random.Next(entries.Count)]);
        }
    }

    private int Portion(int count, int percent)
    {
        var scaled = count * percent;
        return (scaled / 100) + (random.Next(100) < scaled % 100 ? 1 : 0);
    }
}
