"""Empile les fromages d'une composition, laisse la physique les tasser et fige le résultat.

blender --background --python tas.py -- <composition>     compositions/<nom>.json → dispositions/<nom>.json

Un élément s'écrit <id>[_cut|_piece][@lacet] ; « / » devant le pose debout, adossé à ce qui est derrière ; « + » le marque comme
exemplaire supplémentaire. Sans lacet, la tranche (ou la grande face) regarde la caméra.
"""
import functools
import json
import math
import pathlib
import random
import re
import sys

import bpy
from mathutils import Matrix, Vector
from mathutils.geometry import convex_hull_2d

sys.path.insert(0, str(pathlib.Path(__file__).resolve().parent))
import commun  # noqa: E402

U = commun.UNIT
ITEM = re.compile(r"(?P<extra>\+?)(?P<lean>/?)(?P<model>\w+?)(?:@(?P<yaw>-?\d+))?$")
LEAN = math.radians(72)
GAP = 0.03                   # jeu laissé entre deux fromages avant la simulation
FRAMES = 420


def opening(model):
    """Direction, dans le repère du modèle, de ce qui mérite d'être vu."""
    cid, _, variant = model.rpartition("_")
    if variant not in ("cut", "piece"):
        return -90
    cut = commun.read_json(commun.CATALOG / "specs" / f"{cid}.json")["cut"]
    facing = 0 if cut["type"] == "slice" else cut.get("facing", -62)
    return facing + (180 if variant == "piece" and cut["type"] == "wedge" else 0)


class Item:
    """Un fromage orienté : sa rotation, son emprise au sol et sa hauteur, centrés sur l'origine."""

    def __init__(self, text, toward, rng):
        parts = ITEM.match(text)
        self.text, self.model, self.extra = text, parts["model"], bool(parts["extra"])
        swing = rng.choice((-1, 1)) * rng.uniform(14, 36) if self.model.endswith("_cut") else rng.uniform(-12, 12)
        yaw = float(parts["yaw"]) if parts["yaw"] else swing
        if parts["lean"]:
            self.turn = Matrix.Rotation(math.radians(toward + 90 + yaw), 4, "Z") @ Matrix.Rotation(LEAN, 4, "X")
        else:
            self.turn = Matrix.Rotation(math.radians(toward - opening(self.model) + yaw), 4, "Z")
        points = [self.turn @ v.co for v in bpy.data.objects[self.model].data.vertices]
        low, high = (Vector(f(p[i] for p in points) for i in range(3)) for f in (min, max))
        self.offset = Vector((-(low.x + high.x) / 2, -(low.y + high.y) / 2, -low.z))
        self.height = high.z - low.z
        flat = [(p + self.offset).to_2d() for p in points]
        self.outline = [flat[i] for i in convex_hull_2d(flat)]

    def reach(self, direction):
        """Étendue de part et d'autre du centre le long d'une direction horizontale."""
        return max(p.dot(direction) for p in self.outline)


class Stack:
    """Fromages posés les uns sur les autres ; se déplace d'un bloc tant que la physique n'a pas pris la main."""

    def __init__(self, texts, angle, inner, z, rng, ledge, center=None):
        outward = Vector((math.sin(angle), -math.cos(angle)))
        self.items = [Item(t, -90 + math.degrees(angle) * 0.6, rng) for t in texts]
        depth, side = max(i.reach(-outward) for i in self.items), Vector((-outward.y, outward.x))
        self.inner, self.width = inner, 2 * max(i.reach(side) for i in self.items)
        self.center = center or outward * (inner + depth + GAP if inner else 0)
        self.ledge, self.levels = ledge, []
        for item in self.items:
            self.levels.append((z, z + item.height))
            z += item.height + GAP
        self.jitter = [Vector((rng.uniform(-0.1, 0.1), rng.uniform(-0.1, 0.1))) if len(texts) > 1 else Vector((0, 0)) for _ in texts]

    def outlines(self):
        for item, shift, (low, high) in zip(self.items, self.jitter, self.levels):
            yield [p + shift + self.center for p in item.outline], low, high


def separation(a, b):
    """Plus petit déplacement qui sépare deux contours convexes, ou None s'ils sont déjà disjoints."""
    best = None
    for outline in (a, b):
        for p, q in zip(outline, outline[1:] + outline[:1]):
            edge = q - p
            if edge.length < 1e-5:
                continue
            axis = Vector((edge.y, -edge.x)).normalized()
            overlap = min(max(v.dot(axis) for v in a) - min(v.dot(axis) for v in b), max(v.dot(axis) for v in b) - min(v.dot(axis) for v in a)) + GAP
            if overlap <= 0:
                return None
            if best is None or overlap < best.length:
                sign = 1 if sum(v.dot(axis) for v in b) / len(b) >= sum(v.dot(axis) for v in a) / len(a) else -1
                best = axis * overlap * sign
    return best


