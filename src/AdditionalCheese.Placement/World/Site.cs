using System.Text.RegularExpressions;
using Mutagen.Bethesda.Plugins;

namespace AdditionalCheese.Placement.World;

/// <summary>Type de lieu, qui décide du goût : combien de fromages, lesquels, entiers ou entamés.</summary>
internal enum PlaceKind
{
    Auberge,
    Palais,
    MaisonNoble,
    Maison,
    Temple,
    Boutique,
    Marche,
    Ferme,
    Moulin,
    Mine,
    Port,
    Guilde,
    Caserne,
    Fort,
    Camp,
    Repaire,
    Parjures,
    Orques,
    Ruine,

    /// <summary>Tombeau : à peine un fromage oublié par un visiteur.</summary>
    Crypte,
}

internal static class PlaceKinds
{
    /// <summary>Vrai pour un lieu qu'on explore les armes à la main.</summary>
    public static bool IsDungeon(this PlaceKind kind) => kind is PlaceKind.Mine or PlaceKind.Fort or PlaceKind.Camp or PlaceKind.Repaire
        or PlaceKind.Parjures or PlaceKind.Ruine or PlaceKind.Crypte;
}

/// <summary>Cellule située dans la géographie du mod.</summary>
/// <param name="Import">Port ou grande ville où arrivent les fromages lointains.</param>
/// <param name="Indoors">Faux pour une case d'un monde extérieur.</param>
internal sealed record Site(FormKey Cell, string Name, string Hold, PlaceKind Kind, bool Import, bool Indoors = false);

/// <summary>Range chaque cellule joignable dans une châtellerie et un type de lieu, d'après sa Location puis sa position.</summary>
internal sealed partial class SiteClassifier
{
    public static readonly FormKey Tamriel = FormKey.Factory("00003C:Skyrim.esm");

    private static readonly Dictionary<string, string> Holds = new()
    {
        ["WhiterunHoldLocation"] = "whiterun",
        ["RiftHoldLocation"] = "rift",
        ["FalkreathHoldLocation"] = "falkreath",
        ["ReachHoldLocation"] = "reach",
        ["HaafingarHoldLocation"] = "haafingar",
        ["HjaalmarchHoldLocation"] = "hjaalmarch",
        ["PaleHoldLocation"] = "pale",
        ["WinterholdHoldLocation"] = "winterhold",
        ["EastmarchHoldLocation"] = "eastmarch",
        ["DLC2SolstheimLocation"] = "solstheim",
        ["DLC1HunterHQLocation"] = "rift",
        ["DLC1VampireCastleLocation"] = "haafingar",
        ["BrinewaterGrottoLocation"] = "haafingar",
    };

    /// <summary>Premier motif reconnu, du plus précis au plus général : EditorID de la cellule suivi des mots-clés de sa Location.</summary>
    private static readonly (Regex Pattern, PlaceKind Kind)[] Kinds =
    [
        (Rule("LocTypeOrcStronghold|Dushnikh|MorKhazgur|Narzulbur|Largashbur"), PlaceKind.Orques),
        (Rule("LocTypeDraugrCrypt|LocTypeDragonPriestLair"), PlaceKind.Crypte),
        (Rule("LocTypeForswornCamp|Karthspire"), PlaceKind.Parjures),
        (Rule("LocTypeInn|RaggedFlagon|RetchingNetch|MeadHall"), PlaceKind.Auberge),
        (Rule("LocTypeMine|Mine\\d*[ ]"), PlaceKind.Mine),
        (Rule("Farm(?!hand)|Farmhouse"), PlaceKind.Ferme),
        (Rule("LocTypeLumberMill|Mill[A-Z ]|Sawmill|LumberCamp"), PlaceKind.Moulin),
        (Rule("RedWave|EastEmpire|EEW|Brinewater|DaintySload|Docks|Fishery|Lighthouse|RiftenWarehouse|WindhelmWarehouse"), PlaceKind.Port),
        (Rule("Jail|LocTypeBarracks|Barracks|GuardHouse|GuardTower|Bulwark"), PlaceKind.Caserne),
        (Rule("Dragonsreach|BluePalace|UnderstoneKeep|UnderStoneKeep|MistveilKeep|PalaceoftheKings|WindhelmPalace|LocTypeCastle|JarlsLonghouse|WhiteHall|HighmoonHall|SolitudeCastleDour[ ]"), PlaceKind.Palais),
        (Rule("VittoriaVici|Erikur|Bryling|TreasuryHouse|BlackBriar(Manor|Lodge)|ShatterShield|Neposs|MorvaynManor|HouseGrayMane|BattleBorn|SnowShod|CruelSea|GoldenglowEstate"), PlaceKind.MaisonNoble),
        (Rule("LocTypeTemple|Temple|HighHrothgar|HouseofArkay|HalloftheDead"), PlaceKind.Temple),
        (Rule("LocTypeGuild|WinterholdCollege|Jorrvaskr|BardsCollege|DawnguardHQ|ThievesGuild|TelMithryn"), PlaceKind.Guilde),
        (Rule("ShipInterior|ShipCaptain"), PlaceKind.Port),
        (Rule("LocTypeStore|VendorStore|GraveConcoctions|BlackSmith|Stables|Meadery|Warmaidens"), PlaceKind.Boutique),
        (Rule("World.*LocTypeCity"), PlaceKind.Marche),
        (Rule("LocTypeBanditCamp|LocTypeWarlockLair|LocTypeVampireLair"), PlaceKind.Repaire),
        (Rule("LocTypeMilitaryFort|HallOfTheVigilant|StendarrsBeacon"), PlaceKind.Fort),
        (Rule("LocTypeMilitaryCamp|LocTypeGiantCamp|RieklingCamp"), PlaceKind.Camp),
        (Rule("LocTypeDungeon|LocTypeClearable"), PlaceKind.Ruine),
        (Rule("LocTypeHouse|LocTypeDwelling|House"), PlaceKind.Maison),
        (Rule("World.*(LocTypeTown|LocTypeSettlement)"), PlaceKind.Marche),
        (Rule("LocTypeCity|LocTypeTown|LocTypeSettlement"), PlaceKind.Maison),
    ];

