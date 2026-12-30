using AdditionalCheese.Generator;
using AdditionalCheese.Placement.World;

namespace AdditionalCheese.Placement;

/// <summary>Commande suivie de couples <c>--option valeur</c>.</summary>
internal sealed class CommandLine
{
    private static readonly string[] Known =
        ["--stages", "--cells", "--radius", "--source", "--config", "--configs", "--data", "--out", "--seed", "--count", "--dungeons", "--places", "--occupied", "--keep", "--seconds", "--ussep", "--jk", "--mo2-profile", "--mo2-mods"];

    private readonly Dictionary<string, string> _values;

    public CommandLine(string[] args)
    {
        Command = args.FirstOrDefault() ?? "";
        var pairs = args.Skip(1).Chunk(2).ToList();
        if (pairs.FirstOrDefault(p => p.Length < 2 || !Known.Contains(p[0])) is { } wrong)
        {
            throw new GeneratorException($"Option inconnue ou sans valeur : {wrong[0]}");
        }

        _values = pairs.ToDictionary(p => p[0], p => p[1]);
    }

    public string Command { get; }

    public string this[string name] => _values.GetValueOrDefault(name) ?? throw new GeneratorException($"Option requise : {name}");

    public string Text(string name, string byDefault) => _values.GetValueOrDefault(name, byDefault);

    public int Number(string name, int byDefault) => _values.TryGetValue(name, out var text) ? int.Parse(text) : byDefault;

    /// <summary>Configurations de jeu où chaque fromage doit tenir. La source fournit les ancres ; les autres ne font qu'écarter des places.</summary>
    public LoadOrder LoadOrder(string configuration)
    {
        var vanilla = World.LoadOrder.Vanilla(RepoPaths.GameData());
        return configuration switch
        {
            Configurations.Vanilla => vanilla,
            Configurations.Ussep => vanilla.With("ussep", this["--ussep"]),
            Configurations.Jk => vanilla.With("ussep", this["--ussep"]).With("jk", this["--jk"]),
            Configurations.Profile => World.LoadOrder.FromModOrganizer("profil", this["--mo2-profile"], this["--mo2-mods"], RepoPaths.GameData()),
            _ => throw new GeneratorException($"Configuration inconnue : {configuration}"),
        };
    }
}

internal static class Configurations
{
    public const string Vanilla = "vanilla";
    public const string Ussep = "ussep";
    public const string Jk = "jk";
    public const string Profile = "profil";
}
