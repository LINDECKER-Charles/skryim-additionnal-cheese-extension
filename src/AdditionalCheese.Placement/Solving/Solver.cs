using System.Text.RegularExpressions;
using AdditionalCheese.Generator.Catalog;
using AdditionalCheese.Generator.Modules.Placement;
using AdditionalCheese.Placement.World;
using Mutagen.Bethesda.Plugins;

namespace AdditionalCheese.Placement.Solving;

/// <summary>
/// Répartit les fromages en trois temps : les lieux évoqués par leur nom, un minimum d'endroits pour chacun, puis le
/// remplissage tour par tour, une composition par cellule et par tour, pour s'étendre avant de s'entasser.
/// </summary>
internal sealed class Solver
{
    private const int SiteAttempts = 40;

    private readonly IReadOnlyList<Cheese> _cheeses;
    private readonly Taste _taste;
    private readonly Planter _planter;
    private readonly Random _random;
    private readonly List<(Site Site, List<Stage> Stages, int Cap)> _sites;
    private readonly Dictionary<string, HashSet<FormKey>> _places = [];
    private readonly Dictionary<string, int> _used = [];
    private readonly Dictionary<Surface, int> _onSurface = [];

    public Solver(CheeseCatalog catalog, Larder larder, IReadOnlyList<Stage> stages, Random random, IReadOnlyList<CheesePlacement> occupied)
    {
        _cheeses = catalog.Cheeses;
        _taste = new Taste(catalog.Holds);
        _random = random;
        _planter = new Planter(larder, random, occupied);
        _sites = [.. stages.GroupBy(s => s.Surface.Site).Select(g => (g.Key, g.ToList(), Math.Min(Taste.CellCap(g.Key.Kind), 1 + g.Sum(s => Taste.SurfaceCap(s.Surface.Kind)) / 2)))];
    }

    public Planter Planter => _planter;

    public List<string> Warnings { get; } = [];

    public int Places(Cheese cheese) => _places.GetValueOrDefault(cheese.Id)?.Count ?? 0;

    /// <summary>Repart de placements déjà figés : ceux qui tiennent toujours gardent leur place et leur identifiant.</summary>
    /// <returns>Placements écartés, à remplacer.</returns>
    public IReadOnlyList<CheesePlacement> Keep(IReadOnlyList<CheesePlacement> placements)
    {
        var cheeses = _cheeses.ToDictionary(c => c.Id);
        var spots = _sites.SelectMany(s => s.Stages).SelectMany(s => s.Surface.Anchors.Select(a => (Stage: s, Anchor: a)))
            .ToLookup(s => Planted.Prefix(s.Stage.Surface.Site.Cell, s.Anchor));
        var dropped = new List<CheesePlacement>();
        foreach (var placement in placements)
        {
            var kept = !cheeses.TryGetValue(placement.Cheese, out var cheese) ? default : spots[Planted.PrefixOf(placement)]
                .Select(s => (s.Stage, Planted: _planter.TryKeep(s.Stage, cheese, s.Anchor, placement))).FirstOrDefault(k => k.Planted is not null);
            if (kept.Planted is null)
            {
                dropped.Add(placement);
                continue;
            }

            Count(kept.Stage, kept.Planted);
        }

        return dropped;
    }

    public void PlantLandmarks(IReadOnlyDictionary<string, Regex[]> landmarks)
    {
        foreach (var cheese in _cheeses.Where(c => landmarks.ContainsKey(c.Id)))
        {
            var evoked = landmarks[cheese.Id].SelectMany(p => _sites.Where(s => p.IsMatch(s.Site.Name))).ToList();
            var planted = evoked.Any(s => Holds(s.Site, cheese)) || evoked.Any(s => Compose(s.Site, s.Stages, Math.Max(1, s.Cap), cheese));
            if (!planted)
            {
                Warnings.Add($"{cheese.Id} : aucun de ses lieux évoqués ne l'accueille");
            }
        }
    }

