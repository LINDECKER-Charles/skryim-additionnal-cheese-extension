using System.Numerics;
using AdditionalCheese.Placement.Geometry;
using Mutagen.Bethesda.Plugins;
using Mutagen.Bethesda.Skyrim;

namespace AdditionalCheese.Placement.World;

/// <summary>Relief d'une case d'extérieur, reconstruit depuis les écarts de hauteur du champ VHGT.</summary>
internal static class Relief
{
    private const int Points = 33;
    private const float Step = CellInfo.Side / (Points - 1);
    private const float HeightUnit = 8;

    public static float[] Heights(ILandscapeVertexHeightMapGetter map)
    {
        var heights = new float[Points * Points];
        var rowStart = map.Offset;
        for (var y = 0; y < Points; y++)
        {
            rowStart += map.HeightMap[0, y];
            var height = rowStart;
            for (var x = 0; x < Points; x++)
            {
                height += x == 0 ? 0 : map.HeightMap[x, y];
                heights[(y * Points) + x] = height * HeightUnit;
            }
        }

        return heights;
    }

    public static TriangleMesh? Mesh(GameWorld world, CellInfo cell)
    {
        if (cell is not { Grid: { } grid, Worldspace: { } space } || Land(world, space, grid) is not { } heights)
        {
            return null;
        }

        Vector3 Point(int x, int y) => new((grid.X * CellInfo.Side) + (x * Step), (grid.Y * CellInfo.Side) + (y * Step), heights[(y * Points) + x]);
        var corners = new List<Vector3>();
        for (var y = 0; y < Points - 1; y++)
        {
            for (var x = 0; x < Points - 1; x++)
            {
                var (a, b, c, d) = (Point(x, y), Point(x + 1, y), Point(x, y + 1), Point(x + 1, y + 1));
                corners.AddRange((x + y) % 2 == 0 ? [a, b, d, a, d, c] : [a, b, c, b, d, c]);
            }
        }

        return new TriangleMesh([.. corners]);
    }

    /// <summary>Une ville close emprunte le relief de Bordeciel quand elle n'a pas le sien.</summary>
    private static float[]? Land(GameWorld world, FormKey space, (int X, int Y) grid)
    {
        for (FormKey? at = space; at is { } key; at = world.Worldspaces.GetValueOrDefault(key)?.Parent)
        {
            if (world.CellAt(key, grid.X, grid.Y)?.Heights is { } heights)
            {
                return heights;
            }
        }

        return null;
    }
}
