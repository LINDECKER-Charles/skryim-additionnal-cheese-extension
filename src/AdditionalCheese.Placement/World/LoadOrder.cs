using AdditionalCheese.Generator;
using AdditionalCheese.Generator.Plugin;

namespace AdditionalCheese.Placement.World;

/// <summary>
/// Une configuration de jeu : plugins du premier au dernier chargé, dossiers de données du moins au plus prioritaire.
/// </summary>
internal sealed record LoadOrder(string Name, IReadOnlyList<string> Plugins, IReadOnlyList<string> Folders)
{
    public static LoadOrder Vanilla(string gameData) =>
        new("vanilla", [.. PluginContext.OfficialMasters.Select(m => Path.Combine(gameData, m.FileName))], [gameData]);

    /// <summary>Ajoute un mod installé dans son propre dossier.</summary>
    public LoadOrder With(string name, string plugin) =>
        new(name, [.. Plugins, plugin], [.. Folders, Path.GetDirectoryName(plugin)!]);

    /// <summary>
    /// Ordre de chargement d'un profil Mod Organizer 2, lu sans rien y écrire. Les plugins de ce mod n'en font pas partie : chaque
    /// fromage déjà installé se heurterait à lui-même.
    /// </summary>
    public static LoadOrder FromModOrganizer(string name, string profile, string mods, string gameData)
    {
        var overwrite = Path.Combine(Path.GetDirectoryName(mods)!, "overwrite");
        string[] folders =
        [
            gameData,
            .. File.ReadLines(Path.Combine(profile, "modlist.txt"))
                .Where(l => l.StartsWith('+')).Select(l => Path.Combine(mods, l[1..])).Where(Directory.Exists).Reverse(),
            overwrite,
        ];
        var active = File.ReadLines(Path.Combine(profile, "plugins.txt")).Where(l => l.StartsWith('*')).Select(l => l[1..])
            .ToHashSet(StringComparer.OrdinalIgnoreCase);
        var ordered = File.ReadLines(Path.Combine(profile, "loadorder.txt")).Where(l => l.Length > 0 && l[0] != '#').ToList();
        var explicitly = File.ReadLines(Path.Combine(profile, "plugins.txt")).Where(l => l.Length > 0 && l[0] != '#')
            .Select(l => l.TrimStart('*')).ToHashSet(StringComparer.OrdinalIgnoreCase);
        var plugins = ordered.Where(p => (active.Contains(p) || !explicitly.Contains(p)) && !PluginTarget.IsOurs(p))
            .Select(p => folders.Reverse().Select(f => Path.Combine(f, p)).FirstOrDefault(File.Exists))
            .OfType<string>().ToList();
        return plugins.Count > 0 ? new LoadOrder(name, plugins, folders) : throw new GeneratorException($"Aucun plugin actif dans {profile}");
    }
}
