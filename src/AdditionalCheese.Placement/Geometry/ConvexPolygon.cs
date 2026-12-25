using System.Numerics;

namespace AdditionalCheese.Placement.Geometry;

/// <summary>Polygone convexe du plan horizontal, sommets en sens direct.</summary>
internal sealed class ConvexPolygon
{
    private readonly Vector2[] _points;
    private readonly (Vector2 Normal, float Limit)[] _sides;

    private ConvexPolygon(Vector2[] points)
    {
        _points = points;
        _sides = [.. points.Select((p, i) =>
        {
            var edge = points[(i + 1) % points.Length] - p;
            var normal = Vector2.Normalize(new Vector2(edge.Y, -edge.X));
            return (normal, Vector2.Dot(normal, p));
        })];
    }

    public IReadOnlyList<Vector2> Points => _points;

    public Vector2 Center => _points.Aggregate(Vector2.Zero, (sum, p) => sum + p) / _points.Length;

    public float Area => Enumerable.Range(0, _points.Length).Sum(i => Cross(_points[i], _points[(i + 1) % _points.Length])) / 2;

    public Vector2 Centroid
    {
        get
        {
            var sum = Vector2.Zero;
            for (var i = 0; i < _points.Length; i++)
            {
                var (a, b) = (_points[i], _points[(i + 1) % _points.Length]);
                sum += (a + b) * Cross(a, b);
            }

            return sum / (6 * Area);
        }
    }

    /// <summary>Enveloppe convexe (chaîne monotone d'Andrew) ; nulle si les points sont alignés.</summary>
    public static ConvexPolygon? Hull(IEnumerable<Vector2> cloud)
    {
        var points = cloud.Distinct().OrderBy(p => p.X).ThenBy(p => p.Y).ToArray();
        if (points.Length < 3)
        {
            return null;
        }

        Vector2[] hull = [.. Chain(points), .. Chain([.. points.Reverse()])];
        return hull.Length < 3 ? null : new ConvexPolygon(hull);
    }

    /// <summary>Polygone agrandi (ou rétréci si négatif) en éloignant chaque sommet du centre.</summary>
    public ConvexPolygon Grow(float margin)
    {
        var center = Center;
        return new ConvexPolygon([.. _points.Select(p => p + (Vector2.Normalize(p - center) * margin))]);
    }

    /// <summary>Distance signée au bord le plus proche : positive à l'intérieur.</summary>
    public float Depth(Vector2 point) => _sides.Min(s => s.Limit - Vector2.Dot(s.Normal, point));

    /// <summary>Théorème des axes séparateurs ; <paramref name="other"/> peut se réduire à un segment ou à un point.</summary>
    public bool Overlaps(ReadOnlySpan<Vector2> other)
    {
        foreach (var (normal, limit) in _sides)
        {
            var nearest = float.MaxValue;
            foreach (var point in other)
            {
                nearest = MathF.Min(nearest, Vector2.Dot(normal, point));
            }

            if (nearest >= limit)
            {
                return false;
            }
        }

        for (var i = 0; i < other.Length; i++)
        {
            var edge = other[(i + 1) % other.Length] - other[i];
            if (edge.LengthSquared() < 1e-8f)
            {
                continue;
            }

            var axis = new Vector2(edge.Y, -edge.X);
            var (min, max) = Range(_points, axis);
            var (otherMin, otherMax) = Range(other, axis);
            if (max <= otherMin || otherMax <= min)
            {
                return false;
            }
        }

        return true;
    }

    private static (float Min, float Max) Range(ReadOnlySpan<Vector2> points, Vector2 axis)
    {
        var (min, max) = (float.MaxValue, float.MinValue);
        foreach (var point in points)
        {
            var value = Vector2.Dot(axis, point);
            (min, max) = (MathF.Min(min, value), MathF.Max(max, value));
        }

        return (min, max);
    }

    private static List<Vector2> Chain(Vector2[] points)
    {
        var chain = new List<Vector2>();
        foreach (var point in points)
        {
            while (chain.Count >= 2 && Cross(chain[^1] - chain[^2], point - chain[^2]) <= 1e-6f)
            {
                chain.RemoveAt(chain.Count - 1);
            }

            chain.Add(point);
        }

        chain.RemoveAt(chain.Count - 1);
        return chain;
    }

    private static float Cross(Vector2 a, Vector2 b) => (a.X * b.Y) - (a.Y * b.X);
}
