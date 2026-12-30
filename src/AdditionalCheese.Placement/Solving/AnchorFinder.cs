using System.Numerics;
using System.Text.RegularExpressions;
using AdditionalCheese.Placement.Assets;
using AdditionalCheese.Placement.Geometry;
using AdditionalCheese.Placement.World;
using Mutagen.Bethesda.Plugins;

namespace AdditionalCheese.Placement.Solving;

/// <summary>
/// Cherche les aliments et couverts posés à plat sur un meuble fixe, et les groupe par surface. À l'intérieur d'un donjon, où les
/// vivres sont rares, un livre, une fiole ou un panier suffit à montrer qu'on s'est servi du meuble.
/// </summary>
/// <param name="from">Mod dont on complète les étals ; nul pour le monde d'origine.</param>
internal sealed partial class AnchorFinder(GameWorld world, AssetLibrary assets, ModKey? from = null)
{
    private const ThingTraits Unsafe = ThingTraits.Disabled | ThingTraits.EnableParent | ThingTraits.Scripted | ThingTraits.Linked | ThingTraits.Persistent;

    /// <summary>Écart admis entre le bas d'une ancre et son support. Les objets vanilla flottent à 0,3 : le rayon de contact de Havok.</summary>
    private const float MinGap = -0.6f;
    private const float SightReach = 320;
    private const float ArmReach = 60;
    private const int SightRays = 24;
    private const int EdgePoints = 8;
    private const float WallShare = 1 / 3f;
    private const float ClearShare = 1 / 3f;
    private const float TopThickness = 3;
    private const float MaxGap = 0.9f;
    private const float SameLevel = 2;
    private const float SameGroup = 70;
    private const float LowestTop = 20;
    private const float HighestTop = 80;
    private const float StorageReach = 60;
    private const float GoodsReach = 120;
    private const float NeighbourReach = 200;
    private const float MerchantReach = 400;
    private const float LevelHeight = 25;

    private readonly HashSet<FormKey> _food = [.. world.Bases.Values.Where(b => b.Model is not null && Edible(b)).Select(b => b.Key)];

    private readonly HashSet<FormKey> _household = [.. world.Bases.Values.Where(b => b.Model is not null && Household(b)).Select(b => b.Key)];

    /// <summary>Vrai si le lieu contient de quoi l'ouvrir ; avec un mod en référence, seuls comptent ses aliments et ses meubles.</summary>
    public bool Opens(Site site, CellInfo cell) =>
        cell.Things.Any(t => from is null ? IsAnchor(t, site) : t.Key.ModKey == from && (IsAnchor(t, site) || IsSupport(t)));

    private bool IsSupport(PlacedThing thing) =>
        !thing.Has(Unsafe) && world.Bases.GetValueOrDefault(thing.Base) is { Model: not null } source && Supports.KindOf(source.EditorId) is not null;

    private bool IsAnchor(PlacedThing thing, Site site) =>
        !thing.Has(Unsafe) && (_food.Contains(thing.Base) || (site is { Indoors: true } && site.Kind.IsDungeon() && _household.Contains(thing.Base)));

    public IReadOnlyList<Surface> Surfaces(Site site, CellInfo cell, Scene scene)
    {
        var found = new List<(Anchor Anchor, Solid Support)>();
        foreach (var thing in cell.Things.Where(t => IsAnchor(t, site)))
        {
            // Par terre, seuls des vivres font une réserve.
            if (Support(scene, thing) is { } hit && (_food.Contains(thing.Base) || Supports.KindOf(Supports.NameOf(hit.Support)) is not null) && (from is null || Look(scene, hit.Support, hit.Contact).Behind < WallShare))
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

                if (Supports.KindOf(Supports.NameOf(support), site.Kind) is { } kind && (kind != SurfaceKind.Sol || NearStorage(scene, first.Contact - scene.Origin)))
                {
                    surfaces.Add(new Surface(site, kind, Supports.NameOf(support), -(support.Thing?.Rotation.Z ?? 0), Owned(cell, scene, support, kind, near)));
                }
            }
        }

