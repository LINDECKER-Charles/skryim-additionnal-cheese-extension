"""Fait tomber les tas de catalog/tas.json et fige leurs poses dans catalog/placements-tas.json.

blender --background --factory-startup --python tools/tas/tas.py -- --sols <json>... [--data <Data du mod>] [--seul <id>] [--essais 6]

Les sols viennent de « AdditionalCheese.Placement ground » : la matière du jeu autour de chaque pied, dans toutes les configurations
à la fois. Chaque fromage y tombe avec l'enveloppe convexe qu'il a en jeu, par poignées, les plus gros d'abord, dans un cerceau retiré
ensuite : le tas doit tenir seul. Un essai est refusé si un fromage en roule, bouge encore à la fin ou traverse quoi que ce soit ; parmi
les autres, le plus ramassé est gardé.
"""
import argparse
import json
import math
import os
import pathlib
import random
import sys

import bmesh
import bpy
import numpy as np
from mathutils import Euler, Matrix, Vector
from mathutils.bvhtree import BVHTree

ROOT = pathlib.Path(__file__).resolve().parents[2]
UNIT = 0.0143                   # mètres par unité de jeu
FORMS = (("whole", "", 0.62), ("cut", "_cut", 0.22), ("piece", "_piece", 0.16))
NOTE = "mot"
NOTE_SIZE = (16.8, 10.9, 0.5)   # feuille de Note02.nif, en unités de jeu
HANDFUL = 6                     # fromages lâchés à la fois
FALL, REST = 80, 240            # images de simulation par poignée, puis par repos final
MARGIN = 0.0015                 # mètres d'air entre deux enveloppes au repos : invisible, et rien ne se traverse
ROUNDS = 6                      # repos successifs, au plus
STILL = 0.0004                  # mètres parcourus dans les vingt dernières images, au plus
OVERFLOW = 1.6                  # quelques fromages au pied du tas : rayon toléré, rapporté à celui du plan
TILT = math.radians(18)


def reader():
    """Lecteur de NIF de PyNifly, à l'emplacement que donne la configuration du toolkit."""
    config = json.loads(pathlib.Path(os.environ["LOCALAPPDATA"], "SkyrimAIToolkit", "toolkit.json").read_text(encoding="utf-8"))
    sys.path.insert(0, str(pathlib.Path(config["tools"]["pynifly"]).parent))
    from pyn.pynifly import NifFile
    return NifFile


def corners(nif, path):
    """Sommets et triangles d'un fromage, dans le repère de sa référence, en mètres."""
    file = nif(str(path))
    try:
        shape = file.shapes[0]
        t = shape.transform
        turn = np.array([list(r) for r in t.rotation]).reshape(3, 3) * t.scale
        return (np.asarray(shape.verts, float) @ turn.T + np.array(list(t.translation))) * UNIT, np.asarray(shape.tris, int)
    finally:
        file.close()


def slab():
    x, y, z = (s / 2 * UNIT for s in NOTE_SIZE)
    points = np.array([(sx * x, sy * y, sz * z) for sx in (-1, 1) for sy in (-1, 1) for sz in (-1, 1)])
    return points, np.array([(0, 1, 3), (0, 3, 2), (4, 6, 7), (4, 7, 5), (0, 4, 5), (0, 5, 1), (2, 3, 7), (2, 7, 6), (0, 2, 6), (0, 6, 4), (1, 5, 7), (1, 7, 3)])


def mesh_of(name, points, faces):
    data = bpy.data.meshes.new(name)
    data.from_pydata([tuple(p) for p in points], [], [tuple(f) for f in faces])
    return data


def solid(points, faces):
    """Un objet et son enveloppe, ramenés à leur centre de volume : la simulation prend l'origine de l'objet pour centre de gravité."""
    middle = centroid(points)
    return {"points": points - middle, "faces": faces, "middle": middle, "hull": hull_of("enveloppe", points - middle)}


def centroid(points):
    hull = hull_of("mesure", points)
    hull.calc_loop_triangles()
    corners = np.array([[hull.vertices[i].co for i in t.vertices] for t in hull.loop_triangles])
    bpy.data.meshes.remove(hull)
    volumes = np.einsum("ij,ij->i", corners[:, 0], np.cross(corners[:, 1], corners[:, 2]))
    return (corners.sum(1) / 4 * volumes[:, None]).sum(0) / volumes.sum()


def hull_of(name, points):
    bm = bmesh.new()
    for p in points:
        bm.verts.new(p)
    bmesh.ops.convex_hull(bm, input=bm.verts)
    data = bpy.data.meshes.new(name)
    bm.to_mesh(data)
    bm.free()
    return data


