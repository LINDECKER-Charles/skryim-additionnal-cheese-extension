using Mutagen.Bethesda.Skyrim;

namespace AdditionalCheese.Generator.Plugin;

/// <summary>
/// Compare les champs propres de deux versions d'une cellule ou d'un monde, sans leurs enfants ni ce qui n'a pas d'effet en jeu
/// (dates d'édition, compression, octets de remplissage, ordre des régions).
/// </summary>
internal static class ParentComparer
{
    private const int Compressed = 0x0004_0000;
    private const uint QuadrantFlags = 0xF;

    private static readonly Cell.TranslationMask CellFields = new(defaultOn: true)
    {
        Persistent = false,
        Temporary = false,
        NavigationMeshes = false,
        Landscape = false,
        Timestamp = false,
        UnknownGroupData = false,
        PersistentTimestamp = false,
        PersistentUnknownGroupData = false,
        TemporaryTimestamp = false,
        TemporaryUnknownGroupData = false,
        VersionControl = false,
        Version2 = false,
        FormVersion = false,
        MajorRecordFlagsRaw = false,
        SkyrimMajorRecordFlags = false,
        Grid = new CellGrid.TranslationMask(defaultOn: false, onOverall: false),
        Regions = false,
    };

    private static readonly Worldspace.TranslationMask WorldFields = new(defaultOn: true)
    {
        SubCells = false,
        TopCell = false,
        SubCellsTimestamp = false,
        SubCellsUnknown = false,
        OffsetData = false,
        LargeReferences = false,
        VersionControl = false,
        Version2 = false,
        FormVersion = false,
        MajorRecordFlagsRaw = false,
        SkyrimMajorRecordFlags = false,
    };

    public static bool Same(ICellGetter a, ICellGetter b) =>
        a.Equals(b, CellFields) &&
        SameRules(a, b) &&
        a.WaterHeight == b.WaterHeight &&
        (a.Regions ?? []).Select(r => r.FormKey).ToHashSet().SetEquals((b.Regions ?? []).Select(r => r.FormKey));

    /// <summary>
    /// Ce qui change la partie et pas seulement l'ambiance : propriété, niveau des ennemis, appartenance à un lieu, réinitialisation.
    /// </summary>
    public static bool SameRules(ICellGetter a, ICellGetter b) =>
        a.Owner.FormKeyNullable == b.Owner.FormKeyNullable &&
        a.FactionRank == b.FactionRank &&
        a.LockList.FormKeyNullable == b.LockList.FormKeyNullable &&
        a.EncounterZone.FormKeyNullable == b.EncounterZone.FormKeyNullable &&
        a.Location.FormKeyNullable == b.Location.FormKeyNullable &&
        a.Flags == b.Flags &&
        Flags(a) == Flags(b) &&
        a.Grid?.Point == b.Grid?.Point &&
        ((uint)(a.Grid?.Flags ?? 0) & QuadrantFlags) == ((uint)(b.Grid?.Flags ?? 0) & QuadrantFlags);

    public static bool Same(IWorldspaceGetter a, IWorldspaceGetter b) => a.Equals(b, WorldFields) && Flags(a) == Flags(b);

    private static int Flags(ISkyrimMajorRecordGetter record) => record.MajorRecordFlagsRaw & ~Compressed;
}
