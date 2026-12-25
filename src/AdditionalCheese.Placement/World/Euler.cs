using System.Numerics;

namespace AdditionalCheese.Placement.World;

/// <summary>Angles d'une référence à partir d'une matrice : inverse de <see cref="Convention"/>.</summary>
internal static class Euler
{
    public static Vector3 From(Matrix4x4 m)
    {
        var horizontal = MathF.Sqrt((m.M11 * m.M11) + (m.M21 * m.M21));
        var y = MathF.Atan2(m.M31, horizontal);
        return horizontal > 1e-4f
            ? new Vector3(-MathF.Atan2(-m.M32, m.M33), -y, -MathF.Atan2(-m.M21, m.M11))
            : new Vector3(0, -y, -MathF.Atan2(m.M12, m.M22));
    }
}
