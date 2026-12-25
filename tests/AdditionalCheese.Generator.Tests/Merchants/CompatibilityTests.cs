using AdditionalCheese.Generator.Modules.Merchants;
using Mutagen.Bethesda;
using Mutagen.Bethesda.Plugins.Cache;
using Mutagen.Bethesda.Skyrim;

namespace AdditionalCheese.Generator.Tests.Merchants;

/// <summary>
/// Le catalogue confronté aux mods installés. Aucun de leurs fichiers n'est versionné : la variable ACE_COMPAT_PLUGINS donne les
/// chemins des plugins à charger après les masters, séparés par « ; ». Sans elle, ces tests sont sautés.
/// </summary>
public sealed class CompatibilityTests : IDisposable
{
    private readonly MerchantFixture _fixture;
    private readonly List<ISkyrimModDisposableGetter> _mods;
    private readonly ILinkCache _game;

    public CompatibilityTests(MerchantFixture fixture)
    {
        _fixture = fixture;
        _mods = [.. (Environment.GetEnvironmentVariable("ACE_COMPAT_PLUGINS") ?? "").Split(';', StringSplitOptions.RemoveEmptyEntries)
            .Select(p => SkyrimMod.CreateFromBinaryOverlay(p, SkyrimRelease.SkyrimSE))];
        _game = fixture.Context.Masters.Concat(_mods).ToImmutableLinkCache();
    }

    [Fact]
    public void Les_factions_retenues_restent_marchandes_et_ouvrent_un_coffre_connu()
    {
        Assert.SkipWhen(_mods.Count == 0, "ACE_COMPAT_PLUGINS absente");

        Assert.All(Available(), merchant =>
        {
            var faction = _game.Resolve<IFactionGetter>(merchant.Faction);
            Assert.True(VendorLists.IsFoodVendor(faction, _game), merchant.Name);
            Assert.Contains(faction.MerchantContainer.FormKey, merchant.Chests);
        });
    }

    [Fact]
    public void Les_coffres_retenus_ne_sont_ni_supprimes_ni_desactives()
    {
        Assert.SkipWhen(_mods.Count == 0, "ACE_COMPAT_PLUGINS absente");

        Assert.All(Available().SelectMany(m => m.Chests), key =>
        {
            var chest = _game.Resolve<IPlacedObjectGetter>(key);
            Assert.False(chest.IsDeleted);
            Assert.False(chest.SkyrimMajorRecordFlags.HasFlag(SkyrimMajorRecord.SkyrimMajorRecordFlag.InitiallyDisabled), key.ToString());
            Assert.Null(chest.EnableParent);
        });
    }

    [Fact]
    public void Tout_vendeur_ajoute_par_ces_mods_est_retenu_ou_exclu()
    {
        Assert.SkipWhen(_mods.Count == 0, "ACE_COMPAT_PLUGINS absente");
        var known = _fixture.Catalog.Merchants.Select(m => m.Faction).Concat(_fixture.Catalog.Excluded.SelectMany(e => e.Factions)).ToHashSet();
        var forgotten = _mods.SelectMany(m => m.Factions.Where(f => f.FormKey.ModKey == m.ModKey))
            .Where(f => VendorLists.IsFoodVendor(f, _game) && !known.Contains(f.FormKey))
            .Select(f => $"{f.EditorID} {f.FormKey}");

        Assert.Empty(forgotten);
    }

    public void Dispose() => _mods.ForEach(m => m.Dispose());

    private IEnumerable<Merchant> Available() => _fixture.Catalog.Merchants.Where(m => !m.IsForeign || _mods.Any(p => p.ModKey == m.Faction.ModKey));
}
