using System.Numerics;
using AdditionalCheese.Placement.Geometry;

namespace AdditionalCheese.Placement.Solving;

internal enum Verdict
{
    Accepte,
    PorteAFaux,
    SurfaceInegale,
    Collision,
    Enferme,
}

/// <summary>Dit si un fromage tient à un endroit : posé de tout son long, sans rien toucher, et visible.</summary>
internal static class FitChecker
{
    private const float SideMargin = 0.7f;
    private const float TopMargin = 2;
    private const float ProbeAbove = 1.5f;
    private const float Unevenness = 0.45f;
    private const float EdgeMargin = 1.2f;
    private const float FlatNormal = 0.97f;
    private const float SightDistance = 45;
    private const int SightRays = 12;
    private const int MinOpenRays = 3;

    public static Verdict Check(Pocket pocket, Pose pose)
    {
        var support = CheckSupport(pocket, pose);
        return support != Verdict.Accepte ? support
            : Collides(pocket, pose) ? Verdict.Collision
            : IsBuried(pocket, pose) ? Verdict.Enferme
            : Verdict.Accepte;
    }

    /// <summary>Hauteur du premier obstacle sous un point, avec sa capacité à porter ; nul si rien n'est assez proche.</summary>
    public static (float Height, bool Carries)? Ground(Pocket pocket, Vector2 at, float from, float depth)
    {
        (float Height, bool Carries)? best = null;
        foreach (var index in pocket.Over(at))
        {
            ref readonly var triangle = ref pocket[index];
            if (!Covers(triangle, at) || !Ray.Hits(new Vector3(at, from), -Vector3.UnitZ, triangle, out var distance) || distance > depth)
            {
                continue;
            }

            var height = from - distance;
            if (best is null || height > best.Value.Height)
            {
                best = (height, pocket.Carries(triangle) && triangle.Normal.Z > FlatNormal);
            }
        }

        return best;
    }

    private static Verdict CheckSupport(Pocket pocket, Pose pose)
    {
        var contact = pose.Shape.Contact.Grow(EdgeMargin);
        var center = contact.Center;
        var probes = contact.Points.Concat(contact.Points.Select(p => Vector2.Lerp(center, p, 0.5f))).Append(center);
        foreach (var probe in probes)
        {
            if (Ground(pocket, pose.ToScene(probe), pose.Contact.Z + ProbeAbove, ProbeAbove + 4) is not { } ground)
            {
                return Verdict.PorteAFaux;
            }

            if (!ground.Carries || MathF.Abs(ground.Height - pose.Contact.Z) > Unevenness)
            {
                return ground.Height < pose.Contact.Z - Unevenness ? Verdict.PorteAFaux : Verdict.SurfaceInegale;
            }
        }

        return Verdict.Accepte;
    }

    private static bool Collides(Pocket pocket, Pose pose)
    {
        var reach = pose.Shape.Radius + SideMargin;
        var zone = new Box(
            new Vector3(pose.Contact.X - reach, pose.Contact.Y - reach, pose.Low),
            new Vector3(pose.Contact.X + reach, pose.Contact.Y + reach, pose.High + TopMargin));
        var slices = pose.Shape.Slices.Select((s, i) => (s.Low, High: s.High + (i == pose.Shape.Slices.Count - 1 ? TopMargin : 0), Section: s.Shadow.Grow(SideMargin))).ToArray();
        Span<Vector3> clipped = stackalloc Vector3[TriangleClipper.MaxPoints];
        Span<Vector2> flat = stackalloc Vector2[TriangleClipper.MaxPoints];
        foreach (var index in pocket.Within(zone))
        {
            ref readonly var triangle = ref pocket[index];
            if (!triangle.Bounds.Overlaps(zone))
            {
                continue;
            }

            var (a, b, c) = (pose.ToShape(triangle.A), pose.ToShape(triangle.B), pose.ToShape(triangle.C));
            foreach (var (low, high, section) in slices)
            {
                var count = TriangleClipper.Clip(a, b, c, low, high, clipped);
                for (var i = 0; i < count; i++)
                {
                    flat[i] = new Vector2(clipped[i].X, clipped[i].Y);
                }

                if (count > 0 && section.Overlaps(flat[..count]))
                {
                    return true;
                }
            }
        }

        return false;
    }

    /// <summary>
    /// Au fond d'un meuble fermé ou sous un plancher, personne ne trouverait le fromage ; pas plus qu'à l'intérieur d'un décor creux,
    /// reconnu au dos de ses faces.
    /// </summary>
    private static bool IsBuried(Pocket pocket, Pose pose)
    {
        var eye = new Vector3(pose.Center, pose.High + 1);
        var (open, inside) = (0, 0);
        for (var i = 0; i < SightRays; i++)
        {
            var (sin, cos) = MathF.SinCos(i * 2 * MathF.PI / SightRays);
            var direction = Vector3.Normalize(new Vector3(cos, sin, 0.25f));
            var (nearest, back) = (SightDistance, false);
            foreach (var index in pocket.Within(Box.Around([eye, eye + (direction * SightDistance)])))
            {
                if (Ray.Hits(eye, direction, pocket[index], out var distance) && distance < nearest)
                {
                    (nearest, back) = (distance, Vector3.Dot(pocket[index].Normal, direction) > 0);
                }
            }

            open += nearest < SightDistance ? 0 : 1;
            inside += back ? 1 : 0;
        }

        return open < MinOpenRays || inside * 2 > SightRays;
    }

    private static bool Covers(in Triangle triangle, Vector2 at)
    {
        var bounds = triangle.Bounds;
        return at.X >= bounds.Min.X && at.X <= bounds.Max.X && at.Y >= bounds.Min.Y && at.Y <= bounds.Max.Y;
    }
}
