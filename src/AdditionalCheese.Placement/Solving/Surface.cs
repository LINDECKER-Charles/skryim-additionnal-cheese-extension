using System.Numerics;
using AdditionalCheese.Placement.World;
using Mutagen.Bethesda.Plugins;

namespace AdditionalCheese.Placement.Solving;

/// <summary>Meuble porteur, qui décide de la composition : planche à découper, réserve, étal…</summary>
internal enum SurfaceKind
{
    Table,
    Etagere,
    Tonneau,
    Etal,
    Sol,
}

/// <summary>Aliment ou couvert posé bien à plat : la preuve qu'on mange ou qu'on stocke ici.</summary>
internal sealed record Anchor(FormKey Key, Vector3 Contact, FormKey? Owner, int? OwnerRank);

/// <summary>Plan horizontal d'un meuble, avec les ancres qui s'y trouvent. Positions en repère monde.</summary>
internal sealed record Surface(Site Site, SurfaceKind Kind, string SupportName, float SupportYaw, IReadOnlyList<Anchor> Anchors)
{
    /// <summary>Origine du repère local des calculs.</summary>
    public Vector3 Origin => Anchors[0].Contact;
}
