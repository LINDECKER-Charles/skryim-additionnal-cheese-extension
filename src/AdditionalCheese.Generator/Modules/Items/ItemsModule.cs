using AdditionalCheese.Generator.Plugin;

namespace AdditionalCheese.Generator.Modules.Items;

/// <summary>Consommables et effets magiques, depuis catalog/effets.json.</summary>
internal sealed class ItemsModule : IPluginModule
{
    public void Apply(PluginContext context)
    {
        var catalog = FoodCatalog.Load(context.Paths);
        var consumables = new ConsumableFactory(context, catalog, new EffectFactory(context, catalog));
        foreach (var cheese in context.Catalog.Cheeses)
        {
            foreach (var variant in cheese.Variants)
            {
                consumables.Create(cheese, variant);
            }
        }
    }
}
