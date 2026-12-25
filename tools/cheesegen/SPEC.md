# Spécification d'un fromage — `catalog/specs/<id>.json`

Un fichier JSON décrit forme, coupe, accessoires et matières. `build.py` en tire les NIF (entier, entamé, part),
les textures et l'aperçu `work/build/<id>/preview.jpg`. **Unités : centimètres réels**, z = 0 au sol. Les couleurs
sont en sRGB hexadécimal, les angles en degrés. L'échelle en jeu est calculée.

```
python tools/cheesegen/build.py <id> <id> ...            # construit et rend l'aperçu (15 à 40 s le lot)
python tools/cheesegen/sheet.py work/<nom>.jpg --refs <id> ...   # aperçu à côté des deux premières photos
```

Une ligne `FAILED` donne la cause ; un paramètre de forme ou une couche inconnus sont refusés avec la liste des noms valides.

## Racine

| Clé | Rôle |
|---|---|
| `id` | identique au nom du fichier |
| `shape` | la forme (ci-dessous) ; `irregular` (défaut 0.012) = irrégularité artisanale, 0.03 pour du très rustique, 0 pour du net |
| `cut` | la coupe, ou `null` si le fromage ne s'entame pas (petites pièces, tresses, copeaux) |
| `extras` | liste d'accessoires |
| `materials` | `rind` (croûte) et `paste` (intérieur) obligatoires dès qu'il y a une coupe ; plus toute matière nommée par `mat` |
| `relief` | multiplie tout le relief (défaut 1) |
| `cavity` | assombrissement des creux (défaut 0.16 ; 0.08 si les `wrinkles` font traits de feutre) |
| `gloss` | `{power, strength}` brillance globale, défaut 40 et 1 ; 60/1.4 pour une croûte cirée ou humide, 25/0.6 pour du fleuri mat |

## Formes (`shape.type`)

