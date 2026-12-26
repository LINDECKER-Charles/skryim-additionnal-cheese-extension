## commit

| Chemin | Scope |
|---|---|
| `catalog/effets.json`, `src/**/Modules/Items/**`, `tools/effets/**`, `tools/icone/**` | `effets` |
| `catalog/marchands.json`, `src/**/Modules/Merchants/**`, `papyrus/**`, `interface/**`, `tools/papyrus/**` | `marchands` |
| `catalog/placements*.json`, `src/**/Modules/Placement/**`, `src/AdditionalCheese.Placement/**` | `placement` |
| `catalog/formids*.json`, `src/**` (reste), `tests/**`, `tools/package.py`, `tools/fomod.py` | `plugin` |
| `catalog/**` (reste), `tools/fetch_refs.py` | `catalog` |
| `tools/cheesegen/**` | `cheesegen` |
| `tools/board/**`, `tools/make_board.py` | `planche` |
| `tools/affiche/**`, `docs/images/**` | `affiche` |
| `docs/**` (reste), `README.md` | `docs` |
| configuration à la racine | aucun (`chore`) |

## plugin

- `docs/architecture.md` décrit les données, les modules et les règles de compatibilité : le lire avant de toucher au plugin.
- Un FormID de `catalog/formids.json` ne change jamais une fois publié.
- Aucun fichier du jeu ni d'un autre mod dans git ; masters limités aux cinq officiels.
