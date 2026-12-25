"""Réunit les pièces de Barnabé dans la scène, ou n'en rend que l'enveloppe pour les contrôles."""
import bpy
import numpy as np

import etoffes
import matieres
import poils
from sculpture import blend, mesh_object, surface

from . import mains, tenue, visage

GAZE = {-1: (-9, -75, 66), 1: (16, -160, 92)}        # un œil sur le morceau, l'autre sur qui regarde


def pieces():
    """Nom, forme, boîte, finesse du maillage, matière et teinte de chaque pièce."""
    eating, nails_a = mains.eating_hand()
    fork, nails_b = mains.fork_hand()
    skin, paste, wool = etoffes.skin(), etoffes.paste(), etoffes.cloth("drap safran", (0.42, 0.13, 0.008), (0.86, 0.42, 0.045), 15.0)
    moss = etoffes.cloth("drap mousse", (0.030, 0.050, 0.014), (0.165, 0.205, 0.060))
    breeches = etoffes.cloth("culotte", (0.022, 0.013, 0.010), (0.11, 0.066, 0.045), 11.0)
    leather, brass = etoffes.leather(), etoffes.metal("laiton", (0.80, 0.50, 0.18))
    ivory, nail = etoffes.plain("dents", (0.80, 0.70, 0.50), 0.25, 0.6, 0.3), etoffes.plain("ongles", (0.72, 0.36, 0.25), 0.3, 0.5, 0.3)
    return [
        ("tete", visage.head(), (-22, -31, 43), (22, 16, 90), 0.24, skin, visage.skin_tint),
        ("dents", visage.teeth(), (-8, -21, 53), (8, -12, 67), 0.16, ivory, None),
        ("langue", visage.tongue(), (-6, -21, 53), (6, -6, 61), 0.2, etoffes.plain("langue", (0.45, 0.08, 0.07), 0.25, 0.5, 0.4), None),
        ("sous-poil", visage.hair_cores(), (-32, -30, 58), (32, -8, 92), 0.22, etoffes.plain("sous-poil", (0.13, 0.028, 0.006), 0.8), None),
        ("chapeau", visage.hat(), (-24, -24, 78), (26, 26, 101), 0.24, etoffes.paste("meule", 0.35), visage.hat_tint),
        ("ruban", visage.hat_band(), (-24, -24, 76), (26, 26, 96), 0.24, leather, None),
        ("main droite", eating, (-56, -46, 20), (4, 4, 74), 0.24, skin, mains.hand_tint),
        ("main gauche", fork, (28, -32, 20), (58, 6, 76), 0.24, skin, mains.hand_tint),
        ("ongles", blend(0, *nails_a, *nails_b), (-34, -42, 42), (56, -8, 78), 0.18, nail, None),
        ("morceau", mains.wedge(), (-32, -38, 40), (8, -10, 72), 0.18, paste, mains.wedge_tint),
        ("manche", mains.fork_handle(), (36, -24, 43), (50, -10, 72), 0.2, matieres.wood("olivier", (0.05, 0.02, 0.008), (0.26, 0.12, 0.045), axis=2, scale=2.0), None),
        ("fourchette", mains.fork_metal(), (40, -26, 64), (54, -14, 90), 0.14, etoffes.metal("acier", (0.62, 0.60, 0.56), 0.22), None),
        ("dé", mains.morsel(), (38, -30, 72), (58, -10, 92), 0.18, paste, lambda p: np.tile(np.float32((0.92, 0.62, 0.17)), (len(p), 1))),
        ("miettes", visage.crumbs(), (-9, -26, 45), (8, -8, 57), 0.14, paste, lambda p: np.tile(np.float32((0.92, 0.62, 0.17)), (len(p), 1))),
        ("manteau", tenue.coat(), (-56, -34, -16), (56, 38, 64), 0.36, moss, None),
        ("revers", tenue.cuffs(), (-60, -30, 16), (60, 14, 52), 0.28, wool, None),
        ("foulard", tenue.collar(), (-20, -30, 30), (21, 16, 62), 0.28, wool, None),
        ("culotte", tenue.breeches(), (-34, -44, -14), (34, 8, 18), 0.32, breeches, None),
        ("tablier", tenue.apron(), (-36, -46, -12), (36, 34, 62), 0.28, leather, None),
        ("coutures", tenue.stitches(), (-24, -46, -6), (24, -8, 48), 0.16, etoffes.plain("fil", (0.70, 0.56, 0.34), 0.8), None),
        ("boucles", tenue.brass(), (-16, -36, 34), (16, -8, 48), 0.14, brass, None),
        ("bas", tenue.stockings(), (-32, -44, -24), (32, -20, 7), 0.26, etoffes.knit(), tenue.stocking_tint),
        ("sabots", tenue.clogs(), (-46, -56, -34), (46, -16, -8), 0.24, matieres.wood("sabot", (0.20, 0.085, 0.026), (0.44, 0.215, 0.075), axis=0, scale=0.9, relief=0.10), None),
    ]


def sculpt(scale, coarse=1.0):
    """Maille chaque pièce ; coarse multiplie la taille des mailles."""
    return [mesh_object(name, *surface(shape, np.subtract(low, coarse), np.add(high, coarse), min(step * coarse, 1.0)), material, scale, tint)
            for name, shape, low, high, step, material, tint in pieces()]


def build(scale, coarse=1.0):
    """Personnage complet : pièces sculptées, yeux et poils."""
    parts = sculpt(scale, coarse)
    for side, (center, radius) in visage.EYES.items():
        bpy.ops.mesh.primitive_uv_sphere_add(segments=64, ring_count=32, radius=radius * scale, location=[v * scale for v in center])
        eye = bpy.context.object
        eye.name = "oeil"
        eye.data.shade_smooth()
        eye.data.materials.append(etoffes.eyeball(0.30 if side < 0 else 0.20))
        etoffes.look(eye, [v * scale for v in GAZE[side]])
        parts.append(eye)
    parts.append(poils.hair_object("poils", visage.hair_locks(), etoffes.fur(), scale))
    return parts
