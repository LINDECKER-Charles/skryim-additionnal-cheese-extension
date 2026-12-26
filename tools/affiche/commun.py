"""Chemins et petites fonctions partagés par les étapes de l'affiche."""
import json
import os
import pathlib
import sys
import typing

ROOT = pathlib.Path(__file__).resolve().parent.parent.parent
DATA = pathlib.Path(os.environ.get("CHEESE_DATA", ROOT))      # dépôt qui porte dist/ et work/, hors git : à préciser depuis un worktree
CATALOG, MESHES, BUILD = ROOT / "catalog", DATA / "dist" / "Data" / "meshes" / "additionalcheese", DATA / "work" / "build"
WORK = DATA / "dist" / "affiche" / "intermediaires"
LAYOUTS = pathlib.Path(__file__).resolve().parent / "dispositions"
LIBRARY, CHARACTER = WORK / "fromages.blend", WORK / "sheogorath.blend"
UNIT = 0.1                   # une unité de jeu (1,43 cm) en unités Blender : des fromages de 1 à 4, l'échelle que Bullet préfère


class Platform(typing.NamedTuple):
    """Gradin circulaire, en unités de jeu : cote du dessus, rayon, et recul de son centre vers le fond."""
    z: float
    radius: float
    y: float = 0.0


def cheese_ids():
    excluded = json.loads((CATALOG / "exclus.json").read_text("utf8"))
    return [c["id"] for c in json.loads((CATALOG / "cheeses.json").read_text("utf8")) if c["id"] not in excluded]


def script_args():
    return sys.argv[sys.argv.index("--") + 1:]


def read_json(path):
    return json.loads(pathlib.Path(path).read_text("utf8"))


def composition(name):
    """Partition d'une image : cadre, scène, titre, gradins et place de chaque fromage."""
    plan = read_json(pathlib.Path(__file__).resolve().parent / "compositions" / f"{name}.json")
    plan["platforms"] = [Platform(*p) for p in plan["platforms"]]
    return plan
