using System.Buffers.Binary;
using System.Numerics;
using System.Text;
using AdditionalCheese.Placement.Geometry;

namespace AdditionalCheese.Placement.Assets;

/// <summary>
/// Extrait les triangles visibles d'un NIF de Skyrim (20.2.0.7, flux 83 ou 100), dans le repère du modèle.
/// Format : description publique de NifTools (nif.xml). Effets lumineux, marqueurs d'éditeur et formes masquées sont ignorés :
/// ils n'ont pas de matière.
/// </summary>
internal sealed class NifReader
{
    private const uint SupportedVersion = 0x14020007;
    private const int Hidden = 1;
    private const int Root = 0;

    private readonly byte[] _data;
    private readonly string[] _types;
    private readonly int[] _offsets;
    private readonly string[] _strings;
    private readonly List<Vector3> _corners = [];
    private int _at;

    private NifReader(byte[] data)
    {
        _data = data;
        _at = Array.IndexOf(data, (byte)'\n') + 1;
        var version = UInt();
        if (version != SupportedVersion)
        {
            throw new InvalidDataException($"Version de NIF non prise en charge : 0x{version:X8}");
        }

        _at += 1 + 4;
        var count = Int();
        _at += 4;
        for (var i = 0; i < 3; i++)
        {
            _at += 1 + _data[_at];
        }

        var names = Repeat(UShort(), SizedString);
        _types = [.. Repeat(count, UShort).Select(i => names[i & 0x7FFF])];
        var sizes = Repeat(count, Int);
        var strings = Int();
        _at += 4;
        _strings = Repeat(strings, SizedString);
        Skip(4 * Int());
        _offsets = new int[count];
        foreach (var (i, size) in sizes.Index())
        {
            _offsets[i] = _at;
            _at += size;
        }
    }

    public static TriangleMesh Read(byte[] data)
    {
        var reader = new NifReader(data);
        if (reader._types.Length > 0)
        {
            reader.Visit(Root, Matrix4x4.Identity);
        }

        return new TriangleMesh([.. reader._corners]);
    }

    private void Visit(int block, Matrix4x4 parent)
    {
        if (block < 0 || block >= _types.Length)
        {
            return;
        }

        var type = _types[block];
        var isNode = type.EndsWith("Node", StringComparison.Ordinal) || type == "BSDamageStage";
        var isPacked = type is "BSTriShape" or "BSMeshLODTriShape" or "BSSubIndexTriShape";
        var isLegacy = type is "NiTriShape" or "NiTriStrips" or "BSLODTriShape";
        if (!isNode && !isPacked && !isLegacy)
        {
            return;
        }

        _at = _offsets[block];
        var name = Int();
        Skip(4 * Int());
        Skip(4);
        var flags = UInt();
        var local = Transform();
        Skip(4);
        if ((flags & Hidden) != 0 || (name >= 0 && _strings[name].Contains("EditorMarker", StringComparison.OrdinalIgnoreCase)))
        {
            return;
        }

        // Le jeu remplace la transformation de la racine par celle de la référence : une pomme de terre vanilla ne touche
        // sa table qu'à cette condition.
        var world = block == Root ? parent : local * parent;
        if (isNode)
        {
            foreach (var child in Repeat(Int(), Int))
            {
                Visit(child, world);
            }
        }
        else if (isPacked)
        {
            ReadPacked(world);
        }
        else
        {
            ReadLegacy(world);
        }
    }

    private void ReadPacked(Matrix4x4 world)
    {
        Skip(16);
        var skin = Int();
        var shader = Int();
        Skip(4);
        var stride = (int)(UInt() & 0xF) * 4;
        Skip(4);
        int triangles = UShort();
        int vertices = UShort();
        var size = Int();
        if (IsEffect(shader))
        {
            return;
        }

        if (size == 0)
        {
            ReadSkinned(skin, world);
            return;
        }

        var points = Points(vertices, stride, world);
        Add(points, Repeat(triangles * 3, UShort));
    }

    /// <summary>Un livre qui s'ouvre, un faisan pendu : la matière d'une forme articulée est dans son NiSkinPartition.</summary>
    private void ReadSkinned(int skin, Matrix4x4 world)
    {
        if (skin < 0 || _types[skin] is not ("NiSkinInstance" or "BSDismemberSkinInstance"))
        {
            return;
        }

        _at = _offsets[skin] + 4;
        var partition = Int();
        if (partition < 0)
        {
            return;
        }

        _at = _offsets[partition];
        var partitions = Int();
        var size = Int();
        var stride = Int();
        Skip(8);
        if (size == 0)
        {
            return;
        }

        var points = Points(size / stride, stride, world);
        for (var i = 0; i < partitions; i++)
        {
            var (vertices, triangles, bones, strips, weights) = (UShort(), UShort(), UShort(), UShort(), UShort());
            Skip(2 * bones);
            Skip(Bool() ? 2 * vertices : 0);
            Skip(Bool() ? 4 * vertices * weights : 0);
            var lengths = Repeat(strips, UShort);
            Skip(Bool() ? strips > 0 ? 2 * lengths.Sum(l => l) : 6 * triangles : 0);
            Skip(Bool() ? vertices * weights : 0);
            Skip(1 + 1 + 8);
            Add(points, Repeat(triangles * 3, UShort));
        }
    }

