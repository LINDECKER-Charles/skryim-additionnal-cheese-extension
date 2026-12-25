using AdditionalCheese.Generator.Plugin;
using Mutagen.Bethesda;
using Mutagen.Bethesda.Plugins.Records;
using Mutagen.Bethesda.Skyrim;

namespace AdditionalCheese.Generator.Modules.Merchants;

/// <summary>Listes régionales, réglages et quête de réassort, depuis catalog/marchands.json.</summary>
internal sealed class MerchantsModule : IPluginModule
{
    public const string ControllerScript = "ACE_MerchantController";
    public const string MenuScript = "ACE_ConfigMenu";

    public void Apply(PluginContext context)
    {
        var catalog = MerchantCatalog.Load(context.Paths, context.Catalog);
        var records = new RecordFactory(context);
        var stock = new StockLists(context, catalog).Create();
        var merchants = new MerchantLists(context, catalog).Create();

        var controller = ScriptedQuest.Create(context, "ACE_MerchantQuest", ControllerScript, "ACE_PlayerAlias", new Dictionary<string, IMajorRecordGetter>
        {
            ["StockLocal"] = stock.Local,
            ["StockNear"] = stock.Near,
            ["StockFar"] = stock.Far,
            ["StockHerbs"] = stock.Herbs,
            ["Terroirs"] = Terroirs(context, records),
            ["MerchantsByHold"] = merchants.ByHold,
            ["MerchantsByType"] = merchants.ByType,
            ["PortMerchants"] = merchants.ByPlace["port"],
            ["CapitalMerchants"] = merchants.ByPlace["capitale"],
            ["ForeignMerchants"] = merchants.Foreign,
            ["HoldLocations"] = records.FormList("ACE_HoldLocations", HoldLocations.InOrder(context.Catalog)),
            ["AllCheeses"] = records.FormList("ACE_AllCheeses", context.Catalog.Cheeses.SelectMany(c => c.Variants.Select(v => context.Item(c.Id, v)))),
            ["Nothing"] = records.FormList("ACE_Nothing", []),
            ["Stamp"] = records.Token("ACE_StockStamp", "Additional Cheese"),
            ["Quantity"] = records.Global("ACE_Quantity", catalog.Defaults.Quantity),
            ["Imported"] = records.Global("ACE_Import", catalog.Defaults.Import),
            ["Fine"] = records.Global("ACE_Fine", catalog.Defaults.Fine),
            ["ClosedTypes"] = records.Global("ACE_ClosedTypes", 0),
            ["Revision"] = records.Global("ACE_Revision", 1),
        }.Select(p => ScriptedQuest.Reference(p.Key, p.Value.FormKey)));

        ScriptedQuest.Create(context, "ACE_ConfigQuest", MenuScript, "SKI_PlayerLoadGameAlias",
        [
            new ScriptStringProperty { Name = "ModName", Flags = ScriptProperty.Flag.Edited, Data = "Additional Cheese" },
            ScriptedQuest.Reference("Merchants", controller.FormKey),
        ]);
    }

    /// <summary>Fromages entiers de chaque terroir : le rayon complet de la « cave d'affineur » et les spécialités du menu.</summary>
    private static FormList Terroirs(PluginContext context, RecordFactory records) => records.FormList("ACE_Terroirs", context.Catalog.Holds.Values.Select(h =>
        records.FormList($"ACE_Terroir_{h.Id}", context.Catalog.Cheeses.Where(c => c.Hold == h).Select(c => context.Item(c.Id, Catalog.CheeseVariant.Whole))).FormKey));
}
