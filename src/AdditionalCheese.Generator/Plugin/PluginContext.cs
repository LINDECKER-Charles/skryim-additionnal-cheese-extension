using AdditionalCheese.Generator.Catalog;
using Mutagen.Bethesda;
using Mutagen.Bethesda.Plugins;
using Mutagen.Bethesda.Plugins.Binary.Parameters;
using Mutagen.Bethesda.Plugins.Cache;
using Mutagen.Bethesda.Skyrim;
using Mutagen.Bethesda.Strings;

namespace AdditionalCheese.Generator.Plugin;

/// <summary>Ce que reçoit chaque module : le plugin en construction, le registre, le catalogue et les masters officiels.</summary>
internal sealed class PluginContext : IDisposable
{
    public static readonly ModKey ModKey = ModKey.FromFileName("AdditionalCheese.esp");

    /// <summary>Seuls masters admis : le mod ne dépend d'aucun autre mod.</summary>
    public static readonly ModKey[] OfficialMasters =
        [.. new[] { "Skyrim.esm", "Update.esm", "Dawnguard.esm", "HearthFires.esm", "Dragonborn.esm" }.Select(n => ModKey.FromFileName(n))];

    private readonly List<ISkyrimModDisposableGetter> _masters;

    public PluginContext(RepoPaths paths, string gameData, string registryPath)
    {
        Paths = paths;
        Catalog = CheeseCatalog.Load(paths);
        Registry = FormKeyRegistry.Load(registryPath, ModKey);
        Mod = new SkyrimMod(ModKey, SkyrimRelease.SkyrimSE);
        var read = new BinaryReadParameters { StringsParam = new StringsReadParameters { TargetLanguage = Language.English } };
        _masters = [.. OfficialMasters.Select(m => SkyrimMod.CreateFromBinaryOverlay(Path.Combine(gameData, m.FileName), SkyrimRelease.SkyrimSE, read))];
        LinkCache = _masters.ToImmutableLinkCache();
    }

    public RepoPaths Paths { get; }

    public CheeseCatalog Catalog { get; }

    public FormKeyRegistry Registry { get; }

    public SkyrimMod Mod { get; }

    public IReadOnlyList<ISkyrimModGetter> Masters => _masters;

    public ILinkCache<ISkyrimMod, ISkyrimModGetter> LinkCache { get; }

    /// <summary>Consommable d'un fromage. Valable avant même que le module des objets l'ait créé.</summary>
    public FormKey Item(string cheeseId, CheeseVariant variant)
    {
        var cheese = Catalog[cheeseId];
        return cheese.Mass.ContainsKey(variant)
            ? Registry.For(cheese.EditorId(variant))
            : throw new GeneratorException($"{cheeseId} n'a pas de variante {variant}.");
    }

    public void Dispose() => _masters.ForEach(m => m.Dispose());
}
