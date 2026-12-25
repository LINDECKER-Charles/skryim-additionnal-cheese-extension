using System.Numerics;
using System.Text.RegularExpressions;
using AdditionalCheese.Placement.Assets;
using AdditionalCheese.Placement.Geometry;
using AdditionalCheese.Placement.World;
using Mutagen.Bethesda.Plugins;

namespace AdditionalCheese.Placement.Solving;

/// <summary>Cherche les aliments et couverts posés à plat sur un meuble fixe, et les groupe par surface.</summary>
/// <param name="from">Mod dont on complète les étals ; nul pour le monde d'origine.</param>
internal sealed partial class AnchorFinder(GameWorld world, AssetLibrary assets, ModKey? from = null)
{
    private const ThingTraits Unsafe = ThingTraits.Disabled | ThingTraits.EnableParent | ThingTraits.Scripted | ThingTraits.Linked | ThingTraits.Persistent;

    /// <summary>Écart admis entre le bas d'une ancre et son support. Les objets vanilla flottent à 0,3 : le rayon de contact de Havok.</summary>
    private const float MinGap = -0.6f;
    private const float MaxGap = 0.9f;
    private const float SameLevel = 2;
    private const float SameGroup = 70;
    private const float FurnitureSide = 260;
    private const float FurnitureHeight = 15;
    private const float StorageReach = 60;
    private const float FoodReach = 300;

    private readonly HashSet<FormKey> _food = [.. world.Bases.Values.Where(b => b.Model is not null && Edible(b)).Select(b => b.Key)];

    /// <summary>Vrai pour un aliment sûr ; avec un mod en référence, pour ses seuls aliments et meubles.</summary>
    public bool Opens(PlacedThing thing) => from is null ? IsAnchor(thing) : thing.Key.ModKey == from && (IsAnchor(thing) || IsSupport(thing));

    private bool IsSupport(PlacedThing thing) =>
        !thing.Has(Unsafe) && world.Bases.GetValueOrDefault(thing.Base)?.EditorId is { } name && (Stall().IsMatch(name) || Bench().IsMatch(name) || Storage().IsMatch(name));

    public bool IsAnchor(PlacedThing thing) => _food.Contains(thing.Base) && !thing.Has(Unsafe);

    public IReadOnlyList<Surface> Surfaces(Site site, CellInfo cell, Scene scene)
    {
        var found = new List<(Anchor Anchor, Solid Support)>();
        foreach (var thing in cell.Things.Where(IsAnchor))
        {
            if (Support(scene, thing) is { } hit)
            {
                found.Add((new Anchor(thing.Key, hit.Contact + scene.Origin, thing.Owner, thing.OwnerRank), hit.Support));
            }
        }

        var surfaces = new List<Surface>();
        foreach (var group in found.GroupBy(f => f.Support.Index))
        {
            var support = group.First().Support;
            var rest = group.Select(g => g.Anchor).OrderBy(a => a.Contact.Z).ThenBy(a => a.Key.ID).ToList();
            while (rest.Count > 0)
            {
                var first = rest[0];
                var near = rest.Where(a => MathF.Abs(a.Contact.Z - first.Contact.Z) < SameLevel && Vector3.Distance(a.Contact, first.Contact) < SameGroup).ToList();
                rest.RemoveAll(near.Contains);
                if (from is not null && near.All(a => a.Key.ModKey != from))
                {
                    continue;
                }

                var kind = KindOf(site, support);
                if (kind == SurfaceKind.Sol && !NearStorage(scene, first.Contact - scene.Origin))
                {
                    continue;
                }

                surfaces.Add(new Surface(site, kind, support.Source?.EditorId ?? "LAND", -(support.Thing?.Rotation.Z ?? 0), near));
            }
        }

        return from is null ? surfaces : [.. surfaces, .. Bare(site, cell, scene, found)];
    }

    /// <summary>
    /// Tables et étals du mod restés vides, tonneaux et caisses qu'il pose près d'un étal ou de vivres. Le meuble sert alors
    /// d'ancre, et le propriétaire est celui des vivres les plus proches.
    /// </summary>
    private IEnumerable<Surface> Bare(Site site, CellInfo cell, Scene scene, List<(Anchor Anchor, Solid Support)> laid)
    {
        var used = laid.Select(l => l.Support.Index).ToHashSet();
        foreach (var solid in scene.Solids.Where(s => s.Thing is { } t && t.Key.ModKey == from && !t.Has(Unsafe) && !used.Contains(s.Index)))
        {
            var kind = KindOf(site, solid);
            if (kind is SurfaceKind.Sol or SurfaceKind.Etagere || !cell.Things.Contains(solid.Thing!) || !Carries(solid) || Top(solid) is not { } top ||
                (kind == SurfaceKind.Tonneau && !NearFood(scene, top)))
            {
                continue;
            }

            var contact = top + scene.Origin;
            var owner = laid.Where(l => l.Anchor.Owner is not null).OrderBy(l => Vector3.Distance(l.Anchor.Contact, contact))
                .FirstOrDefault(l => Vector3.Distance(l.Anchor.Contact, contact) < FoodReach).Anchor;
            yield return new Surface(site, kind, solid.Source!.EditorId, -solid.Thing!.Rotation.Z,
                [new Anchor(solid.Thing.Key, contact, owner?.Owner ?? solid.Thing.Owner, owner?.OwnerRank ?? solid.Thing.OwnerRank)]);
        }
    }

