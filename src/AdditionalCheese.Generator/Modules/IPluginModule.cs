using AdditionalCheese.Generator.Plugin;

namespace AdditionalCheese.Generator.Modules;

/// <summary>Une famille d'enregistrements, écrite à partir de ses propres données de <c>catalog/</c>.</summary>
internal interface IPluginModule
{
    void Apply(PluginContext context);
}
