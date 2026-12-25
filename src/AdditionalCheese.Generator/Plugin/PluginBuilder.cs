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
        ["placement"] = () => new PlacementModule(),
    };

    public static IEnumerable<string> ModuleNames => Modules.Keys;

    public static void Build(PluginContext context, IEnumerable<string> modules, string output)
    {
        foreach (var name in modules)
        {
            (Modules.GetValueOrDefault(name) ?? throw new GeneratorException($"Module inconnu : {name}"))().Apply(context);
        }

        // ESM : chargé tôt, donc les mods d'intérieur gardent la main sur les cellules partagées. ESL : aucun emplacement consommé.
        context.Mod.IsMaster = true;
        context.Mod.IsSmallMaster = true;
        context.Mod.ModHeader.Author = "LINDECKER Charles";
        Directory.CreateDirectory(Path.GetDirectoryName(output)!);
        context.Mod.WriteToBinary(output, new BinaryWriteParameters
        {
            MastersListOrdering = new MastersListOrderingByLoadOrder(PluginContext.OfficialMasters),
        });

        using var written = SkyrimMod.CreateFromBinaryOverlay(output, SkyrimRelease.SkyrimSE);
        var foreign = written.ModHeader.MasterReferences.Select(m => m.Master).Except(PluginContext.OfficialMasters).ToList();
        if (foreign.Count > 0)
        {
            throw new GeneratorException($"Masters interdits : {string.Join(", ", foreign)}");
        }

        context.Registry.Save();
    }
}
