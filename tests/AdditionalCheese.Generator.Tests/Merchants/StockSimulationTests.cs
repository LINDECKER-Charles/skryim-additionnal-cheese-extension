using AdditionalCheese.Generator.Modules.Merchants;

namespace AdditionalCheese.Generator.Tests.Merchants;

/// <summary>Équilibre des réglages : ce que trouve un joueur, par niveau et par type de marchand.</summary>
public sealed class StockSimulationTests(MerchantFixture fixture, ITestOutputHelper output)
{
    private const int Tours = 40;
    private const int MaxVisits = 3000;
    private const int Cellar = 4;

    private readonly StockSimulator _simulator = new(fixture, new Random(20260));
    private readonly MerchantDefaults _defaults = fixture.Catalog.Defaults;
    private readonly List<string> _camps = [.. HoldLocations.ByHold.Keys];

    /// <summary>Un seul marchand par coffre, sans les mods : c'est la partie du joueur le moins équipé.</summary>
    private readonly List<Merchant> _merchants = [.. fixture.Catalog.Merchants.Where(m => !m.IsForeign).DistinctBy(m => m.Chests[0])];

    [Fact]
    public void Les_niveaux_de_quantite_progressent_et_la_cave_montre_tout()
    {
        var averages = Enumerable.Range(0, Cellar + 1).Select(level => new StockSettings(level, _defaults.Import, _defaults.Fine)).Select(Report).ToList();

        Assert.Equal(0, averages[0].PerMerchant);
        Assert.All(averages.Zip(averages.Skip(1)), pair => Assert.True(pair.Second.PerMerchant > pair.First.PerMerchant));
        Assert.InRange(averages[_defaults.Quantity].PerMerchant, 3, 8);
        Assert.InRange(averages[Cellar].VisitsForAll, 11, 60);
    }

    [Fact]
    public void Un_marche_local_ne_vend_que_son_terroir_et_un_marche_ouvert_vend_de_tout()
    {
        var local = Origins(new StockSettings(3, Import: 0, _defaults.Fine));
        var world = Origins(new StockSettings(3, Import: 100, _defaults.Fine));

        Assert.Equal(["whiterun"], local);
        Assert.Equal(fixture.Context.Catalog.Holds.Count, world.Count);
    }

    [Fact]
    public void Sans_fromages_rares_il_ne_reste_que_les_communs()
    {
        var stall = _merchants.First(m => m.Type == "etal");
        var stock = Enumerable.Range(0, 50).SelectMany(_ => _simulator.Fill(stall, new StockSettings(3, _defaults.Import, 0), "whiterun"));

        Assert.All(stock, i => Assert.False(TerroirRules.IsFine(fixture.Context.Catalog[fixture.Items[i]])));
    }

    private List<string> Origins(StockSettings settings)
    {
        var stall = _merchants.First(m => m is { Type: "etal", Terroir: "whiterun" });
        return [.. Enumerable.Range(0, 100).SelectMany(_ => _simulator.Fill(stall, settings, "whiterun")).Select(i => fixture.Context.Catalog[fixture.Items[i]].Hold.Id).Distinct()];
    }

    private (double PerMerchant, double VisitsForAll) Report(StockSettings settings)
    {
        var random = new Random(7);
        var perType = fixture.Catalog.Types.Select(t => (t.Id, Mean: Enumerable.Range(0, Tours).SelectMany(_ => _merchants.Where(m => m.Type == t.Id)).Average(m => (double)Fill(m).Count))).ToList();
        var perMerchant = Enumerable.Range(0, Tours).SelectMany(_ => _merchants).Average(m => (double)Fill(m).Count);
        var found = Enumerable.Range(0, Tours).Average(_ => (double)_merchants.SelectMany(Fill).Select(i => fixture.Items[i]).Distinct().Count());
        var visits = settings.Quantity == 0 ? double.NaN : Enumerable.Range(0, Tours).Average(_ => (double)VisitsForAll());
        output.WriteLine($"{settings} : {perMerchant:F1} fromages par marchand ({string.Join(", ", perType.Select(p => $"{p.Id} {p.Mean:F1}"))}) ; {found:F0} sortes en un tour des {_merchants.Count} coffres ; {visits:F0} visites pour les 100");
        return (perMerchant, visits);

        List<Mutagen.Bethesda.Plugins.FormKey> Fill(Merchant merchant) => _simulator.Fill(merchant, settings, _camps[random.Next(_camps.Count)]);

        int VisitsForAll()
        {
            var seen = new HashSet<string>();
            var count = 0;
            while (seen.Count < fixture.Context.Catalog.Cheeses.Count && count < MaxVisits)
            {
                foreach (var merchant in _merchants.OrderBy(_ => random.Next()).TakeWhile(_ => seen.Count < fixture.Context.Catalog.Cheeses.Count))
                {
                    seen.UnionWith(Fill(merchant).Select(i => fixture.Items[i]));
                    count++;
                }
            }

            return count;
        }
    }
}
