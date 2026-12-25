using System.Collections.Concurrent;
using AdditionalCheese.Placement.Geometry;
using AdditionalCheese.Placement.World;
using Mutagen.Bethesda;
using Mutagen.Bethesda.Archives;

namespace AdditionalCheese.Placement.Assets;

/// <summary>
/// Fichiers visibles par le jeu pour une configuration : un fichier libre l'emporte sur une archive, puis le dossier ou le plugin
/// le plus prioritaire. Garde en mémoire les derniers maillages lus, et la boîte de tous.
/// </summary>
internal sealed class AssetLibrary
{
    /// <summary>Sommets gardés par génération : 12 octets pièce, deux générations, soit 200 Mo au plus.</summary>
    private const int CornerBudget = 8_000_000;

    private readonly Dictionary<string, Func<byte[]>> _files = new(StringComparer.OrdinalIgnoreCase);
    private readonly ConcurrentDictionary<string, Box?> _bounds = new(StringComparer.OrdinalIgnoreCase);
    private readonly Lock _lock = new();
    private Dictionary<string, TriangleMesh?> _recent = new(StringComparer.OrdinalIgnoreCase);
    private Dictionary<string, TriangleMesh?> _older = [];
    private int _recentCorners;

    public AssetLibrary(LoadOrder order, params string[] roots)
    {
        foreach (var archive in Archives(order).SelectMany(a => Archive.CreateReader(GameRelease.SkyrimSE, a).Files))
        {
            var path = archive.Path;
            if (roots.Any(r => path.StartsWith(r, StringComparison.OrdinalIgnoreCase)))
            {
                _files[path] = archive.GetBytes;
            }
        }

        foreach (var folder in order.Folders)
        {
            foreach (var root in roots.Select(r => Path.Combine(folder, r)).Where(Directory.Exists))
            {
                foreach (var file in Directory.EnumerateFiles(root, "*", SearchOption.AllDirectories))
                {
                    _files[Path.GetRelativePath(folder, file)] = () => File.ReadAllBytes(file);
                }
            }
        }
    }

    public ConcurrentDictionary<string, string> Failures { get; } = new(StringComparer.OrdinalIgnoreCase);

    public byte[]? Bytes(string path) => _files.TryGetValue(path, out var read) ? read() : null;

    /// <summary>Maillage d'un champ MODL ; nul si le fichier manque ou ne se lit pas.</summary>
    public TriangleMesh? Mesh(string model)
    {
        lock (_lock)
        {
            if (_recent.TryGetValue(model, out var known))
            {
                return known;
            }

            if (_older.TryGetValue(model, out known))
            {
                Keep(model, known);
                return known;
            }
        }

        var mesh = Read(model);
        lock (_lock)
        {
            Keep(model, mesh);
        }

        return mesh;
    }

    /// <summary>Boîte d'un modèle ; nulle s'il n'a pas de matière.</summary>
    public Box? Bounds(string model) => _bounds.GetOrAdd(model, m => Mesh(m) is { IsEmpty: false } mesh ? mesh.Bounds : null);

    private void Keep(string model, TriangleMesh? mesh)
    {
        if (_recentCorners > CornerBudget)
        {
            (_older, _recent, _recentCorners) = (_recent, new(StringComparer.OrdinalIgnoreCase), 0);
        }

        if (_recent.TryAdd(model, mesh))
        {
            _recentCorners += mesh?.Corners.Length ?? 0;
        }
    }

    private TriangleMesh? Read(string model)
    {
        var path = model.StartsWith(@"meshes\", StringComparison.OrdinalIgnoreCase) ? model : Path.Combine("meshes", model);
        try
        {
            return Bytes(path) is { } data ? NifReader.Read(data) : throw new FileNotFoundException("absent");
        }
        catch (Exception error) when (error is IOException or IndexOutOfRangeException or ArgumentException or InvalidDataException)
        {
            Failures[model] = error.Message;
            return null;
        }
    }

    private static IEnumerable<string> Archives(LoadOrder order)
    {
        var game = order.Folders[0];
        var found = order.Folders.SelectMany(f => Directory.EnumerateFiles(f, "*.bsa")).ToLookup(Path.GetFileName, StringComparer.OrdinalIgnoreCase);
        string[] names =
        [
            .. Directory.EnumerateFiles(game, "Skyrim - *.bsa").Select(f => Path.GetFileName(f)),
            .. order.Plugins.Select(p => Path.GetFileNameWithoutExtension(p)).SelectMany(n => new[] { $"{n}.bsa", $"{n} - Textures.bsa" }),
        ];
        return names.Distinct(StringComparer.OrdinalIgnoreCase).Select(n => found[n].LastOrDefault()).OfType<string>();
    }
}
