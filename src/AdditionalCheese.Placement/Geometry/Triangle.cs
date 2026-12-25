using System.Numerics;

namespace AdditionalCheese.Placement.Geometry;

/// <summary>Triangle d'une scène ; <paramref name="Solid"/> est l'indice de l'objet auquel il appartient.</summary>
internal readonly record struct Triangle(Vector3 A, Vector3 B, Vector3 C, int Solid)
{
    public Box Bounds => new(Vector3.Min(A, Vector3.Min(B, C)), Vector3.Max(A, Vector3.Max(B, C)));

    public Vector3 Normal => Vector3.Normalize(Vector3.Cross(B - A, C - A));
}
