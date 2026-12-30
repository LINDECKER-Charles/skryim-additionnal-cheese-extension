using AdditionalCheese.Generator.Catalog;
using AdditionalCheese.Generator.Modules.Placement;
using AdditionalCheese.Generator.Plugin;
using AdditionalCheese.Placement.Solving;
using AdditionalCheese.Placement.World;
using Mutagen.Bethesda.Plugins;

namespace AdditionalCheese.Generator.Tests.Placement;

/// <summary>Contrat des placements figés dans <c>catalog/</c>.</summary>
public sealed class PlacementFilesTests
{
    private const string Main = "placements.json";
    private const string Jks = "placements-jk.json";
    private const int MinPlaces = 5;
    private const int LightBudget = 1500;
    private const double MaxFloorShare = 0.01;

    private static readonly RepoPaths Paths = RepoPaths.Locate();
    private static readonly CheeseCatalog Catalog = CheeseCatalog.Load(Paths);

    [Fact]
    public void Chaque_fromage_se_trouve_dans_au_moins_cinq_lieux()
    {
        var places = Read(Main).GroupBy(p => p.Cheese).ToDictionary(g => g.Key, g => g.Select(p => p.Cell).Distinct().Count());
        Assert.All(Catalog.Cheeses, c => Assert.True(places.GetValueOrDefault(c.Id) >= MinPlaces, $"{c.Id} : {places.GetValueOrDefault(c.Id)}"));
    }

    [Theory]
    [InlineData(Main, 1200, 1500)]
    [InlineData(Jks, 60, 200)]
    public void Le_nombre_de_fromages_reste_dans_les_bornes(string file, int min, int max)
    {
        var count = Read(file).Count;
        Assert.InRange(count, min, max);
        Assert.True(count <= LightBudget);
    }

    [Theory]
    [InlineData(Main)]
    [InlineData(Jks)]
    public void Chaque_ligne_designe_un_modele_un_lieu_et_une_cle_uniques(string file)
    {
        var placements = Read(file);
        Assert.Equal(placements.Count, placements.Select(p => p.Id).Distinct().Count());
        Assert.All(placements, p =>
        {
            Assert.Contains(p.Variant, Catalog[p.Cheese].Variants);
            Assert.True(Catalog.Holds.ContainsKey(p.Hold), p.Hold);
            Assert.True(Enum.TryParse<PlaceKind>(p.Place, ignoreCase: true, out _), p.Place);
            Assert.All(p.Position.Concat(p.Rotation), v => Assert.True(float.IsFinite(v)));
        });
    }

    [Theory]
    [InlineData(Main)]
    [InlineData(Jks)]
    public void Aucune_cellule_n_est_surchargee(string file) => Assert.All(
        Read(file).GroupBy(p => p.Cell),
        g => Assert.True(g.Count() <= Math.Max(1, Taste.CellCap(Enum.Parse<PlaceKind>(g.First().Place, ignoreCase: true))), $"{g.Key} : {g.Count()}"));

    /// <summary>Une table, un étal, une étagère, une caisse ; le sol seulement dans une ruine ou un repaire, et rarement.</summary>
    [Theory]
    [InlineData(Main)]
    [InlineData(Jks)]
    public void Chaque_fromage_est_pose_sur_un_support_admis(string file)
    {
        var placements = Read(file);
        Assert.All(placements, p => Assert.True(Supports.KindOf(p.Support, Enum.Parse<PlaceKind>(p.Place, ignoreCase: true)) is not null, $"{p.Id} : {p.Support}"));
        Assert.True(placements.Count(p => Supports.KindOf(p.Support) is null) <= placements.Count * MaxFloorShare);
    }

    [Fact]
    public void Le_fichier_principal_ne_cite_que_les_masters_officiels() => Assert.All(
        Read(Main),
        p => Assert.All(new[] { p.CellKey, p.OwnerKey }.OfType<FormKey>(), k => Assert.Contains(k.ModKey, PluginContext.OfficialMasters)));

    private static IReadOnlyList<CheesePlacement> Read(string file) => PlacementFile.Read(Path.Combine(Paths.Catalog, file));
}
