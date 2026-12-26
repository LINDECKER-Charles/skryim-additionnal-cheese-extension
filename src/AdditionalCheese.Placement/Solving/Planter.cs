using System.Numerics;
using AdditionalCheese.Generator.Catalog;
using AdditionalCheese.Generator.Modules.Placement;
using AdditionalCheese.Placement.Geometry;
using Mutagen.Bethesda.Plugins;

namespace AdditionalCheese.Placement.Solving;

/// <summary>
/// Trouve une place à un fromage sur une surface et tient le compte de ce qui est déjà posé. C'est le seul endroit où un
/// fromage devient un placement.
/// </summary>
/// <param name="occupied">Fromages d'un autre plugin déjà dans le monde : des obstacles, rien de plus.</param>
internal sealed class Planter(Larder larder, Random random, IReadOnlyList<CheesePlacement> occupied)
{
    private const int Attempts = 60;
    private const int Enough = 6;
    private const float AnchorRadius = 5;
    private const float Spread = 26;
    private const float CheeseGap = 0.8f;
    private const float FarApart = 400;

    private readonly Dictionary<FormKey, List<Planted>> _cells = [];
    private readonly ILookup<FormKey, (Vector3 Origin, Pose Pose)> _occupied = occupied.ToLookup(p => p.CellKey, p =>
    {
        var origin = new Vector3(p.Position[0], p.Position[1], p.Position[2]);
        return (origin, larder.PoseOf(p, origin));
    });

    public Dictionary<Verdict, int> Verdicts { get; } = [];

    public IEnumerable<Planted> All => _cells.Values.SelectMany(p => p);

    public IReadOnlyList<Planted> In(FormKey cell) => _cells.GetValueOrDefault(cell) ?? [];

    public bool Allows(Cheese cheese, CheeseVariant variant, SurfaceKind surface) =>
        larder.Has(cheese, variant) && Taste.Suits(larder[cheese, variant].Shape, surface);

    /// <param name="partner">Fromage déjà posé contre lequel composer, ou nul pour s'installer près d'une ancre.</param>
    public Planted? TryPlant(Stage stage, Cheese cheese, CheeseVariant variant, Planted? partner)
    {
        if (!Allows(cheese, variant, stage.Surface.Kind))
        {
            return null;
        }

        var rest = larder[cheese, variant];
        (Pose Pose, Anchor Anchor, float Score)? best = null;
        var accepted = 0;
        for (var i = 0; i < Attempts && accepted < Enough; i++)
        {
            var anchor = partner?.Anchor ?? stage.Surface.Anchors[random.Next(stage.Surface.Anchors.Count)];
            if (Candidate(stage, rest.Shape, anchor, partner) is not { } pose || Judge(stage, pose) != Verdict.Accepte)
            {
                continue;
            }

            accepted++;
            var score = Vector2.Distance(pose.Center, Flat(anchor.Contact - stage.Surface.Origin)) + (random.NextSingle() * 6);
            if (best is null || score < best.Value.Score)
            {
                best = (pose, anchor, score);
            }
        }

        if (best is not { } found)
        {
            return null;
        }

        return Add(new Planted(cheese, variant, new RestPoseAt(rest, found.Pose), stage.Surface, found.Anchor));
    }

    /// <summary>Reprend un placement déjà figé s'il tient toujours sur cette surface.</summary>
    public Planted? TryKeep(Stage stage, Cheese cheese, Anchor anchor, CheesePlacement placement)
    {
        if (!Allows(cheese, placement.Variant, stage.Surface.Kind))
        {
            return null;
        }

        var pose = larder.PoseOf(placement, stage.Surface.Origin);
        return Judge(stage, pose) == Verdict.Accepte
            ? Add(new Planted(cheese, placement.Variant, new RestPoseAt(larder[cheese, placement.Variant], pose), stage.Surface, anchor, placement))
            : null;
    }

    private Planted Add(Planted planted)
    {
        (_cells.TryGetValue(planted.Site.Cell, out var list) ? list : _cells[planted.Site.Cell] = []).Add(planted);
        return planted;
    }

    private Pose? Candidate(Stage stage, CheeseShape shape, Anchor anchor, Planted? partner)
    {
        var (from, distance) = partner is null
            ? (Flat(anchor.Contact - stage.Surface.Origin), AnchorRadius + shape.Radius + (random.NextSingle() * Spread))
            : (partner.Place.Pose.Center, partner.Place.Pose.Shape.Radius + shape.Radius + CheeseGap + (random.NextSingle() * 4));
        var (sin, cos) = MathF.SinCos(random.NextSingle() * MathF.Tau);
        var at = from + (new Vector2(cos, sin) * distance);
        var level = anchor.Contact.Z - stage.Surface.Origin.Z;
        return stage.Knows(new Pose(shape, new Vector3(at, 0), 0)) &&
            FitChecker.Ground(stage.Pockets[0], at, level + 1, 2) is { Carries: true } ground
            ? new Pose(shape, new Vector3(at, ground.Height), Yaw(stage.Surface))
            : null;
    }

    /// <summary>Rangés dans l'axe du meuble en réserve et à l'étal, posés sans façon à table.</summary>
    private float Yaw(Surface surface) => surface.Kind is SurfaceKind.Etagere or SurfaceKind.Etal
        ? surface.SupportYaw + (random.Next(4) * MathF.PI / 2) + ((random.NextSingle() - 0.5f) * 0.45f)
        : random.NextSingle() * MathF.Tau;

    private Verdict Judge(Stage stage, Pose pose)
    {
        var verdict = Neighbours(stage, pose) ? Verdict.Collision : Verdict.Accepte;
        foreach (var pocket in stage.Pockets)
        {
            verdict = verdict == Verdict.Accepte ? FitChecker.Check(pocket, pose) : verdict;
        }

        Verdicts[verdict] = Verdicts.GetValueOrDefault(verdict) + 1;
        return verdict;
    }

    private bool Neighbours(Stage stage, Pose pose) =>
        In(stage.Surface.Site.Cell).Select(p => (p.Surface.Origin, p.Place.Pose)).Concat(_occupied[stage.Surface.Site.Cell]).Any(other =>
        {
            var shift = other.Origin - stage.Surface.Origin;
            return shift.Length() < FarApart && pose.Clashes(other.Pose with { Contact = other.Pose.Contact + shift }, CheeseGap);
        });

    private static Vector2 Flat(Vector3 v) => new(v.X, v.Y);
}
