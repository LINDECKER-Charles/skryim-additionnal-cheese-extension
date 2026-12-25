using System.Numerics;

namespace AdditionalCheese.Placement.Geometry;

/// <summary>
/// Volume d'un fromage posé à plat, vu comme une pile de tranches convexes : fidèle aux cônes et aux gourdes, là où une boîte
/// interdirait des places valables. L'origine est celle du modèle.
/// </summary>
internal sealed class CheeseShape
{
    private const float SliceHeight = 1.5f;
    private const float ContactDepth = 1f;

    private CheeseShape(float bottom, float top, ConvexPolygon contact, ConvexPolygon outline, IReadOnlyList<Slice> slices, float tipping) =>
        (Bottom, Top, Contact, Outline, Slices, TippingDegrees) = (bottom, top, contact, outline, slices, tipping);

    public float Bottom { get; }

    public float Top { get; }

    public float Height => Top - Bottom;

    /// <summary>Partie qui touche la table.</summary>
    public ConvexPolygon Contact { get; }

    /// <summary>Silhouette vue de dessus.</summary>
    public ConvexPolygon Outline { get; }

    public IReadOnlyList<Slice> Slices { get; }

    /// <summary>Inclinaison à partir de laquelle la forme bascule : la stabilité que Havok lui donnera.</summary>
    public float TippingDegrees { get; }

    public float Radius => Outline.Points.Max(p => p.Length());

    public static CheeseShape From(TriangleMesh mesh)
    {
        var (bottom, top) = (mesh.Bounds.Min.Z, mesh.Bounds.Max.Z);
        var outline = Hull(mesh.Corners) ?? throw new InvalidDataException("Modèle plat.");
        var contact = Hull(mesh.Corners.Where(c => c.Z < bottom + ContactDepth)) ?? outline.Grow(-outline.Points.Max(p => p.Length()) * 0.95f);
        var slices = new List<Slice>();
        var shadow = new List<Vector2>();
        var count = (int)MathF.Ceiling((top - bottom) / SliceHeight);
        for (var i = 0; i < count; i++)
        {
            var (low, high) = (bottom + (i * SliceHeight), MathF.Min(top, bottom + ((i + 1) * SliceHeight)));
            if (Hull(Between(mesh, low, high)) is { } section)
            {
                shadow.AddRange(section.Points);
                slices.Add(new Slice(low, high, section, ConvexPolygon.Hull(shadow)!));
            }
        }

        var center = Centroid(slices);
        var tipping = MathF.Atan2(contact.Depth(new Vector2(center.X, center.Y)), center.Z - bottom) * 180 / MathF.PI;
        return new CheeseShape(bottom, top, contact, outline, slices, tipping);
    }

    private static IEnumerable<Vector3> Between(TriangleMesh mesh, float low, float high)
    {
        var buffer = new Vector3[TriangleClipper.MaxPoints];
        for (var i = 0; i < mesh.Corners.Length; i += 3)
        {
            var count = TriangleClipper.Clip(mesh.Corners[i], mesh.Corners[i + 1], mesh.Corners[i + 2], low, high, buffer);
            for (var k = 0; k < count; k++)
            {
                yield return buffer[k];
            }
        }
    }

    private static ConvexPolygon? Hull(IEnumerable<Vector3> points) => ConvexPolygon.Hull(points.Select(p => new Vector2(p.X, p.Y)));

    /// <summary>Centre de masse des tranches. Le modèle n'est pas toujours fermé, et le jeu ne connaît que son enveloppe.</summary>
    private static Vector3 Centroid(IReadOnlyList<Slice> slices)
    {
        var (sum, volume) = (Vector3.Zero, 0f);
        foreach (var slice in slices)
        {
            var part = slice.Section.Area * (slice.High - slice.Low);
            sum += new Vector3(slice.Section.Centroid, (slice.Low + slice.High) / 2) * part;
            volume += part;
        }

        return sum / volume;
    }

    /// <param name="Shadow">Emprise de tout ce qui est plus bas : un rebord d'assiette au-dessus du pied gênerait la pose à la main.</param>
    internal sealed record Slice(float Low, float High, ConvexPolygon Section, ConvexPolygon Shadow);
}
