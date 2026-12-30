using System.Text.RegularExpressions;
using AdditionalCheese.Generator.Modules.Loot;
using AdditionalCheese.Generator.Modules.Merchants;
using AdditionalCheese.Generator.Plugin;
using Mutagen.Bethesda;
using Mutagen.Bethesda.Plugins;
using Mutagen.Bethesda.Skyrim;
using Noggog;

namespace AdditionalCheese.Generator.Tests.Loot;

/// <summary>Le butin ajoute des fromages sans rien retirer : ce que le script suppose des listes, et ce qu'il en fait.</summary>
public sealed class LootModuleTests : IDisposable
{
    private const LeveledItem.Flag OnePick = LeveledItem.Flag.CalculateFromAllLevelsLessThanOrEqualPlayer;

    private readonly PluginContext _context;
    private readonly LootCatalog _catalog;
    private readonly IReadOnlyList<IScriptPropertyGetter> _properties;

    public LootModuleTests()
    {
        var paths = RepoPaths.Locate();
        _context = new PluginContext(paths, RepoPaths.GameData(), Path.Combine(Path.GetTempPath(), $"ace-{Guid.NewGuid():N}.json"));
        _catalog = LootCatalog.Load(paths);
        new MerchantsModule().Apply(_context);
        new LootModule().Apply(_context);
        var quest = _context.Mod.Quests.Single(q => q.EditorID == LootModule.QuestId);
        _properties = [.. quest.VirtualMachineAdapter!.Scripts.Single(s => s.Name == LootModule.ControllerScript).Properties];
    }

    [Fact]
    public void Chaque_propriete_du_script_est_liee_au_bon_type() => Assert.Equal(
        PapyrusScript.Properties(LootModule.ControllerScript).Select(p => (p.Key, p.Value)).Order(),
        _properties.Select(p => (p.Name, p switch
        {
            IScriptIntListPropertyGetter => "Int[]",
            IScriptObjectListPropertyGetter => "LeveledItem[]",
            _ => "GlobalVariable",
        })).Order());

    [Fact]
    public void Les_tableaux_vont_dans_le_meme_ordre()
    {
        var usual = Lists("Usual");
        var batches = Lists("Batches");

        Assert.Equal(_catalog.Targets.Select(t => t.List), Lists("Targets"));
        Assert.Equal(_catalog.Targets.Select(t => t.Share), _properties.OfType<IScriptIntListPropertyGetter>().Single().Data);
        Assert.Equal(_catalog.Targets.Select(t => $"ACE_Loot_{t.Name}_Usual"), usual.Select(k => Own(k).EditorID));
        Assert.Equal(_catalog.Targets.Select(t => $"ACE_Loot_{t.Name}"), batches.Select(k => Own(k).EditorID));
    }

    [Fact]
    public void Un_lot_refait_le_tirage_habituel_et_y_joint_un_fromage() => Assert.All(_catalog.Targets, target =>
    {
        var batch = Own($"ACE_Loot_{target.Name}");
        var usual = Own($"ACE_Loot_{target.Name}_Usual");

        Assert.Equal(LeveledItem.Flag.UseAll, batch.Flags);
        Assert.Equal(new Percent(0), batch.ChanceNone);
        Assert.Equal([usual.FormKey, Own($"ACE_Loot_{target.Assortment}").FormKey], Entries(batch));
        Assert.Equal(OnePick, usual.Flags);
        Assert.Empty(usual.Entries!);
    });

    /// <summary>Un lot dans une liste qui donne tout serait distribué à chaque fois.</summary>
    [Fact]
    public void Les_listes_visees_ne_donnent_qu_une_entree_a_la_fois() => Assert.All(_catalog.Targets, target =>
    {
        var list = _context.LinkCache.Resolve<ILeveledItemGetter>(target.List);
        Assert.False(list.Flags.HasFlag(LeveledItem.Flag.UseAll), list.EditorID);
        Assert.All(list.Entries!, e => Assert.Equal(1, e.Data!.Level));
    });

    [Fact]
    public void Un_fromage_accompagne_la_part_voulue_des_tirages() => Assert.All(_catalog.Targets, target =>
    {
        var size = _context.LinkCache.Resolve<ILeveledItemGetter>(target.List).Entries!.Count;
        var batches = BatchCount(size, target.Share);

        Assert.InRange(size + batches, 1, StockLists.MaxEntries);
        Assert.InRange(100.0 * batches / (size + batches), target.Share - 5, target.Share + 5);
    });

    [Fact]
    public void Aucune_liste_du_jeu_n_est_reecrite() =>
        Assert.All(_context.Mod.EnumerateMajorRecords(), r => Assert.Equal(_context.Mod.ModKey, r.FormKey.ModKey));

    [Fact]
    public void Le_module_reste_petit() =>
        Assert.InRange(_context.Mod.EnumerateMajorRecords().Count(r => r.EditorID!.StartsWith("ACE_Loot", StringComparison.Ordinal)), 1, 15);

    public void Dispose() => _context.Dispose();

    /// <summary>Formule du script, relue dans sa source pour que les deux ne divergent pas.</summary>
    private static int BatchCount(int size, int share)
    {
        Assert.Matches(new Regex(@"Int count = \(aiSize \* aiShare \+ \(100 - aiShare\) / 2\) / \(100 - aiShare\)"), PapyrusScript.Source(LootModule.ControllerScript));
        return Math.Max(1, ((size * share) + ((100 - share) / 2)) / (100 - share));
    }

    private List<FormKey> Lists(string name) =>
        [.. _properties.OfType<IScriptObjectListPropertyGetter>().Single(p => p.Name == name).Objects.Select(o => o.Object.FormKey)];

    private static IEnumerable<FormKey> Entries(LeveledItem list) => list.Entries!.Select(e => e.Data!.Reference.FormKey);

    private LeveledItem Own(string editorId) => _context.Mod.LeveledItems.Single(l => l.EditorID == editorId);

    private LeveledItem Own(FormKey key) => _context.Mod.LeveledItems[key];
}
