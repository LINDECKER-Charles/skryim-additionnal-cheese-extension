"""Rendus de la galerie : présentoir en gradins, table au sommet, ou le seul lointain.

blender --background --python presentoir.py -- <partition.json> <image> [--largeur px] [--echantillons n]

La partition vient de galerie.py. À côté de l'image, un .json donne la place à l'écran de chaque fromage et de chaque étiquette.
"""
import argparse
import json
import math
import pathlib
import random
import sys

import bpy
from bpy_extras.object_utils import world_to_camera_view
from mathutils import Matrix, Vector

sys.path.insert(0, str(pathlib.Path(__file__).resolve().parent))
import commun  # noqa: E402
import decor  # noqa: E402
import matieres  # noqa: E402
import montagne  # noqa: E402
import scene as studio  # noqa: E402
from piles import Item  # noqa: E402

U = commun.UNIT
PITCH = math.radians(20)     # plongée du présentoir : le dessus de chaque fromage se voit, aucune planche ne cache une rangée
LABEL = 70                   # hauteur du bandeau des étiquettes, en pixels de l'image finale
FRONT, GAP, MARGIN = 0.16, 0.35, 0.55     # retrait du bord, air entre deux fromages, marge de l'image
PIXELS = 1920


def apart(first, second, shift):
    """Vrai si une droite sépare deux emprises convexes, la seconde étant décalée de shift."""
    a, b = first, [p + shift for p in second]
    for outline in (a, b):
        for p, q in zip(outline, outline[1:] + outline[:1]):
            normal = Vector((q.y - p.y, p.x - q.x)).normalized()
            if max(v.dot(normal) for v in a) + GAP * 0.25 < min(v.dot(normal) for v in b) or max(v.dot(normal) for v in b) + GAP * 0.25 < min(v.dot(normal) for v in a):
                return True
    return False


class Cell:
    """Un fromage et, devant lui à droite, sa part ; les cotes partent du bord avant gauche de la case."""

    def __init__(self, texts, label, rng):
        self.items, self.label = [Item(t, -90, rng) for t in texts], label
        spans = [(i.reach(Vector((1, 0))), i.reach(Vector((-1, 0))), i.reach(Vector((0, 1))), i.reach(Vector((0, -1)))) for i in self.items]
        right, left, back, front = spans[0]
        self.spots, self.width = [Vector((left, FRONT + front))], left + right
        for item, (r, l, _, f) in zip(self.items[1:], spans[1:]):
            spot = Vector((self.width + l - 0.35 * (l + r), FRONT + f))
            while not apart(self.items[0].outline, item.outline, spot - self.spots[0]):
                self.spots[0].y += 0.02
            self.spots.append(spot)
            self.width = spot.x + r
        self.depth = max(s.y + i.reach(Vector((0, 1))) for s, i in zip(self.spots, self.items)) + FRONT

    def clearance(self, depth):
        """Hauteur à laisser sous le bandeau de la rangée de derrière pour que ce fromage ne le cache pas."""
        return max(i.height - (depth - s.y) * math.tan(PITCH) for s, i in zip(self.spots, self.items)) + 0.5


class Row:
    def __init__(self, plan, rng):
        self.heading = plan.get("heading", 0)
        self.cells = [Cell(c["models"], c["label"], rng) for c in plan["cells"]]
        self.depth = max(c.depth for c in self.cells)
        self.clear = max(c.clearance(self.depth) for c in self.cells)

    def widths(self, frame):
        """Largeur des cases quand l'image couvre frame : au moins le fromage, au moins l'étiquette."""
        return [max(c.width, c.label * frame / PIXELS) + GAP for c in self.cells]

    def need(self, frame):
        return self.heading * frame / PIXELS + sum(self.widths(frame)) + 2 * MARGIN


def place(meshes, item, at):
    obj = bpy.data.objects.new(item.model, meshes[item.model])
    obj.matrix_world = Matrix.Translation(at) @ Matrix.Translation(item.offset) @ item.turn
    bpy.context.scene.collection.objects.link(obj)
    return obj


