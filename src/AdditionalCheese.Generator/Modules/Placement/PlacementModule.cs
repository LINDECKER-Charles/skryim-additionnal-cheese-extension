using AdditionalCheese.Generator.Plugin;
using Mutagen.Bethesda.Plugins;
using Mutagen.Bethesda.Skyrim;

namespace AdditionalCheese.Generator.Modules.Placement;

/// <summary>Fromages posés dans le monde, un REFR par ligne du fichier de placements de <c>catalog/</c>.</summary>
internal sealed class PlacementModule(string file) : IPluginModule
{
    public void Apply(PluginContext context)
    {
        var placements = PlacementFile.Read(Path.Combine(context.Paths.Catalog, file)).Where(p => context.Catalog.Contains(p.Cheese));
        foreach (var group in placements.GroupBy(p => p.CellKey))
        {
            ParentCells.Of(context, group.Key).Temporary.AddRange(group.Select(p => Reference(context, p)));
        }

        WorldspaceCleaner.DropFileSpecificData(context.Mod);
    }

    private static PlacedObject Reference(PluginContext context, CheesePlacement placement)
    {
        var reference = ParentCells.Reference(context, placement.Id, placement.Position, placement.Rotation);
        reference.FactionRank = placement.OwnerRank;
        reference.Base.SetTo(context.Item(placement.Cheese, placement.Variant));
        if (placement.OwnerKey is { } owner)
        {
            reference.Owner.SetTo(owner);
        }

        return reference;
    }
}
