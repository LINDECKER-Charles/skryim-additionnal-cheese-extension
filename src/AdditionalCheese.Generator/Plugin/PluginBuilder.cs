using AdditionalCheese.Generator.Modules;
using AdditionalCheese.Generator.Modules.Items;
using AdditionalCheese.Generator.Modules.Merchants;
using AdditionalCheese.Generator.Modules.Placement;
using Mutagen.Bethesda.Plugins.Binary.Parameters;
using Mutagen.Bethesda.Skyrim;

namespace AdditionalCheese.Generator.Plugin;

internal static class PluginBuilder
{
    private static readonly Dictionary<string, Func<IPluginModule>> Modules = new()
    {
        ["items"] = () => new ItemsModule(),
        ["merchants"] = () => new MerchantsModule(),
        ["placement"] = () => new PlacementModule("placements.json"),
        ["placement-jk"] = () => new PlacementModule("placements-jk.json"),
        ["ussep-parents"] = () => new UssepParentsModule(),
    };

    public static void Build(PluginContext context, IEnumerable<string> modules, string output)
    {
        foreach (var name in modules)
        {
            (Modules.GetValueOrDefault(name) ?? throw new GeneratorException($"Module inconnu : {name}"))().Apply(context);
        }

        // ESM : chargé tôt, donc les mods d'intérieur gardent la main sur les cellules partagées. ESL : aucun emplacement consommé.
        context.Mod.IsMaster = context.Target.IsMaster;
        context.Mod.IsSmallMaster = true;
        context.Mod.ModHeader.Author = "HexAnti";
        Directory.CreateDirectory(Path.GetDirectoryName(output)!);
        context.Mod.WriteToBinary(output, new BinaryWriteParameters
        {
            MastersContentCustomOverride = used => [.. used.Union(context.Target.LoadsAfter)],
            MastersListOrdering = new MastersListOrderingByLoadOrder(context.Target.AllowedMasters),
        });

        using var written = SkyrimMod.CreateFromBinaryOverlay(output, SkyrimRelease.SkyrimSE);
        var foreign = written.ModHeader.MasterReferences.Select(m => m.Master).Except(context.Target.AllowedMasters).ToList();
        if (foreign.Count > 0)
        {
            throw new GeneratorException($"Masters interdits : {string.Join(", ", foreign)}");
        }

        if (context.Registry.Used > 0)
        {
            context.Registry.Save();
        }
    }
}
