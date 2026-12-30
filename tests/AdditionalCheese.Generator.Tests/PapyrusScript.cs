using System.Text.RegularExpressions;
using AdditionalCheese.Generator.Plugin;

namespace AdditionalCheese.Generator.Tests;

/// <summary>Lecture des sources Papyrus du mod, pour les comparer aux enregistrements produits.</summary>
internal static partial class PapyrusScript
{
    public static string Source(string script) =>
        File.ReadAllText(Path.Combine(RepoPaths.Locate().Root, "papyrus", "source", $"{script}.psc")).ReplaceLineEndings("\n");

    /// <summary>Type de chaque propriété automatique, par nom.</summary>
    public static IReadOnlyDictionary<string, string> Properties(string script) =>
        Property().Matches(Source(script)).ToDictionary(m => m.Groups["name"].Value, m => m.Groups["type"].Value);

    [GeneratedRegex(@"^(?<type>\w+(\[\])?) Property (?<name>\w+) Auto\s*$", RegexOptions.Multiline)]
    private static partial Regex Property();
}
