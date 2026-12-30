using AdditionalCheese.Generator.Catalog;
using AdditionalCheese.Placement.Geometry;
using AdditionalCheese.Placement.World;

namespace AdditionalCheese.Placement.Solving;

/// <summary>Règles de goût : quel fromage dans quel lieu, sous quelle forme et en quelle quantité.</summary>
internal sealed class Taste(IReadOnlyDictionary<string, Hold> holds)
{
    private const string Caravan = "caravane";
    private const float BulkyRadius = 16;
    private const float BulkyHeight = 21;

    /// <summary>Plafond de fromages par cellule, avant de tenir compte du nombre de surfaces.</summary>
    public static int CellCap(PlaceKind kind) => kind switch
    {
        PlaceKind.Marche or PlaceKind.Palais => 8,
        PlaceKind.Auberge => 7,
        PlaceKind.Guilde or PlaceKind.Port => 6,
        PlaceKind.MaisonNoble or PlaceKind.Boutique or PlaceKind.Ferme => 5,
        PlaceKind.Fort => 6,
        PlaceKind.Orques or PlaceKind.Moulin or PlaceKind.Repaire or PlaceKind.Mine or PlaceKind.Parjures => 4,
        PlaceKind.Maison or PlaceKind.Temple or PlaceKind.Caserne or PlaceKind.Ruine or PlaceKind.Camp => 3,
        PlaceKind.Crypte => 2,
        _ => 0,
    };

    /// <summary>Chance qu'un lieu soit servi à chaque tour : les vivres d'abord là où l'on vit, quelques trouvailles ailleurs.</summary>
    public static double Turn(PlaceKind kind) => kind switch
    {
        PlaceKind.Repaire or PlaceKind.Ruine or PlaceKind.Camp => 0.16,
        PlaceKind.Fort or PlaceKind.Caserne or PlaceKind.Mine => 0.4,
        PlaceKind.Maison or PlaceKind.Parjures => 0.6,
        _ => 1,
    };

    public static int SurfaceCap(SurfaceKind kind) => kind switch
    {
        SurfaceKind.Etal => 4,
        SurfaceKind.Table or SurfaceKind.Etagere => 3,
        _ => 1,
    };

    /// <summary>Nombre d'exemplaires visé dans le monde, selon la rareté.</summary>
    public static int Goal(Rarity rarity) => rarity switch
    {
        Rarity.Commun => 13,
        Rarity.PeuCommun => 9,
        _ => 6,
    };

    /// <summary>Envie de trouver ce fromage dans ce lieu : terroir d'abord, puis rareté.</summary>
    public double Appeal(Cheese cheese, Site site) => Origin(cheese, site) * Standing(cheese.Rarity, site.Kind);

    /// <summary>Un très gros fromage se garde en réserve ou se vend ; il n'encombre pas une table.</summary>
    public static bool Suits(CheeseShape shape, SurfaceKind surface) =>
        surface != SurfaceKind.Table || (shape.Radius < BulkyRadius && shape.Height < BulkyHeight);

    /// <summary>Poids des formes : parts et entamés à table, entiers en réserve et au marché.</summary>
    public static double Weight(CheeseVariant variant, SurfaceKind surface) => (surface, variant) switch
    {
        (SurfaceKind.Table, CheeseVariant.Whole) => 0.25,
        (SurfaceKind.Table, CheeseVariant.Cut) => 0.45,
        (SurfaceKind.Table, _) => 0.3,
        (SurfaceKind.Tonneau or SurfaceKind.Sol, CheeseVariant.Whole) => 0.9,
        (SurfaceKind.Tonneau or SurfaceKind.Sol, CheeseVariant.Cut) => 0.1,
        (SurfaceKind.Tonneau or SurfaceKind.Sol, _) => 0,
        (_, CheeseVariant.Whole) => 0.72,
        (_, CheeseVariant.Cut) => 0.2,
        _ => 0.08,
    };

    private double Origin(Cheese cheese, Site site)
    {
        if (cheese.Hold.Id == Caravan)
        {
            return site switch
            {
                { Import: true, Hold: "haafingar" } => 0.3,
                { Import: true } => 0.15,
                { Kind: PlaceKind.Port } => 0.3,
                _ => 0,
            };
        }

        return cheese.Hold.Id == site.Hold ? 1
            : cheese.Hold.Neighbours.Contains(site.Hold) ? 0.1
            : holds[site.Hold].Climate == cheese.Hold.Climate ? 0.04
            : site.Import ? 0.02
            : 0;
    }

    private static double Standing(Rarity rarity, PlaceKind kind) => (rarity, kind) switch
    {
        (Rarity.Rare, PlaceKind.Palais) => 3,
        (Rarity.Rare, PlaceKind.MaisonNoble) => 2.5,
        (Rarity.Rare, PlaceKind.Temple or PlaceKind.Guilde) => 0.9,
        (Rarity.Rare, PlaceKind.Auberge or PlaceKind.Boutique or PlaceKind.Marche or PlaceKind.Port) => 0.45,
        (Rarity.Rare, PlaceKind.Repaire or PlaceKind.Parjures) => 0.2,
        (Rarity.Rare, _) => 0.04,
        (Rarity.PeuCommun, PlaceKind.Palais or PlaceKind.MaisonNoble) => 1.3,
        (Rarity.PeuCommun, PlaceKind.Maison or PlaceKind.Ferme or PlaceKind.Mine or PlaceKind.Camp or PlaceKind.Repaire or PlaceKind.Caserne) => 0.5,
        (Rarity.PeuCommun, _) => 0.8,
        (_, PlaceKind.Palais or PlaceKind.MaisonNoble) => 0.5,
        _ => 1,
    };
}
