"""Meules qui portent le reste sans prendre part à la simulation : murs des gradins et trône du personnage."""
import math
import pathlib
import random
import sys

import bpy
from mathutils import Matrix

sys.path.insert(0, str(pathlib.Path(__file__).resolve().parent))
import commun  # noqa: E402

U = commun.UNIT


def walls(plan):
    """Meules de soutènement : elles habillent chaque gradin, sommet à la cote exacte où pose l'étage suivant (hauteur ajustée de moins de 12 %)."""
    rng, placed, floor = random.Random(plan.get("seed", 4)), [], 0.0
    for (z, radius, y), choices in zip(plan["platforms"][1:], plan["walls"]):
        order, angle, end = [], math.radians(-104), math.radians(104)
        while angle < end:
            order.append(choices[len(order) % len(choices)].split())
            width = max(max(bpy.data.objects[m].dimensions[:2]) for m in order[-1])
            distance = radius * U - width / 2
            half = math.asin(min(1.0, width / 2 / distance)) if distance > width / 2 else math.pi
            angle += half
            top = z * U - 0.01
            scale = (top - floor) / sum(bpy.data.objects[m].dimensions.z for m in order[-1])
            if abs(scale - 1) > 0.12:
                raise SystemExit(f"hauteur du gradin {z} : {order[-1]} demande une échelle de {scale:.2f}")
            low = floor
            for model in order[-1]:
                own = radius * U - max(bpy.data.objects[model].dimensions[:2]) / 2 if half < math.pi else 0.0
                place = Matrix.Translation((own * math.sin(angle), y * U - own * math.cos(angle), low))
                placed.append((model, place @ Matrix.Rotation(rng.uniform(0, math.tau), 4, "Z") @ Matrix.Scale(scale, 4, (0, 0, 1))))
                low += bpy.data.objects[model].dimensions.z * scale
            angle += half + 0.01
        floor = z * U
    return placed


def throne(plan):
    """Piles fixes qui portent le personnage : son siège et son accoudoir, chacune étirée de moins de 12 % jusqu'à sa cote."""
    placed = []
    for pile in plan.get("throne", []):
        models, low = pile["stack"].split(), pile["from"] * U
        scale = (pile["to"] * U - low) / sum(bpy.data.objects[m].dimensions.z for m in models)
        if abs(scale - 1) > 0.12:
            raise SystemExit(f"trône, {pile['stack']} : échelle de {scale:.2f}")
        for index, model in enumerate(models):
            placed.append((model, Matrix.Translation((pile["at"][0] * U, pile["at"][1] * U, low)) @ Matrix.Rotation(index * 1.9, 4, "Z") @ Matrix.Scale(scale, 4, (0, 0, 1))))
            low += bpy.data.objects[model].dimensions.z * scale
    return placed
