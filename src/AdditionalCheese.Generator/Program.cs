using Mutagen.Bethesda.Skyrim;
using AdditionalCheese.Generator;
using AdditionalCheese.Generator.Plugin;

// dotnet run --project src/AdditionalCheese.Generator -- [--target main|jk|ussep] [--modules items,merchants,placement] [--out <fichier.esp>]
//     [--registry <formids.json>] [--items-registry <formids.json du plugin principal>] [--third-party <fichier.esp>;<fichier.esp>]
try
{
    var options = Options(args);
    var paths = RepoPaths.Locate();
    var target = PluginTarget.Parse(options.GetValueOrDefault("--target", PluginTarget.Main.Name));
    var output = Path.GetFullPath(options.GetValueOrDefault("--out", Path.Combine(paths.DistData, target.ModKey.FileName)));
    var registry = Path.GetFullPath(options.GetValueOrDefault("--registry", Path.Combine(paths.Catalog, target.RegistryFile)));
    var items = Path.GetFullPath(options.GetValueOrDefault("--items-registry", Path.Combine(paths.Catalog, PluginTarget.Main.RegistryFile)));
    var thirdParty = options.GetValueOrDefault("--third-party", "").Split(';', StringSplitOptions.RemoveEmptyEntries);
    var modules = options.TryGetValue("--modules", out var list) ? list.Split(',') : target.Modules;

    using var context = new PluginContext(target, paths, RepoPaths.GameData(), registry, items, thirdParty);
    PluginBuilder.Build(context, modules, output);
    foreach (var group in context.Mod.EnumerateMajorRecords().GroupBy(r => r.Registration.Name).OrderBy(g => g.Key))
    {
        Console.WriteLine($"{group.Key,-22}{group.Count()}");
    }

    Console.WriteLine($"{output} : {context.Registry.Used} FormID propres sur {FormKeyRegistry.LastLight - FormKeyRegistry.First + 1}");
    return 0;
}
catch (GeneratorException error)
{
    Console.Error.WriteLine($"ERREUR : {error.Message}");
    return 1;
}

static Dictionary<string, string> Options(string[] args)
{
    string[] known = ["--target", "--modules", "--out", "--registry", "--items-registry", "--third-party"];
    if (args.Length % 2 != 0 || args.Where((a, i) => i % 2 == 0 && !known.Contains(a)).Any())
    {
        throw new GeneratorException($"Options : {string.Join(" | ", known)}, chacune suivie d'une valeur.");
    }

    return args.Chunk(2).ToDictionary(p => p[0], p => p[1]);
}
