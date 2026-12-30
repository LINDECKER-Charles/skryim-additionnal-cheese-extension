using AdditionalCheese.Generator.Catalog;
using AdditionalCheese.Generator.Modules.Piles;
using AdditionalCheese.Generator.Modules.Placement;
using AdditionalCheese.Generator.Plugin;
using Mutagen.Bethesda;
using Mutagen.Bethesda.Plugins;
using Mutagen.Bethesda.Skyrim;
using Mutagen.Bethesda.Strings;

namespace AdditionalCheese.Generator.Tests.Piles;

/// <summary>Les tas de Shéogorath : le plan écrit à la main, les poses calculées, et ce que le plugin en fait.</summary>
public sealed class PileTests : IDisposable
{
    private const int MostPiles = 6;
    private const float Reach = 130;

    private readonly RepoPaths _paths = RepoPaths.Locate();
    private readonly string _folder = Directory.CreateTempSubdirectory("ace-").FullName;

    [Fact]
    public void Les_tas_restent_rares_consequents_et_loin_les_uns_des_autres()
    {
        var piles = PileCatalog.Load(_paths);

        Assert.InRange(piles.Count, 1, MostPiles);
        Assert.Equal(piles.Count, piles.Select(p => p.Cell).Distinct().Count());
        Assert.All(piles, p => Assert.InRange(p.Cheeses.Values.Sum(), 25, 40));
        Assert.All(piles, p => Assert.Contains(p.Cell.ModKey, PluginContext.OfficialMasters));
    }

    [Fact]
    public void Chaque_mot_est_ecrit_en_anglais_et_en_francais() => Assert.All(PileCatalog.Load(_paths), pile =>
    {
        foreach (var language in new[] { Language.English, Language.French })
        {
            Assert.NotEmpty(pile.Note.Title[language]);
            Assert.All(pile.Note.Text[language], line => Assert.DoesNotContain(line, c => c is '<' or '>'));
        }

        Assert.Equal(pile.Note.Text[Language.English].Count, pile.Note.Text[Language.French].Count);
    });

    [Fact]
    public void Les_poses_sont_celles_du_plan()
    {
        var catalog = CheeseCatalog.Load(_paths);
        var poses = PileCatalog.Poses(_paths).ToLookup(p => p.Pile);
        var piles = PileCatalog.Load(_paths);

        Assert.Equal(piles.Select(p => p.Id).Order(), poses.Select(g => g.Key).Order());
        Assert.All(piles, pile =>
        {
            var objects = poses[pile.Id].ToList();
            Assert.Single(objects, p => p.Cheese is null);
            Assert.Equal(
                pile.Cheeses.Select(c => (c.Key, c.Value)).Order(),
                objects.Where(p => p.Cheese is not null).GroupBy(p => p.Cheese!).Select(g => (g.Key, g.Count())).Order());
            Assert.All(objects, p => Assert.InRange(Distance(p, pile.Foot), 0, Reach));
            Assert.All(objects.Where(p => p.Cheese is not null), p => Assert.Contains(p.Variant, catalog[p.Cheese!].Variants));
        });
    }

    [Fact]
    public void Aucun_autre_fromage_n_est_pose_dans_un_tas()
    {
        var placements = PlacementFile.Read(Path.Combine(_paths.Catalog, "placements.json")).ToLookup(p => p.CellKey);

        Assert.All(PileCatalog.Load(_paths), pile => Assert.All(placements[pile.Cell], p =>
            Assert.True(Distance(p.Position, pile.Foot) > Reach, p.Id)));
    }

    [Fact]
    public void Le_plugin_pose_chaque_tas_immobile_avec_son_mot()
    {
        Assert.SkipUnless(GameIsInstalled(), "Skyrim Special Edition n'est pas installé.");
        using var context = new PluginContext(_paths, RepoPaths.GameData(), Path.Combine(_folder, "formids.json"));
        var output = Path.Combine(_folder, PluginTarget.Main.ModKey.FileName);
        PluginBuilder.Build(context, ["items", "piles"], output);
        using var plugin = SkyrimMod.CreateFromBinaryOverlay(output, SkyrimRelease.SkyrimSE);

        var references = plugin.EnumerateMajorRecords<IPlacedObjectGetter>().ToList();
        var piles = PileCatalog.Load(_paths);
        Assert.Equal(PileCatalog.Poses(_paths).Count, references.Count);
        Assert.All(references, r => Assert.Equal(PileModule.DontSettle, r.MajorRecordFlagsRaw & PileModule.DontSettle));
        Assert.Equal(piles.Select(p => p.Cell).Order(FormKey.AlphabeticalComparer()), plugin.EnumerateMajorRecords<ICellGetter>().Select(c => c.FormKey).Order(FormKey.AlphabeticalComparer()));
        Assert.All(piles, pile =>
        {
            var note = Assert.Single(plugin.Books, b => b.EditorID == $"ACE_Note_{pile.Id}");
            Assert.Single(references, r => r.Base.FormKey == note.FormKey);
            foreach (var language in new[] { Language.English, Language.French })
            {
                Assert.Equal(pile.Note.Title[language], note.Name!.Lookup(language));
                Assert.All(pile.Note.Text[language], line => Assert.Contains(line, note.BookText.Lookup(language)));
            }

            Assert.Equal(note.BookText.Lookup(Language.English), note.BookText.Lookup(Language.German));
        });
    }

    public void Dispose() => Directory.Delete(_folder, recursive: true);

    private static double Distance(PilePose pose, IReadOnlyList<float> foot) => Distance(pose.Position, foot);

    private static double Distance(IReadOnlyList<float> a, IReadOnlyList<float> b) => Math.Sqrt(a.Zip(b, (x, y) => (double)(x - y) * (x - y)).Sum());

    private static bool GameIsInstalled()
    {
        try
        {
            return Directory.Exists(RepoPaths.GameData());
        }
        catch (IOException)
        {
            return false;
        }
    }
}
