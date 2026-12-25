namespace AdditionalCheese.Generator.Catalog;

/// <summary>Un fromage : fiche, terroir et mesures en jeu tirées du modèle construit.</summary>
internal sealed record Cheese(
    string Id,
    string Name,
    string RealName,
    Hold Hold,
    Rarity Rarity,
    IReadOnlyList<double> Units,
    IReadOnlyDictionary<CheeseVariant, double> Mass)
{
    public IEnumerable<CheeseVariant> Variants => Mass.Keys.Order();

    public static string Suffix(CheeseVariant variant) => variant switch
    {
        CheeseVariant.Whole => "",
        CheeseVariant.Cut => "_cut",
        CheeseVariant.Piece => "_piece",
        _ => throw new ArgumentOutOfRangeException(nameof(variant)),
    };

    /// <summary>Clé stable du registre de FormID et EditorID de l'objet consommable.</summary>
    public string EditorId(CheeseVariant variant) => $"ACE_Cheese_{Id}{Suffix(variant)}";

    /// <summary>Chemin tel qu'écrit dans le champ MODL, relatif à <c>meshes\</c>.</summary>
    public string ModelPath(CheeseVariant variant) => $@"additionalcheese\{Id}{Suffix(variant)}.nif";
}

internal enum Rarity
{
    Commun,
    PeuCommun,
    Rare,
}

/// <summary>Châtellerie productrice. <c>caravane</c> regroupe les fromages de pays chauds, jamais produits en Bordeciel.</summary>
internal sealed record Hold(string Id, string Name, string Climate, IReadOnlyList<string> Neighbours);