- **lathe** — révolution. Simple : `d`, `h`, `edge` (rayon de l'arête), `bulge` (talon bombé > 0, concave < 0, fraction du rayon),
  `taper` (rayon haut / rayon bas), `dish` (profondeur de la cuvette du dessus) et `dish_width` (0..1), `dome`, `hole` (diamètre du trou central),
  `squash` (aplatit en ovale). Libre : `profile` `[[r, z], ...]` du bas vers le haut, premier et dernier r à 0, et `rows` (12 à 22).
  `folds` `{count, depth, from, power, twist}` : plis de tissu noué. `segments` (défaut 28).
- **box** — `l, w, h, corner` (arrondi en plan), `edge`, `taper` (pyramide), `bulge`, `pillow` (dessus bombé, cm).
- **prism** — contour extrudé : `outline` = `heart sheep stag teardrop triangle leaf` ou liste de points `[[x, y], ...]` ; `l, w, h, edge, taper, pillow` (contour convexe seulement).
- **log** — bûche couchée selon x : `l, d, edge, taper, flat` (méplat posé), `squash`, `pinch` `[0.3, 0.7]` (étranglements) et `pinch_depth`.
- **braid** — `l, d, strands, turns, style` (`braid` natte, `rope` torsade), `strand` (rayon d'un brin), `pinch` (finesse des bouts), `steps`, `sides`.
- **strand** — brin à trajet libre : `path` `[[x,y,z], ...]` (lissé), `d`, `tip` (finesse des bouts, 0.2 = pointu), `flat`, `sides`, `steps`, `closed`. Liens, fils, pattes, queues ; à placer dans un `group`.
- **spiral** — ruban roulé : `thick, h` (largeur du ruban), `turns, gap` (**multiplicateur**, 1.08 = presque jointif), `double` (S à deux volutes, défaut vrai).
- **yarn** — pelote de cordon aplati : `d, h, ribbon` (largeur), `thick, loops` (6 à 9), `sway` (ondulation), `seed`.
- **fan** — feuille plissée posée à plat : `l` (rayon), `h` (hauteur des plis), `pleats, angle, thick`.
- **frill** — corolle froncée : `d, h, waves, amp, thick`.
- **group** — `parts: [{shape: {...}, at: [x,y,z], rot: [x,y,z], scale, mat, body, cut, repeat: {count, at, rot, jitter, spin}}]`.
  Pièces empilées, tas de billes, fromage + copeau. `cut: false` = pièce que le couteau n'entame pas (reste avec l'entamé, absente de la part) ; `cut: "whole"` = pièce présente sur l'entier seulement.
  Une pièce posée à côté agrandit l'ensemble et réduit donc le fromage en jeu : à éviter sauf signature du fromage.

## Coupe (`cut`)

- `{"type": "wedge", "angle": 70, "facing": -62}` — meules : part triangulaire retirée ; produit aussi la part seule.
- `{"type": "half", "facing": -80, "offset": 0}` — moitié : pointus, poires, boules, cœurs, petites pièces. `"piece": true` ajoute l'autre moitié.
- `{"type": "slice", "at": 0.68}` — bûches, pains et tresses couchés selon x.

La face coupée doit rester tournée vers la caméra (y négatif) : `facing` proche de -60 à -90.

## Accessoires (`extras`)

- `bands` `{z: [0.3, 0.5, ...], width, thick, mat}` — liens horizontaux, z en fraction de hauteur.
- `sleeve` `{z: [0.05, 0.95], thick, rows, rigid, mat}` — ceinture sur le flanc : écorce (`bark`), linge (`cloth`), boîte (`wood`, `rigid: true`).
- `cord` `{z, radius, loop, tail}` — corde nouée au col ; `loop` = hauteur de l'anse, `tail` = brin pendant.
- `strings` `{count, radius}` — ficelles passant dessus et dessous.
- `leaf` `{l, w, outline, curl}` — feuille posée dessous. `dish` `{d, h, thick}` — coupelle de terre cuite.

Matières prêtes, utilisables sans les définir : `reed cord cloth wood stick bark leaf dish oil hide`.
Pour les ajuster : `"materials": {"bark": {"base": "#...", "append": [couches]}}`, ou `{"use": "cloth", "base": "#..."}` sous un autre nom.

## Matières

`{"base": "#d8c79a", "rough": 0.65, "tone": 0.05, "detail": 1, "layers": [...]}` — `rough` 0.3 huileux/ciré, 0.9 fleuri/poudreux.
Les couches s'empilent dans l'ordre. Champs communs :

| Champ | Rôle |
|---|---|
| `color` ou `colors` | teinte (`colors` = une au hasard par élément) ; `mix` 0..1 ; `blend` `mix`, `multiply` ou `screen` |
| `height` | relief en cm, négatif = creux ; ordre de grandeur 0.02 à 0.1 |
| `rough` | rugosité sous la couche |
| `face` | limite à `top`, `bottom`, `side`, `ends` (dessus + dessous) ou `exposed` (tout sauf dessous) |
| `z` | `[bas, haut]` en fraction de hauteur (`fade` = fondu) |
| `rd` | tranche seulement : `[min, max]` profondeur sous la croûte, cm |

Types de couche (tailles en cm) :

- `noise` `size cover soft octaves warp stretch[x,y,z]` — marbrures, moisissures ; `octaves` 6 = grenu, 2 = grandes plages lisses ; `soft` 0.5 net, 1.4 naturel, 2.5 nuageux.
- `grain` `size` — granulosité fine, poudre. `fill` — voile uniforme.
- `wrinkles` `size width sharp warp` — croûte vermiculée de chèvre ou d'époisses ; `height` > 0 = plis saillants.
- `cracks` `size width cover` — fissures, écailles. `fibers` `axis` (`x y z around`) `size stretch` — pâte filée, bois.
- `spots` `size density ragged jitter snap` — taches, grains de poivre ; `snap: true` les pose toutes en surface (sinon la plupart sont enfouies et invisibles). `flakes` `length width density align` (`z h`) — herbes, graines, foin.
- `holes` `size density squash` — yeux de la pâte ; `height` négatif, `mix` 0.5 à 0.7.
- `mold` `size cover width` — persillé en poches et veines. `veins` `size width cover`, `needles` `gap width cover` — marbrures, traces de piquage.
- `rim` `depth` — tranche : dégradé sous la croûte ; `invert` = cœur crayeux ou coulant.
- `line` `z width` — ligne de cendre horizontale, z en fraction de hauteur (sur une croûte, ajouter `"face": "side"`).
- `rings` `period width` — sillons horizontaux. `stripes` `period width angle cross wobble` — marques de clayette du dessus ; `wobble` 0.1 à 0.2 et `mix` ≤ 0.4, sinon cela fait tissu.
- `weave` `style` (`cloth basket herring diamond`) `size` — empreinte de toile, de jonc ou de moule ; `height` > 0.
- `carve` `rows: [{z, h, count, motif}]` (`diamond chevron tooth sun line`) — frises moulées.
- `emblem` `motif` (`blossom sun ring cross leaf`) `size angle at` — motif au centre du dessus.

## Ce qui rend vrai

1. Couleur de base = teinte moyenne lue sur la photo, plutôt désaturée : l'éclairage du jeu est chaud. Ni blanc pur ni noir pur (rester entre `#1c1a18` et `#f4eee0`).
2. Deux à quatre couches de bruit à des échelles différentes (rayon/3, rayon/8, grain), chacune avec `mix` 0.3 à 0.7.
3. Une croûte : bruit large + détail signature (plis, toile, fissures…) + grain. Une pâte : bruit large pâle + yeux ou grain + `rim`.
4. La signature du fromage doit se lire à deux mètres : silhouette et contraste d'abord, détail ensuite.
5. Pas de texte, de marque, de logo, d'étiquette ni de plastique : on est en Bordeciel.
