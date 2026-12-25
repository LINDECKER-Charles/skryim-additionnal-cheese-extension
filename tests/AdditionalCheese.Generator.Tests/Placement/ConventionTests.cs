using System.Numerics;
using AdditionalCheese.Placement.World;

namespace AdditionalCheese.Generator.Tests.Placement;

public sealed class ConventionTests
{
    [Theory]
    [InlineData(0, 0, 1.2f)]
    [InlineData(0.3f, -0.8f, 2.5f)]
    [InlineData(-1.5f, 0.2f, -3)]
    [InlineData(0, 1.5707963f, 0.7f)]
    public void Les_angles_ecrits_redonnent_la_meme_orientation(float x, float y, float z)
    {
        var expected = Convention.ToWorld(new Vector3(x, y, z), 1, Vector3.Zero);
        var actual = Convention.ToWorld(Euler.From(expected), 1, Vector3.Zero);
        foreach (var axis in new[] { Vector3.UnitX, Vector3.UnitY, Vector3.UnitZ })
        {
            Assert.True(Vector3.Distance(Vector3.Transform(axis, expected), Vector3.Transform(axis, actual)) < 1e-3f);
        }
    }
}
