using System.Numerics;
using System.Text.Json;
using AdditionalCheese.Placement.Assets;
using AdditionalCheese.Placement.Solving;
using AdditionalCheese.Placement.World;
using Mutagen.Bethesda.Plugins;

namespace AdditionalCheese.Placement;

/// <summary>
/// Cherche dans des intérieurs où dresser un tas de fromages, puis extrait la matière qui entoure chaque endroit, réunie de toutes
/// les configurations : <c>tools/tas</c> y fait tomber les fromages.
/// </summary>
internal static class GroundCommand
{
    public static int Run(CommandLine options, Action<string> log)
    {
        var cells = options["--cells"].Split(',').Select(c => FormKey.Factory(c)).ToHashSet();
        foreach (var disputed in PrepareCommand.Disputed(options, cells))
        {
            log($"{disputed} écartée : USSEP ou le Creation Club corrige cette cellule");
            cells.Remove(disputed);
        }

        var radius = options.Number("--radius", 55);
        var found = new Dictionary<FormKey, List<Ground>>();
        foreach (var configuration in options["--configs"].Split(','))
        {
            var order = options.LoadOrder(configuration);
            var world = new GameWorld(order, c => cells.Contains(c.Key));
            var assets = new AssetLibrary(order, "meshes");
            foreach (var key in cells)
            {
                var scene = new Scene(world, assets, world.Cells[key]);
                if (!found.TryGetValue(key, out var grounds))
                {
                    grounds = found[key] = [.. GroundFinder.Search(scene, radius).Take(options.Number("--count", 6))];
                }

                grounds.RemoveAll(g => !GroundFinder.IsClear(scene, g.Foot - scene.Origin, radius));
                grounds.ForEach(g => g.Add(scene, radius));
                log($"{configuration} {world.Cells[key].EditorId} : {grounds.Count} endroits");
            }
        }

        File.WriteAllText(options["--out"], JsonSerializer.Serialize(found.ToDictionary(f => f.Key.ToString(), f => f.Value.Select(g => g.Export()))));
        return 0;
    }
}
