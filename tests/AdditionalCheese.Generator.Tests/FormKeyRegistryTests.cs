using AdditionalCheese.Generator.Plugin;

namespace AdditionalCheese.Generator.Tests;

public sealed class FormKeyRegistryTests : IDisposable
{
    private readonly string _path = Path.Combine(Path.GetTempPath(), $"ace-{Guid.NewGuid():N}.json");

    [Fact]
    public void Un_FormID_attribue_survit_au_rechargement_et_aux_ajouts()
    {
        var first = FormKeyRegistry.Load(_path, PluginContext.ModKey);
        var kept = first.For("zeta");
        first.Save();

        var second = FormKeyRegistry.Load(_path, PluginContext.ModKey);
        var added = second.For("alpha");

        Assert.Equal(FormKeyRegistry.First, kept.ID);
        Assert.Equal(kept, second.For("zeta"));
        Assert.Equal(kept.ID + 1, added.ID);
    }

    [Fact]
    public void Un_FormID_retire_n_est_jamais_reattribue()
    {
        var first = FormKeyRegistry.Load(_path, PluginContext.ModKey);
        first.For("ancien");
        first.Save();

        var second = FormKeyRegistry.Load(_path, PluginContext.ModKey);

        Assert.NotEqual(FormKeyRegistry.First, second.For("nouveau").ID);
    }

    public void Dispose() => File.Delete(_path);
}