class Camera:
    """Cadre posé, avec de quoi retrouver un point de la scène dans l'image, en pixels depuis le haut à gauche."""

    def __init__(self, camera):
        bpy.context.view_layer.update()
        self.camera, render = camera, bpy.context.scene.render
        self.size = render.resolution_x, render.resolution_y

    def pixel(self, point):
        x, y, _ = world_to_camera_view(bpy.context.scene, self.camera, Vector(point))
        return x * self.size[0], (1 - y) * self.size[1]

    def box(self, obj):
        vertices = obj.data.vertices
        points = [self.pixel(obj.matrix_world @ vertices[i].co) for i in range(0, len(vertices), max(1, len(vertices) // 3000))]
        return [round(f(p[i] for p in points), 1) for f in (min, max) for i in (0, 1)]


def stand(plan, width):
    """Présentoir : la première rangée est au fond, en haut. Rend les repères de l'image."""
    rng = random.Random(plan.get("seed", 4))
    rows = [Row(r, rng) for r in plan["rows"]]
    ratio, band, foot = plan["size"][1] / plan["size"][0], plan["band"], plan.get("foot", 0.01)
    along = math.cos(PITCH), math.sin(PITCH)
    tall = sum(r.clear * along[0] + r.depth * along[1] for r in rows)
    frame = tall / (ratio * (1 - band - foot) - len(rows) * LABEL / PIXELS)
    while max(r.need(frame) for r in rows) > frame:
        frame *= 1.01
    lip, floors, z, y = LABEL * frame / PIXELS / along[0], [], 0.0, 0.0
    for row in reversed(rows):       # du premier plan vers le fond
        floors.append((z, y))
        z, y = z + row.clear + lip, y + row.depth
    floors.reverse()
    low = -lip * along[0]
    meshes = studio.take_models(i.model for r in rows for c in r.cells for i in c.items)
    front = matieres.wood("bandeau", (0.016, 0.009, 0.006), (0.095, 0.049, 0.025))
    step, wall = matieres.wood("gradin", (0.022, 0.013, 0.009), (0.17, 0.092, 0.048)), matieres.wood("fond", (0.008, 0.005, 0.004), (0.05, 0.027, 0.015))
    marks = []
    for row, (z, y) in zip(rows, floors):
        decor.box("gradin", (0, y + row.depth / 2 + 0.1, z - 0.2), (frame * 1.2, row.depth + 0.25, 0.4), step, 0.02)
        decor.box("fond", (0, y + 0.1, z - 10.2), (frame * 1.2, 0.2, 20), wall, 0)
        decor.box("bandeau", (0, y - 0.09, z - lip / 2), (frame * 1.2, 0.2, lip), front, 0.05)
        widths, left = row.widths(frame), -frame / 2 + MARGIN
        spare = (frame - row.need(frame)) / len(widths)
        heading = left
        left += row.heading * frame / PIXELS
        for cell, wide in zip(row.cells, widths):
            wide += spare
            start = left + (wide - cell.width) / 2
            objects = [place(meshes, item, (start + s.x, y + s.y, z)) for item, s in zip(cell.items, cell.spots)]
            marks.append({"row": rows.index(row), "face": [(left, y - 0.19, z), (left + wide, y - 0.19, z - lip)], "objects": objects,
                          "heading": [(heading, y + row.depth, z + row.clear), (heading, y, z)]})
            left += wide
    scene = bpy.context.scene
    camera = bpy.data.objects.new("camera", bpy.data.cameras.new("camera"))
    scene.collection.objects.link(camera)
    scene.camera, camera.data.type, camera.data.ortho_scale, camera.data.clip_end = camera, "ORTHO", frame, 500
    middle = low - foot * frame * ratio + frame * ratio / 2
    camera.rotation_euler = (math.pi / 2 - PITCH, 0, 0)
    camera.location = Vector((0, -math.cos(PITCH), math.sin(PITCH))) * 90 + Vector((0, math.sin(PITCH), math.cos(PITCH))) * middle
    scene.render.resolution_x, scene.render.resolution_y, scene.render.film_transparent = width, round(width * ratio), True
    world = bpy.data.worlds.new("salle")
    world.use_nodes = True
    world.node_tree.nodes["Background"].inputs[0].default_value, world.node_tree.nodes["Background"].inputs[1].default_value = (0.3, 0.42, 0.7, 1), 0.35
    scene.world = world
    center, size = Vector((0, floors[0][1] / 2, floors[0][0] / 2)), frame / 26
    for name, at, energy, color, spread in (("foyer", (-17, -26, 20), 15000, (1.0, 0.76, 0.52), 7), ("appoint", (20, -30, 12), 5200, (1.0, 0.88, 0.76), 14),
                                            ("lune", (15, 22, 22), 12000, (0.42, 0.62, 1.0), 8)):
        decor.light("AREA", name, center + Vector(at) * size, energy * size ** 2, color, center, size=spread * size)
    montagne.grade()
    seen = Camera(camera)
    return [{"row": m["row"], "label": [*seen.pixel(m["face"][0]), *seen.pixel(m["face"][1])], "heading": [*seen.pixel(m["heading"][0]), *seen.pixel(m["heading"][1])],
             "models": {o.name.split(".")[0]: seen.box(o) for o in m["objects"]}} for m in marks]


def table(plan, width):
    """Fromages posés un à un sur les planches de l'affiche, au même sommet. Quatrième valeur facultative : la hauteur, négative quand une
    feuille qui dépasse sous le fromage le soulève."""
    rng = random.Random(plan.get("seed", 4))
    items = [(Item(text, -90, rng), x, y, *(z or [0])) for text, x, y, *z in plan["items"]]
    meshes = studio.take_models(item.model for item, *_ in items)
    montagne.build([commun.Platform(0, 500)], plan["stage"])
    camera = Camera(studio.frame({**plan["frame"], "size": plan["size"]}, width))
    objects = [place(meshes, item, (x * U, y * U, z * U)) for item, x, y, z in items]
    bpy.context.view_layer.update()
    for i, (first, x, y, _) in enumerate(items):
        for second, u, v, _ in items[i + 1:]:
            if not apart(first.outline, second.outline, Vector((u - x, v - y)) * U):
                print(f"CHECK {first.text} touche {second.text}", flush=True)
    return [{"models": {o.name.split(".")[0]: camera.box(o)}} for o in objects]


def horizon(plan, width):
    studio.take_models([])
    montagne.horizon()
    montagne.grade()
    studio.frame({**plan["frame"], "size": plan["size"]}, width)
    return []


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("plan")
    parser.add_argument("image", type=pathlib.Path)
    parser.add_argument("--largeur", type=int, default=PIXELS)
    parser.add_argument("--echantillons", type=int, default=64)
    args = parser.parse_args(commun.script_args())
    plan = commun.read_json(args.plan)
    bpy.ops.wm.open_mainfile(filepath=str(commun.LIBRARY))
    marks = {"stand": stand, "table": table, "horizon": horizon}[plan["kind"]](plan, args.largeur)
    args.image.with_suffix(".json").write_text(json.dumps({"width": args.largeur, "marks": marks}), "utf8")
    studio.quality(args.echantillons)
    studio.shoot(args.image)


if __name__ == "__main__":
    main()