    /// <summary>Les plus rares d'abord, tant qu'il reste de la place là où on les attend.</summary>
    public void PlantMinimum(int places)
    {
        for (var round = 0; round < places; round++)
        {
            foreach (var cheese in _cheeses.Where(c => Places(c) <= round).OrderByDescending(c => c.Rarity).ThenBy(c => c.Id, StringComparer.Ordinal))
            {
                var open = _sites.Where(s => _planter.In(s.Site.Cell).Count < s.Cap && !Holds(s.Site, cheese)).ToList();
                while (Places(cheese) <= round && Draw(open, s => _taste.Appeal(cheese, s.Site) * Taste.Turn(s.Site.Kind)) is { Site: not null } site)
                {
                    open.Remove(site);
                    Compose(site.Site, site.Stages, site.Cap, cheese);
                }
            }
        }

        Warnings.AddRange(_cheeses.Where(c => Places(c) < places).Select(c => $"{c.Id} : {Places(c)} endroits seulement"));
    }

    /// <summary>Une composition au moins par lieu : les petits étals se perdraient sinon au hasard du remplissage.</summary>
    public void PlantEverySite()
    {
        foreach (var site in Shuffled([.. _sites.Where(s => _planter.In(s.Site.Cell).Count == 0)]))
        {
            Serve(site.Site, site.Stages, site.Cap);
        }
    }

    /// <summary>Ajoute des fromages aux donjons, une composition par lieu et par tour, les moins servis d'abord.</summary>
    public void PlantDungeons(int count)
    {
        var target = _planter.All.Count() + count;
        var open = _sites.Where(s => s.Site.Kind.IsDungeon()).ToList();
        while (open.Count > 0)
        {
            foreach (var site in Shuffled(open).OrderBy(s => _planter.In(s.Site.Cell).Count).ToList())
            {
                if (_planter.All.Count() >= target)
                {
                    return;
                }

                if (_planter.In(site.Site.Cell).Count >= site.Cap || !Serve(site.Site, site.Stages, site.Cap))
                {
                    open.Remove(site);
                }
            }
        }
    }

    /// <summary>Essaie des fromages, du plus attendu ici au moins attendu, jusqu'à ce que l'un d'eux tienne.</summary>
    private bool Serve(Site site, IReadOnlyList<Stage> stages, int cap)
    {
        var left = _cheeses.Where(c => !Holds(site, c)).ToList();
        for (var attempt = 0; attempt < SiteAttempts && Draw(left, c => _taste.Appeal(c, site) * Demand(c)) is { } cheese; attempt++)
        {
            if (Compose(site, stages, cap, cheese))
            {
                return true;
            }

            left.Remove(cheese);
        }

        return false;
    }

    public void Fill(int target)
    {
        var open = _sites.ToList();
        while (open.Count > 0 && _planter.All.Count() < target)
        {
            foreach (var site in Shuffled(open))
            {
                if (_planter.All.Count() >= target)
                {
                    return;
                }

                if (_random.NextDouble() > Taste.Turn(site.Site.Kind))
                {
                    continue;
                }

                var cheese = Draw(_cheeses, c => Holds(site.Site, c) ? 0 : _taste.Appeal(c, site.Site) * Demand(c));
                if (_planter.In(site.Site.Cell).Count >= site.Cap || cheese is null || !Compose(site.Site, site.Stages, site.Cap, cheese))
                {
                    open.Remove(site);
                }
            }
        }
    }

    private double Demand(Cheese cheese)
    {
        var filled = _used.GetValueOrDefault(cheese.Id) / (double)Taste.Goal(cheese.Rarity);
        return 1 / (0.15 + (filled * filled));
    }

    private bool Holds(Site site, Cheese cheese) => _places.TryGetValue(cheese.Id, out var cells) && cells.Contains(site.Cell);

