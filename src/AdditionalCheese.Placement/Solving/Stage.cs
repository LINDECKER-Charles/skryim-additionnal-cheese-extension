using System.Numerics;
using AdditionalCheese.Placement.Geometry;

namespace AdditionalCheese.Placement.Solving;

/// <summary>Une surface et la matière qui l'entoure dans chaque configuration de jeu où le fromage doit tenir, relue à la demande.</summary>
internal sealed class Stage(Surface surface, Func<IReadOnlyList<Pocket>> pockets)
{
    private const float Margin = 1;

    private readonly Box _known = Pocket.ZoneOf(surface);

    public Surface Surface => surface;

    /// <summary>Vrai si tout le fromage est dans le volume extrait du jeu.</summary>
    public bool Knows(Pose pose)
    {
        var reach = new Vector2(pose.Shape.Radius + Margin);
        var (low, high) = (pose.Center - reach, pose.Center + reach);
        return low.X > _known.Min.X && low.Y > _known.Min.Y && high.X < _known.Max.X && high.Y < _known.Max.Y;
    }

    public IReadOnlyList<Pocket> Pockets => pockets();
}
