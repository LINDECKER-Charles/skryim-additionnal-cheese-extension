using AdditionalCheese.Generator.Modules.Merchants;
using AdditionalCheese.Generator.Plugin;
using Mutagen.Bethesda;
using Mutagen.Bethesda.Plugins;
using Mutagen.Bethesda.Plugins.Records;
using Mutagen.Bethesda.Skyrim;

[assembly: AssemblyFixture(typeof(AdditionalCheese.Generator.Tests.Merchants.MerchantFixture))]

namespace AdditionalCheese.Generator.Tests.Merchants;

/// <summary>Le module des marchands appliqué une fois, avec un registre jetable.</summary>
public sealed class MerchantFixture : IDisposable
{
    private readonly Dictionary<string, IMajorRecordGetter> _records;

    public MerchantFixture()
    {
        var paths = RepoPaths.Locate();
        Context = new PluginContext(paths, RepoPaths.GameData(), Path.Combine(Path.GetTempPath(), $"ace-{Guid.NewGuid():N}.json"));
        Catalog = MerchantCatalog.Load(paths, Context.Catalog);
        new MerchantsModule().Apply(Context);
        _records = Context.Mod.EnumerateMajorRecords().ToDictionary(r => r.EditorID!, IMajorRecordGetter (r) => r);
        Items = Context.Catalog.Cheeses.SelectMany(c => c.Variants.Select(v => (Key: Context.Item(c.Id, v), c.Id))).ToDictionary(p => p.Key, p => p.Id);
    }

    internal PluginContext Context { get; }

    internal MerchantCatalog Catalog { get; }

    /// <summary>Fromage auquel appartient chaque consommable.</summary>
    internal IReadOnlyDictionary<FormKey, string> Items { get; }

    internal T Record<T>(string editorId) => Assert.IsAssignableFrom<T>(_records[editorId]);

    internal IReadOnlyList<FormKey> List(string editorId) => [.. Record<IFormListGetter>(editorId).Items.Select(i => i.FormKey)];

    internal IReadOnlyList<FormKey> Entries(FormKey leveledList) =>
        [.. Context.Mod.LeveledItems[leveledList].Entries!.Select(e => e.Data!.Reference.FormKey)];

    public void Dispose() => Context.Dispose();
}
