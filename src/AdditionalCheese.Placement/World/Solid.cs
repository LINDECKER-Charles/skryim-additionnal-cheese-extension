using System.Numerics;
using AdditionalCheese.Placement.Geometry;

namespace AdditionalCheese.Placement.World;

/// <summary>Objet posé, dans le repère de la scène. Ses triangles ne sont lus que si l'on s'approche de lui.</summary>
internal sealed class Solid(int index, PlacedThing? thing, BaseObject? source, Box bounds, Func<TriangleMesh> mesh, Matrix4x4 toScene)
{
    private Triangle[]? _triangles;

    public int Index => index;

    /// <summary>Nul pour le relief.</summary>
    public PlacedThing? Thing => thing;

    public BaseObject? Source => source;

    public Box Bounds { get; } = bounds.Transform(toScene);

    /// <summary>Objet que le joueur ou un choc peut déplacer : il gêne, mais ne porte pas.</summary>
    public bool IsLoose => source?.Signature is "Ingestible" or "Ingredient" or "MiscItem" or "Book" or "Weapon" or "Ammunition" or "Armor"
        or "SoulGem" or "Scroll" or "Key" or "Light" or "MoveableStatic" or "LeveledItem";

    public Triangle[] Triangles => _triangles ??= Build();

    private Triangle[] Build()
    {
        var corners = mesh().Corners;
        var triangles = new Triangle[corners.Length / 3];
        for (var i = 0; i < triangles.Length; i++)
        {
            triangles[i] = new Triangle(
                Vector3.Transform(corners[3 * i], toScene),
                Vector3.Transform(corners[(3 * i) + 1], toScene),
                Vector3.Transform(corners[(3 * i) + 2], toScene),
                index);
        }

        return triangles;
    }
}
