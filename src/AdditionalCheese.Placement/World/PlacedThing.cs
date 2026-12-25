using System.Numerics;
using Mutagen.Bethesda.Plugins;

namespace AdditionalCheese.Placement.World;

/// <summary>Objet de base dont le modèle peut porter ou gêner un fromage.</summary>
internal sealed record BaseObject(FormKey Key, string Signature, string EditorId, string? Model);

/// <summary>Référence posée, telle que la laisse le dernier plugin qui la touche.</summary>
internal sealed record PlacedThing(
    FormKey Key,
    FormKey Base,
    FormKey Cell,
    Vector3 Position,
    Vector3 Rotation,
    float Scale,
    FormKey? Owner,
    int? OwnerRank,
    ThingTraits Traits)
{
    public bool Has(ThingTraits traits) => (Traits & traits) != 0;

    public Matrix4x4 ToWorld(Vector3 origin) => Convention.ToWorld(Rotation, Scale, Position - origin);
}

[Flags]
internal enum ThingTraits
{
    None = 0,
    Disabled = 1,
    EnableParent = 2,
    Scripted = 4,
    Linked = 8,
    Persistent = 16,
}

/// <summary>Convention de rotation des références de Skyrim, étalonnée sur les 1900 fromages vanilla : c'est elle qui les pose
/// sur leur meuble, y compris les 157 inclinés sur deux axes.</summary>
internal static class Convention
{
    public static Matrix4x4 ToWorld(Vector3 rotation, float scale, Vector3 position) =>
        Matrix4x4.CreateScale(scale) *
        Matrix4x4.CreateRotationZ(-rotation.Z) *
        Matrix4x4.CreateRotationY(-rotation.Y) *
        Matrix4x4.CreateRotationX(-rotation.X) *
        Matrix4x4.CreateTranslation(position);
}
