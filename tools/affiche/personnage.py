"""Construit Shéogorath et le range dans dist/affiche/intermediaires/sheogorath.blend.

blender --background --python personnage.py

Le fichier contient deux versions : le modèle du rendu, et des enveloppes légères, une par pièce, pour la simulation et les contrôles.
"""
import math
import pathlib
import sys

import bpy
from mathutils import Matrix

sys.path.insert(0, str(pathlib.Path(__file__).resolve().parent))
import commun  # noqa: E402

ENVELOPE = "enveloppe "


def placement(plan):
    """Matrice qui assoit le personnage à sa place, ou None si la composition n'en a pas."""
    seat = plan.get("character")
    if not seat:
        return None
    x, y, z = (v * commun.UNIT for v in seat["at"])
    return Matrix.Translation((x, y, z)) @ Matrix.Rotation(math.radians(seat.get("yaw", 0)), 4, "Z") @ Matrix.Scale(seat["scale"], 4)


def load(plan, envelopes):
    """Charge le modèle ou ses enveloppes, posés à leur place ; rien si la composition se passe de lui."""
    place = placement(plan)
    if place is None:
        return []
    with bpy.data.libraries.load(str(commun.CHARACTER)) as (source, target):
        target.objects = [name for name in source.objects if name.startswith(ENVELOPE) == envelopes]
    for obj in target.objects:
        obj.matrix_world = place @ Matrix.LocRotScale(obj.location, obj.rotation_euler, obj.scale)
    return list(target.objects)


def main():
    from sheogorath import assemblage      # lit les fichiers du jeu, inutiles à qui ne fait que charger le résultat
    bpy.ops.wm.read_factory_settings(use_empty=True)
    kept = assemblage.envelopes(commun.UNIT), assemblage.build(commun.UNIT)
    envelopes, parts = kept
    for obj in set(bpy.data.objects) - {*envelopes, *parts}:
        bpy.data.objects.remove(obj)
    for obj in envelopes:
        obj.name = ENVELOPE + obj.name.split(".")[0]
    bpy.data.orphans_purge(do_recursive=True)
    commun.WORK.mkdir(parents=True, exist_ok=True)
    bpy.ops.wm.save_as_mainfile(filepath=str(commun.CHARACTER), compress=False)
    count = [sum(len(o.data.polygons) for o in group if o.type == "MESH") for group in (parts, envelopes)]
    print(f"CHARACTER {count[0]} facettes, enveloppes {count[1]}", flush=True)


if __name__ == "__main__":
    main()
