using System.Numerics;
using AdditionalCheese.Placement.Geometry;
using AdditionalCheese.Placement.Solving;
using static AdditionalCheese.Generator.Tests.Placement.Shapes;

namespace AdditionalCheese.Generator.Tests.Placement;

public sealed class FitCheckerTests
{
    private const float TableHalf = 30;

    private static readonly CheeseShape Cheese = CheeseShape.From(Block(Vector3.Zero, new Vector3(12, 12, 6)));

    [Fact]
    public void Un_fromage_au_milieu_d_une_table_tient() => Assert.Equal(Verdict.Accepte, Check(0, 0));

    [Theory]
    [InlineData(TableHalf - 3)]
    [InlineData(TableHalf + 40)]
    public void Un_fromage_au_bord_ou_dans_le_vide_est_refuse(float x) => Assert.Equal(Verdict.PorteAFaux, Check(x, 0));

    [Fact]
    public void Un_objet_voisin_qui_touche_le_fromage_le_fait_refuser() =>
        Assert.Equal(Verdict.Collision, Check(0, 0, Block(new Vector3(8, 0, 0), new Vector3(6, 6, 20))));

    [Fact]
    public void Un_objet_voisin_a_distance_ne_gene_pas() =>
        Assert.Equal(Verdict.Accepte, Check(0, 0, Block(new Vector3(20, 0, 0), new Vector3(6, 6, 20))));

    [Fact]
    public void Une_etagere_trop_basse_est_refusee() =>
        Assert.Equal(Verdict.Collision, Check(0, 0, Block(new Vector3(0, 0, 5), new Vector3(60, 60, 1))));

    [Fact]
    public void Un_objet_qui_ne_porte_pas_ne_sert_pas_de_support() =>
        Assert.Equal(Verdict.SurfaceInegale, Check(0, 0, Block(Vector3.Zero, new Vector3(40, 40, 0.2f))));

    /// <summary>Même paroi à trois côtés : vue de face c'est une niche, vue de dos c'est l'intérieur d'un rocher ou d'une arche.</summary>
    [Theory]
    [InlineData(true, Verdict.Enferme)]
    [InlineData(false, Verdict.Accepte)]
    public void Un_fromage_pris_dans_un_decor_creux_est_refuse(bool fromBehind, object expected)
    {
        var walls = Block(new Vector3(0, 0, -2), new Vector3(44, 44, 44)).Corners.Chunk(3).Where(c => c.Any(p => p.X < 0) && c.Any(p => p.Z > 0));
        var mesh = new TriangleMesh([.. walls.SelectMany(c => fromBehind ? c : c.Reverse())]);
        Assert.Equal((Verdict)expected, Check(0, 0, mesh));
    }

    [Fact]
    public void Un_volume_se_relit_tel_qu_il_a_ete_ecrit()
    {
        var pocket = Table(Block(new Vector3(8, 0, 0), new Vector3(6, 6, 20)));
        using var stream = new MemoryStream();
        using var writer = new BinaryWriter(stream);
        pocket.Write(writer);
        stream.Position = 0;
        using var reader = new BinaryReader(stream);
        Assert.True(pocket.SameAs(Pocket.Read(reader)));
    }

    private static Verdict Check(float x, float y, TriangleMesh? neighbour = null) =>
        FitChecker.Check(Table(neighbour), new Pose(Cheese, new Vector3(x, y, 0), 0.4f));

    private static Pocket Table(TriangleMesh? neighbour)
    {
        var table = Triangles(Block(new Vector3(0, 0, -4), new Vector3(2 * TableHalf, 2 * TableHalf, 4)), 0);
        return new Pocket([.. table, .. neighbour is null ? [] : Triangles(neighbour, 1)], [true, false]);
    }
}
