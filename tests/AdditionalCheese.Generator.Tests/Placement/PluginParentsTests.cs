using AdditionalCheese.Generator.Modules.Placement;
using AdditionalCheese.Generator.Plugin;
using Mutagen.Bethesda;
using Mutagen.Bethesda.Skyrim;

namespace AdditionalCheese.Generator.Tests.Placement;

/// <summary>Construit les placements contre le vrai jeu ; ignoré là où il n'est pas installé.</summary>
public sealed class PluginParentsTests : IDisposable
{
    private readonly string _folder = Directory.CreateTempSubdirectory("ace-").FullName;

    [Fact]
    public void Les_parents_sont_ceux_du_dernier_master_et_rien_d_autre_n_est_touche()
    {
        var paths = RepoPaths.Locate();
        Assert.SkipUnless(GameIsInstalled(), "Skyrim Special Edition n'est pas installé.");

        var output = Path.Combine(_folder, PluginTarget.Main.ModKey.FileName);
        using var context = new PluginContext(paths, RepoPaths.GameData(), Path.Combine(_folder, "formids.json"));
        PluginBuilder.Build(context, ["placement"], output);
        using var plugin = SkyrimMod.CreateFromBinaryOverlay(output, SkyrimRelease.SkyrimSE);

        var placements = PlacementFile.Read(Path.Combine(paths.Catalog, "placements.json"));
        var records = plugin.EnumerateMajorRecords().ToList();
        Assert.Equal(placements.Count, records.OfType<IPlacedObjectGetter>().Count());
        Assert.All(records, r => Assert.True(r is ICellGetter or IWorldspaceGetter or IPlacedObjectGetter, r.GetType().Name));
        Assert.All(records.OfType<IPlacedObjectGetter>(), r => Assert.Equal(PluginTarget.Main.ModKey, r.FormKey.ModKey));
        Assert.All(records.OfType<ICellGetter>(), c => Assert.True(ParentComparer.Same(context.LinkCache.Resolve<ICellGetter>(c.FormKey), c), c.ToString()));
        Assert.All(records.OfType<IWorldspaceGetter>(), w => Assert.True(ParentComparer.Same(context.LinkCache.Resolve<IWorldspaceGetter>(w.FormKey), w), w.ToString()));
    }

    public void Dispose() => Directory.Delete(_folder, recursive: true);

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
