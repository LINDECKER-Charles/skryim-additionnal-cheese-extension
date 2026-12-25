using AdditionalCheese.Generator.Plugin;
using Mutagen.Bethesda;
using Mutagen.Bethesda.Plugins;
using Mutagen.Bethesda.Skyrim;
using Noggog;

namespace AdditionalCheese.Generator.Modules.Placement;

/// <summary>Fromages posés dans le monde, un REFR par ligne du fichier de placements de <c>catalog/</c>.</summary>
internal sealed class PlacementModule(string file) : IPluginModule
{
    public void Apply(PluginContext context)
    {
        var placements = PlacementFile.Read(Path.Combine(context.Paths.Catalog, file)).Where(p => context.Catalog.Contains(p.Cheese));
        foreach (var group in placements.GroupBy(p => p.CellKey))
        {
            var cell = Parent(context, group.Key);
            cell.Temporary.AddRange(group.Select(p => Reference(context, p)));
        }

        WorldspaceCleaner.DropFileSpecificData(context.Mod);
    }

    /// <summary>Cellule parente, copiée sans ses enfants de la dernière version que voient les masters de la cible.</summary>
    private static ICell Parent(PluginContext context, FormKey key) =>
        context.LinkCache.TryResolveContext<ICell, ICellGetter>(key, out var cell)
            ? cell.GetOrAddAsOverride(context.Mod)
            : throw new GeneratorException($"Cellule absente des masters : {key}");

    private static PlacedObject Reference(PluginContext context, CheesePlacement placement)
    {
        var reference = new PlacedObject(context.Registry.For($"ref/{placement.Id}"), SkyrimRelease.SkyrimSE)
        {
            Placement = new Mutagen.Bethesda.Skyrim.Placement
            {
                Position = Vector(placement.Position),
                Rotation = Vector(placement.Rotation),
            },
            FactionRank = placement.OwnerRank,
        };
        reference.Base.SetTo(context.Item(placement.Cheese, placement.Variant));
        if (placement.OwnerKey is { } owner)
        {
            reference.Owner.SetTo(owner);
        }

        return reference;
    }

    private static P3Float Vector(float[] values) => new(values[0], values[1], values[2]);
}
