using System.Numerics;
using AdditionalCheese.Generator.Catalog;
using AdditionalCheese.Generator.Modules.Placement;
using AdditionalCheese.Placement.World;
using Mutagen.Bethesda.Plugins;

namespace AdditionalCheese.Placement.Solving;

/// <summary>Fromage retenu, à côté de l'ancre dont il reprend le propriétaire.</summary>
/// <param name="Kept">Placement déjà figé, qui garde son identifiant et sa pose ; nul pour un fromage qui vient d'être posé.</param>
internal sealed record Planted(Cheese Cheese, CheeseVariant Variant, RestPoseAt Place, Surface Surface, Anchor Anchor, CheesePlacement? Kept = null)
{
    public Site Site => Surface.Site;

    /// <summary>Partie de l'identifiant commune aux fromages posés autour d'une ancre.</summary>
    public static string Prefix(FormKey cell, Anchor anchor) => $"{Compact(cell)}-{Compact(anchor.Key)}-";

    public static string PrefixOf(CheesePlacement placement) => placement.Id[..(placement.Id.LastIndexOf('-') + 1)];

    /// <param name="rank">Rang de ce fromage autour de son ancre.</param>
    public CheesePlacement ToPlacement(int rank)
    {
        if (Kept is not null)
        {
            return Kept with { Owner = Anchor.Owner?.ToString(), OwnerRank = Anchor.OwnerRank, Support = Surface.SupportName };
        }

        var matrix = Place.Rest.Tilt * Matrix4x4.CreateRotationZ(Place.Pose.Yaw);
        var angles = Euler.From(matrix);
        var contact = Surface.Origin + Place.Pose.Contact;
        var position = contact + new Vector3(0, 0, Pose.Clearance - Place.Pose.Shape.Bottom);
        return new CheesePlacement(
            $"{Prefix(Site.Cell, Anchor)}{rank}",
            Cheese.Id,
            Variant,
            Site.Cell.ToString(),
            Rounded(position, 3),
            Rounded(angles, 5),
            Anchor.Owner?.ToString(),
            Anchor.OwnerRank,
            Site.Hold,
            Site.Kind.ToString().ToLowerInvariant(),
            Surface.SupportName);
    }

    /// <summary>« 00A2C5:Skyrim.esm » devient « 00a2c5s » : le FormID et l'initiale distincte de son master.</summary>
    private static string Compact(FormKey key) => $"{key.ID:x6}{key.ModKey.Name.ToLowerInvariant() switch
    {
        "skyrim" => "s",
        "update" => "u",
        "dawnguard" => "dg",
        "hearthfires" => "hf",
        "dragonborn" => "db",
        var other => "-" + other.Replace(" ", "", StringComparison.Ordinal),
    }}";

    private static float[] Rounded(Vector3 v, int digits) => [Rounded(v.X, digits), Rounded(v.Y, digits), Rounded(v.Z, digits)];

    /// <summary>L'ajout de zéro efface le signe de « -0 ».</summary>
    private static float Rounded(float value, int digits) => MathF.Round(value, digits) + 0f;
}

/// <summary>Pose choisie et orientation de repos du modèle.</summary>
internal sealed record RestPoseAt(Geometry.RestPose Rest, Pose Pose);
