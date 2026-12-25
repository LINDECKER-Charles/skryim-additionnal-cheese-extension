using System.Buffers.Binary;
using AdditionalCheese.Generator.Plugin;
using Mutagen.Bethesda;
using Mutagen.Bethesda.Plugins;
using Mutagen.Bethesda.Plugins.Aspects;
using Mutagen.Bethesda.Skyrim;
using Mutagen.Bethesda.Strings;

namespace AdditionalCheese.Generator.Tests.Plugin;

/// <summary>Fichiers de langue et en-tête du plugin produit, relus sur le disque. Ignorés sur un poste sans le jeu.</summary>
public sealed class LocalizationTests : IDisposable
{
    private const int HeaderVersionOffset = 30;

    private readonly string _folder = Directory.CreateTempSubdirectory("ace-").FullName;

    [Fact]
    public void Chaque_langue_a_toutes_les_cles_et_les_lieux_gardent_leur_nom()
    {
        Assert.SkipUnless(Directory.Exists(GameData()), "Skyrim Special Edition n'est pas installé.");
        var output = Path.Combine(_folder, PluginTarget.Main.ModKey.FileName);
        using var context = new PluginContext(RepoPaths.Locate(), GameData()!, Path.Combine(_folder, "formids.json"));
        PluginBuilder.Build(context, ["items", "placement"], output);
        using var plugin = SkyrimMod.CreateFromBinaryOverlay(output, SkyrimRelease.SkyrimSE);

        Assert.True(plugin.UsingLocalization);
        Assert.Equal(1.70f, BinaryPrimitives.ReadSingleLittleEndian(File.ReadAllBytes(output).AsSpan(HeaderVersionOffset)));
        Assert.Equal(StringTables.Languages.Count * 3, Directory.GetFiles(StringTables.Folder(output)).Length);
        foreach (var source in Enum.GetValues<StringsSource>())
        {
            var keys = Keys(Language.English, source);
            Assert.All(StringTables.Languages, l => Assert.Equal(keys, Keys(l, source)));
        }

        Assert.NotEmpty(Keys(Language.English, StringsSource.Normal));
        Assert.All(plugin.Ingestibles, i => Assert.All(StringTables.Languages, l => Assert.Equal(context.Mod.Ingestibles[i.FormKey].Name!.String, i.Name!.Lookup(l))));
        Assert.All(plugin.EnumerateMajorRecords<ICellGetter>(), c => SameNames(context.LinkCache.Resolve<ICellGetter>(c.FormKey), c));
        Assert.All(plugin.Worldspaces, w => SameNames(context.LinkCache.Resolve<IWorldspaceGetter>(w.FormKey), w));
    }

    [Theory]
    [InlineData(0x7FF)]
    [InlineData(0x1000)]
    public void Un_FormID_hors_de_la_plage_legere_arrete_la_generation(uint id)
    {
        var mod = new SkyrimMod(PluginTarget.Main.ModKey, SkyrimRelease.SkyrimSE);
        mod.Keywords.Add(new Keyword(new FormKey(mod.ModKey, FormKeyRegistry.First), SkyrimRelease.SkyrimSE));
        mod.Keywords.Add(new Keyword(new FormKey(mod.ModKey, FormKeyRegistry.LastLight), SkyrimRelease.SkyrimSE));
        PluginBuilder.CheckLightRange(mod);

        mod.Keywords.Add(new Keyword(new FormKey(mod.ModKey, id), SkyrimRelease.SkyrimSE));

        Assert.Throws<GeneratorException>(() => PluginBuilder.CheckLightRange(mod));
    }

    public void Dispose() => Directory.Delete(_folder, recursive: true);

    private static void SameNames(ITranslatedNamedGetter game, ITranslatedNamedGetter ours) => Assert.All(
        StringTables.Languages,
        l => Assert.Equal(game.Name?.TryLookup(l, out var name) == true ? name : game.Name?.String, ours.Name?.Lookup(l)));

    private uint[] Keys(Language language, StringsSource source)
    {
        var name = StringsUtility.GetFileName(StringsLanguageFormat.FullName, PluginTarget.Main.ModKey, language, source);
        var file = File.ReadAllBytes(Path.Combine(StringTables.Folder(Path.Combine(_folder, "x")), name)).AsSpan();
        var keys = new uint[BinaryPrimitives.ReadInt32LittleEndian(file)];
        for (var i = 0; i < keys.Length; i++)
        {
            keys[i] = BinaryPrimitives.ReadUInt32LittleEndian(file[(8 + i * 8)..]);
        }

        return [.. keys.Order()];
    }

    private static string? GameData()
    {
        try
        {
            return RepoPaths.GameData();
        }
        catch (IOException)
        {
            return null;
        }
    }
}
