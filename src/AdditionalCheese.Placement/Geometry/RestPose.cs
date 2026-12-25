using System.Numerics;

namespace AdditionalCheese.Placement.Geometry;

/// <summary>
/// Pose de repos d'un fromage : debout comme il est modelé, ou couché quand il basculerait (fuseau, part haute et étroite).
/// </summary>
/// <param name="Tilt">Rotation appliquée au modèle avant le lacet.</param>
internal sealed record RestPose(CheeseShape Shape, Matrix4x4 Tilt)
{
    private const float StableDegrees = 13;
    private const int RollStep = 3;

    public static RestPose Of(TriangleMesh mesh)
    {
        var upright = new RestPose(CheeseShape.From(mesh), Matrix4x4.Identity);
        if (upright.Shape.TippingDegrees >= StableDegrees)
        {
            return upright;
        }

        return Enumerable.Range(0, 360 / RollStep)
            .Select(i => Matrix4x4.CreateRotationZ(i * RollStep * MathF.PI / 180) * Matrix4x4.CreateRotationX(MathF.PI / 2))
            .Select(tilt => new RestPose(CheeseShape.From(mesh.Transform(tilt)), tilt))
            .Where(p => p.Shape.Height < upright.Shape.Height)
            .Append(upright)
            .MaxBy(p => p.Shape.TippingDegrees)!;
    }
}
