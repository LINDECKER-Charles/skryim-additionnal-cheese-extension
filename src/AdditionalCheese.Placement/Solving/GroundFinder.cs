using System.Numerics;
using System.Text.RegularExpressions;
using AdditionalCheese.Placement.Geometry;
using AdditionalCheese.Placement.World;

namespace AdditionalCheese.Placement.Solving;

/// <summary>Pied d'un tas, en coordonnées de jeu, et la matière qui l'entoure dans toutes les configurations.</summary>
/// <param name="Walls">Directions fermées par un mur, sur <see cref="GroundFinder.Directions"/>.</param>
internal sealed record Ground(Vector3 Foot, int Walls, float Open, IReadOnlyList<string> Neighbours)
{
    private readonly HashSet<(Vector3, Vector3, Vector3)> _triangles = [];

    public void Add(Scene scene, float radius)
    {
        var reach = new Vector3(2 * radius, 2 * radius, 0);
        var foot = Foot - scene.Origin;
        foreach (var t in scene.Near(new Box(foot - reach - new Vector3(0, 0, 40), foot + reach + new Vector3(0, 0, 160))))
        {
            _triangles.Add((Rounded(t.A - foot), Rounded(t.B - foot), Rounded(t.C - foot)));
        }
    }

    public object Export() => new
    {
        foot = new[] { Foot.X, Foot.Y, Foot.Z },
        walls = Walls,
        open = Open,
        near = Neighbours,
        triangles = _triangles.SelectMany(t => new[] { t.Item1, t.Item2, t.Item3 }).SelectMany(v => new[] { v.X, v.Y, v.Z }),
    };

    private static Vector3 Rounded(Vector3 v) => new(MathF.Round(v.X, 2), MathF.Round(v.Y, 2), MathF.Round(v.Z, 2));
}

/// <summary>Cherche un sol plat et dégagé, au pied d'un mur, assez loin des portes et des repères d'animation pour ne gêner personne.</summary>
internal static partial class GroundFinder
{
    public const int Directions = 16;

    private const float Step = 28;
    private const float SeedReach = 260;
    private const float Eye = 60;
    private const float Headroom = 130;
    private const float Flat = 5;
    private const float Upright = 0.97f;

    /// <summary>Distance entre le bord du tas et le mur auquel il s'adosse.</summary>
    private const float WallGap = 45;

    /// <summary>Place laissée devant le tas, pour passer sans l'accrocher.</summary>
    private const float Passage = 190;

    /// <summary>Écart entre le pied d'un tas et une porte, un levier, un piège ou un repère d'animation.</summary>
    private const float KeepOff = 130;

    private const float Apart = 220;

    private static readonly float[] WallHeights = [12, 40, 80, 118];

    public static IEnumerable<Ground> Search(Scene scene, float radius)
    {
        var seeds = scene.Solids.Where(s => s.IsLoose || Lived().IsMatch(s.Source?.EditorId ?? "")).Select(s => s.Thing!.Position - scene.Origin).ToList();
        var busy = scene.Solids.Where(s => s.Source is { } b && (b.Signature is "Door" or "Activator" or "Furniture" or "Hazard" || Moving().IsMatch(b.EditorId))).Select(s => s.Thing!.Position - scene.Origin).ToList();
        var chosen = new List<Ground>();
        foreach (var ground in Candidates(seeds).AsParallel().AsOrdered().Select(c => Judge(scene, c, busy, radius)).OfType<Ground>().OrderByDescending(g => g.Walls).ThenByDescending(g => g.Open))
        {
            if (chosen.All(c => Vector3.Distance(c.Foot, ground.Foot) > Apart))
            {
                chosen.Add(ground);
                yield return ground;
            }
        }
    }

    /// <summary>Vrai si rien ne dépasse du sol à la place du tas ni ne la traverse, si ce sol porte partout et si rien ne pend au-dessus.</summary>
    public static bool IsClear(Scene scene, Vector3 foot, float radius) =>
        IsClear(scene.Near(new Box(foot - new Vector3(radius, radius, 30), foot + new Vector3(radius, radius, Headroom))), foot, radius);

