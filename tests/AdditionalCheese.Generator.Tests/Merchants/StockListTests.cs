using AdditionalCheese.Generator.Catalog;
using AdditionalCheese.Generator.Modules.Merchants;
using Mutagen.Bethesda.Plugins;
using Mutagen.Bethesda.Skyrim;

namespace AdditionalCheese.Generator.Tests.Merchants;

public sealed class StockListTests(MerchantFixture fixture)
{
    private readonly CheeseCatalog _cheeses = fixture.Context.Catalog;

    [Fact]
    public void Aucune_liste_n_est_vide_ni_trop_longue_pour_le_moteur()
    {
        Assert.All(fixture.Context.Mod.LeveledItems, l => Assert.InRange(l.Entries!.Count, 1, StockLists.MaxEntries));
        Assert.All(fixture.Context.Mod.LeveledItems, l => Assert.True(l.Flags.HasFlag(LeveledItem.Flag.CalculateForEachItemInCount), l.EditorID));
    }

    [Fact]
    public void Chaque_fromage_et_chaque_coupe_se_vendent_dans_leur_terroir_et_au_loin()
    {
        Assert.All(_cheeses.Cheeses, c => Assert.All(c.Variants, v =>
        {
            var item = fixture.Context.Item(c.Id, v);
            Assert.Contains(item, Stock("Local", c.Hold.Id));
            Assert.Contains(item, Stock("Far"));
        }));
    }

    [Fact]
    public void Une_liste_locale_ne_contient_que_son_terroir() =>
        Assert.All(_cheeses.Holds.Values, h => Assert.All(Stock("Local", h.Id), i => Assert.Equal(h, _cheeses[fixture.Items[i]].Hold)));

    [Fact]
    public void Un_fromage_de_pays_froid_pese_plus_dans_une_region_froide()
    {
        var markets = _cheeses.Holds.Values.Where(h => h.Id != TerroirRules.Caravan).ToList();

        Assert.All(_cheeses.Cheeses.Where(c => c.Hold.Climate == "froid"), c =>
        {
            var cold = markets.Where(h => h.Climate == "froid").Average(h => Share(c, h));
            var warmer = markets.Where(h => h.Climate != "froid").Average(h => Share(c, h));
            Assert.True(cold > 2 * warmer, $"{c.Id} : {cold:P2} au froid, {warmer:P2} ailleurs");
        });
    }

    [Fact]
    public void L_origine_passe_avant_la_voisine_puis_avant_le_meme_climat()
    {
        var pale = _cheeses.Holds["pale"];
        var local = _cheeses.Cheeses.First(c => c.Hold == pale);
        var both = _cheeses.Cheeses.First(c => c.Hold.Id == "winterhold");
        var neighbour = _cheeses.Cheeses.First(c => c.Hold.Id == "hjaalmarch");
        var climate = _cheeses.Cheeses.First(c => c.Hold.Id == "solstheim");
        int[] weights = [TerroirRules.ForHerbalist(local, pale), TerroirRules.FromAround(both, pale), TerroirRules.FromAround(neighbour, pale), TerroirRules.FromAround(climate, pale)];

        Assert.Equal(weights.OrderDescending(), weights);
        Assert.Equal(weights.Length, weights.Distinct().Count());
    }

    [Fact]
    public void Un_fromage_rare_sort_moins_qu_un_peu_commun() => Assert.All(_cheeses.Holds.Keys, _ =>
    {
        var counts = Stock("Far").CountBy(i => _cheeses[fixture.Items[i]]).ToList();
        Assert.True(counts.Where(p => p.Key.Rarity == Rarity.Rare).Max(p => p.Value) < counts.Where(p => p.Key.Rarity == Rarity.PeuCommun).Min(p => p.Value));
    });

    /// <summary>Part d'un fromage dans les ventes d'une châtellerie, aux parts locales et régionales par défaut.</summary>
    private double Share(Cheese cheese, Hold market)
    {
        var outside = fixture.Catalog.Defaults.Import / 100.0;
        var far = outside * outside;
        return ((1 - outside) * Density(cheese, Stock("Local", market.Id))) + ((outside - far) * Density(cheese, Stock("Near", market.Id))) + (far * Density(cheese, Stock("Far")));
    }

    private double Density(Cheese cheese, IReadOnlyList<FormKey> entries) => entries.Count(i => fixture.Items[i] == cheese.Id) / (double)entries.Count;

    private List<FormKey> Stock(string scope, string? hold = null) =>
    [
        .. new[] { "Whole_Common", "Whole_Fine", "Portion_Common", "Portion_Fine" }
            .SelectMany(t => fixture.Entries(fixture.Record<ILeveledItemGetter>($"ACE_Stock_{scope}_{(hold is null ? t : $"{hold}_{t}")}").FormKey)),
    ];
}
