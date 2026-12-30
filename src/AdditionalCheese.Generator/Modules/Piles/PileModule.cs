using AdditionalCheese.Generator.Modules.Placement;
using AdditionalCheese.Generator.Plugin;
using Mutagen.Bethesda;
using Mutagen.Bethesda.Plugins;
using Mutagen.Bethesda.Skyrim;
using Mutagen.Bethesda.Strings;

namespace AdditionalCheese.Generator.Modules.Piles;

/// <summary>Quelques tas de fromages oubliés par Shéogorath au fond des donjons, et le mot qu'il laisse à côté.</summary>
internal sealed class PileModule : IPluginModule
{
    /// <summary>« Don't Havok Settle » : l'objet attend d'être touché pour obéir à la physique. Sans lui, le tas s'écroulerait à l'entrée du joueur.</summary>
    public const int DontSettle = 0x20000000;

    private const string NoteModel = @"Clutter\Books\Note02.nif";
    private const string LineBreak = "\r\n\r\n";

    private static readonly FormKey NoteCloseUp = FormKey.Factory("01541B:Skyrim.esm");
    private static readonly FormKey NoteSound = FormKey.Factory("0C7A54:Skyrim.esm");
    private static readonly FormKey VendorItemBook = FormKey.Factory("0937A2:Skyrim.esm");

    public void Apply(PluginContext context)
    {
        var poses = PileCatalog.Poses(context.Paths).ToLookup(p => p.Pile);
        foreach (var pile in PileCatalog.Load(context.Paths))
        {
            var note = Note(context, pile);
            var cell = ParentCells.Of(context, pile.Cell);
            cell.Temporary.AddRange(poses[pile.Id].Select((p, rank) => Reference(context, p, rank, note)));
        }
    }

    private static PlacedObject Reference(PluginContext context, PilePose pose, int rank, FormKey note)
    {
        var reference = ParentCells.Reference(context, $"tas/{pose.Pile}/{(pose.Cheese is null ? "mot" : rank)}", pose.Position, pose.Rotation);
        reference.Base.SetTo(pose.Cheese is null ? note : context.Item(pose.Cheese, pose.Variant));
        reference.MajorRecordFlagsRaw |= DontSettle;
        return reference;
    }

    private static FormKey Note(PluginContext context, Pile pile)
    {
        var editorId = $"ACE_Note_{pile.Id}";
        var note = new Book(context.Registry.For(editorId), SkyrimRelease.SkyrimSE)
        {
            EditorID = editorId,
            Name = Translated(pile.Note.Title, t => t),
            BookText = Translated(pile.Note.Text, lines => $"<font face='$HandwrittenFont'>{string.Join(LineBreak, lines)}</font>"),
            Model = new Model { File = NoteModel },
            Teaches = new BookTeachesNothing(),
            Keywords = [VendorItemBook.ToLink<IKeywordGetter>()],
        };
        note.InventoryArt.SetTo(NoteCloseUp);
        note.PickUpSound.SetTo(NoteSound);
        context.Mod.Books.Add(note);
        return note.FormKey;
    }

    private static TranslatedString Translated<T>(IReadOnlyDictionary<Language, T> texts, Func<T, string> write)
    {
        var translated = new TranslatedString(Language.English, write(texts[Language.English]));
        foreach (var (language, text) in texts)
        {
            translated.Set(language, write(text));
        }

        return translated;
    }
}
