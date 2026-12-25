using System.Numerics;
using AdditionalCheese.Placement.Geometry;

namespace AdditionalCheese.Placement.Solving;

/// <summary>Fromage à un endroit d'une surface : contact avec le meuble en repère local, et lacet.</summary>
internal sealed record Pose(CheeseShape Shape, Vector3 Contact, float Yaw)
{
    /// <summary>Jeu laissé sous le fromage, celui des objets vanilla : Havok le stabilise sans saut.</summary>
    public const float Clearance = 0.3f;

    private readonly (float Sin, float Cos) _turn = MathF.SinCos(Yaw);

    /// <summary>Point de la scène ramené dans le repère du fromage.</summary>
    public Vector3 ToShape(Vector3 point)
    {
        var (x, y) = (point.X - Contact.X, point.Y - Contact.Y);
        return new Vector3((x * _turn.Cos) + (y * _turn.Sin), (y * _turn.Cos) - (x * _turn.Sin), point.Z - Contact.Z - Clearance + Shape.Bottom);
    }

    public Vector2 ToScene(Vector2 point) =>
        new(Contact.X + (point.X * _turn.Cos) - (point.Y * _turn.Sin), Contact.Y + (point.X * _turn.Sin) + (point.Y * _turn.Cos));

    public float Low => Contact.Z + Clearance;

    public float High => Low + Shape.Height;

    public Vector2 Center => ToScene(Shape.Outline.Center);

    public bool Clashes(Pose other, float margin)
    {
        if (Low > other.High + margin || other.Low > High + margin)
        {
            return false;
        }

        Vector2[] outline = [.. other.Shape.Outline.Points.Select(p => other.ToScene(p)).Select(p => ToShape(new Vector3(p, 0))).Select(p => new Vector2(p.X, p.Y))];
        return Shape.Outline.Grow(margin).Overlaps(outline);
    }
}
