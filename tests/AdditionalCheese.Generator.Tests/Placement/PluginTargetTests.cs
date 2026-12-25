using AdditionalCheese.Generator.Plugin;

namespace AdditionalCheese.Generator.Tests.Placement;

/// <summary>Contrat de compatibilité des trois plugins produits.</summary>
public sealed class PluginTargetTests
{
    [Fact]
    public void Le_plugin_principal_ne_depend_que_du_jeu()
    {
        Assert.Equal(PluginContext.OfficialMasters, PluginTarget.Main.AllowedMasters);
        Assert.Empty(PluginTarget.Main.LoadsAfter);
        Assert.True(PluginTarget.Main.IsMaster);
    }

    [Theory]
    [InlineData("jk", "JKs Skyrim.esp", false)]
    [InlineData("ussep", "unofficial skyrim special edition patch.esp", true)]
    public void Un_patch_se_charge_apres_le_mod_et_le_plugin_qu_il_accorde(string name, string thirdParty, bool master)
    {
        var target = PluginTarget.Parse(name);
        Assert.Equal([PluginTarget.Main.ModKey.FileName.String, thirdParty], target.LoadsAfter.Select(m => m.FileName.String));
        Assert.Equal(master, target.IsMaster);
        Assert.NotEqual(PluginTarget.Main.RegistryFile, target.RegistryFile);
    }

    [Fact]
    public void Un_patch_sans_son_plugin_tiers_est_refuse() => Assert.Throws<GeneratorException>(
        () => new PluginContext(PluginTarget.JksSkyrim, RepoPaths.Locate(), "", "", "", []));

    [Fact]
    public void Une_cible_inconnue_est_refusee() => Assert.Throws<GeneratorException>(() => PluginTarget.Parse("autre"));
}
