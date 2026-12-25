using AdditionalCheese.Generator.Modules.Merchants;
using AdditionalCheese.Generator.Plugin;
using Mutagen.Bethesda;
using Mutagen.Bethesda.Plugins;
using Mutagen.Bethesda.Skyrim;

namespace AdditionalCheese.Generator.Modules.Items;

/// <summary>
/// Vision nocturne des fromages. L'effet du jeu (06B10C) s'éteint quand on le relance, et le partage de son image le ferait
/// s'éteindre avec un pouvoir : le mod a donc son script et sa copie de l'image. L'effet ne porte pas le mot-clé
/// <c>MagicNightEye</c>, que les pouvoirs du jeu dissipent en se lançant.
/// </summary>
internal static class NightVision
{
    private const string Image = "ACE_NightVisionImod";

    public static void Attach(PluginContext context, MagicEffect effect, VisionSheet sheet)
    {
        var records = new RecordFactory(context);
        effect.Archetype = new MagicEffectArchetype(MagicEffectArchetype.TypeEnum.Script);
        effect.Flags |= MagicEffect.Flag.NoMagnitude;
        effect.VirtualMachineAdapter = new VirtualMachineAdapter
        {
            Scripts =
            {
                new ScriptEntry
                {
                    Name = sheet.Script,
                    Flags = ScriptEntry.Flag.Local,
                    Properties =
                    {
                        ScriptedQuest.Reference("View", CopyImage(context, FormKey.Factory(sheet.Image))),
                        ScriptedQuest.Reference("Owner", records.Global("ACE_NightVisionOwner", 0).FormKey),
                        ScriptedQuest.Reference("Shown", records.Global("ACE_NightVisionShown", 0).FormKey),
                        ScriptedQuest.Reference("GameState", FormKey.Factory(sheet.State)),
                    },
                },
            },
        };
    }

    private static FormKey CopyImage(PluginContext context, FormKey source)
    {
        var copy = context.LinkCache.Resolve<IImageSpaceAdapterGetter>(source).Duplicate(context.Registry.For(Image));
        copy.EditorID = Image;
        context.Mod.ImageSpaceAdapters.Add(copy);
        return copy.FormKey;
    }
}
