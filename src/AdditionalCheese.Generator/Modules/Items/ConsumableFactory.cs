using AdditionalCheese.Generator.Catalog;
using AdditionalCheese.Generator.Plugin;
using Mutagen.Bethesda;
using Mutagen.Bethesda.Plugins;
using Mutagen.Bethesda.Skyrim;
using Noggog;

namespace AdditionalCheese.Generator.Modules.Items;

/// <summary>Crée le consommable d'une variante, sur le modèle des fromages vanilla (FoodCheeseWheel01A).</summary>
internal sealed class ConsumableFactory
{
    /// <summary>Porté par tous les fromages du mod ; tools/icone s'en sert pour leur donner leur icône d'inventaire.</summary>
    public const string CheeseKeyword = "ACE_FoodTypeCheese";

    private static readonly FormKey EatSound = FormKey.Factory("0CAF94:Skyrim.esm");
    private static readonly FormKey VendorItemFood = FormKey.Factory("08CDEA:Skyrim.esm");

    private readonly PluginContext _context;
    private readonly FoodCatalog _catalog;
    private readonly EffectFactory _effects;
    private readonly Keyword _cheese;

    public ConsumableFactory(PluginContext context, FoodCatalog catalog, EffectFactory effects)
    {
        (_context, _catalog, _effects) = (context, catalog, effects);
        _cheese = new Keyword(context.Registry.For(CheeseKeyword), SkyrimRelease.SkyrimSE) { EditorID = CheeseKeyword };
        context.Mod.Keywords.Add(_cheese);
    }

    public void Create(Cheese cheese, CheeseVariant variant)
    {
        var serving = _catalog.Serving(cheese, variant);
        var item = new Ingestible(_context.Item(cheese.Id, variant), SkyrimRelease.SkyrimSE)
        {
            EditorID = cheese.EditorId(variant),
            Name = serving.Name,
            Model = new Model { File = cheese.ModelPath(variant) },
            ObjectBounds = Bounds(cheese, variant),
            Weight = serving.Weight,
            Value = serving.Value,
            Flags = Ingestible.Flag.NoAutoCalc | Ingestible.Flag.FoodItem,
            Keywords = [VendorItemFood.ToLink<IKeywordGetter>(), _cheese.ToLink<IKeywordGetter>()],
        };
        item.ConsumeSound.SetTo(EatSound);

        item.Effects.Add(Effect(FormKey.Factory(_catalog.RestoreHealth), serving.Health));
        item.Effects.AddRange(serving.Doses.Select(dose => Effect(
            _effects.For(dose.Effect),
            _catalog.Effects[dose.Effect].Fraction ? dose.Magnitude / 100f : dose.Magnitude,
            dose.Duration)));

        // Effets de satiété fournis par Update.esm : inertes sans le mode Survie, complétés par lui quand il est chargé.
        item.Effects.Add(Effect(FormKey.Factory(_catalog.Hunger[serving.Hunger])));
        _context.Mod.Ingestibles.Add(item);
    }

    private static Effect Effect(FormKey effect, float magnitude = 0, int duration = 0) => new()
    {
        BaseEffect = effect.ToNullableLink<IMagicEffectGetter>(),
        Data = new EffectData { Magnitude = magnitude, Duration = duration },
    };

    /// <summary>
    /// Les modèles sont posés sur z = 0 et centrés. L'entamé garde l'origine de l'entier ; la part est recentrée et tient
    /// dans la moitié de l'emprise.
    /// </summary>
    private static ObjectBounds Bounds(Cheese cheese, CheeseVariant variant)
    {
        var share = variant == CheeseVariant.Piece ? 4 : 2;
        var (x, y, z) = (Extent(cheese.Units[0] / share), Extent(cheese.Units[1] / share), Extent(cheese.Units[2]));
        return new ObjectBounds { First = new P3Int16((short)-x, (short)-y, 0), Second = new P3Int16(x, y, z) };
    }

    private static short Extent(double units) => (short)Math.Ceiling(units);
}
