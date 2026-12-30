using System.Globalization;
using AdditionalCheese.Generator;
using AdditionalCheese.Generator.Catalog;
using AdditionalCheese.Generator.Modules.Placement;
using AdditionalCheese.Placement.Solving;

namespace AdditionalCheese.Placement;

/// <summary>Répartit les fromages parmi les surfaces préparées et fige le résultat.</summary>
internal static class SolveCommand
{
    public static int Run(CommandLine options, Action<string> log)
    {
        var catalog = CheeseCatalog.Load(RepoPaths.Locate());
        var larder = new Larder(catalog, options["--data"]);
        var stages = new StageStore(options["--stages"]).Stages(options["--configs"].Split(','));
        log($"{stages.Count} surfaces, {stages.Sum(s => s.Surface.Anchors.Count)} ancres");

        var occupied = options.Text("--occupied", "") is { Length: > 0 } file ? PlacementFile.Read(file) : [];
        var solver = new Solver(catalog, larder, stages, new Random(options.Number("--seed", 1)), occupied);
        var previous = options.Text("--keep", "") is { Length: > 0 } frozen ? PlacementFile.Read(frozen) : [];
        var dropped = solver.Keep(previous);
        log($"conservés : {previous.Count - dropped.Count}, à remplacer : {dropped.Count}");
        if (options.Number("--places", 5) is > 0 and var places)
        {
            solver.PlantLandmarks(Landmarks.Load());
            log($"lieux évoqués : {solver.Planter.All.Count()} fromages");
            solver.PlantMinimum(places);
            log($"minimum : {solver.Planter.All.Count()} fromages");
        }
        else
        {
            solver.PlantEverySite();
        }

        solver.Fill(options.Number("--count", 1000));
        solver.PlantDungeons(options.Number("--dungeons", 0));
        log($"total : {solver.Planter.All.Count()} fromages");
        solver.Warnings.ForEach(log);
        log("essais : " + string.Join(", ", solver.Planter.Verdicts.OrderBy(v => v.Key).Select(v => $"{v.Key} {v.Value}")));
        Summary(solver.Planter.All.ToList(), log);
        PlacementFile.Write(options["--out"], Export(solver.Planter.All, previous));
        return 0;
    }

    /// <param name="previous">Leurs identifiants ne sont jamais redonnés à un autre fromage.</param>
    private static List<CheesePlacement> Export(IEnumerable<Planted> planted, IReadOnlyList<CheesePlacement> previous)
    {
        var ranks = previous.GroupBy(Planted.PrefixOf)
            .ToDictionary(g => g.Key, g => g.Max(p => int.Parse(p.Id[g.Key.Length..], CultureInfo.InvariantCulture)));
        return [.. planted.Select(p =>
        {
            var key = Planted.Prefix(p.Site.Cell, p.Anchor);
            return p.ToPlacement(p.Kept is null ? ranks[key] = ranks.GetValueOrDefault(key) + 1 : 0);
        }).OrderBy(p => p.Id, StringComparer.Ordinal)];
    }

    private static void Summary(List<Planted> all, Action<string> log)
    {
        void Count<T>(string title, Func<Planted, T> by) =>
            log($"{title} : " + string.Join(", ", all.GroupBy(by).OrderByDescending(g => g.Count()).Select(g => $"{g.Key} {g.Count()}")));

        Count("châtelleries", p => p.Site.Hold);
        Count("lieux", p => p.Site.Kind);
        Count("meubles", p => p.Surface.Kind);
        Count("supports", p => $"{p.Surface.Kind}/{p.Surface.SupportName}");
        Count("formes", p => p.Variant);
        log($"cellules : {all.Select(p => p.Site.Cell).Distinct().Count()}");
    }
}
