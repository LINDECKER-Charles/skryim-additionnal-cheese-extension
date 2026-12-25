using System.Numerics;

namespace AdditionalCheese.Placement.Geometry;

/// <summary>Coupe un triangle entre deux plans horizontaux.</summary>
internal static class TriangleClipper
{
    public const int MaxPoints = 8;

    /// <returns>Nombre de sommets écrits dans <paramref name="output"/> ; zéro si le triangle est hors de la tranche.</returns>
    public static int Clip(Vector3 a, Vector3 b, Vector3 c, float low, float high, Span<Vector3> output)
    {
        Span<Vector3> source = [a, b, c];
        Span<Vector3> middle = stackalloc Vector3[MaxPoints];
        var count = Keep(source, low, 1, middle);
        return Keep(middle[..count], high, -1, output);
    }

    private static int Keep(ReadOnlySpan<Vector3> points, float height, float side, Span<Vector3> output)
    {
        var count = 0;
        for (var i = 0; i < points.Length; i++)
        {
            var (from, to) = (points[i], points[(i + 1) % points.Length]);
            var (inFrom, inTo) = ((from.Z - height) * side, (to.Z - height) * side);
            if (inFrom >= 0)
            {
                output[count++] = from;
            }

            if (inFrom * inTo < 0)
            {
                output[count++] = Vector3.Lerp(from, to, inFrom / (inFrom - inTo));
            }
        }

        return count;
    }
}
