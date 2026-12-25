using AdditionalCheese.Generator.Catalog;

namespace AdditionalCheese.Generator.Modules.Merchants;

/// <summary>
/// Poids de vente d'un fromage selon son origine et sa rareté. Ordre voulu : châtellerie d'origine, puis voisines, puis même climat.
/// </summary>
internal static class TerroirRules
{
    /// <summary>Terroir des pays chauds : jamais produit sur place, donc sans région autour de lui.</summary>
    public const string Caravan = "caravane";

    private const int Neighbour = 2;
    private const int SameClimate = 1;

    public static bool IsFine(Cheese cheese) => cheese.Rarity != Rarity.Commun;

    /// <summary>Poids dans une liste qui sépare déjà les fromages courants des fins.</summary>
    public static int WithinTier(Cheese cheese) => cheese.Rarity == Rarity.PeuCommun ? 2 : 1;

    /// <summary>Poids dans une liste qui mélange toutes les raretés.</summary>
    public static int AcrossTiers(Cheese cheese) => cheese.Rarity switch
    {
        Rarity.Commun => 3,
        Rarity.PeuCommun => 2,
        _ => 1,
    };

    /// <summary>Proximité d'un fromage venu d'ailleurs ; nulle s'il est du lieu même ou trop lointain.</summary>
    public static int FromAround(Cheese cheese, Hold market) => cheese.Hold == market
        ? 0
        : (market.Neighbours.Contains(cheese.Hold.Id) ? Neighbour : 0) + (market.Climate == cheese.Hold.Climate ? SameClimate : 0);

    /// <summary>Poids chez un herboriste : le terroir domine, la région complète.</summary>
    public static int ForHerbalist(Cheese cheese, Hold market) =>
        cheese.Hold == market ? 2 * (Neighbour + SameClimate) : FromAround(cheese, market);
}
