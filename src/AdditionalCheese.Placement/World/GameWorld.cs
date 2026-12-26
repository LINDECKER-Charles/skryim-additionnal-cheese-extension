using System.Numerics;
using Mutagen.Bethesda;
using Mutagen.Bethesda.Plugins;
using Mutagen.Bethesda.Plugins.Binary.Parameters;
using Mutagen.Bethesda.Plugins.Records;
using Mutagen.Bethesda.Skyrim;
using Mutagen.Bethesda.Strings;

namespace AdditionalCheese.Placement.World;

/// <summary>
/// Monde fusionné d'une configuration : pour chaque enregistrement, la version du dernier plugin chargé. Les références
/// persistantes des extérieurs sont rendues à la case où elles se trouvent.
/// </summary>
internal sealed class GameWorld
{
    private static readonly BinaryReadParameters English = new() { StringsParam = new StringsReadParameters { TargetLanguage = Language.English } };

    private readonly Dictionary<FormKey, PlacedThing> _things = [];
    private readonly Dictionary<(FormKey World, int X, int Y), FormKey> _grid = [];
    private readonly Dictionary<FormKey, FormKey> _doors = [];
    private readonly Func<CellInfo, bool> _wanted;

    /// <summary>Copie ce qui sert et referme chaque plugin aussitôt : une liste de 400 mods ne tient pas ouverte en mémoire.</summary>
    /// <param name="wanted">Cellules à lire ; les autres gardent leur fiche mais aucune référence.</param>
    /// <param name="ownersFrom">Correctif dont seuls les propriétaires rendus aux objets du jeu sont repris.</param>
    public GameWorld(LoadOrder order, Func<CellInfo, bool>? wanted = null, string? ownersFrom = null)
    {
        _wanted = wanted ?? (_ => true);
        foreach (var plugin in order.Plugins)
        {
            using var mod = SkyrimMod.CreateFromBinaryOverlay(plugin, SkyrimRelease.SkyrimSE, English);
            ReadLocations(mod);
            ReadBases(mod);
            foreach (var cell in mod.Cells.SelectMany(b => b.SubBlocks).SelectMany(s => s.Cells))
            {
                Read(cell, null);
            }

            foreach (var world in mod.Worldspaces)
            {
                Worldspaces[world.FormKey] = new WorldInfo(world.EditorID, Link(world.Location), world.Parent?.Worldspace.FormKeyNullable);
                foreach (var cell in world.SubCells.SelectMany(b => b.Items).SelectMany(s => s.Items))
                {
                    Read(cell, world.FormKey);
                }

                if (world.TopCell is { } top)
                {
                    Read(top, world.FormKey);
                }
            }
        }

        if (ownersFrom is not null)
        {
            ReadOwners(ownersFrom);
        }

        foreach (var thing in _things.Values.OrderBy(t => t.Key.ModKey.FileName.String, StringComparer.Ordinal).ThenBy(t => t.Key.ID))
        {
            if (Home(thing) is { } cell && _wanted(cell))
            {
                cell.Things.Add(thing);
            }
        }

        foreach (var (door, target) in _doors)
        {
            if (_things.TryGetValue(door, out var from) && _things.TryGetValue(target, out var to) && Home(from) is { } a && Home(to) is { } b)
            {
                a.DoorsTo.Add(b.Key);
                b.DoorsTo.Add(a.Key);
            }
        }
    }

    public Dictionary<FormKey, BaseObject> Bases { get; } = [];

    public Dictionary<FormKey, CellInfo> Cells { get; } = [];

    public Dictionary<FormKey, WorldInfo> Worldspaces { get; } = [];

    public Dictionary<FormKey, LocationInfo> Locations { get; } = [];

    public Dictionary<FormKey, string> Keywords { get; } = [];

    public CellInfo? CellAt(FormKey world, int x, int y) => _grid.TryGetValue((world, x, y), out var key) ? Cells[key] : null;

    private CellInfo? Home(PlacedThing thing)
    {
        if (!Cells.TryGetValue(thing.Cell, out var cell) || cell.Worldspace is not { } world)
        {
            return cell;
        }

        var (x, y) = CellInfo.GridOf(thing.Position.X, thing.Position.Y);
        return CellAt(world, x, y) ?? cell;
    }

