using AdditionalCheese.Generator;
using AdditionalCheese.Generator.Catalog;
using AdditionalCheese.Generator.Modules.Placement;
using AdditionalCheese.Placement.Solving;
using Mutagen.Bethesda.Plugins;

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
        if (options.Number("--places", 5) is > 0 and var places)
        {
            solver.PlantLandmarks(Landmarks.Load());
            log($"lieux évoqués : {solver.Planter.All.Count()} fromages");
            solver.PlantMinimum(places);
            log($"minimum : {solver.Planter.All.Count()} fromages");
        }

        solver.Fill(options.Number("--count", 1000));
        log($"total : {solver.Planter.All.Count()} fromages");
        solver.Warnings.ForEach(log);
        log("essais : " + string.Join(", ", solver.Planter.Verdicts.OrderBy(v => v.Key).Select(v => $"{v.Key} {v.Value}")));
        Summary(solver.Planter.All.ToList(), log);
        PlacementFile.Write(options["--out"], Export(solver.Planter.All));
        return 0;
    }

    private static List<CheesePlacement> Export(IEnumerable<Planted> planted)
    {
        var ranks = new Dictionary<(FormKey, FormKey), int>();
        return [.. planted.Select(p =>
        {
            var key = (p.Site.Cell, p.Anchor.Key);
            return p.ToPlacement(ranks[key] = ranks.GetValueOrDefault(key) + 1);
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