    private static Vector3? Top(Solid solid)
    {
        var above = solid.Bounds.Center with { Z = solid.Bounds.Max.Z + 1 };
        var hits = solid.Triangles.Select(t => Ray.Hits(above, -Vector3.UnitZ, t, out var distance) ? distance : float.MaxValue);
        return hits.DefaultIfEmpty(float.MaxValue).Min() is < float.MaxValue and var depth ? above with { Z = above.Z - depth } : null;
    }

    private bool NearFood(Scene scene, Vector3 spot) => scene.Solids.Any(s => s.Source is { } source &&
        (_food.Contains(source.Key) || Stall().IsMatch(source.EditorId)) && s.Bounds.Overlaps(new Box(spot, spot).Grow(FoodReach)));

    /// <summary>Un meuble porteur est fixe, présent dès le départ et sans quête attachée.</summary>
    public static bool Carries(Solid solid) =>
        solid.Thing is null ||
        (!solid.IsLoose && !Hot().IsMatch(solid.Source!.EditorId) && !solid.Thing.Has(ThingTraits.Disabled | ThingTraits.EnableParent | ThingTraits.Scripted) &&
         (solid.Source.Signature == "Static" || Storage().IsMatch(solid.Source.EditorId) ||
          (solid.Source.Signature == "Furniture" && solid.Source.EditorId.Contains("Table", StringComparison.Ordinal))));

    private (Vector3 Contact, Solid Support)? Support(Scene scene, PlacedThing thing)
    {
        if (assets.Mesh(world.Bases[thing.Base].Model!) is not { IsEmpty: false } mesh)
        {
            return null;
        }

        var corners = mesh.Transform(thing.ToWorld(scene.Origin)).Corners;
        var bottom = corners.Min(c => c.Z);
        var feet = corners.Where(c => c.Z < bottom + 0.5f).ToList();
        var foot = feet.Aggregate(Vector3.Zero, (sum, c) => sum + (c / feet.Count)) with { Z = bottom };
        var top = foot + new Vector3(0, 0, 2);
        (float Distance, Solid Solid)? best = null;
        foreach (var triangle in scene.Near(new Box(foot, foot).Grow(3)))
        {
            var solid = scene.Solids[triangle.Solid];
            if (solid.Thing != thing && Ray.Hits(top, -Vector3.UnitZ, triangle, out var distance) && (best is null || distance < best.Value.Distance))
            {
                best = (distance, solid);
            }
        }

        return best is { } hit && hit.Distance - 2 is >= MinGap and <= MaxGap && Carries(hit.Solid)
            ? (top with { Z = top.Z - hit.Distance }, hit.Solid)
            : null;
    }

    private static SurfaceKind KindOf(Site site, Solid support)
    {
        var name = support.Source?.EditorId ?? "";
        return name switch
        {
            _ when support.Thing is null => SurfaceKind.Sol,
            _ when Stall().IsMatch(name) || (site.Kind == PlaceKind.Marche && Bench().IsMatch(name)) => SurfaceKind.Etal,
            _ when Shelf().IsMatch(name) => SurfaceKind.Etagere,
            _ when Storage().IsMatch(name) => SurfaceKind.Tonneau,
            _ when Bench().IsMatch(name) || IsFurniture(support) => SurfaceKind.Table,
            _ => SurfaceKind.Sol,
        };
    }

    /// <summary>Un socle, un billot, un buffet : de la taille d'un meuble, et pas un simple revêtement.</summary>
    private static bool IsFurniture(Solid support) =>
        support.Bounds.Size is { X: < FurnitureSide, Y: < FurnitureSide, Z: > FurnitureHeight } && !Covering().IsMatch(support.Source!.EditorId);

    /// <summary>Par terre, un fromage n'a sa place qu'au pied des tonneaux et des caisses.</summary>
    private static bool NearStorage(Scene scene, Vector3 spot) => scene.Solids.Any(s =>
        s.Source is { } source && Storage().IsMatch(source.EditorId) && s.Bounds.Overlaps(new Box(spot, spot).Grow(StorageReach)));

    private static bool Edible(BaseObject b) => b.Signature switch
    {
        "Ingestible" => Meal().IsMatch(b.EditorId),
        "MiscItem" => Tableware().IsMatch(b.EditorId),
        _ => false,
    };

    [GeneratedRegex("^(DLC\\d|BYOH)?Food|^Ale$|Mead|^DLC2(Shein|Sujamma|Matze|Flin)")]
    private static partial Regex Meal();

    [GeneratedRegex("Plate0|Platter|Tankard|Goblet|Bowl0|Cup0|Jug0|^BasicFork|^BasicKnife")]
    private static partial Regex Tableware();

    [GeneratedRegex("Rug|Pelt|Hay|Linen|Flo|Scaffold|Room|Stairs|Rubble|Wall|Rm|RW|Ext|Hall|Railing")]
    private static partial Regex Covering();

    [GeneratedRegex("Hearth|FirePit|Campfire|Forge|Oven|Cook|Brazier", RegexOptions.IgnoreCase)]
    private static partial Regex Hot();

    [GeneratedRegex("Shelf|Cupboard|Dresser|Wardrobe|EndTable|Bookcase", RegexOptions.IgnoreCase)]
    private static partial Regex Shelf();

    [GeneratedRegex("Barrel|Crate|Keg|Cask|MeadBarrel", RegexOptions.IgnoreCase)]
    private static partial Regex Storage();

    [GeneratedRegex("Stall|Market|Stand0|Vendor", RegexOptions.IgnoreCase)]
    private static partial Regex Stall();

    [GeneratedRegex("Table|Counter|Bar(Straight|Corner)|Bench|Workbench|Desk|Altar|Shrine", RegexOptions.IgnoreCase)]
    private static partial Regex Bench();
}
