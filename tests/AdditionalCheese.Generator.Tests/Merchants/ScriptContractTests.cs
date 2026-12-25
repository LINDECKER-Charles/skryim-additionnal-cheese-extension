using System.Text;
using System.Text.RegularExpressions;
using AdditionalCheese.Generator.Modules.Merchants;
using AdditionalCheese.Generator.Plugin;
using Mutagen.Bethesda.Skyrim;

namespace AdditionalCheese.Generator.Tests.Merchants;

/// <summary>Ce que les scripts supposent des enregistrements, et réciproquement : rien d'autre ne le vérifie avant le jeu.</summary>
public sealed partial class ScriptContractTests(MerchantFixture fixture)
{
    private const int Budget = 170;

    private static readonly string Root = RepoPaths.Locate().Root;

    [Theory]
    [InlineData("ACE_MerchantQuest", MerchantsModule.ControllerScript)]
    [InlineData("ACE_ConfigQuest", MerchantsModule.MenuScript)]
    public void Chaque_propriete_du_script_est_liee_a_un_enregistrement_du_bon_type(string questId, string script)
    {
        var quest = fixture.Record<IQuestGetter>(questId);
        var bound = quest.VirtualMachineAdapter!.Scripts.Single(s => s.Name == script).Properties;
        var declared = Property().Matches(Source(script)).ToDictionary(m => m.Groups["name"].Value, m => m.Groups["type"].Value);

        Assert.Equal(declared.Keys.Order(), bound.Select(p => p.Name).Where(n => n != "ModName").Order());
        Assert.All(bound.OfType<IScriptObjectPropertyGetter>(), p => Assert.Equal(declared[p.Name], PapyrusType(p, script)));
    }

    [Fact]
    public void Les_quetes_demarrent_seules_et_suivent_le_joueur() => Assert.All(fixture.Context.Mod.Quests, quest =>
    {
        Assert.True(quest.Flags.HasFlag(Quest.Flag.StartGameEnabled));
        var alias = Assert.Single(quest.Aliases);
        Assert.Equal("000014:Skyrim.esm", alias.ForcedReference.FormKey.ToString());
        var script = Assert.Single(quest.VirtualMachineAdapter!.Aliases);
        Assert.Equal((quest.FormKey, (short)alias.ID), (script.Property.Object.FormKey, script.Property.Alias));
    });

    [Fact]
    public void Les_listes_suivent_l_ordre_que_le_script_attend()
    {
        var holds = fixture.List("ACE_HoldLocations").Count;

        Assert.Equal((holds + 1) * 4, fixture.List("ACE_StockIndex_Local").Count);
        Assert.Equal(holds * 4, fixture.List("ACE_StockIndex_Near").Count);
        Assert.Equal(4, fixture.List("ACE_StockIndex_Far").Count);
        Assert.Equal(holds + 1, fixture.List("ACE_StockIndex_Herbs").Count);
        Assert.Equal(holds + 1, fixture.List("ACE_Terroirs").Count);
        Assert.Equal(holds + 1, fixture.List("ACE_MerchantsByHold").Count);
        Assert.Equal(fixture.Catalog.Types.Count, fixture.List("ACE_MerchantsByType").Count);
        Assert.Equal(TerroirRules.Caravan, fixture.Context.Catalog.Holds.Keys.Last());
        Assert.Equal(fixture.Items.Keys.Order(), fixture.List("ACE_AllCheeses").Order());
        Assert.Empty(fixture.List("ACE_Nothing"));
        Assert.All(fixture.Context.Mod.FormLists, l => Assert.Equal(l.Items.Count, l.Items.Select(i => i.FormKey).Distinct().Count()));
    }

    [Fact]
    public void Chaque_marchand_est_classe_une_seule_fois_par_type_et_par_terroir() => Assert.All((string[])["ACE_MerchantsByType", "ACE_MerchantsByHold"], index =>
    {
        var classed = fixture.List(index).SelectMany(g => fixture.Context.Mod.FormLists[g].Items.Select(i => i.FormKey)).ToList();

        Assert.Equal(classed.Distinct(), classed);
        Assert.Equal(fixture.Catalog.Merchants.Select(m => m.Faction).Distinct().Count(), classed.Count);
    });

