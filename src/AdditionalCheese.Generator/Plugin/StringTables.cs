using System.Text;
using Mutagen.Bethesda;
using Mutagen.Bethesda.Plugins;
using Mutagen.Bethesda.Strings;
using Mutagen.Bethesda.Strings.DI;

namespace AdditionalCheese.Generator.Plugin;

/// <summary>
/// Fichiers de langue d'un plugin localisé. Le jeu ne lit que ceux de sa langue et affiche une erreur à la place d'une clé
/// absente : chaque langue reçoit donc toutes les clés, en anglais là où il n'y a pas de traduction.
/// </summary>
internal sealed class StringTables : IMutagenEncodingProvider
{
    /// <summary>Langues livrées avec le jeu, et le tchèque de la première édition, encore réglable. L'anglais, en tête, sert de repli.</summary>
    public static readonly IReadOnlyList<Language> Languages =
    [
        Language.English, Language.French, Language.German, Language.Italian, Language.Spanish,
        Language.Polish, Language.Czech, Language.Russian, Language.Japanese, Language.Chinese,
    ];

    /// <summary>Encodage de tous les fichiers de langue du jeu, anglais compris.</summary>
    private static readonly IMutagenEncoding Utf8 = new MutagenEncodingWrapper(new UTF8Encoding(false));

    private readonly string _folder;
    private readonly ModKey _mod;

    private StringTables(string folder, ModKey mod) => (_folder, _mod) = (folder, mod);

    public static string Folder(string plugin) => Path.Combine(Path.GetDirectoryName(plugin)!, "Strings");

    /// <summary>Écrit un plugin localisé par <paramref name="write"/>, puis complète ses fichiers de langue.</summary>
    public static void Write(string plugin, ModKey mod, Action<StringsWriter> write)
    {
        var tables = new StringTables(Folder(plugin), mod);
        tables.Clear();
        using (var writer = new StringsWriter(GameRelease.SkyrimSE, mod, tables._folder, tables))
        {
            write(writer);
        }

        foreach (var source in Enum.GetValues<StringsSource>())
        {
            tables.Complete(source);
        }
    }

    public IMutagenEncoding GetEncoding(GameRelease release, Language language) => Utf8;

    private void Clear()
    {
        Directory.CreateDirectory(_folder);
        foreach (var file in from language in Languages from source in Enum.GetValues<StringsSource>() select FilePath(language, source))
        {
            File.Delete(file);
        }
    }

    private void Complete(StringsSource source)
    {
        var tables = Languages.ToDictionary(l => l, l => Read(l, source));
        var fallback = new SortedDictionary<uint, string>();
        foreach (var (key, text) in Languages.SelectMany(l => tables[l]))
        {
            fallback.TryAdd(key, text);
        }

        foreach (var (language, translated) in tables)
        {
            Save(FilePath(language, source), StringsUtility.GetFormat(source), [.. fallback.Select(p => (p.Key, translated.GetValueOrDefault(p.Key, p.Value)))]);
        }
    }

    private Dictionary<uint, string> Read(Language language, StringsSource source)
    {
        var path = FilePath(language, source);
        return File.Exists(path) ? new StringsLookupOverlay(path, source, Utf8).ToDictionary(p => p.Key, p => p.Value) : [];
    }

    private string FilePath(Language language, StringsSource source) =>
        Path.Combine(_folder, StringsUtility.GetFileName(StringsLanguageFormat.FullName, _mod, language, source));

    /// <summary>Nombre de clés, taille des textes, puis l'index (clé, décalage) et les textes terminés par un zéro.</summary>
    private static void Save(string path, StringsFileFormat format, IReadOnlyList<(uint Key, string Text)> entries)
    {
        using var texts = new MemoryStream();
        using var text = new BinaryWriter(texts);
        using var file = new BinaryWriter(File.Create(path));
        var offsets = new List<uint>();
        foreach (var bytes in entries.Select(e => Encoding.UTF8.GetBytes(e.Text + '\0')))
        {
            offsets.Add((uint)texts.Position);
            if (format == StringsFileFormat.LengthPrepended)
            {
                text.Write(bytes.Length);
            }

            text.Write(bytes);
        }

        file.Write(entries.Count);
        file.Write((int)texts.Length);
        foreach (var (entry, offset) in entries.Zip(offsets))
        {
            file.Write(entry.Key);
            file.Write(offset);
        }

        file.Write(texts.ToArray());
    }
}
