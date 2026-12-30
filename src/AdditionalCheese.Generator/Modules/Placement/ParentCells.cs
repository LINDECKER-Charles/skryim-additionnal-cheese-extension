using AdditionalCheese.Generator.Plugin;
using Mutagen.Bethesda;
using Mutagen.Bethesda.Plugins;
using Mutagen.Bethesda.Skyrim;
using Noggog;

namespace AdditionalCheese.Generator.Modules.Placement;

/// <summary>Cellules du jeu qui reçoivent nos objets, et la référence qu'on y pose.</summary>
internal static class ParentCells
{
    /// <summary>Cellule parente, copiée sans ses enfants de la dernière version que voient les masters de la cible.</summary>
    public static ICell Of(PluginContext context, FormKey key) =>
        context.LinkCache.TryResolveContext<ICell, ICellGetter>(key, out var cell)
            ? cell.GetOrAddAsOverride(context.Mod)
            : throw new GeneratorException($"Cellule absente des masters : {key}");

    /// <param name="id">Clé stable du registre de FormID.</param>
    public static PlacedObject Reference(PluginContext context, string id, float[] position, float[] rotation) =>
        new(context.Registry.For($"ref/{id}"), SkyrimRelease.SkyrimSE)
        {
            Placement = new Mutagen.Bethesda.Skyrim.Placement { Position = Vector(position), Rotation = Vector(rotation) },
        };

    private static P3Float Vector(float[] values) => new(values[0], values[1], values[2]);
}
