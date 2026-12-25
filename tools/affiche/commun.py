"""Chemins et petites fonctions partagés par les étapes de l'affiche."""
import json
import pathlib
import sys

ROOT = pathlib.Path(__file__).resolve().parent.parent.parent
CATALOG, MESHES, BUILD = ROOT / "catalog", ROOT / "dist" / "Data" / "meshes" / "additionalcheese", ROOT / "work" / "build"
WORK = ROOT / "dist" / "affiche" / "intermediaires"
LAYOUTS = pathlib.Path(__file__).resolve().parent / "dispositions"
LIBRARY = WORK / "fromages.blend"
UNIT = 0.1                   # une unité de jeu (1,43 cm) en unités Blender : des fromages de 1 à 4, l'échelle que Bullet préfère


def cheese_ids():
    excluded = json.loads((CATALOG / "exclus.json").read_text("utf8"))
    return [c["id"] for c in json.loads((CATALOG / "cheeses.json").read_text("utf8")) if c["id"] not in excluded]


def script_args():
    return sys.argv[sys.argv.index("--") + 1:]


def read_json(path):
    return json.loads(pathlib.Path(path).read_text("utf8"))


def composition(name):
    """Partition d'une image : cadre, scène, titre, gradins et place de chaque fromage."""
    return read_json(pathlib.Path(__file__).resolve().parent / "compositions" / f"{name}.json")