    private readonly GameWorld _world;
    private readonly HashSet<FormKey> _reachable = [];
    private readonly List<(float X, float Y, string Hold)> _landmarks = [];

    public SiteClassifier(GameWorld world)
    {
        _world = world;
        Explore();
        foreach (var cell in world.Cells.Values.Where(c => c.Worldspace == Tamriel && c.Grid is not null))
        {
            if (HoldOf(Chain(cell.Location)) is { } hold)
            {
                _landmarks.Add((cell.Grid!.Value.X, cell.Grid.Value.Y, hold));
            }
        }
    }

    /// <returns>Nul si la cellule est hors d'atteinte, réservée à une quête, ou sans rapport avec les vivres.</returns>
    public Site? Classify(CellInfo cell)
    {
        if (!_reachable.Contains(cell.Key))
        {
            return null;
        }

        var worldspace = cell.Worldspace is { } key ? _world.Worldspaces[key] : null;
        var chain = Chain(cell.Location ?? worldspace?.Location).ToList();
        var keywords = chain.Take(1).SelectMany(l => l.Keywords).Select(k => _world.Keywords.GetValueOrDefault(k, ""));
        var label = $"{cell.EditorId} {chain.FirstOrDefault()?.EditorId} {(worldspace is null ? "" : "World")} {string.Join(' ', keywords)}";
        if (Forbidden().IsMatch(label))
        {
            return null;
        }

        var hold = HoldOf(chain) ?? (cell.Worldspace == Tamriel ? Nearest(cell) : worldspace?.EditorId == "DLC2SolstheimWorld" ? "solstheim" : null);
        var kind = Kinds.Where(k => k.Pattern.IsMatch(label)).Select(k => (PlaceKind?)k.Kind).FirstOrDefault()
            ?? (cell.Grid is not null ? PlaceKind.Camp : PlaceKind.Repaire);
        return hold is null ? null : new Site(cell.Key, cell.EditorId ?? cell.Key.ToString(), hold, kind, ImportHub().IsMatch(label), cell.Worldspace is null);
    }

    /// <summary>Tests, quêtes à usage unique, maisons du joueur, au-delà : personne n'y range un fromage de pays.</summary>
    [GeneratedRegex("Warehouse(Traps|Bookshelves)|Helgen|ThalmorEmbassy|Katariah|PelagiusWing|BluePalaceWing|EmperorsTower|DA14|DA02|FalmerValley|SoulCairn|" +
        "Boneyard|FalmerRavine|FalmerPlayground|TempleStart|FVWayShrine|DarkBrotherhood|DawnstarSanctuary|PlayerHouse|BYOH|Homestead|Labyrinthian|" +
        "MarkarthAbandonedHouse|ZCell|E3demo|SeptimusSignus|TwilightSepulcher|DLC2Vahlok", RegexOptions.IgnoreCase)]
    private static partial Regex Forbidden();

    [GeneratedRegex("Solitude|EastEmpire|EEW|Brinewater|RedWave|Windhelm|Whiterun[A-Z ]|Markarth|Riften|RavenRock|DLC2RR|DaintySload")]
    private static partial Regex ImportHub();

    private static Regex Rule(string pattern) => new(pattern, RegexOptions.Compiled);

    private IEnumerable<LocationInfo> Chain(FormKey? start)
    {
        for (var key = start; key is { } at && _world.Locations.TryGetValue(at, out var location); key = location.Parent)
        {
            yield return location;
        }
    }

    private static string? HoldOf(IEnumerable<LocationInfo> chain) => chain.Select(l => Holds.GetValueOrDefault(l.EditorId)).FirstOrDefault(h => h is not null);

    private string Nearest(CellInfo cell)
    {
        var (x, y) = cell.Grid ?? default;
        return _landmarks.MinBy(l => ((l.X - x) * (l.X - x)) + ((l.Y - y) * (l.Y - y))).Hold;
    }

    /// <summary>Suit les portes depuis Bordeciel. Un monde extérieur entre en entier dès qu'une de ses cases est jointe.</summary>
    private void Explore()
    {
        var byWorld = _world.Cells.Values.Where(c => c.Worldspace is not null).ToLookup(c => c.Worldspace!.Value);
        var worlds = new HashSet<FormKey>();
        var pending = new Stack<CellInfo>(byWorld[Tamriel].Take(1));
        while (pending.TryPop(out var cell))
        {
            if (!_reachable.Add(cell.Key))
            {
                continue;
            }

            foreach (var next in cell.DoorsTo)
            {
                pending.Push(_world.Cells[next]);
            }

            if (cell.Worldspace is { } space && worlds.Add(space))
            {
                foreach (var next in byWorld[space])
                {
                    pending.Push(next);
                }
            }
        }
    }
}
