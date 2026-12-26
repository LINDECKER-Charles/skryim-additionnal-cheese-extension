"""Décor « sommet » : le tas sur une corniche de neige, au-dessus d'une mer de brume, face aux montagnes et à l'aurore."""
import bpy

import commun
import decor
import matieres

U = commun.UNIT
SKY = [(0.0, (0.34, 0.2, 0.17)), (0.06, (0.24, 0.17, 0.22)), (0.16, (0.06, 0.09, 0.19)), (0.5, (0.007, 0.015, 0.045))]


def landscape():
    """Chaînes de montagnes, éclairées à part par la dernière lueur du couchant, et nappes de brume entre elles."""
    rock = matieres.stone("cimes", (0.02, 0.024, 0.036), (0.085, 0.09, 0.11), 0.12, snow=(0.5, 0.78))
    far = decor.mountain_range("lointains", 560, 1100, 260, 150, 21, [(-0.33, 0.6, 0.1), (-0.08, 0.5, 0.08), (0.12, 0.75, 0.09), (0.38, 0.62, 0.12)], rock, base=-55)
    near = decor.mountain_range("chaine", 230, 560, 240, 150, 8, [(-0.17, 1.0, 0.1), (0.21, 0.72, 0.09), (-0.4, 0.7, 0.1), (0.42, 0.6, 0.1)], rock, base=-62)
    glow = decor.light("SUN", "couchant", (0, 0, 0), 1.8, (1.0, 0.5, 0.36), (0.9, 0.35, -0.22), angle=0.03)
    cold = decor.light("SUN", "nuit", (0, 0, 0), 0.5, (0.45, 0.62, 1.0), (-0.5, 0.6, -0.6), angle=0.2)
    for lamp in (glow, cold):
        decor.only_lights(lamp, (far, near))
    for y, z, height, color, opacity in ((480, -60, 95, (0.24, 0.18, 0.24), 0.8), (215, -70, 78, (0.15, 0.16, 0.25), 0.9), (70, -45, 48, (0.10, 0.125, 0.21), 0.85)):
        decor.mist("brume", y, z, y * 4, height, matieres.veil(color, opacity, 7.0))


def candles(stage):
    maker = decor.Candles(energy=45)
    for x, y, radius, height in stage["candles"]:
        maker.add(x * U, y * U, 0, radius * U, height * U)


def horizon():
    """Ciel, montagnes, brumes et aurores : tout ce qui est loin."""
    bpy.context.scene.world = matieres.night_sky(SKY)
    landscape()
    green = matieres.aurora((0.08, 0.95, 0.5), (0.32, 0.2, 0.85), 0.8)
    decor.aurora_ribbon([(-620, 800, 190), (-330, 860, 120), (-90, 820, 74), (150, 760, 62), (380, 820, 96), (620, 760, 150)], 150, green)
    decor.aurora_ribbon([(-420, 640, 96), (-200, 700, 120), (20, 640, 134), (230, 700, 118), (520, 620, 70)], 120, matieres.aurora((0.06, 0.7, 0.62), (0.36, 0.16, 0.8), 0.45))


def grade():
    view = bpy.context.scene.view_settings
    view.view_transform, view.look = "AgX", "AgX - Medium High Contrast"


def build(platforms, stage):
    horizon()
    core = matieres.stone("coeur", (0.012, 0.01, 0.009), (0.03, 0.025, 0.02))
    below = -0.5
    for z, radius, y in platforms[1:]:      # l'intérieur du tas : invisible, il bouche le jour entre les meules
        half = max(0.1, radius * U - 1.7)
        decor.lathe("coeur", [(half, below), (half, z * U - 0.06), (0, z * U - 0.06)], core).location.y = y * U
        below = z * U - 0.5
    decor.snow_ledge(matieres.snow())
    decor.deck(stage["deck"] * U, -21.5, 11.0, 1.5, matieres.wood("planches", (0.022, 0.013, 0.009), (0.16, 0.088, 0.047), frost=[r * U for r in stage["frost"]]))
    candles(stage)
    decor.light("AREA", "foyer", (-22, -36, 17), 13500, (1.0, 0.7, 0.43), (0, 0, 7), size=6)
    decor.light("AREA", "lune", (24, 22, 26), 17000, (0.42, 0.62, 1.0), (0, 0, 8), size=6)
    decor.light("AREA", "contre", (-26, 20, 16), 6500, (0.5, 0.6, 1.0), (0, 0, 8), size=6)
    decor.light("AREA", "appoint", (26, -44, 12), 2800, (1.0, 0.86, 0.74), (0, 0, 6), size=14)
    if "portrait" in stage:
        x, y, z = (v * U for v in stage["portrait"])
        decor.light("AREA", "portrait", (x - 6, y - 14, z + 8), 1500, (1.0, 0.8, 0.6), (x, y, z), size=3)
    decor.snowfall(450, (-18, -38, 0), (18, 30, 30))
    grade()
