using AdditionalCheese.Generator.Modules;
using AdditionalCheese.Generator.Modules.Items;
using AdditionalCheese.Generator.Modules.Loot;
using AdditionalCheese.Generator.Modules.Merchants;
using AdditionalCheese.Generator.Modules.Piles;
using AdditionalCheese.Generator.Modules.Placement;
using Mutagen.Bethesda;
using Mutagen.Bethesda.Plugins.Binary.Parameters;
using Mutagen.Bethesda.Skyrim;

namespace AdditionalCheese.Generator.Plugin;

internal static class PluginBuilder
{
    /// <summary>
    /// Version d'en-tête que lisent toutes les éditions SE et AE. La 1.71 n'apporte que des FormID sous 0x800, inutiles ici, et
    /// demande le jeu 1.6.1130 ou un correctif.
    /// </summary>
    private const float HeaderVersion = 1.70f;

    private static readonly Dictionary<string, Func<IPluginModule>> Modules = new()
    {
        ["items"] = () => new ItemsModule(),
        ["merchants"] = () => new MerchantsModule(),
        ["loot"] = () => new LootModule(),
        ["piles"] = () => new PileModule(),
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

        CheckLightRange(context.Mod);
        ParentNames.Translate(context);

        // ESM : chargé tôt, donc les mods d'intérieur gardent la main sur les cellules partagées. ESL : aucun emplacement consommé.
        context.Mod.IsMaster = context.Target.IsMaster;
        context.Mod.IsSmallMaster = true;
        context.Mod.ModHeader.Author = "HexAnti";
        context.Mod.ModHeader.Stats.Version = HeaderVersion;
        context.Mod.UsingLocalization = true;
        Directory.CreateDirectory(Path.GetDirectoryName(output)!);
        StringTables.Write(output, context.Target.ModKey, strings => context.Mod.WriteToBinary(output, new BinaryWriteParameters
        {
            StringsWriter = strings,
            // Un seul fil : l'ordre d'écriture numérote les clés de langue, qui doivent rester les mêmes d'une génération à l'autre.
            Parallel = new ParallelWriteParameters { MaxDegreeOfParallelism = 1 },
            MastersContentCustomOverride = used => [.. used.Union(context.Target.LoadsAfter)],
            MastersListOrdering = new MastersListOrderingByLoadOrder(context.Target.AllowedMasters),
        }));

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

    /// <summary>Un FormID propre hors de la plage légère en désigne un autre une fois le plugin chargé, ou aucun.</summary>
    internal static void CheckLightRange(ISkyrimModGetter mod)
    {
        var strays = mod.EnumerateMajorRecords()
            .Where(r => r.FormKey.ModKey == mod.ModKey && r.FormKey.ID is < FormKeyRegistry.First or > FormKeyRegistry.LastLight)
            .Select(r => $"{r.FormKey} {r.EditorID}")
            .ToList();
        if (strays.Count > 0)
        {
            throw new GeneratorException($"FormID hors de 0x{FormKeyRegistry.First:X}-0x{FormKeyRegistry.LastLight:X} : {string.Join(", ", strays)}");
        }
    }
}
