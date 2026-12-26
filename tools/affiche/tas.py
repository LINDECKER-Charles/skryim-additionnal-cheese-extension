"""Empile les fromages d'une composition, laisse la physique les tasser et fige le résultat.

blender --background --python tas.py -- <composition>     compositions/<nom>.json → dispositions/<nom>.json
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

sys.path.insert(0, str(pathlib.Path(__file__).resolve().parent))
import commun  # noqa: E402
import personnage  # noqa: E402
import soutien  # noqa: E402
from piles import GAP, Obstacle, Stack, ring, spread_out  # noqa: E402

U = commun.UNIT
FRAMES = 420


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


def build(plan, fixed):
    rng, stacks = random.Random(plan.get("seed", 4)), []
    floors = {p.z: p for p in plan["platforms"]}
    for tier in plan["tiers"]:
        stacks += ring(tier, floors[tier["z"]], rng)
    for texts, x, y, *z in plan["free"]:
        stacks.append(Stack(texts.split(), math.atan2(x, -y) * 0.5, 99, floors[z[0] if z else 0], rng, Vector((x * U, y * U))))
    spread_out(stacks, plan["platforms"], [Obstacle([o.matrix_world @ v.co for v in o.data.vertices]) for o in fixed])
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


def rigid(obj, kind, shape="CONVEX_HULL"):
    bpy.context.view_layer.objects.active = obj
    bpy.ops.rigidbody.object_add(type=kind)
    body = obj.rigid_body
    body.collision_shape, body.friction, body.restitution = shape, 0.95, 0.0
    body.use_margin, body.collision_margin = True, 0.004
    if kind == "ACTIVE":
        size = obj.dimensions
        body.mass, body.linear_damping, body.angular_damping = max(0.2, size.x * size.y * size.z * 0.3), 0.2, 0.5
        body.use_deactivation = False        # sinon Bullet fige un corps lent au milieu de sa chute


def add_platforms(platforms):
    below = -1.0
    for z, radius, y in platforms:
        top = z * U
        bpy.ops.mesh.primitive_cylinder_add(vertices=96, radius=radius * U, depth=top - below, location=(0, y * U, (top + below) / 2))
        rigid(bpy.context.object, "PASSIVE")


def settle(bodies, platforms, fixed):
    scene = bpy.context.scene
    if scene.rigidbody_world:                # laissé par l'import des NIF
        bpy.ops.rigidbody.world_remove()
    bpy.ops.rigidbody.world_add()
    world = scene.rigidbody_world
    world.substeps_per_frame, world.solver_iterations = 20, 60
    world.point_cache.frame_end = scene.frame_end = FRAMES
    add_platforms(platforms)
    for obj in fixed:
        scene.collection.objects.link(obj)
        rigid(obj, "PASSIVE", "MESH")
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
    fixed = personnage.load(plan, envelopes=True)
    for model, matrix in soutien.throne(plan):
        fixed.append(bpy.data.objects.new("trône", bpy.data.objects[model].data))
        fixed[-1].matrix_world = matrix
    bodies = build(plan, fixed)
    counted = [re.sub(r"_(cut|piece)$", "", o["model"]) for o in bodies if not o["extra"]]
    ids = commun.cheese_ids()
    print("MISSING", *[i for i in ids if i not in counted], "| DOUBLE", *{i for i in counted if counted.count(i) > 1}, flush=True)
    final = settle(bodies, plan["platforms"], fixed)
    placed = [entry(o["model"], final[o] @ Matrix.Translation(-centred(o["model"])[1]), o["extra"]) for o in bodies]
    placed += [entry(model, matrix, True) for model, matrix in soutien.walls(plan) + soutien.throne(plan)]
    commun.LAYOUTS.mkdir(exist_ok=True)
    lines = ",\n  ".join(json.dumps(p) for p in placed)
    (commun.LAYOUTS / f"{name}.json").write_text(f'{{\n "platforms": {json.dumps(plan["platforms"])},\n "cheeses": [\n  {lines}\n ]\n}}\n', "utf8")
    print("SETTLED", len(placed), flush=True)


if __name__ == "__main__":
    main()
