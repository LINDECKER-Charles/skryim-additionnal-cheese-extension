using System.Diagnostics;
using AdditionalCheese.Generator.Plugin;
using AdditionalCheese.Placement.Assets;
using AdditionalCheese.Placement.Solving;
using AdditionalCheese.Placement.World;
using Mutagen.Bethesda.Plugins;
using Mutagen.Bethesda.Skyrim;

namespace AdditionalCheese.Placement;

/// <summary>Extrait d'une configuration de jeu les surfaces où l'on mange ou stocke, et la matière qui les entoure.</summary>
internal static class PrepareCommand
{
    private const string SitesFile = "lieux.txt";
    private const int Finished = 0;
    private const int Remaining = 2;

    private static readonly int Workers = Math.Min(6, Environment.ProcessorCount);

    /// <returns><see cref="Remaining"/> si le temps imparti s'est écoulé avant la fin.</returns>
    public static int Run(CommandLine options, Stopwatch clock, Action<string> log)
    {
        var configuration = options["--config"];
        var folder = options["--stages"];
        var store = new StageStore(folder);
        var order = options.LoadOrder(configuration);
        var limit = TimeSpan.FromSeconds(options.Number("--seconds", 90));

        // USSEP rend leur propriétaire à des vivres que le jeu a oubliés : un fromage libre au milieu serait à prendre sans vol.
        // La configuration source est lue en entier : il faut toutes les portes pour savoir quels lieux sont joignables.
        var source = options.Text("--source", Configurations.Vanilla);
        var first = configuration == source;
        var known = first ? null : ReadSites(folder);
        var world = new GameWorld(order, known is null ? null : Neighbourhood(known), configuration == Configurations.Vanilla ? options["--ussep"] : null);
        var assets = new AssetLibrary(order, "meshes");
        log($"{configuration} lu : {order.Plugins.Count} plugins");

        var finder = new AnchorFinder(world, assets, source == Configurations.Vanilla ? (ModKey?)null : ModKey.FromFileName(Path.GetFileName(order.Plugins[^1])));
        var sites = first ? Sites(world, finder, folder, options, log) : [];
        IReadOnlyList<FormKey> cells = first ? [.. sites.Select(s => s.Cell)] : [.. known!.Select(k => k.Cell).Where(store.HasSurfaces)];
        var todo = cells.Where(c => !store.HasPockets(c, configuration)).ToList();
        var bySite = sites.ToDictionary(s => s.Cell);
        var done = 0;
        Parallel.ForEach(todo, new ParallelOptions { MaxDegreeOfParallelism = Workers }, (key, state) =>
        {
            if (clock.Elapsed > limit)
            {
                state.Stop();
                return;
            }

            if (world.Cells.TryGetValue(key, out var cell))
            {
                var scene = new World.Scene(world, assets, cell);
                if (first)
                {
                    store.Write(key, finder.Surfaces(bySite[key], cell, scene));
                }

                store.Write(key, configuration, [.. store.Surfaces(key).Select(s => Pocket.Around(s, scene))]);
            }
            else
            {
                store.Write(key, configuration, []);
            }

            Interlocked.Increment(ref done);
        });
        log($"{done} cellules préparées, reste {todo.Count - done} ; {assets.Failures.Count} maillages illisibles");
        foreach (var (model, error) in assets.Failures.OrderBy(f => f.Key, StringComparer.OrdinalIgnoreCase))
        {
            log($"illisible : {model} ({error})");
        }

        return done == todo.Count ? Finished : Remaining;
    }

    /// <summary>Lieux à vivres, relus d'une exécution à l'autre. Les cellules que disputent USSEP ou le Creation Club sont laissées de côté.</summary>
    private static List<Site> Sites(GameWorld world, AnchorFinder finder, string folder, CommandLine options, Action<string> log)
    {
        var classifier = new SiteClassifier(world);
        var sites = world.Cells.Values.Where(c => c.Things.Count > 0).Select(classifier.Classify).OfType<Site>()
            .Where(s => finder.Opens(s, world.Cells[s.Cell]))
            .OrderBy(s => s.Cell.ToString(), StringComparer.Ordinal).ToList();
        var disputed = options.Text("--source", Configurations.Vanilla) == Configurations.Vanilla ? Disputed(options, [.. sites.Select(s => s.Cell)]) : [];
        var found = sites.Count;
        sites.RemoveAll(s => disputed.Contains(s.Cell));
        log($"{found} lieux avec vivres, {found - sites.Count} écartés : USSEP ou le Creation Club corrige leur cellule");
        Directory.CreateDirectory(folder);
        File.WriteAllLines(Path.Combine(folder, SitesFile), sites.Select(s => world.Cells[s.Cell]).Select(c => $"{c.Key}\t{c.Worldspace}\t{c.Grid?.X}\t{c.Grid?.Y}"));
        return sites;
    }

