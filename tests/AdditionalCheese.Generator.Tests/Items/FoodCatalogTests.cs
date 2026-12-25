using AdditionalCheese.Generator.Catalog;
using AdditionalCheese.Generator.Modules.Items;

namespace AdditionalCheese.Generator.Tests.Items;

public sealed class FoodCatalogTests
{
    private const string Drawback = "contrepartie";

    private static readonly CheeseCatalog Cheeses = CheeseCatalog.Load(RepoPaths.Locate());
    private static readonly FoodCatalog Foods = FoodCatalog.Load(RepoPaths.Locate());

    private static readonly IReadOnlyList<(Cheese Cheese, CheeseVariant Variant, ServingSheet Serving)> Servings =
        [.. from cheese in Cheeses.Cheeses from variant in cheese.Variants select (cheese, variant, Foods.Serving(cheese, variant))];

    [Fact]
    public void Chaque_modele_a_sa_fiche_et_aucune_fiche_n_est_sans_modele()
    {
        Assert.All(Cheeses.Cheeses, c => Assert.Equal(c.Variants, Foods.Foods[c.Id].Servings.Keys.Order()));
    }

    [Fact]
    public void Deux_fromages_n_ont_jamais_la_meme_signature()
    {
        var signatures = Cheeses.Cheeses.Select(c => string.Join('+', Foods.Serving(c, CheeseVariant.Whole).Doses.Select(d => d.Effect).Order()));

        Assert.Equal(Cheeses.Cheeses.Count, signatures.Distinct().Count());
    }

    [Fact]
    public void Tous_les_profils_et_tous_les_noms_sont_distincts()
    {
        Assert.Equal(Servings.Count, Servings.Select(s => $"{s.Serving.Health}|{string.Join('|', s.Serving.Doses)}").Distinct().Count());
        Assert.Equal(Servings.Count, Servings.Select(s => s.Serving.Name).Distinct().Count());
        Assert.All(Cheeses.Cheeses, c => Assert.Equal(c.Name, Foods.Serving(c, CheeseVariant.Whole).Name));
    }

    [Fact]
    public void Une_signature_a_un_ou_deux_bienfaits_et_au_plus_une_contrepartie()
    {
        Assert.All(Servings, s =>
        {
            var drawbacks = s.Serving.Doses.Count(d => Foods.Effects[d.Effect].Family == Drawback);
            Assert.InRange(s.Serving.Doses.Count - drawbacks, 1, 2);
            Assert.InRange(drawbacks, 0, 1);
        });
    }

    [Fact]
    public void Aucun_effet_n_est_orphelin_ni_dominant()
    {
        var uses = Cheeses.Cheeses.SelectMany(c => Foods.Serving(c, CheeseVariant.Whole).Doses).CountBy(d => d.Effect).ToDictionary();

        Assert.Equal(Foods.Effects.Keys.Order(), uses.Keys.Order());
        Assert.All(uses, u => Assert.InRange(u.Value, 2, Cheeses.Cheeses.Count * 15 / 100));
        Assert.All(Foods.Effects.Values, e => Assert.Contains(e.Family, Foods.Families.Keys));
    }

    /// <summary>
    /// Bornes tirées du jeu : 15 de santé pour une meule vanilla, 25 points pendant 720 s pour un ragoût, 20 à 25 % pour une
    /// potion de premier rang, 2 de poids pour une meule.
    /// </summary>
    [Fact]
    public void Un_fromage_reste_un_aliment()
    {
        Assert.All(Servings, s =>
        {
            Assert.InRange(s.Serving.Health, 1, 40);
            Assert.InRange(s.Serving.Weight, 0.1f, 6f);
            Assert.InRange(s.Serving.Value, 2u, 80u);
            Assert.All(s.Serving.Doses.Where(d => d.Duration > 0), d => Assert.InRange(d.Duration, 45, 720));
            Assert.All(s.Serving.Doses.Where(d => Foods.Effects[d.Effect].ActorValue is not null), d => Assert.InRange(d.Magnitude, 1, 50));
        });
    }

    /// <summary>La plus grosse coupe est la mieux dosée ; pour deux fromages, c'est la part et non l'entamé.</summary>
    [Fact]
    public void L_entier_vaut_mieux_que_ses_coupes()
    {
        foreach (var cheese in Cheeses.Cheeses)
        {
            var ranked = cheese.Variants.Select(v => Foods.Serving(cheese, v)).OrderByDescending(s => s.Value).ToList();
            Assert.Same(Foods.Serving(cheese, CheeseVariant.Whole), ranked[0]);
            foreach (var (larger, smaller) in ranked.Zip(ranked.Skip(1)))
            {
                Assert.True(larger.Weight > smaller.Weight && larger.Value > smaller.Value && larger.Health > smaller.Health, smaller.Name);
                Assert.All(smaller.Doses, d =>
                {
                    var reference = larger.Doses.Single(l => l.Effect == d.Effect);
                    Assert.True(d.Magnitude <= reference.Magnitude && (d.Duration < reference.Duration || d.Duration == 0), smaller.Name);
                });
            }
        }
    }
}
