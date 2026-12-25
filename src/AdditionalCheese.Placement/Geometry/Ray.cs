using System.Numerics;

namespace AdditionalCheese.Placement.Geometry;

/// <summary>Intersection rayon-triangle (Möller-Trumbore), sans tenir compte du sens de la face.</summary>
internal static class Ray
{
    public static bool Hits(Vector3 origin, Vector3 direction, in Triangle triangle, out float distance)
    {
        distance = 0;
        var (ab, ac) = (triangle.B - triangle.A, triangle.C - triangle.A);
        var p = Vector3.Cross(direction, ac);
        var determinant = Vector3.Dot(ab, p);
        if (MathF.Abs(determinant) < 1e-9f)
        {
            return false;
        }

        var toOrigin = origin - triangle.A;
        var u = Vector3.Dot(toOrigin, p) / determinant;
        if (u is < 0 or > 1)
        {
            return false;
        }

        var q = Vector3.Cross(toOrigin, ab);
        var v = Vector3.Dot(direction, q) / determinant;
        if (v < 0 || u + v > 1)
        {
            return false;
        }

        distance = Vector3.Dot(ac, q) / determinant;
        return distance > 0;
    }
}
