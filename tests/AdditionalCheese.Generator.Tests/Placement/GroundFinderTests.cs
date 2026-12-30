using System.Numerics;
using AdditionalCheese.Placement.Geometry;
using AdditionalCheese.Placement.Solving;
using static AdditionalCheese.Generator.Tests.Placement.Shapes;

namespace AdditionalCheese.Generator.Tests.Placement;

public sealed class GroundFinderTests
{
    private const float Radius = 55;

    [Fact]
    public void Un_sol_plat_et_degage_recoit_un_tas() => Assert.True(IsClear());

    [Fact]
    public void Un_mur_au_dela_du_tas_ne_gene_pas() => Assert.True(IsClear(Wall(Radius + 10)));

    /// <summary>Les rayons tombés d'en haut passent de chaque côté d'une paroi aussi mince.</summary>
    [Fact]
    public void Une_paroi_mince_qui_traverse_le_tas_le_fait_refuser() => Assert.False(IsClear(Wall(30)));

    private static TriangleMesh Wall(float x) => Block(new Vector3(x, 0, 0), new Vector3(0.2f, 400, 300));

    private static bool IsClear(params TriangleMesh[] walls) => GroundFinder.IsClear(
        [.. walls.Prepend(Block(new Vector3(0, 0, -10), new Vector3(400, 400, 10))).SelectMany((mesh, i) => Triangles(mesh, i))], Vector3.Zero, Radius);
}
