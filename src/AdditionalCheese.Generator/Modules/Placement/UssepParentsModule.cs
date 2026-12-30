using AdditionalCheese.Generator.Modules.Piles;
using AdditionalCheese.Generator.Plugin;
using Mutagen.Bethesda;
using Mutagen.Bethesda.Plugins.Cache;
using Mutagen.Bethesda.Skyrim;

namespace AdditionalCheese.Generator.Modules.Placement;

/// <summary>
/// Rend aux cellules et aux mondes où sont posés les fromages les champs que corrige USSEP : le plugin principal, chargé après
/// lui, les ramènerait à la version du jeu d'origine.
/// </summary>
internal sealed class UssepParentsModule : IPluginModule
{
    public void Apply(PluginContext context)
    {
        var official = context.Masters.Take(PluginContext.OfficialMasters.Length).ToImmutableLinkCache();
        var cells = PlacementFile.Read(Path.Combine(context.Paths.Catalog, "placements.json")).Select(p => p.CellKey)
            .Union(PileCatalog.Load(context.Paths).Select(p => p.Cell));
        var worlds = new Dictionary<Mutagen.Bethesda.Plugins.FormKey, IWorldspaceGetter>();
        foreach (var key in cells)
        {
            if (!context.LinkCache.TryResolveContext<ICell, ICellGetter>(key, out var corrected))
            {
                throw new GeneratorException($"Cellule absente des masters : {key}");
            }

            if (corrected.TryGetParent<IWorldspaceGetter>(out var world))
            {
                worlds[world.FormKey] = world;
            }

            if (!ParentComparer.Same(official.Resolve<ICellGetter>(key), corrected.Record))
            {
                corrected.GetOrAddAsOverride(context.Mod);
            }
        }

        foreach (var key in worlds.Keys)
        {
            var corrected = context.LinkCache.ResolveContext<IWorldspace, IWorldspaceGetter>(key);
            if (!ParentComparer.Same(official.Resolve<IWorldspaceGetter>(key), corrected.Record))
            {
                corrected.GetOrAddAsOverride(context.Mod);
            }
        }

        WorldspaceCleaner.DropFileSpecificData(context.Mod);
    }
}