    private static List<(FormKey Cell, FormKey? Worldspace, int X, int Y)> ReadSites(string folder) =>
        [.. File.ReadLines(Path.Combine(folder, SitesFile)).Select(l => l.TrimEnd().Split('\t')).Select(p =>
            p.Length == 4 ? (FormKey.Factory(p[0]), FormKey.Factory(p[1]), int.Parse(p[2]), int.Parse(p[3])) : (FormKey.Factory(p[0]), (FormKey?)null, 0, 0))];

    /// <summary>Cellules demandées et, en extérieur, leurs huit voisines, avec les cases de Bordeciel dont une ville close emprunte le relief : le reste du monde n'est pas gardé en mémoire.</summary>
    private static Func<CellInfo, bool> Neighbourhood(List<(FormKey Cell, FormKey? Worldspace, int X, int Y)> sites)
    {
        var inside = sites.Select(s => s.Cell).ToHashSet();
        var outside = sites.Where(s => s.Worldspace is not null)
            .SelectMany(s => from space in new[] { s.Worldspace!.Value, SiteClassifier.Tamriel }
                             from dx in new[] { -1, 0, 1 }
                             from dy in new[] { -1, 0, 1 }
                             select (space, s.X + dx, s.Y + dy)).ToHashSet();
        return cell => inside.Contains(cell.Key) || (cell is { Worldspace: { } world, Grid: { } grid } && outside.Contains((world, grid.X, grid.Y)));
    }

    /// <summary>
    /// Cellules dont USSEP corrige les règles de jeu : notre copie du parent, chargée après lui, annulerait la correction. Les
    /// écarts d'ambiance restants sont rendus par le patch USSEP. Aucun patch ne rend ceux du Creation Club : la moindre différence écarte la cellule.
    /// </summary>
    internal static HashSet<FormKey> Disputed(CommandLine options, HashSet<FormKey> sites)
    {
        var plugins = options.LoadOrder(Configurations.Ussep).Plugins;
        var official = plugins.SkipLast(1).ToList();
        var creations = Directory.EnumerateFiles(Path.GetDirectoryName(official[0])!, "cc*.es?").ToList();
        using var ussep = SkyrimMod.CreateFromBinaryOverlay(plugins[^1], SkyrimRelease.SkyrimSE);
        var corrected = Cells(ussep).Where(c => sites.Contains(c.FormKey)).ToLookup(c => c.FormKey);
        var overlays = creations.Select(c => SkyrimMod.CreateFromBinaryOverlay(c, SkyrimRelease.SkyrimSE)).ToList();
        try
        {
            var extended = overlays.SelectMany(Cells).Where(c => sites.Contains(c.FormKey)).ToLookup(c => c.FormKey);
            var agreed = new Dictionary<FormKey, bool>();
            foreach (var master in official)
            {
                using var mod = SkyrimMod.CreateFromBinaryOverlay(master, SkyrimRelease.SkyrimSE);
                foreach (var cell in Cells(mod).Where(c => sites.Contains(c.FormKey)))
                {
                    agreed[cell.FormKey] = corrected[cell.FormKey].All(c => ParentComparer.SameRules(cell, c)) && extended[cell.FormKey].All(c => ParentComparer.Same(cell, c));
                }
            }

            return [.. agreed.Where(c => !c.Value).Select(c => c.Key)];
        }
        finally
        {
            overlays.ForEach(o => o.Dispose());
        }
    }

    private static IEnumerable<ICellGetter> Cells(ISkyrimModGetter mod) => mod.Cells.SelectMany(b => b.SubBlocks).SelectMany(s => s.Cells)
        .Concat(mod.Worldspaces.SelectMany(w => w.SubCells).SelectMany(b => b.Items).SelectMany(s => s.Items));
}