    internal static bool IsClear(List<Triangle> near, Vector3 foot, float radius)
    {
        if (IsCrossed(near, foot, radius))
        {
            return false;
        }

        for (var ring = 0; ring <= 3; ring++)
        {
            for (var i = 0; i < (ring == 0 ? 1 : Directions); i++)
            {
                var at = foot + (Direction(i) * radius * ring / 3) + new Vector3(0, 0, Headroom - 1);
                if (!Cast(near, at, -Vector3.UnitZ, out var distance, out var normal) || MathF.Abs(distance - Headroom + 1) > Flat || MathF.Abs(normal.Z) < 0.9f)
                {
                    return false;
                }
            }
        }

        return true;
    }

    /// <summary>Une paroi mince et verticale échappe aux rayons tombés d'en haut : le tas serait à cheval sur le mur.</summary>
    private static bool IsCrossed(List<Triangle> near, Vector3 foot, float radius) =>
        WallHeights.Any(height => Enumerable.Range(0, Directions).Any(i =>
            Cast(near, foot + new Vector3(0, 0, height), Direction(i), out var distance, out _) && distance < radius));

    private static IEnumerable<Vector3> Candidates(List<Vector3> seeds)
    {
        var seen = new HashSet<(int, int, int)>();
        foreach (var seed in seeds)
        {
            for (var dx = -SeedReach; dx <= SeedReach; dx += Step)
            {
                for (var dy = -SeedReach; dy <= SeedReach; dy += Step)
                {
                    var at = new Vector3(MathF.Round((seed.X + dx) / Step) * Step, MathF.Round((seed.Y + dy) / Step) * Step, seed.Z + Eye);
                    if (seen.Add(((int)at.X, (int)at.Y, (int)MathF.Round(seed.Z / 100))))
                    {
                        yield return at;
                    }
                }
            }
        }
    }

    private static Ground? Judge(Scene scene, Vector3 from, List<Vector3> busy, float radius)
    {
        var column = scene.Near(new Box(from - new Vector3(1, 1, 200), from + new Vector3(1, 1, 0)));
        if (!Cast(column, from, -Vector3.UnitZ, out var depth, out var normal) || depth < 20 || MathF.Abs(normal.Z) < Upright)
        {
            return null;
        }

        var foot = from - new Vector3(0, 0, depth);
        if (busy.Any(b => MathF.Abs(b.Z - foot.Z) < 150 && Vector2.Distance(new(b.X, b.Y), new(foot.X, foot.Y)) < radius + KeepOff) || !IsClear(scene, foot, radius))
        {
            return null;
        }

        var around = scene.Near(new Box(foot + new Vector3(-600, -600, 30), foot + new Vector3(600, 600, 50)));
        var reach = Enumerable.Range(0, Directions).Select(i => Cast(around, foot + new Vector3(0, 0, 40), Direction(i), out var d, out _) ? d : 600).ToArray();
        var walls = reach.Count(d => d < radius + WallGap);
        var open = Enumerable.Range(0, Directions).Max(i => Enumerable.Range(-2, 5).Min(k => reach[(i + k + Directions) % Directions]));
        if (walls < 3 || open < radius + Passage)
        {
            return null;
        }

        var near = scene.Solids.Where(s => s.Thing is not null && Vector3.Distance(s.Thing.Position - scene.Origin, foot) < 320)
            .OrderBy(s => Vector3.Distance(s.Thing!.Position - scene.Origin, foot)).Select(s => s.Source!.EditorId).Distinct().Take(14).ToList();
        return new Ground(foot + scene.Origin, walls, open, near);
    }

    private static bool Cast(List<Triangle> triangles, Vector3 from, Vector3 direction, out float distance, out Vector3 normal)
    {
        (distance, normal) = (float.MaxValue, default);
        foreach (var triangle in triangles)
        {
            if (Ray.Hits(from, direction, triangle, out var d) && d < distance)
            {
                (distance, normal) = (d, triangle.Normal);
            }
        }

        return distance < float.MaxValue;
    }

    private static Vector3 Direction(int index) => new(MathF.Cos(MathF.Tau * index / Directions), MathF.Sin(MathF.Tau * index / Directions), 0);

    [GeneratedRegex("Barrel|Crate|Sack|Table|Shelf|Bed|Campfire|Brazier|Candle|Urn|Chest|Tent|Cart|Lantern", RegexOptions.IgnoreCase)]
    private static partial Regex Lived();

    [GeneratedRegex("Marker|Trap|Lever|Pressure|Gate|Trigger", RegexOptions.IgnoreCase)]
    private static partial Regex Moving();
}