    /// <summary>Les bases portant le drapeau « marqueur » ne sont pas dessinées en jeu : elles n'ont pas de modèle ici.</summary>
    private void ReadBases(ISkyrimModGetter mod)
    {
        foreach (var record in mod.EnumerateMajorRecords<IPlaceableObjectGetter>())
        {
            var model = (record as IModeledGetter)?.Model?.File.GivenPath ?? (record as IArmorGetter)?.WorldModel?.Male?.Model?.File.GivenPath;
            var marker = record is not IIngestibleGetter and not IMiscItemGetter && (((ISkyrimMajorRecordGetter)record).MajorRecordFlagsRaw & 0x0080_0000) != 0;
            Bases[record.FormKey] = new BaseObject(record.FormKey, Signature(record), record.EditorID ?? "", marker ? null : model);
        }
    }

    private void ReadOwners(string plugin)
    {
        using var mod = SkyrimMod.CreateFromBinaryOverlay(plugin, SkyrimRelease.SkyrimSE, English);
        foreach (var placed in mod.EnumerateMajorRecords<IPlacedObjectGetter>())
        {
            if (Link(placed.Owner) is { } owner && owner.ModKey != mod.ModKey && _things.TryGetValue(placed.FormKey, out var thing))
            {
                _things[placed.FormKey] = thing with { Owner = owner, OwnerRank = placed.FactionRank };
            }
        }
    }

    private void ReadLocations(ISkyrimModGetter mod)
    {
        foreach (var keyword in mod.Keywords)
        {
            Keywords[keyword.FormKey] = keyword.EditorID ?? "";
        }

        foreach (var location in mod.Locations)
        {
            Locations[location.FormKey] = new LocationInfo(
                location.EditorID ?? "", Link(location.ParentLocation), [.. (location.Keywords ?? []).Select(k => k.FormKey)]);
        }
    }

    private static string Signature(IMajorRecordGetter record) => ((ISkyrimMajorRecordGetter)record).Registration.Name;

    private void Read(ICellGetter cell, FormKey? world)
    {
        var key = cell.FormKey;
        var grid = cell.Grid is { } g && world is not null ? (g.Point.X, g.Point.Y) : ((int, int)?)null;
        var previous = Cells.GetValueOrDefault(key);
        var info = new CellInfo(key, cell.EditorID, world, grid, Link(cell.Location), Link(cell.Owner))
        {
            Heights = previous?.Heights,
        };
        var wanted = _wanted(info);
        if (wanted && cell.Landscape?.VertexHeightMap is { } map)
        {
            info.Heights = Relief.Heights(map);
        }

        Cells[key] = info;
        if (world is { } w && grid is { } at)
        {
            _grid[(w, at.Item1, at.Item2)] = key;
        }

        var persistentWorldCell = world is not null && grid is null;
        if (!persistentWorldCell && !wanted)
        {
            return;
        }

        foreach (var placed in cell.Persistent.OfType<IPlacedObjectGetter>())
        {
            Read(placed, key, ThingTraits.Persistent);
        }

        foreach (var placed in cell.Temporary.OfType<IPlacedObjectGetter>())
        {
            Read(placed, key, ThingTraits.None);
        }
    }

    private void Read(IPlacedObjectGetter placed, FormKey cell, ThingTraits traits)
    {
        if (placed.IsDeleted || placed.Placement is not { } placement)
        {
            _things.Remove(placed.FormKey);
            return;
        }

        const int initiallyDisabled = 0x800;
        traits |= (placed.MajorRecordFlagsRaw & initiallyDisabled) != 0 ? ThingTraits.Disabled : 0;
        traits |= placed.EnableParent is not null ? ThingTraits.EnableParent : 0;
        traits |= placed.VirtualMachineAdapter is { Scripts.Count: > 0 } ? ThingTraits.Scripted : 0;
        traits |= placed.LinkedReferences.Count > 0 || placed.LocationRefTypes is { Count: > 0 } ? ThingTraits.Linked : 0;
        _things[placed.FormKey] = new PlacedThing(
            placed.FormKey,
            placed.Base.FormKey,
            cell,
            new Vector3(placement.Position.X, placement.Position.Y, placement.Position.Z),
            new Vector3(placement.Rotation.X, placement.Rotation.Y, placement.Rotation.Z),
            placed.Scale ?? 1,
            Link(placed.Owner),
            placed.FactionRank,
            traits);
        if (placed.TeleportDestination is { } door)
        {
            _doors[placed.FormKey] = door.Door.FormKey;
        }
    }

    private static FormKey? Link<T>(IFormLinkNullableGetter<T> link)
        where T : class, IMajorRecordGetter => link.FormKeyNullable;
}
