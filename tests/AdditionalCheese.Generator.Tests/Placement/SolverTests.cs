using System.Numerics;
using AdditionalCheese.Generator.Catalog;
using AdditionalCheese.Generator.Modules.Placement;
using AdditionalCheese.Generator.Plugin;
using AdditionalCheese.Placement.Solving;
using AdditionalCheese.Placement.World;
using Mutagen.Bethesda.Plugins;
using static AdditionalCheese.Generator.Tests.Placement.Shapes;

namespace AdditionalCheese.Generator.Tests.Placement;

/// <summary>Le solveur entier, sur des étals et des tables fabriqués.</summary>
public sealed class SolverTests
{
    private const int SiteCount = 40;
    private const int Target = 90;
    private const int Seed = 7;

    private static readonly CheeseCatalog Catalog = CheeseCatalog.Load(RepoPaths.Locate());
    private static readonly Larder Larder = new(Catalog, (_, _) => Block(Vector3.Zero, new Vector3(12, 12, 6)));
    private static readonly FormKey Owner = FormKey.Factory("0ABCDE:Skyrim.esm");

    [Fact]
    public void La_meme_graine_donne_le_meme_monde()
    {
        var first = Solve(Seed, []);
        Assert.Equal(Lines(first), Lines(Solve(Seed, [])));
        Assert.NotEqual(Lines(first), Lines(Solve(Seed + 1, [])));
    }

    [Fact]
    public void Aucun_fromage_n_en_touche_un_autre()
    {
        var all = Solve(Seed, []);
        Assert.Contains(all.GroupBy(p => p.Site.Cell), g => g.Count() > 1);
        Assert.All(all.GroupBy(p => p.Surface), g => Assert.DoesNotContain(Pairs(g.ToList()), p => p.A.Clashes(p.B, 0)));
    }

    [Fact]
    public void Un_patch_contourne_les_fromages_du_plugin_principal()
    {
        List<CheesePlacement> occupied = [.. Solve(Seed, []).Select((p, i) => p.ToPlacement(i))];
        var added = Solve(Seed, occupied);

        Assert.NotEmpty(added);
        Assert.All(added, p => Assert.DoesNotContain(
            occupied.Where(o => o.CellKey == p.Site.Cell),
            o => p.Place.Pose.Clashes(Larder.PoseOf(o, p.Surface.Origin), 0)));
    }

    [Fact]
    public void Un_fromage_reprend_le_proprietaire_et_le_rang_de_son_ancre() => Assert.All(Solve(Seed, []), p =>
    {
        var placement = p.ToPlacement(1);
        Assert.Equal((p.Anchor.Owner, p.Anchor.OwnerRank), (placement.OwnerKey, placement.OwnerRank));
    });

    [Fact]
    public void Un_placement_fige_qui_tient_toujours_garde_sa_pose_et_son_identifiant()
    {
        List<CheesePlacement> frozen = [.. Solve(Seed, []).Select((p, i) => p.ToPlacement(i))];
        var moved = frozen[0] with { Position = [frozen[0].Position[0] + 500, frozen[0].Position[1], frozen[0].Position[2]] };
        var solver = Prepare(Seed + 1, []);

        Assert.Equal([moved], solver.Keep([moved, .. frozen.Skip(1)]));
        Assert.Equal(frozen.Skip(1).ToHashSet(), solver.Planter.All.Select(p => p.ToPlacement(0)).ToHashSet());
    }

    [Fact]
    public void Chaque_donjon_est_servi_et_aucun_autre_lieu_ne_l_est()
    {
        const int Dungeons = 12;
        var solver = new Solver(Catalog, Larder,
            [.. Enumerable.Range(0, Dungeons).Select(i => Stage(i, PlaceKind.Fort)), .. Enumerable.Range(Dungeons, Dungeons).Select(i => Stage(i))],
            new Random(Seed), []);

        solver.PlantDungeons(Dungeons * Taste.CellCap(PlaceKind.Fort) / 2);

        var all = solver.Planter.All.ToList();
        Assert.All(all, p => Assert.Equal(PlaceKind.Fort, p.Site.Kind));
        Assert.All(all.GroupBy(p => p.Site.Cell), g => Assert.InRange(g.Count(), 1, Taste.CellCap(PlaceKind.Fort)));
        Assert.Equal(Dungeons, all.Select(p => p.Site.Cell).Distinct().Count());
    }

    [Fact]
    public void Un_monde_sans_donjon_ne_recoit_rien_de_plus()
    {
        var solver = Prepare(Seed, []);

        solver.PlantDungeons(Target);

        Assert.Empty(solver.Planter.All);
    }

    private static List<Planted> Solve(int seed, IReadOnlyList<CheesePlacement> occupied)
    {
        var solver = Prepare(seed, occupied);
        solver.Fill(Target);
        return [.. solver.Planter.All];
    }

    private static Solver Prepare(int seed, IReadOnlyList<CheesePlacement> occupied) =>
        new(Catalog, Larder, [.. Enumerable.Range(0, SiteCount).Select(i => Stage(i))], new Random(seed), occupied);

    /// <summary>Un étal de 120 unités dans la châtellerie de Blancherive, avec deux ancres dont une appartient à quelqu'un.</summary>
    private static Stage Stage(int index, PlaceKind kind = PlaceKind.Marche)
    {
        var origin = new Vector3(1000 * index, 0, 100);
        var site = new Site(new FormKey(PluginContext.OfficialMasters[0], (uint)(0x1000 + index)), $"{kind}{index}", "whiterun", kind, Import: true);
        Anchor[] anchors =
        [
            new(new FormKey(site.Cell.ModKey, (uint)(0x2000 + (2 * index))), origin, Owner, 1),
            new(new FormKey(site.Cell.ModKey, (uint)(0x2001 + (2 * index))), origin + new Vector3(20, 0, 0), null, null),
        ];
        Pocket[] pockets = [new([.. Triangles(Block(new Vector3(0, 0, -4), new Vector3(120, 120, 4)), 0)], [true])];
        return new Stage(new Surface(site, SurfaceKind.Etal, "SMarketStall01", 0, anchors), () => pockets);
    }

    private static IEnumerable<(Pose A, Pose B)> Pairs(List<Planted> planted) =>
        planted.SelectMany((a, i) => planted.Skip(i + 1).Select(b => (a.Place.Pose, b.Place.Pose)));

    private static List<string> Lines(IEnumerable<Planted> planted) =>
        [.. planted.Select(p => p.ToPlacement(1)).Select(p => $"{p.Id} {p.Cheese} {p.Variant} {string.Join(' ', p.Position)} {string.Join(' ', p.Rotation)}")];
}
