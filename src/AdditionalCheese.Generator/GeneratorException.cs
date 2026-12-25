namespace AdditionalCheese.Generator;

/// <summary>Erreur attendue (donnée ou environnement) : affichée sans trace d'appel.</summary>
internal sealed class GeneratorException(string message) : Exception(message);
