using Mutagen.Bethesda;
using Mutagen.Bethesda.Skyrim;
using Mutagen.Bethesda.Strings;

namespace AdditionalCheese.Generator.Plugin;

/// <summary>
/// Rend aux cellules et aux mondes recopiés leur nom dans chaque langue. Un plugin tiers n'en porte souvent qu'une : les autres
/// viennent alors du jeu, sinon les portes, la carte et les sauvegardes passeraient à l'anglais.
/// </summary>
internal static class ParentNames
{
    public static void Translate(PluginContext context)
    {
        var official = context.Masters.Take(PluginContext.OfficialMasters.Length).ToImmutableLinkCache();
        foreach (var cell in context.Mod.EnumerateMajorRecords<ICell>())
        {
            Complete(cell.Name, official.TryResolve<ICellGetter>(cell.FormKey, out var source) ? source.Name : null);
        }

        foreach (var world in context.Mod.Worldspaces)
        {
            Complete(world.Name, official.TryResolve<IWorldspaceGetter>(world.FormKey, out var source) ? source.Name : null);
        }
    }

    private static void Complete(TranslatedString? name, ITranslatedStringGetter? source)
    {
        foreach (var language in StringTables.Languages.Where(l => name?.TryLookup(l, out _) == false))
        {
            if (source?.TryLookup(language, out var text) == true)
            {
                name!.Set(language, text);
            }
        }
    }
}
