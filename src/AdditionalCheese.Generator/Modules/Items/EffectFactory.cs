using AdditionalCheese.Generator.Plugin;
using Mutagen.Bethesda;
using Mutagen.Bethesda.Plugins;
using Mutagen.Bethesda.Skyrim;

namespace AdditionalCheese.Generator.Modules.Items;

/// <summary>Crée à la demande les effets magiques, avec les mots-clés et perks dont ils dépendent.</summary>
internal sealed class EffectFactory(PluginContext context, FoodCatalog catalog)
{
    /// <summary>Objet affiché dans le menu des effets actifs, commun à tous les effets d'aliments et de potions vanilla.</summary>
    private static readonly FormKey MenuObject = FormKey.Factory("0435A5:Skyrim.esm");

    /// <summary>Perk ou lumière : sans valeur à comparer, le dernier effet mangé dissipe celui du même mot-clé.</summary>
    private const MagicEffect.Flag Replacing = MagicEffect.Flag.NoMagnitude | MagicEffect.Flag.DispelWithKeywords;

    private readonly Dictionary<string, FormKey> _effects = [];
    private readonly Dictionary<string, FormKey> _keywords = [];

    public FormKey For(string id)
    {
        if (!_effects.TryGetValue(id, out var key))
        {
            var sheet = catalog.Effects.GetValueOrDefault(id) ?? throw new GeneratorException($"Effet inconnu : {id}");
            _effects[id] = key = sheet.Vanilla is { } vanilla ? FormKey.Factory(vanilla) : Create(id, sheet);
        }

        return key;
    }

    private FormKey Create(string id, EffectSheet sheet)
    {
        var editorId = sheet.EditorId ?? throw new GeneratorException($"L'effet {id} n'a pas d'EditorID.");
        var effect = new MagicEffect(context.Registry.For(editorId), SkyrimRelease.SkyrimSE)
        {
            EditorID = editorId,
            Name = sheet.Name,
            Description = sheet.Description,
            CastType = CastType.FireAndForget,
            TargetType = TargetType.Self,
            Flags = MagicEffect.Flag.Recover | MagicEffect.Flag.NoArea,
        };
        effect.MenuDisplayObject.SetTo(MenuObject);
        if (sheet.Keyword is { } keyword)
        {
            effect.Keywords = [Keyword(keyword).ToLink<IKeywordGetter>()];
        }

        if (sheet.ActorValue is { } value)
        {
            ModifyValue(effect, Enum.Parse<ActorValue>(value), sheet.Detrimental);
        }
        else if (sheet.Vision is { } vision)
        {
            NightVision.Attach(context, effect, vision);
        }
        else if (sheet.Perk is { } perk)
        {
            effect.Archetype = new MagicEffectArchetype(MagicEffectArchetype.TypeEnum.Script);
            effect.Flags |= Replacing;
            effect.PerkToApply.SetTo(Perk(perk, sheet.Name));
        }
        else if (sheet.Light is { } light)
        {
            var archetype = new MagicEffectLightArchetype();
            archetype.Association.SetTo(FormKey.Factory(light.Source));
            effect.Archetype = archetype;
            effect.HitEffectArt.SetTo(FormKey.Factory(light.Art));
            effect.Flags |= Replacing | MagicEffect.Flag.FXPersist;
        }
        else
        {
            throw new GeneratorException($"L'effet {id} n'a aucune mécanique.");
        }

        context.Mod.MagicEffects.Add(effect);
        return effect.FormKey;
    }

    /// <summary>
    /// Entre effets de même mot-clé, seul le plus fort agit : remanger, ou mêler entier, entamé et part, ne cumule rien.
    /// Les mots-clés <c>MagicAlch*</c> vanilla étendent la règle aux potions du même genre.
    /// </summary>
    private static void ModifyValue(MagicEffect effect, ActorValue value, bool detrimental)
    {
        var archetype = new MagicEffectPeakValueModArchetype { ActorValue = value };
        archetype.Association.SetTo(effect.Keywords!.Single());
        effect.Archetype = archetype;
        effect.Flags |= MagicEffect.Flag.PowerAffectsMagnitude;
        if (detrimental)
        {
            effect.Flags |= MagicEffect.Flag.Detrimental;
        }
    }

    /// <summary>Mot-clé vanilla (FormKey), ou mot-clé du mod (EditorID) quand le jeu n'en a pas pour cette valeur.</summary>
    private FormKey Keyword(string reference)
    {
        if (reference.Contains(':'))
        {
            return FormKey.Factory(reference);
        }

        if (!_keywords.TryGetValue(reference, out var key))
        {
            _keywords[reference] = key = context.Registry.For(reference);
            context.Mod.Keywords.Add(new Keyword(key, SkyrimRelease.SkyrimSE) { EditorID = reference });
        }

        return key;
    }

    private FormKey Perk(PerkSheet sheet, string name)
    {
        var entry = new PerkEntryPointModifyValue
        {
            EntryPoint = Enum.Parse<APerkEntryPointEffect.EntryType>(sheet.EntryPoint),
            Modification = PerkEntryPointModifyValue.ModificationType.Multiply,
            Value = sheet.Factor,
            PerkConditionTabCount = sheet.TabCount,
        };
        if (sheet.Keyword is { } keyword)
        {
            var target = new HasKeywordConditionData();
            target.Keyword.Link.SetTo(FormKey.Factory(keyword));
            entry.Conditions.Add(new PerkCondition
            {
                RunOnTabIndex = sheet.Tab,
                Conditions = [new ConditionFloat { CompareOperator = CompareOperator.EqualTo, ComparisonValue = 1, Data = target }],
            });
        }

        var perk = new Perk(context.Registry.For(sheet.EditorId), SkyrimRelease.SkyrimSE)
        {
            EditorID = sheet.EditorId,
            Name = name,
            NumRanks = 1,
            Playable = false,
            Hidden = true,
            Effects = [entry],
        };
        context.Mod.Perks.Add(perk);
        return perk.FormKey;
    }
}
