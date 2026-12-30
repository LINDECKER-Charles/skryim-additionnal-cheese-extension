using AdditionalCheese.Placement.Solving;
using AdditionalCheese.Placement.World;

namespace AdditionalCheese.Generator.Tests.Placement;

public sealed class SupportsTests
{
    [Theory]
    [InlineData("CommonTable01", "Table")]
    [InlineData("CounterStraight01", "Table")]
    [InlineData("SMarketStall01", "Etal")]
    [InlineData("HandCart02", "Etal")]
    [InlineData("CommonShelf01", "Etagere")]
    [InlineData("Barrel02Static", "Tonneau")]
    public void Un_meuble_a_vivres_porte(string name, string kind) => Assert.Equal(kind, Supports.KindOf(name).ToString());

    [Theory]
    [InlineData("ImpStableRoofPiece01")]
    [InlineData("WRStableStr01")]
    [InlineData("WHstep1")]
    [InlineData("HHColumn01")]
    [InlineData("WHmarket01")]
    [InlineData("MrkBlockB01")]
    [InlineData("SMarketStallTop")]
    [InlineData("CraftingEnchantingWorkbenchTabletop")]
    [InlineData("CommonChair02Static")]
    [InlineData("FarmTableBench01")]
    [InlineData("BFXOilBarrelClosed01Static")]
    [InlineData("ChoppingBlockBloody01")]
    [InlineData("CommonCoffinOpen01")]
    [InlineData("SMdCFirePlace01")]
    [InlineData("ShipWoodBeamStraight01")]
    [InlineData("RuinsBrokenTable01")]
    public void Un_decor_un_toit_ou_une_marche_ne_porte_jamais(string name) =>
        Assert.All(Enum.GetValues<PlaceKind>(), p => Assert.Null(Supports.KindOf(name, p)));

    [Theory]
    [InlineData("SMarketStall01", true)]
    [InlineData("CommonTable01", true)]
    [InlineData("Barrel02Static", false)]
    [InlineData("DweClutterPedestal01", false)]
    [InlineData("HandCart02", false)]
    public void Un_meuble_vide_n_appelle_un_fromage_que_si_l_on_y_mange_ou_y_vend(string name, bool invites) => Assert.Equal(invites, Supports.InvitesFood(name));

    [Theory]
    [InlineData("CounterStraight01", true)]
    [InlineData("BarCornerIn01", true)]
    [InlineData("CommonTable01", false)]
    [InlineData("Barrel02Static", false)]
    public void Seuls_comptoirs_et_bars_se_prolongent_d_un_segment_a_l_autre(string name, bool segment) => Assert.Equal(segment, Supports.IsSegment(name));

    [Theory]
    [InlineData("HayScatter05")]
    [InlineData(Supports.Land)]
    public void Le_sol_ne_sert_que_dans_une_ruine_ou_un_repaire(string floor) => Assert.All(
        Enum.GetValues<PlaceKind>(),
        p => Assert.Equal(p is PlaceKind.Ruine or PlaceKind.Repaire, Supports.KindOf(floor, p) == SurfaceKind.Sol));
}
