using System.Text.Json;
using System.Text.RegularExpressions;

namespace AdditionalCheese.Placement.Solving;

/// <summary>Lieux évoqués par le nom ou la légende d'un fromage : chacun y reçoit au moins un exemplaire. Motifs d'EditorID, par préférence.</summary>
internal static class Landmarks
{
    public static IReadOnlyDictionary<string, Regex[]> Load()
    {
        using var stream = typeof(Landmarks).Assembly.GetManifestResourceStream("lieux.json")!;
        return JsonSerializer.Deserialize<Dictionary<string, string[]>>(stream)!
            .ToDictionary(p => p.Key, p => p.Value.Select(v => new Regex(v)).ToArray());
    }
}
