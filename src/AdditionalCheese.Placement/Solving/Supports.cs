using System.Text.RegularExpressions;
using AdditionalCheese.Placement.World;

namespace AdditionalCheese.Placement.Solving;

/// <summary>
/// Ce qui a le droit de porter un fromage : un meuble où l'on mange, vend ou range des vivres. La liste est fermée : un décor
/// inconnu est refusé, même plat et à bonne hauteur, sinon des fromages finissent sur des marches, des murets et des toits.
/// </summary>
internal static partial class Supports
{
    /// <summary>Nom noté pour un fromage posé sur le relief.</summary>
    public const string Land = "LAND";

    /// <summary>Usage du meuble d'après son EditorID ; nul si ce n'en est pas un.</summary>
    public static SurfaceKind? KindOf(string editorId) => editorId switch
    {
        _ when Never().IsMatch(editorId) => null,
        _ when Stall().IsMatch(editorId) => SurfaceKind.Etal,
        _ when Shelf().IsMatch(editorId) => SurfaceKind.Etagere,
        _ when Storage().IsMatch(editorId) => SurfaceKind.Tonneau,
        _ when Table().IsMatch(editorId) => SurfaceKind.Table,
        _ => null,
    };

    /// <summary>Usage du meuble là où il se trouve ; nul si rien ne doit y être posé.</summary>
    public static SurfaceKind? KindOf(string editorId, PlaceKind place) => KindOf(editorId) switch
    {
        SurfaceKind.Table when place == PlaceKind.Marche => SurfaceKind.Etal,
        null when IsFloor(editorId) && AllowsFloor(place) => SurfaceKind.Sol,
        var kind => kind,
    };

    /// <summary>Vrai si l'objet peut porter un fromage posé sur une surface de ce type.</summary>
    public static bool Carries(Solid solid, SurfaceKind surface) =>
        IsFixed(solid) && (surface == SurfaceKind.Sol ? IsFloor(NameOf(solid)) : KindOf(NameOf(solid)) is not null);

    /// <summary>Vrai pour un objet immobile, présent quoi qu'il arrive, sans quête attachée ni feu dessous.</summary>
    public static bool IsFixed(Solid solid) =>
        solid.Thing is null ||
        (!solid.IsLoose && !Hot().IsMatch(NameOf(solid)) && !solid.Thing.Has(ThingTraits.Disabled | ThingTraits.EnableParent | ThingTraits.Scripted) &&
         (solid.Source!.Signature == "Static" || Storage().IsMatch(NameOf(solid)) ||
          (solid.Source.Signature == "Furniture" && NameOf(solid).Contains("Table", StringComparison.Ordinal))));

    /// <summary>Vrai pour un étal ou une table, qui appellent des vivres même vides ; un tonneau, un socle ou une charrette à bras n'en porte que si le décor en a déjà mis.</summary>
    public static bool InvitesFood(string editorId) =>
        KindOf(editorId) is SurfaceKind.Etal or SurfaceKind.Table && !Bearer().IsMatch(editorId);

    /// <summary>Comptoirs et bars, montés bout à bout.</summary>
    public static bool IsSegment(string editorId) => Segment().IsMatch(editorId);

    public static bool IsStorage(string editorId) => Storage().IsMatch(editorId);

    public static bool IsStall(string editorId) => KindOf(editorId) == SurfaceKind.Etal;

    public static string NameOf(Solid solid) => solid.Source?.EditorId ?? Land;

    /// <summary>Un campement de brigands ou une ruine laisse parfois ses vivres par terre ; ailleurs, le sol n'est jamais un support.</summary>
    private static bool AllowsFloor(PlaceKind place) => place is PlaceKind.Ruine or PlaceKind.Repaire;

    private static bool IsFloor(string editorId) => editorId == Land || Floor().IsMatch(editorId);

    [GeneratedRegex("Stable|FarmTableBench|Chair|Coffin|Altar|Crafting|Candle|Marker|Wheel|Canopy|Roof|StallTop|Rain|Oil|Blood|Rubble|Broken|1stPerson", RegexOptions.IgnoreCase)]
    private static partial Regex Never();

    [GeneratedRegex("Counter|Bar(Straight|Corner|Left|Right)")]
    private static partial Regex Segment();

    [GeneratedRegex("Pedestal|HandCart")]
    private static partial Regex Bearer();

    [GeneratedRegex("MarketStall|MarketStand|VendorCart|HandCart")]
    private static partial Regex Stall();

    [GeneratedRegex("Shelf|Cupboard|Dresser|Wardrobe|EndTable|Bookcase", RegexOptions.IgnoreCase)]
    private static partial Regex Shelf();

    [GeneratedRegex("Barrel|Crate|Keg|Cask", RegexOptions.IgnoreCase)]
    private static partial Regex Storage();

    [GeneratedRegex("Table|Counter|Bar(Straight|Corner|Left|Right)|Desk|Workbench|SideBoard|Pedestal|ChoppingBlock", RegexOptions.IgnoreCase)]
    private static partial Regex Table();

    [GeneratedRegex("Rug|Pelt|Hay|Floor|Planks")]
    private static partial Regex Floor();

    [GeneratedRegex("Hearth|FirePit|FirePlace|Campfire|Forge|Oven|Cook|Brazier", RegexOptions.IgnoreCase)]
    private static partial Regex Hot();
}