def game_rotation(matrix):
    """Angles d'une référence de Skyrim : axes parcourus X, Y, Z, chacun dans le sens inverse de Blender."""
    turn = matrix.to_euler("ZYX")
    back = Matrix.Rotation(turn.x, 3, "X") @ Matrix.Rotation(turn.y, 3, "Y") @ Matrix.Rotation(turn.z, 3, "Z")
    if max(abs(a - b) for r, s in zip(back, matrix.to_3x3()) for a, b in zip(r, s)) > 1e-4:
        raise SystemExit("convention de rotation rompue")
    return [-turn.x, -turn.y, -turn.z]


class Ground:
    """Matière du jeu autour d'un pied de tas, ramenée à l'origine."""

    def __init__(self, entry):
        self.foot = np.array(entry["foot"])
        self.triangles = np.array(entry["triangles"]).reshape(-1, 3, 3) * UNIT
        points, faces = self.triangles.reshape(-1, 3), np.arange(len(self.triangles) * 3).reshape(-1, 3)
        self.tree = BVHTree.FromPolygons(points.tolist(), faces.tolist())
        self.object = bpy.data.objects.new("sol", mesh_of("sol", points, faces))

    def open_side(self):
        """Direction du plus grand dégagement : c'est là que le joueur arrive, et qu'on laisse le mot."""
        def reach(angle):
            hit = self.tree.ray_cast(Vector((0, 0, 40 * UNIT)), Vector((math.cos(angle), math.sin(angle), 0)))
            return hit[3] if hit[0] is not None else 99.0
        turns = [math.tau * i / 24 for i in range(24)]
        distances = [min(reach(a), 220 * UNIT) for a in turns]
        return turns[max(range(24), key=lambda i: sum(distances[(i + k) % 24] for k in range(-3, 4)))]


