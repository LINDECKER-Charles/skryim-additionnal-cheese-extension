using AdditionalCheese.Placement.Solving;
using Mutagen.Bethesda.Plugins;

namespace AdditionalCheese.Generator.Tests.Placement;

public sealed class OwnerTests
{
    private static readonly Owner Merchant = new(FormKey.Factory("09F25A:Skyrim.esm"), null);
    private static readonly Owner Guest = new(FormKey.Factory("0ABCDE:Skyrim.esm"), 1);

    [Fact]
    public void Un_objet_libre_parmi_des_vivres_possedes_ne_libere_pas_les_fromages() =>
        Assert.Equal(Merchant, Owner.Majority([null, Merchant, Merchant, Guest]));

    [Fact]
    public void Un_objet_possede_parmi_des_vivres_libres_ne_les_confisque_pas() =>
        Assert.Null(Owner.Majority([null, null, null, Merchant]));

    [Fact]
    public void Un_meuble_vide_n_a_pas_de_majorite() => Assert.Null(Owner.Majority([]));
}
