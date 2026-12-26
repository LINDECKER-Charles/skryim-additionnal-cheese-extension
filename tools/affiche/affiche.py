"""Chaîne de l'affiche, étape par étape ou d'un bloc.

python tools/affiche/affiche.py modeles|personnage
python tools/affiche/affiche.py disposition|physique|visibilite|rendu|titre|tout [affiche|banniere]
python tools/affiche/affiche.py essai affiche --largeur 800 --echantillons 48

« modeles » relit les NIF de dist/Data, « personnage » pose Shéogorath à partir des fichiers du jeu : à relancer seulement quand ils changent ; « tout » enchaîne disposition, physique, visibilite, rendu et titre.
Le rendu final se fait par bandes et reprend où il s'était arrêté.
"""
import argparse
import json
import os
import pathlib
import shlex
import subprocess
import sys

import bandes
import commun
import titre

HERE = pathlib.Path(__file__).resolve().parent


class Blender:
    """Lance les scripts dans le Blender du toolkit ; prefix = commande qui l'enveloppe, par exemple un ordonnanceur."""

    def __init__(self, prefix="", threads=0):
        toolkit = json.loads(pathlib.Path(os.environ["LOCALAPPDATA"], "SkyrimAIToolkit", "toolkit.json").read_text("utf-8-sig"))
        self.command = [*shlex.split(prefix), toolkit["tools"]["blender"], "--background", *(["--threads", str(threads)] if threads else []), "--python-exit-code", "1"]
        self.environment = {**os.environ, "BLENDER_USER_RESOURCES": toolkit["blenderUser"], "PYTHONIOENCODING": "utf8", "PYTHONDONTWRITEBYTECODE": "1"}

    def run(self, script, *arguments):
        done = subprocess.run([*self.command, "--python", str(HERE / script), "--", *map(str, arguments)], capture_output=True, text=True,
                              encoding="utf8", errors="replace", env=self.environment)
        lines = done.stdout.splitlines()
        print("\n".join(line for line in lines if line.split(" ")[0].isupper() and line.split(" ")[0].isalpha()), flush=True)
        if done.returncode:
            print("\n".join((lines + done.stderr.splitlines())[-12:]), file=sys.stderr)
            raise SystemExit(done.returncode)


def main():
    parser = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    parser.add_argument("etape", choices=["modeles", "personnage", "disposition", "physique", "visibilite", "essai", "rendu", "titre", "tout"])
    parser.add_argument("nom", nargs="?", default="affiche", choices=["affiche", "banniere"])
    parser.add_argument("--echantillons", type=int, default=384)
    parser.add_argument("--largeur", type=int, default=800, help="largeur d'un essai")
    parser.add_argument("--region", type=float, nargs=4, help="cadre d'un essai, en fractions : x0 y0 x1 y1 depuis le bas à gauche")
    parser.add_argument("--bandes", type=int, default=8)
    parser.add_argument("--fils", type=int, default=0, help="fils de calcul de Blender")
    parser.add_argument("--lanceur", default="", help="commande placée devant chaque appel à Blender")
    args = parser.parse_args()
    blender, rendered = Blender(args.lanceur, args.fils), commun.WORK / f"{args.nom}.png"
    steps = {
        "modeles": lambda: blender.run("modeles.py"),
        "personnage": lambda: blender.run("personnage.py"),
        "disposition": lambda: blender.run("tas.py", args.nom),
        "physique": lambda: blender.run("physique.py", args.nom),
        "visibilite": lambda: blender.run("visibilite.py", args.nom),
        "essai": lambda: blender.run("scene.py", args.nom, commun.WORK / f"essai_{args.nom}.jpg", "--largeur", args.largeur, "--echantillons", args.echantillons,
                                     *(["--region", *args.region] if args.region else [])),
        "rendu": lambda: bandes.render(args.nom, rendered, args.echantillons, args.bandes, lambda *a: blender.run("scene.py", *a)),
        "titre": lambda: titre.compose(args.nom, rendered),
    }
    for step in ("disposition", "physique", "visibilite", "rendu", "titre") if args.etape == "tout" else (args.etape,):
        steps[step]()


if __name__ == "__main__":
    main()
