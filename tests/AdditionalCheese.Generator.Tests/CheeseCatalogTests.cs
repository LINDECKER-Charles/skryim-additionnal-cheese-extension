using AdditionalCheese.Generator.Catalog;

namespace AdditionalCheese.Generator.Tests;

public sealed class CheeseCatalogTests
{
    private static readonly CheeseCatalog Catalog = CheeseCatalog.Load(RepoPaths.Locate());

    [Fact]
    public void Chaque_fromage_a_un_terroir_et_un_modele_entier()
    {
        Assert.NotEmpty(Catalog.Cheeses);
        Assert.All(Catalog.Cheeses, c => Assert.Contains(CheeseVariant.Whole, c.Variants));
        Assert.All(Catalog.Cheeses, c => Assert.Same(Catalog.Holds[c.Hold.Id], c.Hold));
    }

    [Fact]
    public void Les_voisins_existent_et_sont_reciproques()
    {
        Assert.All(Catalog.Holds.Values, h => Assert.All(h.Neighbours, n => Assert.Contains(h.Id, Catalog.Holds[n].Neighbours)));
    }
}
