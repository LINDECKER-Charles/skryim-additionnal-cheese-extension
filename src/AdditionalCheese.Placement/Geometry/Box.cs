using System.Numerics;

namespace AdditionalCheese.Placement.Geometry;

/// <summary>Boîte alignée sur les axes.</summary>
internal readonly record struct Box(Vector3 Min, Vector3 Max)
{
    public Vector3 Center => (Min + Max) / 2;

    public Vector3 Size => Max - Min;

    public static Box Around(ReadOnlySpan<Vector3> points)
    {
        if (points.IsEmpty)
        {
            return default;
        }

        var (min, max) = (points[0], points[0]);
        foreach (var point in points)
        {
            min = Vector3.Min(min, point);
            max = Vector3.Max(max, point);
        }

        return new Box(min, max);
    }

    public bool Overlaps(Box other) =>
        Min.X <= other.Max.X && Max.X >= other.Min.X &&
        Min.Y <= other.Max.Y && Max.Y >= other.Min.Y &&
        Min.Z <= other.Max.Z && Max.Z >= other.Min.Z;

    public Box Grow(float margin) => new(Min - new Vector3(margin), Max + new Vector3(margin));

    /// <summary>Boîte englobant celle-ci une fois transformée.</summary>
    public Box Transform(Matrix4x4 matrix)
    {
        Span<Vector3> corners = stackalloc Vector3[8];
        for (var i = 0; i < 8; i++)
        {
            corners[i] = Vector3.Transform(
                new Vector3((i & 1) == 0 ? Min.X : Max.X, (i & 2) == 0 ? Min.Y : Max.Y, (i & 4) == 0 ? Min.Z : Max.Z), matrix);
        }

        return Around(corners);
    }
}
