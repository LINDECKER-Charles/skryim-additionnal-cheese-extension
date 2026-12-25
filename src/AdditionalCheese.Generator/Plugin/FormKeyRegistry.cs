using System.Globalization;
using System.Text.Json;
using Mutagen.Bethesda.Plugins;

namespace AdditionalCheese.Generator.Plugin;

/// <summary>
/// Attribution persistante clé → FormID. Un FormID publié ne change jamais et n'est jamais réattribué : les sauvegardes
/// en dépendent. Une clé retirée garde donc sa ligne dans le registre.
/// </summary>
internal sealed class FormKeyRegistry
{
    public const uint First = 0x800;
    public const uint LastLight = 0xFFF;

    private static readonly JsonSerializerOptions Format = new() { WriteIndented = true };

    private readonly string _path;
    private readonly ModKey _mod;
    private readonly SortedDictionary<string, uint> _ids;
    private readonly HashSet<string> _used = [];

    private FormKeyRegistry(string path, ModKey mod, SortedDictionary<string, uint> ids) => (_path, _mod, _ids) = (path, mod, ids);

    public uint Next => _ids.Count == 0 ? First : _ids.Values.Max() + 1;

    public int Used => _used.Count;

    public static FormKeyRegistry Load(string path, ModKey mod)
    {
        var ids = File.Exists(path)
            ? JsonSerializer.Deserialize<Dictionary<string, string>>(File.ReadAllText(path))!
                .ToDictionary(p => p.Key, p => uint.Parse(p.Value, NumberStyles.HexNumber, CultureInfo.InvariantCulture))
            : [];
        if (ids.Values.Distinct().Count() != ids.Count)
        {
            throw new GeneratorException($"{path} attribue deux fois le même FormID.");
        }

        return new FormKeyRegistry(path, mod, new SortedDictionary<string, uint>(ids, StringComparer.Ordinal));
    }

    public bool Contains(string key) => _ids.ContainsKey(key);

    /// <summary>FormKey d'une clé stable (EditorID, ou <c>ref/...</c> pour un objet posé).</summary>
    public FormKey For(string key)
    {
        if (!_ids.TryGetValue(key, out var id))
        {
            id = Next;
            if (id > LastLight)
            {
                throw new GeneratorException($"Plage légère épuisée (0x{LastLight:X}) à la clé {key}.");
            }

            _ids[key] = id;
        }

        _used.Add(key);
        return new FormKey(_mod, id);
    }

    public void Save() => File.WriteAllText(_path, JsonSerializer.Serialize(_ids.ToDictionary(p => p.Key, p => p.Value.ToString("X3", CultureInfo.InvariantCulture)), Format) + "\n");
}
