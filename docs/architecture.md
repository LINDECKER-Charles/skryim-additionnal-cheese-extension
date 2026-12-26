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

## Plugins produits

| Cible | Plugin | Contenu | Registre |
|---|---|---|---|
| `main` (défaut) | `AdditionalCheese.esp` | consommables, effets, marchands, fromages posés | `catalog/formids.json` |
| `jk` | `AdditionalCheese - JKs Skyrim.esp` | fromages sur les étals et tables ajoutés par JK's Skyrim (`catalog/placements-jk.json`) | `catalog/formids-jk.json` |
| `ussep` | `AdditionalCheese - USSEP.esp` | corrections d'USSEP sur les cellules que le plugin principal recopie | aucun FormID propre |

Les patchs reprennent les FormID des consommables : générer `main` d'abord. Le plugin tiers se passe en option, il n'est jamais versionné.

```
dotnet run --project src/AdditionalCheese.Generator -- --target jk    --third-party "<JKs Skyrim.esp>"
dotnet run --project src/AdditionalCheese.Generator -- --target ussep --third-party "<unofficial skyrim special edition patch.esp>"
```

## Règles

- **Masters** du plugin principal : Skyrim, Update, Dawnguard, HearthFires et Dragonborn, rien d'autre. Un patch y ajoute le plugin
  principal et sa cible. Le générateur échoue sinon.
- **Aucun override de coffre marchand (CONT) ni de liste vanilla (LVLI).** Ces enregistrements sont réécrits par la plupart des mods
  de cuisine et de commerce : un override effacerait leur travail. Le réassort passe par un script, sur les coffres placés.
- **Seuls overrides admis** : les CELL et WRLD parents d'un fromage posé, copiés à l'identique du dernier master officiel.
- **ESM + ESL** : chargé tôt, le plugin laisse les mods d'intérieur gagner sur les cellules partagées, et n'occupe pas d'emplacement.
- **Langues** : plugins localisés, textes dans `dist/Data/Strings`. Un lieu recopié garde son nom dans chaque langue du jeu ; toute
  chaîne sans traduction est écrite en anglais, car le jeu affiche une erreur à la place d'une clé absente. Le générateur lit les
  langues installées sur le poste.
- **En-tête 1.70** : lisible par toutes les versions SE et AE. Le générateur échoue si un FormID propre sort de 0x800-0xFFF.
- **FormID** : `PluginContext.Registry.For(clé)`, jamais `AddNew()`. Clé = EditorID, ou `ref/<id du placement>` pour un objet posé.
  Le registre `catalog/formids.json` est la mémoire des FormID publiés. Budget de 2048 : 269 consommables, 60 effets, 170 marchands,
  1500 fromages posés.
- **EditorID** : préfixe `ACE_`. Consommable : `ACE_Cheese_<id>`, `ACE_Cheese_<id>_cut` (entamé), `ACE_Cheese_<id>_piece` (part).
- **Exclure un fromage** : ajouter `"<id>": "motif"` à `catalog/exclus.json`. Il disparaît du plugin, pas du catalogue.

## Terroir

`catalog/terroir.json` donne à chaque fromage sa châtellerie, sa rareté et la raison du choix ; à chaque châtellerie son climat et ses
voisines. Effets, marchands et placements lisent cette table, donc un fromage de neige se trouve, se vend et agit comme tel.
`caravane` regroupe les fromages de pays chauds : jamais produits en Bordeciel, vendus par les Khajiits et les ports.

## Marchands

`catalog/marchands.json` donne à chaque marchand son type, son terroir, sa faction et ses coffres. Le module en tire les listes régionales ;
les scripts de `papyrus/source` garnissent les coffres.

- Le moteur vide un coffre marchand à l'ouverture du troc. `ACE_MerchantController` le garnit donc à ce moment, puis fait redessiner la
  liste ; si elle est illisible ou ne bouge pas, il ferme et rouvre le troc une seule fois. Sans SKSE, il reste inactif.
- Un jeton non jouable, posé avec les fromages, disparaît avec eux : son absence demande un réassort, sa présence l'interdit.
- Les marchands de JK's Skyrim sont résolus en jeu par `Game.GetFormFromFile`, sans master ni patch.
- Le menu SkyUI (`ACE_ConfigMenu`) est à part : sans SkyUI, les réglages par défaut s'appliquent.

`python tools/papyrus/compile.py` écrit `ACE_Assortment.psc` depuis le catalogue, compile, puis range scripts et traductions dans
`dist/Data`. À relancer après toute modification de `marchands.json`.

## Icône d'inventaire

SkyUI n'a pas d'icône de fromage, et la sienne ne se complète pas sans remplacer ses fichiers. Chaque consommable porte donc le mot-clé
`ACE_FoodTypeCheese`, et `python tools/icone/icone.py` écrit dans `dist/Data` l'icône et la règle qui l'associe à ce mot-clé pour Inventory
Interface Information Injector. Sans ce mod, les deux fichiers sont inertes.

## Placement

`catalog/placements.json` et `placements-jk.json` sont calculés par `src/AdditionalCheese.Placement`, puis versionnés.

1. `prepare` lit une configuration de jeu (vanilla, avec USSEP, avec USSEP et JK's Skyrim, ou un profil MO2 en lecture seule), cellule par
   cellule, et range la géométrie utile dans un dossier de travail. Elle rend le code 2 tant qu'il en reste.
2. `solve` choisit les poses. Un fromage n'est gardé que s'il repose à plat, sans rien traverser, dans toutes les configurations. Même
   graine, même résultat. `--keep <fichier>` repart d'un résultat précédent : une pose encore valable garde sa place et son identifiant.
   À utiliser dès qu'une version est publiée, et toujours pour `placements-jk.json`, qui vient de deux passes : la graine seule ne le refait
   pas.

Le dossier de travail contient de la géométrie du jeu : il reste hors de git.

- **Supports** : seuls les tables, comptoirs, étals, étagères et tonneaux de `Supports.cs` portent un fromage. Un décor inconnu est refusé.
- **Propriétaire** : celui de la majorité des objets posés à côté, pour que prendre un fromage soit un vol là où prendre l'assiette voisine
  en est un.
- **Cellules évitées** : celles dont USSEP change les règles (propriétaire, serrure, zone de rencontre) et celles que modifie le Creation
  Club, car notre copie du parent annulerait leur correction.

## Installateur

`python tools/package.py <version>` contrôle `dist/Data`, puis produit l'archive et son installateur FOMOD (`tools/fomod.py`). Les patchs
présents dans `dist/Data` y deviennent des cases, chacune avec ses fichiers de langue : cochées d'office quand le mod visé est actif,
grisées quand il manque.