class Heap:
    """Un essai : les fromages d'un tas tirés dans un ordre et une forme donnés par la graine."""

    def __init__(self, plan, ground, library, seed):
        self.plan, self.ground, self.library = plan, ground, library
        self.rng = random.Random(f"{plan['id']} {seed}")
        self.radius = plan["rayon"] * UNIT
        self.scene = bpy.context.scene
        self.objects = []

    def draw(self):
        """Fromages du tas, les plus gros en premier : ils font l'assise."""
        items = []
        for cheese, count in self.plan["fromages"].items():
            forms = [(form, suffix, share) for form, suffix, share in FORMS if cheese + suffix in self.library]
            items += [(cheese, *self.rng.choices([f[:2] for f in forms], [f[2] for f in forms])[0]) for _ in range(count)]
        size = lambda item: float(np.prod(np.ptp(self.library[item[0] + item[2]]["points"], axis=0)))
        return sorted(items, key=lambda item: -size(item) * self.rng.uniform(0.6, 1.4))

    def world(self):
        if self.scene.rigidbody_world:
            bpy.ops.rigidbody.world_remove()
        bpy.ops.rigidbody.world_add()
        world = self.scene.rigidbody_world
        world.collection = bpy.data.collections.new("corps")
        world.substeps_per_frame, world.solver_iterations = 12, 40
        self.scene.render.fps = 60
        self.add(self.ground.object, "PASSIVE", "MESH")
        return world

    def add(self, obj, kind, shape, mass=1.0):
        if obj.name not in self.scene.collection.objects:
            self.scene.collection.objects.link(obj)
        self.scene.rigidbody_world.collection.objects.link(obj)
        body = obj.rigid_body
        body.type, body.collision_shape, body.mass = kind, shape, mass
        body.friction, body.restitution = 0.95, 0.0
        # Bullet ignore la résistance au roulement : sans ces freins, une meule tombée sur la tranche roule jusqu'au bout de la salle.
        body.linear_damping, body.angular_damping = 0.8, 0.99
        body.use_deactivation, body.deactivate_linear_velocity, body.deactivate_angular_velocity = True, 0.05, 0.3
        body.use_margin, body.collision_margin = True, MARGIN

    def hoop(self):
        """Paroi provisoire autour du tas, le temps des chutes."""
        turns = [math.tau * i / 40 for i in range(40)]
        points = [(self.radius * math.cos(a), self.radius * math.sin(a), z) for z in (-0.2, 3.0) for a in turns]
        faces = [(i, (i + 1) % 40, 40 + (i + 1) % 40) for i in range(40)] + [(i, 40 + (i + 1) % 40, 40 + i) for i in range(40)]
        wall = bpy.data.objects.new("cerceau", mesh_of("cerceau", points, faces))
        self.add(wall, "PASSIVE", "MESH")
        wall.rigid_body.friction = 0.2
        return wall

    def top(self, x, y, reach):
        """Hauteur de ce qui occupe déjà la place où tombe un fromage."""
        high = 0.0
        for obj in self.objects:
            box = [obj.matrix_world @ Vector(c) for c in obj.bound_box]
            if min(c.x for c in box) < x + reach and max(c.x for c in box) > x - reach and min(c.y for c in box) < y + reach and max(c.y for c in box) > y - reach:
                high = max(high, *(c.z for c in box))
        return high

    def spawn(self, key, x, y, tilt=TILT):
        points = self.library[key]["points"]
        turn = Euler((self.rng.uniform(-tilt, tilt), self.rng.uniform(-tilt, tilt), self.rng.uniform(0, math.tau))).to_matrix()
        placed = points @ np.array(turn).T
        middle = (placed.min(0) + placed.max(0)) / 2
        reach = float(np.abs(placed[:, :2] - middle[:2]).max())
        obj = bpy.data.objects.new(key, self.library[key]["hull"])
        obj.matrix_world = Matrix.Translation((x - middle[0], y - middle[1], self.top(x, y, reach) - placed[:, 2].min() + 1.2 * UNIT)) @ turn.to_4x4()
        obj["key"] = key
        self.objects.append(obj)
        self.add(obj, "ACTIVE", "CONVEX_HULL", max(0.2, float(np.prod(np.ptp(points, axis=0))) * 700))
        bpy.context.view_layer.update()
        return obj

    def run(self, frames):
        """Avance la simulation, puis fait de l'état atteint le nouveau départ. Rend le plus grand déplacement des vingt dernières images."""
        cache = self.scene.rigidbody_world.point_cache
        cache.frame_start, cache.frame_end = 1, frames
        self.scene.frame_start, self.scene.frame_end = 1, frames
        before = {}
        for frame in range(1, frames + 1):
            self.scene.frame_set(frame)
            if frame == frames - 20:
                before = {o.name: o.matrix_world.translation.copy() for o in self.objects}
        graph = bpy.context.evaluated_depsgraph_get()
        reached = {o.name: o.evaluated_get(graph).matrix_world.copy() for o in self.objects}
        self.scene.frame_set(1)
        for obj in self.objects:
            obj.matrix_world = reached[obj.name]
        bpy.ops.ptcache.free_bake_all()
        bpy.context.view_layer.update()
        return max((reached[n].translation - p).length for n, p in before.items())

    def middle(self, obj):
        return obj.matrix_world @ (sum((Vector(c) for c in obj.bound_box), Vector()) / 8)

    def strays(self):
        return [o for o in self.objects if o["key"] != NOTE and (math.hypot(*self.middle(o)[:2]) > self.radius * OVERFLOW or self.middle(o).z < -0.02)]

    def build(self):
        self.world()
        hoop = self.hoop()
        items = self.draw()
        for start in range(0, len(items), HANDFUL):
            spread = 0.72 * (1 - 0.75 * start / len(items))
            for cheese, _, suffix in items[start:start + HANDFUL]:
                r, a = self.radius * spread * math.sqrt(self.rng.random()), self.rng.uniform(0, math.tau)
                self.spawn(cheese + suffix, r * math.cos(a), r * math.sin(a))
            self.run(FALL)
        bpy.data.objects.remove(hoop)
        self.run(FALL)
        self.settle(FALL)
        self.leave_note()
        self.moved = self.settle(REST)

    def settle(self, frames):
        """Laisse reposer jusqu'à l'immobilité ; un fromage qui a roulé retombe au sommet. Rend le dernier déplacement."""
        for _ in range(ROUNDS):
            for obj in self.strays():
                key = obj["key"]
                self.objects.remove(obj)
                bpy.data.objects.remove(obj)
                self.spawn(key, self.rng.uniform(-0.2, 0.2) * self.radius, self.rng.uniform(-0.2, 0.2) * self.radius)
            moved = self.run(frames)
            if moved < STILL and not self.strays():
                break
        return moved

    def leave_note(self):
        """Le mot au sol, devant le tas, tourné vers celui qui arrive."""
        side = self.ground.open_side()
        ahead = Vector((math.cos(side), math.sin(side), 0))
        aside = Vector((-ahead.y, ahead.x, 0))
        edge = max((o.matrix_world @ Vector(c)).dot(ahead) for o in self.objects if abs(self.middle(o).dot(aside)) < 20 * UNIT for c in o.bound_box)
        spot = ahead * (edge + 9 * UNIT)
        note = self.spawn(NOTE, spot.x, spot.y, tilt=0.0)
        note.matrix_world = Matrix.Translation(note.matrix_world.translation) @ Matrix.Rotation(side + math.pi / 2 + self.rng.uniform(-0.35, 0.35), 4, "Z")

    def faults(self):
        found = [f"{o['key']} à {math.hypot(*self.middle(o)[:2]) / UNIT:.0f}" for o in self.strays()]
        if self.moved > STILL:
            found.append(f"bouge encore de {self.moved * 1000:.2f} mm")
        trees = [(o["key"], self.tree(o)) for o in self.objects]
        found += [f"{k} traverse le décor" for k, t in trees if t.overlap(self.ground.tree)]
        found += [f"{a} traverse {b}" for i, (a, s) in enumerate(trees) for b, t in trees[i + 1:] if s.overlap(t)]
        return found

    def tree(self, obj):
        entry = self.library[obj["key"]]
        points = entry["points"] @ np.array(obj.matrix_world.to_3x3()).T + np.array(obj.matrix_world.translation)
        return BVHTree.FromPolygons(points.tolist(), entry["faces"].tolist())

    def spread(self):
        return float(np.mean([math.hypot(*self.middle(o)[:2]) for o in self.objects]))

    def height(self):
        return max((o.matrix_world @ Vector(c)).z for o in self.objects for c in o.bound_box) / UNIT

    def origin(self, obj):
        """Origine du modèle, d'où Skyrim le pose."""
        return obj.matrix_world @ Vector(-self.library[obj["key"]]["middle"])

    def rows(self):
        names = {c + suffix: f"{c}/{form}" for c in self.plan["fromages"] for form, suffix, _ in FORMS} | {NOTE: NOTE}
        return [{
            "tas": self.plan["id"],
            "item": names[o["key"]],
            "position": [round(float(v), 3) for v in np.array(self.origin(o)) / UNIT + self.ground.foot],
            "rotation": [round(v, 5) for v in game_rotation(o.matrix_world)],
        } for o in self.objects]

    def clear(self):
        for obj in self.objects:
            bpy.data.objects.remove(obj)
        self.objects = []


