using System.Numerics;
using System.Runtime.CompilerServices;
using System.Runtime.InteropServices;
using AdditionalCheese.Placement.Geometry;
using AdditionalCheese.Placement.World;

namespace AdditionalCheese.Placement.Solving;

/// <summary>Matière autour d'une surface dans une configuration de jeu, en repère local à la surface.</summary>
internal sealed class Pocket
{
    public const float Reach = 48;
    private const float ColumnSide = 8;
    private const int ColumnLimit = 40;
    private const float Below = 12;
    private const float Above = 75;

    private readonly Triangle[] _triangles;
    private readonly bool[] _carries;

    private readonly Dictionary<(int X, int Y), int[]> _columns;

    /// <param name="carries">Pour chaque objet, désigné par <see cref="Triangle.Solid"/>, s'il peut porter un fromage.</param>
    public Pocket(Triangle[] triangles, bool[] carries)
    {
        (_triangles, _carries) = (triangles, carries);
        var columns = new Dictionary<(int, int), List<int>>();
        for (var i = 0; i < triangles.Length; i++)
        {
            foreach (var column in Columns(triangles[i].Bounds))
            {
                (columns.TryGetValue(column, out var list) ? list : columns[column] = []).Add(i);
            }
        }

        _columns = columns.ToDictionary(c => c.Key, c => c.Value.ToArray());
    }

    /// <summary>Triangles qui peuvent toucher la verticale d'un point.</summary>
    public ReadOnlySpan<int> Over(Vector2 at) =>
        _columns.TryGetValue((Column(at.X), Column(at.Y)), out var found) ? found : [];

    /// <summary>Triangles qui peuvent toucher une zone, sans doublon.</summary>
    public IEnumerable<int> Within(Box zone) => Columns(zone).SelectMany(c => _columns.GetValueOrDefault(c) ?? []).Distinct();

    public ref readonly Triangle this[int index] => ref _triangles[index];

    /// <summary>Volume extrait autour des ancres, en repère local : au-delà, on ne sait rien de ce qui s'y trouve.</summary>
    public static Box ZoneOf(Surface surface)
    {
        var spread = Box.Around([.. surface.Anchors.Select(a => a.Contact - surface.Origin)]);
        return new Box(spread.Min - new Vector3(Reach, Reach, Below), spread.Max + new Vector3(Reach, Reach, Above));
    }

    public static Pocket Around(Surface surface, Scene scene)
    {
        var shift = scene.Origin - surface.Origin;
        var zone = ZoneOf(surface);
        zone = new Box(zone.Min - shift, zone.Max - shift);
        var solids = new Dictionary<int, int>();
        var carries = new List<bool>();
        var triangles = scene.Near(zone).Select(t =>
        {
            if (!solids.TryGetValue(t.Solid, out var index))
            {
                solids[t.Solid] = index = carries.Count;
                carries.Add(Supports.Carries(scene.Solids[t.Solid], surface.Kind));
            }

            return new Triangle(t.A + shift, t.B + shift, t.C + shift, index);
        });
        return new Pocket([.. triangles], [.. carries]);
    }

    public bool Carries(in Triangle triangle) => _carries[triangle.Solid];

    public int Size => _triangles.Length;

    public static Pocket Read(BinaryReader reader)
    {
        var carries = new bool[reader.ReadInt32()];
        var triangles = new Triangle[reader.ReadInt32()];
        reader.BaseStream.ReadExactly(MemoryMarshal.AsBytes(carries.AsSpan()));
        reader.BaseStream.ReadExactly(MemoryMarshal.AsBytes(triangles.AsSpan()));
        return new Pocket(triangles, carries);
    }

    public static void Skip(BinaryReader reader)
    {
        var (carries, triangles) = (reader.ReadInt32(), reader.ReadInt32());
        reader.BaseStream.Seek(carries + ((long)triangles * Unsafe.SizeOf<Triangle>()), SeekOrigin.Current);
    }

    public void Write(BinaryWriter writer)
    {
        writer.Write(_carries.Length);
        writer.Write(_triangles.Length);
        writer.Write(MemoryMarshal.AsBytes(_carries.AsSpan()));
        writer.Write(MemoryMarshal.AsBytes(_triangles.AsSpan()));
    }

    public bool SameAs(Pocket other) => _triangles.AsSpan().SequenceEqual(other._triangles) && _carries.AsSpan().SequenceEqual(other._carries);

    private static int Column(float value) => (int)MathF.Floor(Math.Clamp(value / ColumnSide, -ColumnLimit, ColumnLimit));

    private static IEnumerable<(int X, int Y)> Columns(Box box)
    {
        for (var x = Column(box.Min.X); x <= Column(box.Max.X); x++)
        {
            for (var y = Column(box.Min.Y); y <= Column(box.Max.Y); y++)
            {
                yield return (x, y);
            }
        }
    }
}
