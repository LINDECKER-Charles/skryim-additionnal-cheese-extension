using System.Text.Json;
using System.Text.Json.Serialization;
using AdditionalCheese.Generator;
using AdditionalCheese.Placement.Geometry;
using AdditionalCheese.Placement.World;
using Mutagen.Bethesda.Plugins;

namespace AdditionalCheese.Placement.Solving;

/// <summary>
/// Surfaces et volumes déjà extraits du jeu, un dossier par cellule. L'extraction s'interrompt et reprend sans rien perdre, et
/// le solveur ne garde en mémoire que les volumes qu'il regarde. Contient de la géométrie du jeu : jamais dans le dépôt.
/// </summary>
internal sealed class StageStore(string folder)
{
    /// <summary>Triangles gardés par génération : 40 octets pièce, deux générations.</summary>
    private const int TriangleBudget = 6_000_000;

    private const string SurfacesFile = "surfaces.json";

    private static readonly JsonSerializerOptions Json = new() { IncludeFields = true, Converters = { new FormKeyConverter(), new JsonStringEnumConverter() } };

    private Dictionary<(FormKey Cell, int Index), IReadOnlyList<Pocket>> _recent = [];
    private Dictionary<(FormKey Cell, int Index), IReadOnlyList<Pocket>> _older = [];
    private int _recentTriangles;

    public bool HasSurfaces(FormKey cell) => File.Exists(PathOf(cell, SurfacesFile));

    public void Write(FormKey cell, IReadOnlyList<Surface> surfaces) =>
        Save(PathOf(cell, SurfacesFile), stream => JsonSerializer.Serialize(stream, surfaces, Json));

    public IReadOnlyList<Surface> Surfaces(FormKey cell)
    {
        using var stream = File.OpenRead(PathOf(cell, SurfacesFile));
        return JsonSerializer.Deserialize<List<Surface>>(stream, Json)!;
    }

    public bool HasPockets(FormKey cell, string configuration) => File.Exists(PathOf(cell, configuration + ".bin"));

    /// <param name="pockets">Un volume par surface, ou aucun si la configuration n'a plus cette cellule.</param>
    public void Write(FormKey cell, string configuration, IReadOnlyList<Pocket> pockets) => Save(PathOf(cell, configuration + ".bin"), stream =>
    {
        using var writer = new BinaryWriter(stream);
        writer.Write(pockets.Count);
        foreach (var pocket in pockets)
        {
            pocket.Write(writer);
        }
    });

    /// <summary>Surfaces présentes dans toutes les configurations, dans un ordre stable.</summary>
    public IReadOnlyList<Stage> Stages(IReadOnlyList<string> configurations)
    {
        var stages = new List<Stage>();
        foreach (var directory in Directory.EnumerateDirectories(folder).Order(StringComparer.Ordinal))
        {
            var surfaces = File.Exists(Path.Combine(directory, SurfacesFile)) ? Surfaces(Parse(Path.GetFileName(directory))) : [];
            if (surfaces.Count == 0)
            {
                continue;
            }

            var cell = surfaces[0].Site.Cell;
            if (configurations.FirstOrDefault(c => !HasPockets(cell, c)) is { } missing)
            {
                throw new GeneratorException($"{surfaces[0].Site.Name} n'est pas préparé pour « {missing} ».");
            }

            if (configurations.All(c => Count(cell, c) == surfaces.Count))
            {
                stages.AddRange(surfaces.Select((s, i) => new Stage(s, () => Pockets(cell, i, configurations))));
            }
        }

        return stages;
    }

    private IReadOnlyList<Pocket> Pockets(FormKey cell, int index, IReadOnlyList<string> configurations)
    {
        if (_recent.TryGetValue((cell, index), out var known))
        {
            return known;
        }

        if (!_older.TryGetValue((cell, index), out known))
        {
            known = Load(cell, index, configurations);
        }

        if (_recentTriangles > TriangleBudget)
        {
            (_older, _recent, _recentTriangles) = (_recent, [], 0);
        }

        _recent[(cell, index)] = known;
        _recentTriangles += known.Sum(p => p.Size);
        return known;
    }

    /// <summary>Deux configurations donnent souvent la même matière : inutile de la vérifier deux fois.</summary>
    private List<Pocket> Load(FormKey cell, int index, IReadOnlyList<string> configurations)
    {
        var distinct = new List<Pocket>();
        foreach (var configuration in configurations)
        {
            using var reader = new BinaryReader(File.OpenRead(PathOf(cell, configuration + ".bin")));
            reader.ReadInt32();
            for (var i = 0; i < index; i++)
            {
                Pocket.Skip(reader);
            }

            var pocket = Pocket.Read(reader);
            if (!distinct.Any(pocket.SameAs))
            {
                distinct.Add(pocket);
            }
        }

        return distinct;
    }

    private int Count(FormKey cell, string configuration)
    {
        using var reader = new BinaryReader(File.OpenRead(PathOf(cell, configuration + ".bin")));
        return reader.ReadInt32();
    }

    private string PathOf(FormKey cell, string file) => Path.Combine(folder, $"{cell.ID:X6}_{cell.ModKey.FileName}", file);

    private static FormKey Parse(string directory) => FormKey.Factory(directory.Replace('_', ':'));

    /// <summary>Une interruption ne laisse jamais un fichier à moitié écrit sous son nom définitif.</summary>
    private static void Save(string path, Action<Stream> write)
    {
        Directory.CreateDirectory(Path.GetDirectoryName(path)!);
        var draft = path + ".tmp";
        using (var stream = File.Create(draft))
        {
            write(stream);
        }

        File.Move(draft, path, overwrite: true);
    }

    private sealed class FormKeyConverter : JsonConverter<FormKey>
    {
        public override FormKey Read(ref Utf8JsonReader reader, Type typeToConvert, JsonSerializerOptions options) => FormKey.Factory(reader.GetString()!);

        public override void Write(Utf8JsonWriter writer, FormKey value, JsonSerializerOptions options) => writer.WriteStringValue(value.ToString());
    }
}
