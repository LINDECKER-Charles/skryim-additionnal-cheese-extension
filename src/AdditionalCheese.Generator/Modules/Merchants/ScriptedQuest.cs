using AdditionalCheese.Generator.Plugin;
using Mutagen.Bethesda;
using Mutagen.Bethesda.Plugins;
using Mutagen.Bethesda.Skyrim;

namespace AdditionalCheese.Generator.Modules.Merchants;

/// <summary>Quête de service lancée avec la partie : un script, et un alias du joueur qui l'avertit des chargements.</summary>
internal static class ScriptedQuest
{
    private const Quest.Flag Service = Quest.Flag.StartGameEnabled | Quest.Flag.RunOnce | (Quest.Flag)0x10;
    private const short NoAlias = -1;

    private static readonly FormKey PlayerReference = FormKey.Factory("000014:Skyrim.esm");

    public static Quest Create(PluginContext context, string editorId, string script, string aliasScript, IEnumerable<ScriptProperty> properties)
    {
        var quest = new Quest(context.Registry.For(editorId), SkyrimRelease.SkyrimSE)
        {
            EditorID = editorId,
            Name = "Additional Cheese",
            Flags = Service,
            NextAliasID = 1,
            Aliases = { new QuestAlias { ID = 0, Name = "Player", Type = QuestAlias.TypeEnum.Reference, Flags = 0, ForcedReference = PlayerReference.ToNullableLink<IPlacedGetter>(), VoiceTypes = FormKey.Null.ToNullableLink<IAliasVoiceTypeGetter>() } },
            VirtualMachineAdapter = new QuestAdapter
            {
                Scripts = { Script(script, properties) },
                Aliases = { new QuestFragmentAlias { Property = Reference("", context.Registry.For(editorId), alias: 0), Scripts = { Script(aliasScript, []) } } },
            },
        };
        context.Mod.Quests.Add(quest);
        return quest;
    }

    public static ScriptObjectProperty Reference(string name, FormKey target, short alias = NoAlias) =>
        new() { Name = name, Flags = ScriptProperty.Flag.Edited, Object = target.ToLink<ISkyrimMajorRecordGetter>(), Alias = alias };

    private static ScriptEntry Script(string name, IEnumerable<ScriptProperty> properties)
    {
        var entry = new ScriptEntry { Name = name, Flags = ScriptEntry.Flag.Local };
        entry.Properties.AddRange(properties);
        return entry;
    }
}
