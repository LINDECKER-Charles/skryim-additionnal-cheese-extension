"""Construit Barnabé Croûtefolle et le range dans dist/affiche/intermediaires/barnabe.blend.

blender --background --python fromager.py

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
COARSE = 4.0                  # les enveloppes ont des mailles quatre fois plus larges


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
    from barnabe import assemblage      # tire tout l'atelier de sculpture, inutile à qui ne fait que charger le résultat
    bpy.ops.wm.read_factory_settings(use_empty=True)
    parts = assemblage.build(commun.UNIT)
    envelopes = assemblage.sculpt(commun.UNIT, COARSE)
    for obj in envelopes:
        obj.name = ENVELOPE + obj.name.split(".")[0]
        obj.data.materials.clear()
    commun.WORK.mkdir(parents=True, exist_ok=True)
    bpy.ops.wm.save_as_mainfile(filepath=str(commun.CHARACTER), compress=False)
    count = [sum(len(o.data.polygons) for o in group if o.type == "MESH") for group in (parts, envelopes)]
    print(f"CHARACTER {count[0]} facettes, enveloppes {count[1]}", flush=True)


if __name__ == "__main__":
    main()
