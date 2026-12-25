using System.Numerics;

namespace AdditionalCheese.Placement.Geometry;

/// <summary>Triangles d'un modèle dans son repère : trois sommets consécutifs par triangle.</summary>
internal sealed record TriangleMesh(Vector3[] Corners)
{
    public static readonly TriangleMesh Empty = new([]);

    public Box Bounds { get; } = Box.Around(Corners);

    public TriangleMesh Transform(Matrix4x4 matrix) => new([.. Corners.Select(c => Vector3.Transform(c, matrix))]);

    public bool IsEmpty => Corners.Length == 0;
}
