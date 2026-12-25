using Mutagen.Bethesda.Skyrim;

namespace AdditionalCheese.Generator.Modules.Placement;

/// <summary>
/// OFST et RNAM décrivent les cases et les grandes références du fichier qui les porte. Recopiés, ils seraient faux ici ;
/// le Creation Kit et les autres mods les laissent de côté.
/// </summary>
internal static class WorldspaceCleaner
{
    public static void DropFileSpecificData(ISkyrimMod mod)
    {
        foreach (var world in mod.Worldspaces)
        {
            world.OffsetData = null;
            world.LargeReferences.Clear();
        }
    }
}