def spread_out(stacks, platforms):
    """Écarte les piles qui se chevauchent et les garde hors des gradins."""
    for turn in range(400):
        clashes = []
        for i, a in enumerate(stacks):
            for b in stacks[i + 1:]:
                if (a.center - b.center).length > (a.width + b.width):
                    continue
                push = max((s for p, l1, h1 in a.outlines() for q, l2, h2 in b.outlines() if l1 < h2 and l2 < h1 for s in [separation(p, q)] if s),
                           key=lambda v: v.length, default=None)
                if push:
                    clashes.append(f"{a.items[0].model}/{b.items[0].model}")
                    share = 0.5 if a.inner == b.inner else (0.8 if a.inner > b.inner else 0.2)      # la rangée extérieure cède
                    a.center -= push * share
                    b.center += push * (1 - share)
        for s in stacks:
            if s.center.length > s.ledge:            # le centre de gravité reste au-dessus de son gradin ; le mur, corrigé ensuite, l'emporte
                s.center *= s.ledge / s.center.length
            for outline, low, high in s.outlines():
                walls = [r * U for z, r in platforms[1:] if z * U > low + 0.01]
                nearest = min(closest(outline).length, 99)
                if walls and nearest < max(walls) + GAP:
                    s.center += s.center.normalized() * (max(walls) + GAP - nearest)
        if not clashes:
            break
    print(f"SPREAD {turn + 1} tours, {len(clashes)} chevauchements : {', '.join(clashes)}", flush=True)


def closest(outline):
    """Point d'un contour le plus proche de l'axe du tas."""
    best = None
    for p, q in zip(outline, outline[1:] + outline[:1]):
        edge = q - p
        t = min(1, max(0, -p.dot(edge) / max(edge.length_squared, 1e-9)))
        point = p + edge * t
        if best is None or point.length < best.length:
            best = point
    return best


def ring(tier, ledge, rng):
    """Aligne des piles le long d'un arc, dos au gradin suivant, serrées selon leur largeur."""
    inner, spread, texts = tier["inner"] * U, math.radians(tier["spread"]), [s.split() for s in tier["stacks"]]
    widths = [max(max(bpy.data.objects[ITEM.match(t)["model"]].dimensions[:2]) for t in stack) for stack in texts]
    total, travelled, stacks = sum(widths) - (widths[0] + widths[-1]) / 2, 0.0, []
    for i, stack in enumerate(texts):
        angle = -spread + 2 * spread * travelled / total if len(texts) > 1 else 0.0
        stacks.append(Stack(stack, angle, inner, tier["z"] * U, rng, ledge))
        travelled += (widths[i] + widths[min(i + 1, len(texts) - 1)]) / 2
    print(f"TIER z={tier['z']} jeu {(2 * spread * (inner + sum(widths) / len(widths) / 2) - total) / U:.0f}", flush=True)
    return stacks


@functools.lru_cache(maxsize=None)
def centred(model):
    """Copie du maillage ramenée à son centre de volume, et ce centre : la simulation prend l'origine de l'objet pour centre de gravité."""
    mesh = bpy.data.objects[model].data.copy()
    mesh.calc_loop_triangles()
    corners = [[mesh.vertices[v].co for v in t.vertices] for t in mesh.loop_triangles]
    volumes = [a.dot(b.cross(c)) for a, b, c in corners]
    centre = sum(((a + b + c) * v for (a, b, c), v in zip(corners, volumes)), Vector()) / (4 * sum(volumes))
    mesh.transform(Matrix.Translation(-centre))
    return mesh, centre


def build(plan):
    rng, stacks = random.Random(plan.get("seed", 4)), []
    ledges = {z: (radius - 1) * U for z, radius in plan["platforms"]}
    for tier in plan["tiers"]:
        stacks += ring(tier, ledges[tier["z"]], rng)
    for texts, x, y, *z in plan["free"]:
        z = z[0] if z else 0
        stacks.append(Stack(texts.split(), math.atan2(x, -y) * 0.5, 99, z * U, rng, ledges[z], Vector((x * U, y * U))))
    spread_out(stacks, plan["platforms"])
    bodies = []
    for stack in stacks:
        for item, shift, (low, _) in zip(stack.items, stack.jitter, stack.levels):
            mesh, centre = centred(item.model)
            obj = bpy.data.objects.new(item.text, mesh)
            obj.matrix_world = Matrix.Translation(item.offset + (stack.center + shift).to_3d() + Vector((0, 0, low + GAP / 2))) @ item.turn @ Matrix.Translation(centre)
            obj["model"], obj["extra"] = item.model, item.extra
            bpy.context.scene.collection.objects.link(obj)
            bodies.append(obj)
    return sorted(bodies, key=lambda o: o["extra"])


