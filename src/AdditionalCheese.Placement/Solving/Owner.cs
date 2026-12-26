using Mutagen.Bethesda.Plugins;

namespace AdditionalCheese.Placement.Solving;

/// <summary>Propriétaire d'un objet, et rang de faction qui dispense du vol.</summary>
internal readonly record struct Owner(FormKey Key, int? Rank)
{
    public static Owner? Of(FormKey? key, int? rank) => key is { } known ? new Owner(known, rank) : null;

    /// <summary>
    /// Propriétaire le plus fréquent d'objets posés ensemble, si un tiers au moins en a un : un fromage libre au milieu d'un étal
    /// possédé se prendrait sans vol.
    /// </summary>
    public static Owner? Majority(IReadOnlyCollection<Owner?> goods)
    {
        var owned = goods.OfType<Owner>().ToList();
        return owned.Count > 0 && owned.Count * 3 >= goods.Count
            ? owned.GroupBy(o => o).OrderByDescending(g => g.Count()).ThenBy(g => g.Key.ToString(), StringComparer.Ordinal).First().Key
            : null;
    }
}