def library(plans, data):
    nif, shelf = reader(), {}
    for cheese in sorted({c for p in plans for c in p["fromages"]}):
        for _, suffix, _ in FORMS:
            path = data / "meshes" / "additionalcheese" / f"{cheese}{suffix}.nif"
            if path.exists():
                shelf[cheese + suffix] = solid(*corners(nif, path))
    shelf[NOTE] = solid(*slab())
    return shelf


def ground_for(plan, files):
    near = [g for f in files for cell, grounds in f.items() if cell == plan["cellule"] for g in grounds if math.dist(g["foot"], plan["pied"]) < 2]
    if not near:
        raise SystemExit(f"{plan['id']} : aucun sol extrait à {plan['pied']}")
    return Ground(near[0])


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("--sols", nargs="+", required=True, type=pathlib.Path)
    parser.add_argument("--data", type=pathlib.Path, default=ROOT / "dist" / "Data")
    parser.add_argument("--seul")
    parser.add_argument("--essais", type=int, default=6)
    args = parser.parse_args(sys.argv[sys.argv.index("--") + 1:])
    plans = json.loads((ROOT / "catalog" / "tas.json").read_text(encoding="utf-8"))["tas"]
    output = ROOT / "catalog" / "placements-tas.json"
    kept = [r for r in json.loads(output.read_text(encoding="utf-8")) if r["tas"] != args.seul] if args.seul else []
    files = [json.loads(p.read_text(encoding="utf-8")) for p in args.sols]
    chosen = [p for p in plans if args.seul in (None, p["id"])]
    for obj in list(bpy.data.objects):
        bpy.data.objects.remove(obj)
    shelf = library(chosen, args.data)
    for plan in chosen:
        ground, best = ground_for(plan, files), None
        for seed in range(args.essais):
            heap = Heap(plan, ground, shelf, seed)
            heap.build()
            faults = heap.faults()
            print(f"TAS {plan['id']} essai {seed} : haut {heap.height():.0f}, étalement {heap.spread() / UNIT:.0f}, {', '.join(faults[:6]) or 'tient'}", flush=True)
            if not faults and (best is None or heap.spread() < best[0]):
                best = heap.spread(), heap.rows()
            heap.clear()
        if best is None:
            raise SystemExit(f"{plan['id']} : aucun essai ne tient")
        kept += best[1]
        bpy.data.objects.remove(ground.object)
    order = [p["id"] for p in plans]
    kept.sort(key=lambda r: order.index(r["tas"]))
    output.write_text("[\n" + ",\n".join(json.dumps(r, ensure_ascii=False) for r in kept) + "\n]\n", encoding="utf-8", newline="\n")
    print(f"TAS écrits : {len(kept)} objets", flush=True)


if __name__ == "__main__":
    main()
