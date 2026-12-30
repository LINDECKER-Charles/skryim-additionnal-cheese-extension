using Mutagen.Bethesda;
using Mutagen.Bethesda.Plugins;
using Mutagen.Bethesda.Skyrim;

namespace AdditionalCheese.Generator.Plugin;

/// <summary>Enregistrements simples, dont l'EditorID sert de clé de registre.</summary>
internal sealed class RecordFactory(PluginContext context)
{
    public FormList FormList(string editorId, IEnumerable<FormKey> items)
    {
        var list = new FormList(context.Registry.For(editorId), SkyrimRelease.SkyrimSE) { EditorID = editorId };
        list.Items.AddRange(items.Select(i => i.ToLink<ISkyrimMajorRecordGetter>()));
        context.Mod.FormLists.Add(list);
        return list;
    }

    /// <param name="entries">Tirées à égalité ; une entrée répétée pèse d'autant plus.</param>
    public LeveledItem LeveledItem(string editorId, LeveledItem.Flag flags, IEnumerable<FormKey> entries)
    {
        var list = new LeveledItem(context.Registry.For(editorId), SkyrimRelease.SkyrimSE) { EditorID = editorId, Flags = flags, Entries = [.. entries.Select(Entry)] };
        context.Mod.LeveledItems.Add(list);
        return list;
    }

    public GlobalShort Global(string editorId, int value)
    {
        var global = new GlobalShort(context.Registry.For(editorId), SkyrimRelease.SkyrimSE) { EditorID = editorId, Data = (short)value };
        context.Mod.Globals.Add(global);
        return global;
    }

    /// <summary>Objet jamais visible en jeu : il ne sert qu'à porter une donnée.</summary>
    public MiscItem Token(string editorId, string name, uint value = 0)
    {
        var token = new MiscItem(context.Registry.For(editorId), SkyrimRelease.SkyrimSE)
        {
            EditorID = editorId,
            Name = name,
            Value = value,
            MajorFlags = MiscItem.MajorFlag.NonPlayable,
        };
        context.Mod.MiscItems.Add(token);
        return token;
    }

    private static LeveledItemEntry Entry(FormKey item)
    {
        var data = new LeveledItemEntryData { Level = 1, Count = 1 };
        data.Reference.SetTo(item);
        return new LeveledItemEntry { Data = data };
    }
}
