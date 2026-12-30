# Additional Cheese

![Shéogorath, assis sur un trône de fromages, une part de Leyden entamée à la main, parmi les cent fromages du mod](docs/images/affiche.jpg)

Cent vrais fromages pour Skyrim Special Edition, du crottin à la meule de beaufort, chacun avec son modèle 3D, son terroir et ses effets.

## En jeu

- **100 fromages, 269 objets** : entiers, entamés ou en parts.
- **40 effets**, et aucun fromage n'a la même combinaison qu'un autre. Certains ont une contrepartie.
- **75 marchands** en vendent : auberges, étals, bazars, apothicaires et caravanes khajiites. Chacun met en avant les fromages de sa région.
- **1 330 fromages posés** dans les maisons, auberges, boutiques, palais, marchés et dans presque tous les donjons où quelqu'un a pu manger,
  surtout dans leur région d'origine.
- **Du fromage dans le butin** : tonneaux, sacs, besaces et poches en contiennent parfois un, en plus de leurs vivres habituels.
- **Cinq tas de fromages** au fond de cinq lieux, chacun avec un mot de Shéogorath. À vous de les trouver.
- **Un menu de réglages** : quantité en vente, part de fromages venus d'ailleurs, part de fromages rares, types de marchands. En « Cave
  d'affineur », une courte tournée des marchands suffit pour réunir la collection.

## En images

![Trois fromages, chacun entier, entamé et en part, sur une table face aux montagnes](docs/images/nexus/2-whole-cut-wedge.jpg)

![Les douze fromages de la Crevasse et les douze de Haafingar, avec leur nom en jeu et leur vrai nom](docs/images/nexus/4-the-reach-haafingar.jpg)

![Les quarante effets et leurs icônes, avec les effets exacts de quatre fromages](docs/images/nexus/7-effects.jpg)

![Carte de Bordeciel et de Solstheim, avec le nombre de fromages posés dans chaque lieu](docs/images/nexus/9-cheese-map.jpg)

![Carte des soixante-quinze marchands, par ville et par châtellerie](docs/images/nexus/10-merchant-map.jpg)

![Six rendus de fromages posés dans les décors du jeu](docs/images/nexus/8-placed-in-the-world.jpg)

![Six rendus de fromages posés dans des forts, des ruines, une tour et une prison](docs/images/nexus/15-dungeons.jpg)

![Six rendus de fromages posés dans des auberges, des marchés et une boutique](docs/images/nexus/11-shops-inns-markets.jpg)

## Installation

1. Installer l'archive avec Mod Organizer 2 ou Vortex.
2. Laisser les cases de compatibilité proposées : elles se cochent seules quand le mod visé est actif, et sont grisées quand il manque.

| Mod | Rôle |
|---|---|
| [SKSE64](https://skse.silverlock.org/) | nécessaire pour les fromages des marchands et du butin |
| [SkyUI](https://www.nexusmods.com/skyrimspecialedition/mods/12604) | nécessaire pour le menu de réglages |
| [Inventory Interface Information Injector](https://www.nexusmods.com/skyrimspecialedition/mods/85702) | facultatif : icône de fromage dans l'inventaire de SkyUI |
| USSEP | compatible, patch dans l'installateur |
| JK's Skyrim | compatible, patch dans l'installateur : 100 fromages de plus sur ses étals et ses tables |

Le plugin est léger (ESL) et ne remplace aucun coffre ni aucune liste d'objets du jeu : un script y ajoute le fromage, sans rien retirer.

**À savoir**

- Le patch JK's Skyrim se place juste après `JKs Skyrim.esp` dans l'ordre de chargement. Plus bas, il annulerait des réglages d'autres mods.
- Dans une partie en cours, un tonneau ou un sac déjà garni par le jeu ne contient du fromage qu'après sa réapparition.
- Un marchand renouvelle ses fromages avec son stock. Ceux de ce mod que vous lui avez vendus partent avec l'ancien stock.

## Construire le mod

Il faut le jeu, le SDK .NET, Python et Blender avec PyNifly. Le plugin, les scripts et l'archive se régénèrent depuis `catalog/` :

```
dotnet run --project src/AdditionalCheese.Generator
python tools/papyrus/compile.py
python tools/icone/icone.py
dotnet test --solution AdditionalCheese.slnx
python tools/package.py 1.1.0
```

Les données, les règles de compatibilité et les patchs sont décrits dans [docs/architecture.md](docs/architecture.md).

Aucun fichier du jeu ni d'un autre mod n'est présent dans ce dépôt. Shéogorath, les icônes d'effets et de châtelleries, le relief des cartes
et les décors sont des images tirées de Skyrim, propriété de Bethesda Softworks ; la planche de JK's Skyrim montre aussi les décors de ce
mod. Pour les refaire, `tools/affiche` lit les archives du jeu, extraites à part.
