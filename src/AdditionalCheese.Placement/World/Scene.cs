using System.Numerics;
using AdditionalCheese.Placement.Assets;
using AdditionalCheese.Placement.Geometry;

namespace AdditionalCheese.Placement.World;

/// <summary>
/// Matière d'une cellule et de ses huit voisines en extérieur, dans un repère local : à deux cent mille unités de l'origine
/// du monde, la précision d'un flottant ne suffirait pas.
/// </summary>
internal sealed class Scene
{
    private const float UnknownItemHalfSize = 7;
    private const float OriginStep = 2048;

    private static readonly TriangleMesh UnknownItem = Cuboid(UnknownItemHalfSize);

    private readonly List<Solid> _solids = [];

    public Scene(GameWorld world, AssetLibrary assets, CellInfo cell)
    {
        Origin = cell.Grid is { } g
            ? new Vector3((g.X + 0.5f) * CellInfo.Side, (g.Y + 0.5f) * CellInfo.Side, 0)
            : Rounded(cell.Things.Aggregate(Vector3.Zero, (sum, t) => sum + (t.Position / cell.Things.Count)));
        foreach (var near in Around(world, cell))
        {
            foreach (var thing in near.Things)
            {
                var source = world.Bases.GetValueOrDefault(thing.Base);
                if (source?.Signature == "LeveledItem")
                {
                    _solids.Add(new Solid(_solids.Count, thing, source, UnknownItem.Bounds, () => UnknownItem, thing.ToWorld(Origin)));
                }
                else if (source?.Model is { Length: > 0 } model && assets.Bounds(model) is { } bounds)
                {
                    _solids.Add(new Solid(_solids.Count, thing, source, bounds, () => assets.Mesh(model)!, thing.ToWorld(Origin)));
                }
            }

            if (Relief.Mesh(world, near) is { } land)
            {
                _solids.Add(new Solid(_solids.Count, null, null, land.Bounds, () => land, Matrix4x4.CreateTranslation(-Origin)));
            }
        }
    }

    public Vector3 Origin { get; }

    public IReadOnlyList<Solid> Solids => _solids;

    /// <summary>Triangles dont la boîte touche <paramref name="zone"/>.</summary>
    public List<Triangle> Near(Box zone)
    {
        var found = new List<Triangle>();
        foreach (var solid in _solids)
        {
            if (!solid.Bounds.Overlaps(zone))
            {
                continue;
            }

            foreach (var triangle in solid.Triangles)
            {
                if (triangle.Bounds.Overlaps(zone))
                {
                    found.Add(triangle);
                }
            }
        }

        return found;
    }

    private static IEnumerable<CellInfo> Around(GameWorld world, CellInfo cell)
    {
        if (cell is not { Grid: { } grid, Worldspace: { } space })
        {
            return [cell];
        }

        return from dx in new[] { -1, 0, 1 }
               from dy in new[] { -1, 0, 1 }
               let near = world.CellAt(space, grid.X + dx, grid.Y + dy)
               where near is not null
               select near;
    }

    /// <summary>Un mod qui ajoute une chaise ne doit pas décaler tout le repère : deux configurations restent comparables au bit près.</summary>
    private static Vector3 Rounded(Vector3 v) => new Vector3(MathF.Round(v.X / OriginStep), MathF.Round(v.Y / OriginStep), MathF.Round(v.Z / OriginStep)) * OriginStep;

    private static TriangleMesh Cuboid(float half)
    {
        var box = new Box(new Vector3(-half, -half, 0), new Vector3(half, half, 2 * half));
        int[] faces = [0, 1, 3, 0, 3, 2, 4, 5, 7, 4, 7, 6, 0, 1, 5, 0, 5, 4, 2, 3, 7, 2, 7, 6, 0, 2, 6, 0, 6, 4, 1, 3, 7, 1, 7, 5];
        return new TriangleMesh([.. faces.Select(i => new Vector3(
            (i & 1) == 0 ? box.Min.X : box.Max.X, (i & 2) == 0 ? box.Min.Y : box.Max.Y, (i & 4) == 0 ? box.Min.Z : box.Max.Z))]);
    }
}
