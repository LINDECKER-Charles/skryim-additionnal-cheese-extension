using System.Text.Json;

namespace AdditionalCheese.Generator;

/// <summary>Emplacements du dépôt et du jeu ; le jeu vient de la configuration du toolkit, jamais du code.</summary>
internal sealed record RepoPaths(string Root)
{
    public string Catalog => Path.Combine(Root, "catalog");

    public string DistData => Path.Combine(Root, "dist", "Data");

    public static RepoPaths Locate()
    {
        for (var folder = new DirectoryInfo(Environment.CurrentDirectory); folder is not null; folder = folder.Parent)
        {
            if (File.Exists(Path.Combine(folder.FullName, "AdditionalCheese.slnx")))
            {
                return new RepoPaths(folder.FullName);
            }
        }

        throw new GeneratorException("Lancer la commande depuis le dépôt : AdditionalCheese.slnx introuvable.");
    }

    public static string GameData()
    {
        var config = Path.Combine(Environment.GetFolderPath(Environment.SpecialFolder.LocalApplicationData), "SkyrimAIToolkit", "toolkit.json");
        using var document = JsonDocument.Parse(File.ReadAllText(config));
        return Path.Combine(document.RootElement.GetProperty("game").GetString()!, "Data");
    }
}
