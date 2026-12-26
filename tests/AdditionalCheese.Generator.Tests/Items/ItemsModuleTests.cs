using AdditionalCheese.Generator.Catalog;
using AdditionalCheese.Generator.Modules.Items;
using AdditionalCheese.Generator.Plugin;
using Mutagen.Bethesda;
using Mutagen.Bethesda.Plugins;
using Mutagen.Bethesda.Skyrim;

namespace AdditionalCheese.Generator.Tests.Items;

/// <summary>Enregistrements produits, relus en mémoire. Ignorés sur un poste sans le jeu.</summary>
public sealed class ItemsModuleTests : IDisposable
{
    private const int EffectBudget = 60;

    private readonly string _registry = Path.Combine(Path.GetTempPath(), $"ace-{Guid.NewGuid():N}.json");
    private readonly PluginContext _context;

    public ItemsModuleTests()
    {
        var data = GameData();
        Assert.SkipWhen(data is null, "Skyrim SE n'est pas installé sur ce poste.");
        _context = new PluginContext(RepoPaths.Locate(), data!, _registry);
        new ItemsModule().Apply(_context);
    }

    [Fact]
    public void Chaque_variante_a_son_consommable_vendu_comme_nourriture()
    {
        var expected = _context.Catalog.Cheeses.SelectMany(c => c.Variants.Select(v => (Key: _context.Item(c.Id, v), Model: c.ModelPath(v))));
        var items = _context.Mod.Ingestibles.ToDictionary(i => i.FormKey);

        Assert.Equal(expected.Select(e => e.Key).ToHashSet(), items.Keys.ToHashSet());
        Assert.All(expected, e => Assert.Equal(e.Model, items[e.Key].Model!.File.GivenPath, ignoreCase: true));
        Assert.All(items.Values, i => Assert.True(i.Flags.HasFlag(Ingestible.Flag.FoodItem | Ingestible.Flag.NoAutoCalc)));
        Assert.All(items.Values, i => Assert.Contains(FormKey.Factory("08CDEA:Skyrim.esm"), i.Keywords!.Select(k => k.FormKey)));
    }

    [Fact]
    public void Chaque_consommable_porte_le_mot_cle_de_son_icone()
    {
        var cheese = _context.Mod.Keywords.Single(k => k.EditorID == ConsumableFactory.CheeseKeyword);

        Assert.All(_context.Mod.Ingestibles, i => Assert.Contains(cheese.FormKey, i.Keywords!.Select(k => k.FormKey)));
    }

    [Fact]
    public void Tous_les_liens_menent_a_un_enregistrement_et_aucun_effet_n_est_orphelin()
    {
        using var cache = _context.Mod.ToImmutableLinkCache();
        foreach (var link in _context.Mod.EnumerateMajorRecords().SelectMany(r => r.EnumerateFormLinks()).Where(l => !l.IsNull))
        {
            Assert.True(
                cache.TryResolve(link.FormKey, link.Type, out _) || _context.LinkCache.TryResolve(link.FormKey, link.Type, out _),
                $"{link.FormKey} ({link.Type.Name})");
        }

        var used = _context.Mod.Ingestibles.SelectMany(i => i.Effects).Select(e => e.BaseEffect.FormKey).ToHashSet();
        Assert.All(_context.Mod.MagicEffects, m => Assert.Contains(m.FormKey, used));
    }

    [Fact]
    public void Une_valeur_modifiee_ne_se_cumule_pas_et_retombe_a_la_fin()
    {
        var modifiers = _context.Mod.MagicEffects.Where(m => m.Archetype.ActorValue != ActorValue.None).ToList();

        Assert.NotEmpty(modifiers);
        Assert.All(modifiers, m =>
        {
            var archetype = Assert.IsType<MagicEffectPeakValueModArchetype>(m.Archetype);
            Assert.False(archetype.Association.IsNull);
            Assert.Contains(archetype.Association.FormKey, m.Keywords!.Select(k => k.FormKey));
            Assert.True(m.Flags.HasFlag(MagicEffect.Flag.Recover));
        });
    }

    [Fact]
    public void Un_perk_ou_une_lumiere_remplace_le_precedent()
    {
        var others = _context.Mod.MagicEffects.Where(m => m.Archetype.ActorValue == ActorValue.None && m.VirtualMachineAdapter is null).ToList();

        Assert.NotEmpty(others);
        Assert.All(others, m =>
        {
            Assert.True(m.Flags.HasFlag(MagicEffect.Flag.DispelWithKeywords | MagicEffect.Flag.Recover));
            Assert.Single(m.Keywords!);
        });
        Assert.Equal(others.Count, others.Select(m => m.Keywords![0].FormKey).Distinct().Count());
    }

    [Fact]
    public void Remanger_une_vision_nocturne_ne_la_coupe_pas()
    {
        var gameEffect = FormKey.Factory("06B10C:Skyrim.esm");
        var vision = Assert.Single(_context.Mod.MagicEffects, m => m.VirtualMachineAdapter is not null);
        var script = Assert.Single(vision.VirtualMachineAdapter!.Scripts);
        var bound = script.Properties.Cast<IScriptObjectPropertyGetter>().ToDictionary(p => p.Name, p => p.Object.FormKey);

        Assert.DoesNotContain(gameEffect, _context.Mod.Ingestibles.SelectMany(i => i.Effects).Select(e => e.BaseEffect.FormKey));
        Assert.False(vision.Flags.HasFlag(MagicEffect.Flag.DispelWithKeywords));
        Assert.Empty(vision.Keywords ?? []);
        Assert.Equal(PapyrusScript.Properties(script.Name).Keys.Order(), bound.Keys.Order());
        Assert.True(_context.Mod.ImageSpaceAdapters.ContainsKey(bound["View"]));
        Assert.All(["Owner", "Shown"], name => Assert.True(_context.Mod.Globals.ContainsKey(bound[name])));
        Assert.True(_context.LinkCache.TryResolve<IGlobalGetter>(bound["GameState"], out _));
    }

    [Fact]
    public void Les_effets_tiennent_dans_leur_budget_de_FormID()
    {
        Assert.InRange(_context.Registry.Used - _context.Mod.Ingestibles.Count, 1, EffectBudget);
    }

    public void Dispose()
    {
        _context?.Dispose();
        File.Delete(_registry);
    }

    private static string? GameData()
    {
        try
        {
            return RepoPaths.GameData() is var data && Directory.Exists(data) ? data : null;
        }
        catch (IOException)
        {
            return null;
        }
    }
}