        return from is null ? surfaces : [.. surfaces, .. Bare(site, cell, scene, found)];
    }

    /// <summary>Tables et étals du mod restés vides. Le meuble sert alors d'ancre.</summary>
    private IEnumerable<Surface> Bare(Site site, CellInfo cell, Scene scene, List<(Anchor Anchor, Solid Support)> laid)
    {
        var used = laid.Select(l => l.Support.Index).ToHashSet();
        foreach (var solid in scene.Solids.Where(s => s.Thing is { } t && t.Key.ModKey == from && !t.Has(Unsafe) && !used.Contains(s.Index)))
        {
            if (Supports.KindOf(solid.Source!.EditorId, site.Kind) is not { } kind || !Supports.InvitesFood(solid.Source.EditorId) ||
                !cell.Things.Contains(solid.Thing!) || !Supports.IsFixed(solid) || Top(solid) is not { } top || !IsInTheOpen(scene, solid, top))
            {
                continue;
            }

            yield return new Surface(
                site, kind, solid.Source.EditorId, -solid.Thing!.Rotation.Z, Owned(cell, scene, solid, kind, [new Anchor(solid.Thing.Key, top + scene.Origin, null, null)]));
        }
    }

    /// <summary>
    /// Donne aux ancres le propriétaire de ce qui est posé avec elles, à défaut le leur, à défaut celui du meuble. Un mod de décor
    /// laisse souvent ses étals sans propriétaire : ils reviennent alors à celui dont les affaires sont juste à côté.
    /// </summary>
    private List<Anchor> Owned(CellInfo cell, Scene scene, Solid support, SurfaceKind kind, List<Anchor> anchors)
    {
        var goods = Goods(scene, anchors, support);
        var shared = Majority(goods.Where(g => g.Source!.Signature == "Ingestible" && Meal().IsMatch(g.Source.EditorId))) ?? Majority(goods) ?? (Supports.IsSegment(Supports.NameOf(support)) ? Majority(Goods(scene, anchors, null)) : null);
        return [.. anchors.Select(anchor =>
        {
            var owner = shared ?? Owner.Of(anchor.Owner, anchor.OwnerRank) ?? Owner.Of(support.Thing?.Owner, support.Thing?.OwnerRank) ??
                (from is null ? null : Nearest(cell, anchor.Contact, kind == SurfaceKind.Etal ? MerchantReach : NeighbourReach));
            return anchor with { Owner = owner?.Key, OwnerRank = owner?.Rank };
        })];
    }

    /// <param name="support">Meuble qui les porte ; tout meuble voisin de même hauteur sinon, un comptoir étant fait de plusieurs segments.</param>
    private static List<Solid> Goods(Scene scene, List<Anchor> anchors, Solid? support) =>
        [.. scene.Solids.Where(s => s is { IsLoose: true, Thing: { } thing } && !thing.Has(ThingTraits.Disabled) && IsWith(anchors, support, scene, thing))];

    private static Owner? Majority(IEnumerable<Solid> goods) => Owner.Majority([.. goods.Select(g => Owner.Of(g.Thing!.Owner, g.Thing.OwnerRank))]);

    /// <summary>Vrai pour un objet du même plateau, même posé sur un présentoir ou dans un plat.</summary>
    private static bool IsWith(List<Anchor> anchors, Solid? support, Scene scene, PlacedThing thing)
    {
        var spot = thing.Position - scene.Origin;
        return (support is null || support.Bounds.Overlaps(new Box(spot, spot).Grow(MaxGap))) &&
            anchors.Any(a => Vector3.Distance(a.Contact, thing.Position) < GoodsReach && Math.Abs(a.Contact.Z - thing.Position.Z) < LevelHeight);
    }

    private static Owner? Nearest(CellInfo cell, Vector3 spot, float reach) =>
        cell.Things.Where(t => t.Owner is not null && Vector3.Distance(t.Position, spot) < reach)
            .OrderBy(t => Vector3.Distance(t.Position, spot)).ThenBy(t => t.Key.ToString(), StringComparer.Ordinal)
            .Select(t => Owner.Of(t.Owner, t.OwnerRank)).FirstOrDefault();

    /// <summary>Plateau au milieu du meuble, à hauteur de main : ni l'auvent d'un étal, ni son plancher.</summary>
    private static Vector3? Top(Solid solid)
    {
        var above = solid.Bounds.Center with { Z = solid.Bounds.Max.Z + 1 };
        var levels = solid.Triangles
            .Select(t => Ray.Hits(above, -Vector3.UnitZ, t, out var distance) ? above.Z - distance : float.MinValue)
            .Where(z => z - solid.Bounds.Min.Z is >= LowestTop and <= HighestTop)
            .ToList();
        return levels.Count > 0 ? above with { Z = levels.Max() } : null;
    }

    /// <summary>
    /// Un mod de décor enfonce des tables dans la roche ou les murs, et ferme des étals : ce qu'on y pose ne se verrait pas. Un plateau
    /// dégagé au milieu peut encore finir dans un mur, d'où le second regard vers ses bords.
    /// </summary>
    private static bool IsInTheOpen(Scene scene, Solid table, Vector3 top)
    {
        var (behind, clear) = Look(scene, table, top);
        if (behind >= WallShare || clear < ClearShare)
        {
            return false;
        }

        var edge = table.Triangles.SelectMany(t => new[] { t.A, t.B, t.C }).Where(p => MathF.Abs(p.Z - top.Z) < TopThickness).ToList();
        return edge.Count == 0 || Enumerable.Range(0, EdgePoints)
            .Select(i => MathF.SinCos(i * 2 * MathF.PI / EdgePoints))
            .Select(turn => edge.MaxBy(p => ((p.X - top.X) * turn.Cos) + ((p.Y - top.Y) * turn.Sin)))
            .Distinct()
            .All(p => Look(scene, table, Vector3.Lerp(top, p with { Z = top.Z }, 0.6f)).Behind <= 0.5f);
    }

    /// <summary>Parts des directions qui donnent sur le dos d'une paroi et de celles qui sont dégagées, juste au-dessus d'un point du meuble.</summary>
    private static (float Behind, float Clear) Look(Scene scene, Solid table, Vector3 point)
    {
        var eye = point + new Vector3(0, 0, 10);
        var walls = scene.Near(new Box(eye, eye).Grow(SightReach)).Where(t => t.Solid != table.Index && !scene.Solids[t.Solid].IsLoose).ToList();
        var (open, behind) = (0, 0);
        for (var i = 0; i < SightRays; i++)
        {
            var (sin, cos) = MathF.SinCos(i * 2 * MathF.PI / SightRays);
            var direction = Vector3.Normalize(new Vector3(cos, sin, i % 2 == 0 ? 0.1f : 0.5f));
            var (nearest, back) = (SightReach, false);
            foreach (var wall in walls)
            {
                if (Ray.Hits(eye, direction, wall, out var distance) && distance < nearest)
                {
                    (nearest, back) = (distance, Vector3.Dot(wall.Normal, direction) > 0);
                }
            }

            open += nearest > ArmReach && !back ? 1 : 0;
            behind += back ? 1 : 0;
        }

        return ((float)behind / SightRays, (float)open / SightRays);
    }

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

        return best is { } hit && hit.Distance - 2 is >= MinGap and <= MaxGap && Supports.IsFixed(hit.Solid)
            ? (top with { Z = top.Z - hit.Distance }, hit.Solid)
            : null;
    }

    /// <summary>Par terre, un fromage n'a sa place qu'au pied des tonneaux et des caisses.</summary>
    private static bool NearStorage(Scene scene, Vector3 spot) => scene.Solids.Any(s =>
        s.Source is { } source && Supports.IsStorage(source.EditorId) && s.Bounds.Overlaps(new Box(spot, spot).Grow(StorageReach)));

    private static bool Edible(BaseObject b) => b.Signature switch
    {
        "Ingestible" => Meal().IsMatch(b.EditorId),
        "MiscItem" => Tableware().IsMatch(b.EditorId),
        _ => false,
    };

    private static bool Household(BaseObject b) => b.Signature switch
    {
        "Ingestible" or "Ingredient" or "Book" => true,
        "MiscItem" => Utensil().IsMatch(b.EditorId),
        _ => false,
    };

    [GeneratedRegex("^(DLC\\d|BYOH)?Food|^Ale$|Mead|^DLC2(Shein|Sujamma|Matze|Flin)")]
    private static partial Regex Meal();

    [GeneratedRegex("Plate0|Platter|Tankard|Goblet|Bowl0|Cup0|Jug0|^BasicFork|^BasicKnife")]
    private static partial Regex Tableware();

    [GeneratedRegex("(Ruined|Burned)Book|Basket|Bucket|CastIronPot|Kettle|Lantern|Inkwell|Quill|WoodenLadle|Dwarven(Bowl|Urn|HighPot)")]
    private static partial Regex Utensil();
}
