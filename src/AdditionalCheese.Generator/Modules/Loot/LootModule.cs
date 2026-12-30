using AdditionalCheese.Generator.Modules.Merchants;
using AdditionalCheese.Generator.Plugin;
using Mutagen.Bethesda.Plugins;
using Mutagen.Bethesda.Skyrim;

namespace AdditionalCheese.Generator.Modules.Loot;

/// <summary>
/// Fromages parmi les vivres des tonneaux, des sacs et des corps, depuis catalog/butin.json. Aucune liste du jeu n'est réécrite :
/// le script y ajoute, une fois par partie, un lot fait d'un tirage de la liste elle-même et d'un fromage. Rien n'y perd sa chance.
/// </summary>
internal sealed class LootModule : IPluginModule
{
    public const string QuestId = "ACE_LootQuest";
    public const string ControllerScript = "ACE_LootController";

    public void Apply(PluginContext context)
    {
        var catalog = LootCatalog.Load(context.Paths);
        var records = new RecordFactory(context);
        var assortments = catalog.Assortments.ToDictionary(a => a.Key, a => records.LeveledItem(
            $"ACE_Loot_{a.Key}",
            LeveledItem.Flag.CalculateFromAllLevelsLessThanOrEqualPlayer | LeveledItem.Flag.CalculateForEachItemInCount,
            a.Value.SelectMany(t => Enumerable.Repeat(context.Registry.For(StockLists.FarAway(t.Key)), t.Value))).FormKey);

        // Vide dans le plugin : le script y recopie la liste telle que les autres mods l'ont laissée.
        var usual = catalog.Targets.Select(t => records.LeveledItem($"ACE_Loot_{t.Name}_Usual", LeveledItem.Flag.CalculateFromAllLevelsLessThanOrEqualPlayer, []).FormKey).ToList();
        var batches = catalog.Targets.Zip(usual, (t, u) => records.LeveledItem($"ACE_Loot_{t.Name}", LeveledItem.Flag.UseAll, [u, assortments[t.Assortment]]).FormKey).ToList();

        ScriptedQuest.Create(context, QuestId, ControllerScript, "ACE_LootAlias",
        [
            Lists("Targets", catalog.Targets.Select(t => t.List)),
            Lists("Usual", usual),
            Lists("Batches", batches),
            new ScriptIntListProperty { Name = "Shares", Flags = ScriptProperty.Flag.Edited, Data = [.. catalog.Targets.Select(t => t.Share)] },
            ScriptedQuest.Reference("Added", records.Global("ACE_LootAdded", 0).FormKey),
        ]);
    }

    private static ScriptObjectListProperty Lists(string name, IEnumerable<FormKey> lists) =>
        new() { Name = name, Flags = ScriptProperty.Flag.Edited, Objects = [.. lists.Select(l => ScriptedQuest.Reference("", l))] };
}