def walls(plan):
    """Meules de soutènement : elles habillent chaque gradin, sommet à la cote exacte où pose l'étage suivant (hauteur ajustée de moins de 12 %)."""
    rng, placed, floor = random.Random(plan.get("seed", 4)), [], 0.0
    for (z, radius), choices in zip(plan["platforms"][1:], plan["walls"]):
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
                place = Matrix.Translation((own * math.sin(angle), -own * math.cos(angle), low))
                placed.append((model, place @ Matrix.Rotation(rng.uniform(0, math.tau), 4, "Z") @ Matrix.Scale(scale, 4, (0, 0, 1))))
                low += bpy.data.objects[model].dimensions.z * scale
            angle += half + 0.01
        floor = z * U
    return placed


def rigid(obj, kind):
    bpy.context.view_layer.objects.active = obj
    bpy.ops.rigidbody.object_add(type=kind)
    body = obj.rigid_body
    body.collision_shape, body.friction, body.restitution = "CONVEX_HULL", 0.95, 0.0
    body.use_margin, body.collision_margin = True, 0.004
    if kind == "ACTIVE":
        size = obj.dimensions
        body.mass, body.linear_damping, body.angular_damping = max(0.2, size.x * size.y * size.z * 0.3), 0.2, 0.5
        body.use_deactivation = False        # sinon Bullet fige un corps lent au milieu de sa chute


def add_platforms(platforms):
    below = -1.0
    for z, radius in platforms:
        top = z * U
        bpy.ops.mesh.primitive_cylinder_add(vertices=96, radius=radius * U, depth=top - below, location=(0, 0, (top + below) / 2))
        rigid(bpy.context.object, "PASSIVE")


def settle(bodies, platforms):
    scene = bpy.context.scene
    if scene.rigidbody_world:                # laissé par l'import des NIF
        bpy.ops.rigidbody.world_remove()
    bpy.ops.rigidbody.world_add()
    world = scene.rigidbody_world
    world.substeps_per_frame, world.solver_iterations = 20, 60
    world.point_cache.frame_end = scene.frame_end = FRAMES
    add_platforms(platforms)
    for obj in bodies:
        rigid(obj, "ACTIVE")
    start = {o: o.matrix_world.translation.copy() for o in bodies}
    poses = {}
    for frame in range(1, FRAMES + 1):
        scene.frame_set(frame)
        if frame in (FRAMES - 12, FRAMES):
            graph = bpy.context.evaluated_depsgraph_get()
            poses[frame] = {o: o.evaluated_get(graph).matrix_world.copy() for o in bodies}
    before, final = poses.values()
    drift = max((final[o].translation - before[o].translation).length for o in bodies) / U
    print(f"REST déplacement maximal sur la dernière demi-seconde : {drift:.3f} unité", flush=True)
    for obj, matrix in final.items():
        moved = (matrix.translation - start[obj]).length / U
        if moved > 5:
            print(f"MOVED {obj['model']} {moved:.0f}", flush=True)
    return final


def entry(model, matrix, extra):
    return {"model": model, **({"extra": True} if extra else {}), "matrix": [round(v, 4) for row in matrix[:3] for v in row]}


def main():
    name = commun.script_args()[0]
    bpy.ops.wm.open_mainfile(filepath=str(commun.LIBRARY))
    plan = commun.composition(name)
    bodies = build(plan)
    counted = [re.sub(r"_(cut|piece)$", "", o["model"]) for o in bodies if not o["extra"]]
    ids = commun.cheese_ids()
    print("MISSING", *[i for i in ids if i not in counted], "| DOUBLE", *{i for i in counted if counted.count(i) > 1}, flush=True)
    final = settle(bodies, plan["platforms"])
    placed = [entry(o["model"], final[o] @ Matrix.Translation(-centred(o["model"])[1]), o["extra"]) for o in bodies] + [entry(model, matrix, True) for model, matrix in walls(plan)]
    commun.LAYOUTS.mkdir(exist_ok=True)
    lines = ",\n  ".join(json.dumps(p) for p in placed)
    (commun.LAYOUTS / f"{name}.json").write_text(f'{{\n "platforms": {json.dumps(plan["platforms"])},\n "cheeses": [\n  {lines}\n ]\n}}\n', "utf8")
    print("SETTLED", len(placed), flush=True)


if __name__ == "__main__":
    main()