    [Fact]
    public void Un_marchand_d_un_autre_mod_se_retrouve_par_son_jeton()
    {
        var foreign = fixture.Catalog.Merchants.Where(m => m.IsForeign).ToList();
        var tokens = fixture.List("ACE_MerchantsForeign").Select(k => fixture.Context.Mod.MiscItems[k]).ToList();

        Assert.Equal(foreign.Select(m => ((string)m.Faction.ModKey.FileName, m.Faction.ID)), tokens.Select(t => (t.Name!.String!, t.Value)));
        Assert.InRange(tokens.Count, 0, 64);
        Assert.All(foreign.Zip(tokens), pair =>
        {
            Assert.Contains(pair.Second.FormKey, fixture.List($"ACE_Merchants_{pair.First.Terroir}"));
            Assert.Contains(pair.Second.FormKey, fixture.List($"ACE_Merchants_{pair.First.Type}"));
        });
    }

    [Fact]
    public void Les_constantes_du_script_sont_celles_du_catalogue()
    {
        var source = Source("ACE_Assortment");
        var types = fixture.Catalog.Types;

        Assert.Equal(types.Select(t => $"\"{t.Id}\""), Table(source, "TypeId"));
        Assert.Equal(types.SelectMany(t => t.Draws).Select(d => d.ToString()), Table(source, "Draws"));
        Assert.Equal(types.Select(t => t.WholeShare.ToString()), Table(source, "WholeShare"));
        Assert.Equal(types.Select(t => t.FineBonus.ToString()), Table(source, "FineBonus"));
        Assert.Equal(types.Select(t => t.ImportBonus.ToString()), Table(source, "ImportBonus"));
        Assert.Equal(types.Select(t => t.HerbShare.ToString()), Table(source, "HerbShare"));
        Assert.Equal(types.Select(t => t.FullTerroir ? "true" : "false"), Table(source, "HasFullTerroir"));
        Assert.All(types, t => Assert.Equal(types[0].Draws.Count, t.Draws.Count));
        Assert.Contains($"DefaultQuantity() Global\n\tReturn {fixture.Catalog.Defaults.Quantity}\n", source);
        Assert.Contains($"DefaultImport() Global\n\tReturn {fixture.Catalog.Defaults.Import}\n", source);
        Assert.Contains($"DefaultFine() Global\n\tReturn {fixture.Catalog.Defaults.Fine}\n", source);
    }

    [Theory]
    [InlineData("ENGLISH")]
    [InlineData("FRENCH")]
    public void Chaque_cle_du_menu_est_traduite(string language)
    {
        var file = Path.Combine(Root, "interface", "translations", $"AdditionalCheese_{language}.txt");
        Assert.Equal([0xFF, 0xFE], File.ReadAllBytes(file).Take(2));
        var translated = File.ReadAllLines(file, Encoding.Unicode).Select(l => l.Split('\t')).ToDictionary(p => p[0], p => p[1]);
        var used = TranslationKey().Matches(Source(MerchantsModule.MenuScript)).Select(m => m.Value).Where(k => !k.EndsWith('_'))
            .Concat(fixture.Catalog.Types.Select(t => $"$ACE_Type_{t.Id}"))
            .Concat(fixture.Catalog.Types[0].Draws.Select((_, level) => $"$ACE_Quantity_{level}"));

        Assert.Equal(used.Distinct().Order(), translated.Keys.Order());
        Assert.All(translated.Values, Assert.NotEmpty);
    }

    [Fact]
    public void Le_module_tient_dans_son_budget_de_FormID() =>
        Assert.InRange(fixture.Context.Mod.EnumerateMajorRecords().Count(), 1, Budget);

    private static string Source(string script) => File.ReadAllText(Path.Combine(Root, "papyrus", "source", $"{script}.psc")).ReplaceLineEndings("\n");

    private static IEnumerable<string> Table(string source, string function)
    {
        var body = Regex.Match(source, $@"Function {function}\([^)]*\) Global\n(.*?)EndFunction", RegexOptions.Singleline).Groups[1].Value;
        return Regex.Matches(body, @"values\[\d+\] = (\S+)").Select(m => m.Groups[1].Value);
    }

    private string PapyrusType(IScriptObjectPropertyGetter property, string owner) =>
        fixture.Context.Mod.EnumerateMajorRecords().Single(r => r.FormKey == property.Object.FormKey) switch
        {
            IFormListGetter => "FormList",
            IGlobalGetter => "GlobalVariable",
            IMiscItemGetter => "MiscObject",
            IQuestGetter when owner == MerchantsModule.MenuScript => MerchantsModule.ControllerScript,
            var other => other.Registration.Name,
        };

    [GeneratedRegex(@"^(?<type>\w+) Property (?<name>\w+) Auto\s*$", RegexOptions.Multiline)]
    private static partial Regex Property();

    [GeneratedRegex(@"\$ACE_\w+")]
    private static partial Regex TranslationKey();
}