    /// <summary>Position de chaque sommet, en tête d'un enregistrement de <paramref name="stride"/> octets.</summary>
    private Vector3[] Points(int count, int stride, Matrix4x4 world)
    {
        var start = _at;
        var points = new Vector3[count];
        for (var i = 0; i < count; i++)
        {
            _at = start + (i * stride);
            points[i] = Vector3.Transform(Vector(), world);
        }

        _at = start + (count * stride);
        return points;
    }

    private void ReadLegacy(Matrix4x4 world)
    {
        var data = Int();
        Skip(4);
        Skip(8 * Int());
        Skip(4 + 1);
        var shader = Int();
        if (data < 0 || IsEffect(shader))
        {
            return;
        }

        _at = _offsets[data] + 4;
        int vertices = UShort();
        Skip(2);
        if (!Bool())
        {
            return;
        }

        var points = Repeat(vertices, () => Vector3.Transform(Vector(), world));
        var flags = UShort();
        Skip(4);
        if (Bool())
        {
            Skip(vertices * ((flags & 0x1000) != 0 ? 36 : 12));
        }

        Skip(16);
        if (Bool())
        {
            Skip(vertices * 16);
        }

        Skip((vertices * 8 * (flags & 1)) + 2 + 4 + 2);
        if (_types[data] == "NiTriShapeData")
        {
            var indices = Int();
            Add(points, Bool() ? Repeat(indices, UShort) : []);
        }
        else if (_types[data] == "NiTriStripsData")
        {
            var lengths = Repeat(UShort(), UShort);
            Add(points, Bool() ? [.. lengths.SelectMany(l => Unroll(Repeat(l, UShort)))] : []);
        }
    }

    private static IEnumerable<ushort> Unroll(ushort[] strip) =>
        Enumerable.Range(2, Math.Max(0, strip.Length - 2)).SelectMany(i => new[] { strip[i - 2], strip[i - 1], strip[i] });

    private bool IsEffect(int shader) =>
        shader >= 0 && _types[shader] is "BSEffectShaderProperty" or "BSWaterShaderProperty" or "BSSkyShaderProperty";

    private void Add(Vector3[] points, ushort[] indices)
    {
        for (var i = 0; i + 2 < indices.Length; i += 3)
        {
            var (a, b, c) = (points[indices[i]], points[indices[i + 1]], points[indices[i + 2]]);
            if (Vector3.Cross(b - a, c - a).LengthSquared() > 1e-10f)
            {
                _corners.Add(a);
                _corners.Add(b);
                _corners.Add(c);
            }
        }
    }

    /// <summary>Le NIF écrit une matrice pour vecteurs colonnes ; System.Numerics emploie des vecteurs lignes, d'où la transposition.</summary>
    private Matrix4x4 Transform()
    {
        var move = Vector();
        var m = Repeat(9, Float);
        var s = Float();
        return new Matrix4x4(
            m[0] * s, m[3] * s, m[6] * s, 0,
            m[1] * s, m[4] * s, m[7] * s, 0,
            m[2] * s, m[5] * s, m[8] * s, 0,
            move.X, move.Y, move.Z, 1);
    }

    private static T[] Repeat<T>(int count, Func<T> read)
    {
        var values = new T[count];
        for (var i = 0; i < count; i++)
        {
            values[i] = read();
        }

        return values;
    }

    private void Skip(int bytes) => _at += bytes;

    private bool Bool() => _data[_at++] != 0;

    private ushort UShort() => BinaryPrimitives.ReadUInt16LittleEndian(Take(2));

    private int Int() => BinaryPrimitives.ReadInt32LittleEndian(Take(4));

    private uint UInt() => BinaryPrimitives.ReadUInt32LittleEndian(Take(4));

    private float Float() => BinaryPrimitives.ReadSingleLittleEndian(Take(4));

    private Vector3 Vector() => new(Float(), Float(), Float());

    private string SizedString()
    {
        var length = Int();
        return Encoding.Latin1.GetString(Take(length));
    }

    private ReadOnlySpan<byte> Take(int length)
    {
        var span = _data.AsSpan(_at, length);
        _at += length;
        return span;
    }
}
