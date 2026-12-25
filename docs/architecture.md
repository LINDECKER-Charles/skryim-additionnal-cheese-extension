# Architecture du plugin

`AdditionalCheese.esp` est généré : on ne l'édite jamais à la main. Les données vivent dans `catalog/`, un générateur C# (Mutagen)
les transforme en enregistrements, un module par famille.

```
catalog/cheeses.json ─┐
catalog/terroir.json ─┼─► Items      ◄── catalog/effets.json      ALCH, MGEF
catalog/mesures.json ─┤
catalog/exclus.json ──┼─► Merchants  ◄── catalog/marchands.json   LVLI, GLOB, FLST, QUST (scripts dans papyrus/)
                      └─► Placement  ◄── catalog/placements.json  REFR
```

```
dotnet run --project src/AdditionalCheese.Generator            # écrit dist/Data/AdditionalCheese.esp
dotnet test --solution AdditionalCheese.slnx
```

## Règles

- **Masters** : Skyrim, Update, Dawnguard, HearthFires et Dragonborn, rien d'autre. Le générateur échoue sinon.
- **Aucun override de coffre marchand (CONT) ni de liste vanilla (LVLI).** Ces enregistrements sont réécrits par la plupart des mods
  de cuisine et de commerce : un override effacerait leur travail. Le réassort passe par un script, sur les coffres placés.
- **Seuls overrides admis** : les CELL et WRLD parents d'un fromage posé, copiés à l'identique du dernier master officiel.
- **ESM + ESL** : chargé tôt, le plugin laisse les mods d'intérieur gagner sur les cellules partagées, et n'occupe pas d'emplacement.
- **FormID** : `PluginContext.Registry.For(clé)`, jamais `AddNew()`. Clé = EditorID, ou `ref/<id du placement>` pour un objet posé.
  Le registre `catalog/formids.json` est la mémoire des FormID publiés. Budget de 2048 : 269 consommables, 60 effets, 170 marchands,
  1500 fromages posés.
- **EditorID** : préfixe `ACE_`. Consommable : `ACE_Cheese_<id>`, `ACE_Cheese_<id>_cut` (entamé), `ACE_Cheese_<id>_piece` (part).
- **Exclure un fromage** : ajouter `"<id>": "motif"` à `catalog/exclus.json`. Il disparaît du plugin, pas du catalogue.

## Terroir

`catalog/terroir.json` donne à chaque fromage sa châtellerie, sa rareté et la raison du choix ; à chaque châtellerie son climat et ses
voisines. Effets, marchands et placements lisent cette table, donc un fromage de neige se trouve, se vend et agit comme tel.
`caravane` regroupe les fromages de pays chauds : jamais produits en Bordeciel, vendus par les Khajiits et les ports.