    /// <summary>Pose un fromage sur une surface libre du lieu, puis de quoi l'accompagner.</summary>
    private bool Compose(Site site, IReadOnlyList<Stage> stages, int cap, Cheese cheese)
    {
        foreach (var stage in Shuffled(stages).Where(s => Room(s) > 0))
        {
            var kind = stage.Surface.Kind;
            foreach (var variant in Variants(cheese, kind))
            {
                if (Plant(stage, cheese, variant, null) is not { } first)
                {
                    continue;
                }

                Accompany(site, stage, first, cap);
                return true;
            }
        }

        return false;
    }

    private void Accompany(Site site, Stage stage, Planted first, int cap)
    {
        bool Full() => Room(stage) == 0 || _planter.In(site.Cell).Count >= cap;

        switch (stage.Surface.Kind)
        {
            // Une meule entamée appelle sa part.
            case SurfaceKind.Table when first.Variant == CheeseVariant.Cut && !Full() && _random.NextDouble() < 0.5:
                Plant(stage, first.Cheese, CheeseVariant.Piece, first);
                break;
            case SurfaceKind.Table when !Full() && _random.NextDouble() < 0.12:
            case SurfaceKind.Etagere when !Full() && _random.NextDouble() < 0.35:
                Mate(site, stage, first);
                break;
            case SurfaceKind.Etal:
                for (var last = first; last is not null && !Full() && _random.NextDouble() < 0.8;)
                {
                    last = Mate(site, stage, last);
                }

                break;
            default:
                break;
        }
    }

    /// <summary>Un voisin du même terroir, ou un second exemplaire du même fromage en réserve.</summary>
    private Planted? Mate(Site site, Stage stage, Planted partner)
    {
        var twin = stage.Surface.Kind == SurfaceKind.Etagere && _random.NextDouble() < 0.4;
        var cheese = twin
            ? partner.Cheese
            : Draw(_cheeses, c => c.Hold.Id != partner.Cheese.Hold.Id || Holds(site, c) ? 0 : _taste.Appeal(c, site) * Demand(c));
        return cheese is null ? null : Variants(cheese, stage.Surface.Kind).Take(1).Select(v => Plant(stage, cheese, v, partner)).FirstOrDefault();
    }

    private Planted? Plant(Stage stage, Cheese cheese, CheeseVariant variant, Planted? partner)
    {
        if (_planter.TryPlant(stage, cheese, variant, partner) is not { } planted)
        {
            return null;
        }

        Count(stage, planted);
        return planted;
    }

    private void Count(Stage stage, Planted planted)
    {
        var id = planted.Cheese.Id;
        _used[id] = _used.GetValueOrDefault(id) + 1;
        _onSurface[stage.Surface] = _onSurface.GetValueOrDefault(stage.Surface) + 1;
        (_places.TryGetValue(id, out var cells) ? cells : _places[id] = []).Add(planted.Site.Cell);
    }

    private int Room(Stage stage) => Taste.SurfaceCap(stage.Surface.Kind) - _onSurface.GetValueOrDefault(stage.Surface);

    /// <summary>Formes possibles, tirées sans remise selon le goût du lieu.</summary>
    private IEnumerable<CheeseVariant> Variants(Cheese cheese, SurfaceKind surface)
    {
        var left = cheese.Variants.Where(v => _planter.Allows(cheese, v, surface)).ToList();
        while (left.Count > 0)
        {
            var weights = left.Select(v => Taste.Weight(v, surface)).ToList();
            var index = Index(weights);
            if (index < 0)
            {
                yield break;
            }

            yield return left[index];
            left.RemoveAt(index);
        }
    }

    private T? Draw<T>(IReadOnlyList<T> items, Func<T, double> weight)
    {
        var index = Index([.. items.Select(weight)]);
        return index < 0 ? default : items[index];
    }

    private int Index(IReadOnlyList<double> weights)
    {
        var target = _random.NextDouble() * weights.Sum();
        for (var i = 0; i < weights.Count; i++)
        {
            target -= weights[i];
            if (target < 0 && weights[i] > 0)
            {
                return i;
            }
        }

        return -1;
    }

    private T[] Shuffled<T>(IReadOnlyList<T> items)
    {
        T[] copy = [.. items];
        _random.Shuffle(copy);
        return copy;
    }
}
