using AdditionalCheese.Generator.Modules.Merchants;
using Mutagen.Bethesda.Plugins;
using Mutagen.Bethesda.Plugins.Cache;
using Mutagen.Bethesda.Skyrim;

namespace AdditionalCheese.Generator.Tests.Merchants;

/// <summary>Le catalogue confronté aux masters officiels, tels qu'installés.</summary>
public sealed class MerchantCatalogTests(MerchantFixture fixture)
{
    private readonly ILinkCache _game = fixture.Context.LinkCache;
    private readonly List<Merchant> _official = [.. fixture.Catalog.Merchants.Where(m => !m.IsForeign)];

    [Fact]
    public void Chaque_faction_ouvre_le_coffre_du_catalogue_et_affiche_la_nourriture()
    {
        Assert.All(_official, merchant =>
        {
            var faction = _game.Resolve<IFactionGetter>(merchant.Faction);
            Assert.True(VendorLists.IsFoodVendor(faction, _game), merchant.Name);
            Assert.Equal(merchant.Chests[0], faction.MerchantContainer.FormKey);
        });
    }

    [Fact]
    public void Chaque_coffre_existe_reste_actif_et_se_reassortit()
    {
        Assert.All(_official.SelectMany(m => m.Chests), key =>
        {
            var chest = _game.Resolve<IPlacedObjectGetter>(key);
            Assert.False(chest.IsDeleted);
            Assert.Null(chest.EnableParent);
            Assert.True(_game.Resolve<IContainerGetter>(chest.Base.FormKey).Flags.HasFlag(Container.Flag.Respawns), key.ToString());
        });
    }

    [Fact]
    public void Tout_vendeur_de_nourriture_du_jeu_est_retenu_ou_exclu_avec_un_motif()
    {
        var known = fixture.Catalog.Merchants.Select(m => m.Faction).Concat(fixture.Catalog.Excluded.SelectMany(e => e.Factions)).ToHashSet();
        var forgotten = fixture.Context.Masters.SelectMany(m => m.Factions).Select(f => f.FormKey).Distinct()
            .Select(k => _game.Resolve<IFactionGetter>(k))
            .Where(f => VendorLists.IsFoodVendor(f, _game) && !known.Contains(f.FormKey))
            .Select(f => $"{f.EditorID} {f.FormKey}");

        Assert.Empty(forgotten);
        Assert.All(fixture.Catalog.Excluded, e => Assert.NotEmpty(e.Reason));
    }

    [Fact]
    public void Un_marchand_n_est_cite_qu_une_fois()
    {
        var factions = fixture.Catalog.Merchants.Select(m => m.Faction).Concat(fixture.Catalog.Excluded.SelectMany(e => e.Factions)).ToList();

        Assert.Equal(factions.Count, factions.Distinct().Count());
    }

    [Fact]
    public void Les_marchands_d_un_meme_coffre_vendent_le_meme_assortiment()
    {
        var shared = fixture.Catalog.Merchants.SelectMany(m => m.Chests.Select(c => (Chest: c, m.Type, m.Terroir))).GroupBy(p => p.Chest);

        Assert.All(shared, chest => Assert.Single(chest.Distinct()));
    }

    [Fact]
    public void Le_terroir_est_la_chatellerie_du_coffre()
    {
        var checkedCount = 0;
        foreach (var merchant in _official.Where(m => m.Terroir != Merchant.Itinerant))
        {
            if (HoldOf(merchant.Chests[0]) is { } hold)
            {
                Assert.Equal((merchant.Name, merchant.Terroir), (merchant.Name, hold));
                checkedCount++;
            }
        }

        // Les coffres des étals de plein air sont dans des cellules sans lieu : seuls les autres se vérifient.
        Assert.InRange(checkedCount, 45, _official.Count);
    }

    private string? HoldOf(FormKey chest)
    {
        var holds = HoldLocations.ByHold.ToDictionary(p => p.Value, p => p.Key);
        _game.TryResolveSimpleContext<IPlacedObjectGetter>(chest, out var context);
        var location = (context?.Parent?.Record as ICellGetter)?.Location.TryResolve(_game);
        while (location is not null && !holds.ContainsKey(location.FormKey))
        {
            location = location.ParentLocation.TryResolve(_game);
        }

        return location is null ? null : holds[location.FormKey];
    }
}
