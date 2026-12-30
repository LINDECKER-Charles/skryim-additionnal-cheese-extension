using Mutagen.Bethesda.Plugins;

namespace AdditionalCheese.Generator.Plugin;

/// <summary>
/// Un plugin produit : son nom, les plugins tiers qu'il a le droit d'avoir pour masters, son registre et ses modules par défaut.
/// </summary>
/// <param name="ThirdParty">Plugins tiers attendus sur la ligne de commande, dans leur ordre de chargement.</param>
internal sealed record PluginTarget(
    string Name,
    ModKey ModKey,
    IReadOnlyList<ModKey> ThirdParty,
    bool IsMaster,
    string RegistryFile,
    IReadOnlyList<string> Modules)
{
    /// <summary>Le mod lui-même. Il ne dépend que du jeu.</summary>
    public static readonly PluginTarget Main = new(
        "main", ModKey.FromFileName("AdditionalCheese.esp"), [], IsMaster: true, "formids.json", ["items", "merchants", "loot", "piles", "placement"]);

    /// <summary>Patch facultatif : des fromages sur les étals et tables que JK's Skyrim ajoute dans les villes.</summary>
    public static readonly PluginTarget JksSkyrim = new(
        "jk", ModKey.FromFileName("AdditionalCheese - JKs Skyrim.esp"), [ModKey.FromFileName("JKs Skyrim.esp")], IsMaster: false, "formids-jk.json", ["placement-jk"]);

    /// <summary>
    /// Patch facultatif : les corrections d'USSEP sur les cellules que le mod recopie. ESM lui aussi, pour se charger juste après
    /// le mod et laisser la main à tous les esp d'ambiance.
    /// </summary>
    public static readonly PluginTarget Ussep = new(
        "ussep",
        ModKey.FromFileName("AdditionalCheese - USSEP.esp"),
        [ModKey.FromFileName("unofficial skyrim special edition patch.esp")],
        IsMaster: true,
        "formids-ussep.json",
        ["ussep-parents"]);

    private static readonly PluginTarget[] All = [Main, JksSkyrim, Ussep];

    public static IEnumerable<string> Names => All.Select(t => t.Name);

    /// <summary>Vrai pour un fichier produit par ce dépôt.</summary>
    public static bool IsOurs(string plugin) => All.Any(t => string.Equals(t.ModKey.FileName, plugin, StringComparison.OrdinalIgnoreCase));

    /// <summary>Un patch pose les fromages du plugin principal : il l'a donc pour master.</summary>
    public bool IsPatch => this != Main;

    public IReadOnlyList<ModKey> AllowedMasters => IsPatch ? [.. PluginContext.OfficialMasters, Main.ModKey, .. ThirdParty] : PluginContext.OfficialMasters;

    /// <summary>Masters déclarés même sans enregistrement en commun : le jeu charge un plugin après ses masters.</summary>
    public IEnumerable<ModKey> LoadsAfter => IsPatch ? [Main.ModKey, .. ThirdParty] : [];

    public static PluginTarget Parse(string name) =>
        All.FirstOrDefault(t => t.Name == name) ?? throw new GeneratorException($"Cible inconnue : {name} (attendu : {string.Join(", ", Names)})");
}
