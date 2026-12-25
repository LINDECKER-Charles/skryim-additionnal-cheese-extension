using System.Numerics;
using AdditionalCheese.Placement.Geometry;

namespace AdditionalCheese.Generator.Tests.Placement;

/// <summary>Volumes simples pour monter une scène sans le jeu.</summary>
internal static class Shapes
{
    /// <param name="foot">Centre de la face du dessous.</param>
    public static TriangleMesh Block(Vector3 foot, Vector3 size)
    {
        int[] faces = [0, 3, 1, 0, 2, 3, 4, 5, 7, 4, 7, 6, 0, 1, 5, 0, 5, 4, 2, 7, 3, 2, 6, 7, 0, 6, 2, 0, 4, 6, 1, 3, 7, 1, 7, 5];
        return new TriangleMesh([.. faces.Select(i => foot + new Vector3(
            ((i & 1) - 0.5f) * size.X, (((i >> 1) & 1) - 0.5f) * size.Y, (i >> 2) * size.Z))]);
    }

    public static IEnumerable<Triangle> Triangles(TriangleMesh mesh, int solid) =>
        mesh.Corners.Chunk(3).Select(c => new Triangle(c[0], c[1], c[2], solid));
}
