using AdditionalCheese.Generator.Catalog;
using Mutagen.Bethesda;
using Mutagen.Bethesda.Plugins;
using Mutagen.Bethesda.Plugins.Binary.Parameters;
using Mutagen.Bethesda.Plugins.Cache;
using Mutagen.Bethesda.Skyrim;
using Mutagen.Bethesda.Strings;

namespace AdditionalCheese.Generator.Plugin;

/// <summary>Ce que reçoit chaque module : le plugin en construction, le registre, le catalogue et les plugins dont il dépend.</summary>
internal sealed class PluginContext : IDisposable
{
    public static readonly ModKey ModKey = PluginTarget.Main.ModKey;

    /// <summary>Seuls masters admis pour le mod lui-même : il ne dépend d'aucun autre mod.</summary>
    public static readonly ModKey[] OfficialMasters =
        [.. new[] { "Skyrim.esm", "Update.esm", "Dawnguard.esm", "HearthFires.esm", "Dragonborn.esm" }.Select(n => ModKey.FromFileName(n))];

    private readonly List<ISkyrimModDisposableGetter> _masters;
    private readonly FormKeyRegistry _items;

    public PluginContext(RepoPaths paths, string gameData, string registryPath)
        : this(PluginTarget.Main, paths, gameData, registryPath, registryPath, [])
    {
    }

    /// <param name="itemsRegistryPath">Registre du plugin principal, où sont les FormID des consommables.</param>
    /// <param name="thirdParty">Fichiers des plugins tiers de la cible.</param>
    public PluginContext(PluginTarget target, RepoPaths paths, string gameData, string registryPath, string itemsRegistryPath, IReadOnlyList<string> thirdParty)
    {
        if (!thirdParty.Select(p => ModKey.FromFileName(Path.GetFileName(p))).SequenceEqual(target.ThirdParty))
        {
            throw new GeneratorException($"La cible {target.Name} attend : --third-party \"{string.Join(';', target.ThirdParty)}\"");
        }

        Target = target;
        Paths = paths;
        Catalog = CheeseCatalog.Load(paths);
        Registry = FormKeyRegistry.Load(registryPath, target.ModKey);
        _items = target.IsPatch ? FormKeyRegistry.Load(itemsRegistryPath, ModKey) : Registry;
        Mod = new SkyrimMod(target.ModKey, SkyrimRelease.SkyrimSE);
        var read = new BinaryReadParameters { StringsParam = new StringsReadParameters { TargetLanguage = Language.English } };
        _masters = [.. OfficialMasters.Select(m => Path.Combine(gameData, m.FileName)).Concat(thirdParty)
            .Select(p => SkyrimMod.CreateFromBinaryOverlay(p, SkyrimRelease.SkyrimSE, read))];
        LinkCache = _masters.ToImmutableLinkCache();
    }

    public PluginTarget Target { get; }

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
        if (!cheese.Mass.ContainsKey(variant))
        {
            throw new GeneratorException($"{cheeseId} n'a pas de variante {variant}.");
        }

        var editorId = cheese.EditorId(variant);
        return !Target.IsPatch || _items.Contains(editorId)
            ? _items.For(editorId)
            : throw new GeneratorException($"{editorId} n'a pas de FormID : générer d'abord le plugin principal.");
    }

    public void Dispose() => _masters.ForEach(m => m.Dispose());
}
