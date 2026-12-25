"""Étage Blender : spec JSON → meshes entier / entamé / part (NIF) + données de surface pour la synthèse des textures.

blender --background --python mesh.py -- <gabarit.nif> <dossier Data> <dossier work> <spec.json> ...
"""
import json
import math
import pathlib
import sys

import addon_utils
import bmesh
import bpy
import numpy as np
from mathutils import geometry, Matrix, Vector
from mathutils.bvhtree import BVHTree

sys.path.insert(0, str(pathlib.Path(__file__).parent))
import shapes  # noqa: E402

NAMESPACE = "additionalcheese"
PASTE_BAND = 0.30            # part haute de l'atlas réservée à la tranche
PLANE_GRID = (128, 128)
WHEEL_WIDTH, WHEEL_MASS = 31.57, 25.0     # meule vanilla : l'étalon d'échelle et de masse
HAVOK = 69.99125


def game_scale(size_cm, override=None):
    """Compresse les tailles réelles : une petite pièce reste visible et saisissable, une meule reste portable."""
    return (override or 4.9 * size_cm ** 0.49) / size_cm


def new_mesh(name, verts, faces, mats, face_mats):
    mesh = bpy.data.meshes.new(name)
    mesh.from_pydata(verts, [], faces)
    for m in mats:
        mesh.materials.append(m)
    mesh.polygons.foreach_set("material_index", face_mats)
    mesh.validate()
    mesh.update()
    return mesh


def add_object(name, mesh):
    obj = bpy.data.objects.new(name, mesh)
    bpy.context.scene.collection.objects.link(obj)
    return obj


def activate(obj):
    bpy.ops.object.select_all(action="DESELECT")
    obj.select_set(True)
    bpy.context.view_layer.objects.active = obj


def recalc_outward(mesh):
    bm = bmesh.new()
    bm.from_mesh(mesh)
    bmesh.ops.recalc_face_normals(bm, faces=bm.faces)
    bm.to_mesh(mesh)
    bm.free()


# --- coupe --------------------------------------------------------------------------------------------------------------

def cutter(cut, low, high, paste):
    """Volume du couteau et plans de tranche. Chaque plan : origine, axe s (horizontal), axe z, étendues et rectangle UV."""
    size = max(high - low) * 3
    z0, z1 = low.z, high.z
    reach = max(abs(low.x), abs(high.x), abs(low.y), abs(high.y)) * 1.02
    kind = cut["type"]
    if kind == "wedge":
        facing, half = math.radians(cut.get("facing", -62)), math.radians(cut.get("angle", 70) / 2)
        planes = [dict(origin=Vector((0, 0, 0)), axis=Vector((math.cos(a), math.sin(a), 0)), span=(0, reach)) for a in (facing - half, facing + half)]
        a, b = (p["axis"] * size for p in planes)
        outline = [Vector((0, 0, 0)), a, (a + b).normalized() * size * 2, b]
        sides = [0, None, None, 1]
    else:
        if kind == "half":
            normal, offset = Vector((math.cos(math.radians(cut.get("facing", -80))), math.sin(math.radians(cut.get("facing", -80))), 0)), cut.get("offset", 0.0)
        else:
            normal, offset = Vector((1, 0, 0)), low.x + (high.x - low.x) * cut.get("at", 0.68)
        along = Vector((-normal.y, normal.x, 0))
        corners = [Vector((x, y, 0)).dot(along) for x in (low.x, high.x) for y in (low.y, high.y)]
        planes = [dict(origin=normal * offset, axis=along, span=(min(corners) * 1.02, max(corners) * 1.02))]
        base = normal * offset
        outline = [base - along * size, base + normal * size - along * size, base + normal * size + along * size, base + along * size]
        sides = [None, None, None, 0]
    width = 1 / len(planes)
    for i, p in enumerate(planes):
        p.update(z=(z0 - 0.02, z1 + 0.02), rect=(i * width + 0.012, (i + 1) * width - 0.012, 1 - PASTE_BAND + 0.012, 1 - 0.012))
    count = len(outline)
    verts = [(p.x, p.y, z) for z in (z0 - size, z1 + size) for p in outline]
    faces = [tuple(reversed(range(count))), tuple(range(count, 2 * count))] + [(k, (k + 1) % count, count + (k + 1) % count, count + k) for k in range(count)]
    mesh = new_mesh("knife", verts, faces, [paste], [0] * len(faces))
    recalc_outward(mesh)
    uv = mesh.uv_layers.new(name="UVMap")
    for poly in mesh.polygons:
        side = sides[poly.index - 2] if poly.index >= 2 else None
        for li in poly.loop_indices:
            co = mesh.vertices[mesh.loops[li].vertex_index].co
            uv.data[li].uv = plane_uv(planes[side], co) if side is not None else (0.5, 1 - PASTE_BAND / 2)
    return add_object("knife", mesh), planes


def plane_uv(p, co):
    s = (co - p["origin"]).dot(p["axis"])
    (s0, s1), (z0, z1), (u0, u1, v0, v1) = p["span"], p["z"], p["rect"]
    return u0 + (u1 - u0) * (s - s0) / (s1 - s0), v0 + (v1 - v0) * (co.z - z0) / (z1 - z0)


def volume_of(mesh):
    bm = bmesh.new()
    bm.from_mesh(mesh)
    volume = abs(bm.calc_volume(signed=True))
    bm.free()
    return volume


def boolean(obj, knife, operation, solver):
    mod = obj.modifiers.new("cut", "BOOLEAN")
    mod.operation, mod.object, mod.solver = operation, knife, solver[0]
    if solver[0] == "EXACT":
        mod.use_self, mod.material_mode = solver[1], "TRANSFER"
    mesh = bpy.data.meshes.new_from_object(obj.evaluated_get(bpy.context.evaluated_depsgraph_get()))
    obj.modifiers.remove(mod)
    return mesh


def hull_caps(mesh, planes, paste):
    """Rebouche une tranche au contour croisé (brin replié sur lui-même) par l'enveloppe convexe de sa section."""
    bm = bmesh.new()
    bm.from_mesh(mesh)
    layer = bm.loops.layers.uv.active
    caps = [f for f in bm.faces if f.material_index == paste]
    kept = [v.co for f in bm.faces if f.material_index != paste for v in f.verts]
    points = {tuple(v.co) for f in caps for v in f.verts}
    bmesh.ops.delete(bm, geom=caps, context="FACES_ONLY")
    for plane in planes:
        axis = plane["axis"]
        normal = Vector((-axis.y, axis.x, 0))
        section = [Vector(c) for c in points if abs((Vector(c) - plane["origin"]).dot(normal)) < 1e-3]
        if len(section) < 3:
            continue
        flat = [Vector(((c - plane["origin"]).dot(axis), c.z)) for c in section]
        ring = [section[i] for i in geometry.convex_hull_2d(flat)]
        middle = sum(((c - plane["origin"]).dot(normal) for c in kept), 0.0)
        face = bm.faces.new([bm.verts.new(c) for c in ring])
        face.material_index = paste
        face.normal_update()
        if face.normal.dot(normal) * middle > 0:      # la tranche regarde à l'opposé de la matière
            face.normal_flip()
        for loop in face.loops:
            loop[layer].uv = plane_uv(plane, loop.vert.co)
    bm.to_mesh(mesh)
    bm.free()


def lift_caps(mesh, paste, amount):
    """Décale les tranches vers l'extérieur : deux pièces qui se recouvrent ne partagent plus le même plan."""
    shift = {}
    for face in mesh.polygons:
        if face.material_index == paste:
            for v in face.vertices:
                shift.setdefault(v, []).append(face.normal.copy())
    for v, normals in shift.items():
        mesh.vertices[v].co += sum(normals, Vector()).normalized() * amount


def split(obj, knife, planes, paste):
    """(reste, part) : on garde le premier solveur dont les deux morceaux redonnent bien le volume entier."""
    whole = volume_of(obj.data)
    for solver in (("EXACT", False), ("MANIFOLD", False), ("EXACT", True), ("FLOAT", False)):
        remain, piece = (boolean(obj, knife, operation, solver) for operation in ("DIFFERENCE", "INTERSECT"))
        if abs(volume_of(remain) + volume_of(piece) - whole) < 0.03 * whole:
            if solver != ("EXACT", False):      # le solveur strict échoue sur une surface qui se recoupe
                hull_caps(remain, planes, paste)
                hull_caps(piece, planes, paste)
            return remain, piece
    raise RuntimeError(f"coupe impossible pour {obj.data.name} : aucun solveur ne conserve le volume")


# --- données de surface ---------------------------------------------------------------------------------------------------

def surface_dump(mesh, names, planes, tree):
    """Triangles (uv, position, normale, matière) et plans de tranche échantillonnés avec leur distance à la croûte."""
    mesh.calc_loop_triangles()
    loops = np.empty(len(mesh.loop_triangles) * 3, np.int32)
    mesh.loop_triangles.foreach_get("loops", loops)
    verts = np.empty(len(mesh.loop_triangles) * 3, np.int32)
    mesh.loop_triangles.foreach_get("vertices", verts)
    mat = np.empty(len(mesh.loop_triangles), np.int32)
    mesh.loop_triangles.foreach_get("material_index", mat)
    uv = np.empty(len(mesh.loops) * 2, np.float32)
    mesh.uv_layers.active.data.foreach_get("uv", uv)
    co = np.empty(len(mesh.vertices) * 3, np.float32)
    mesh.vertices.foreach_get("co", co)
    normals = np.empty(len(mesh.loops) * 3, np.float32)
    mesh.corner_normals.foreach_get("vector", normals)
    data = dict(uv=uv.reshape(-1, 2)[loops].reshape(-1, 3, 2), pos=co.reshape(-1, 3)[verts].reshape(-1, 3, 3),
                nrm=normals.reshape(-1, 3)[loops].reshape(-1, 3, 3), mat=mat, names=np.array(names))
    for i, p in enumerate(planes):
        nx, nz = PLANE_GRID
        depth = np.zeros((nz, nx), np.float32)
        for row in range(nz):
            for col in range(nx):
                point = p["origin"] + p["axis"] * (p["span"][0] + (p["span"][1] - p["span"][0]) * (col + 0.5) / nx)
                point.z = p["z"][0] + (p["z"][1] - p["z"][0]) * (row + 0.5) / nz
                depth[row, col] = tree.find_nearest(point)[3] or 0
        data[f"plane{i}"] = depth
        data[f"plane{i}_frame"] = np.array([*p["origin"], *p["axis"], *p["span"], *p["z"], *p["rect"]], np.float32)
    data["planes"] = np.array(len(planes))
    return data


# --- NIF ------------------------------------------------------------------------------------------------------------------

def hull(points, limit=30):
    """Enveloppe convexe réduite : les points extrêmes dans des directions régulières."""
    golden, chosen = math.pi * (3 - math.sqrt(5)), []
    for k in range(limit):
        z = 1 - 2 * (k + 0.5) / limit
        r = math.sqrt(1 - z * z)
        d = Vector((r * math.cos(golden * k), r * math.sin(golden * k), z))
        chosen.append(max(points, key=d.dot))
    bm = bmesh.new()
    for p in {tuple(round(c, 4) for c in p) for p in chosen}:
        bm.verts.new(p)
    bmesh.ops.convex_hull(bm, input=bm.verts)
    bmesh.ops.delete(bm, geom=[v for v in bm.verts if not v.link_faces], context="VERTS")
    volume = abs(bm.calc_volume(signed=True))
    return bm, volume


def write_nif(template, path, name, mesh, texture, gloss):
    for o in list(bpy.data.objects):
        if o.get("keep") is None:
            bpy.data.objects.remove(o)
    bpy.ops.object.select_all(action="DESELECT")
    bpy.context.view_layer.objects.active = None
    before = set(bpy.data.objects)
    bpy.ops.import_scene.pynifly(filepath=template)
    made = [o for o in bpy.data.objects if o not in before]
    shape = next(o for o in made if o.type == "MESH" and not o.name.startswith("bhk"))
    body = next(o for o in made if o.name.startswith("bhk"))
    root = next(o for o in made if o.get("pynRoot"))
    material = shape.data.materials[0]
    material["BSShaderTextureSet_Diffuse"] = f"textures\\{NAMESPACE}\\{texture}.dds"
    material["BSShaderTextureSet_Normal"] = f"textures\\{NAMESPACE}\\{texture}_n.dds"
    shader = next(n for n in material.node_tree.nodes if n.type == "GROUP" and "Shader" in n.name)
    for key, value in (("Glossiness", gloss["power"]), ("Specular Str", gloss["strength"]), ("Specular Color", (*gloss["color"], 1))):
        if key in shader.inputs:
            shader.inputs[key].default_value = value
    mesh.materials.clear()
    mesh.materials.append(material)
    mesh.polygons.foreach_set("material_index", [0] * len(mesh.polygons))
    shape.data, shape.location = mesh, (0, 0, 0)
    shape.name = f"{name}:0"
    shape["pynNodeName"] = f"{name}:0"
    root.name = f"{name}:ROOT"
    root["pynNodeName"] = name

    points = [v.co.copy() for v in mesh.vertices]
    bm, volume = hull(points)
    center = sum((v.co for v in bm.verts), Vector()) / len(bm.verts)
    bm.transform(body.matrix_world.inverted())
    collision = bpy.data.meshes.new("collision")
    bm.to_mesh(collision)
    bm.free()
    body.data = collision
    size = max(max(p[i] for p in points) - min(p[i] for p in points) for i in range(3))
    mass = min(max(WHEEL_MASS * volume / (math.pi * (WHEEL_WIDTH / 2) ** 2 * 15.79), 0.8), 60)
    ratio = mass / body.rigid_body.mass * (size / WHEEL_WIDTH) ** 2
    body.rigid_body.mass = mass
    props = body.pyn_rigidbody
    props.inertiaMatrix = [v * ratio for v in props.inertiaMatrix]
    props.center = (*(c / HAVOK for c in center), 0)
    bpy.ops.object.select_all(action="DESELECT")
    for o in made:
        o.select_set(True)
    bpy.context.view_layer.objects.active = root
    path.parent.mkdir(parents=True, exist_ok=True)
    bpy.ops.export_scene.pynifly(filepath=str(path), target_game="SKYRIMSE")
    if not path.exists():
        raise RuntimeError(f"NIF non écrit : {path}")
    return round(mass, 1)


# --- un fromage -------------------------------------------------------------------------------------------------------------

def finish(mesh, angle):
    """Arêtes vives : angle franc ou frontière entre deux matières."""
    mesh.shade_smooth()
    mesh.set_sharp_from_angle(angle=math.radians(angle))
    owners = {}
    for p in mesh.polygons:
        for key in p.edge_keys:
            owners.setdefault(key, set()).add(p.material_index)
    for e in mesh.edges:
        if len(owners.get(e.key, ())) > 1:
            e.use_edge_sharp = True


def joined(meshes, name):
    objects = [add_object(name, m) for m in meshes if len(m.polygons)]
    activate(objects[0])
    for o in objects[1:]:
        o.select_set(True)
    if len(objects) > 1:
        bpy.ops.object.join()
    return objects[0].data


def build(spec, template, data_root, work_root):
    for o in list(bpy.data.objects):
        bpy.data.objects.remove(o)
    parts = shapes.assemble(spec)
    low = Vector([min(v[i] for p in parts for v in p.verts) for i in range(3)])
    high = Vector([max(v[i] for p in parts for v in p.verts) for i in range(3)])
    names = list(dict.fromkeys([p.mat for p in parts])) + ["paste"]
    mats = [bpy.data.materials.new(n) for n in names]

    verts, faces = shapes.merged(parts)
    face_mats = [names.index(p.mat) for p in parts for _ in p.faces]
    whole = new_mesh("whole", verts, faces, mats, face_mats)
    if len(whole.polygons) != len(faces):
        raise RuntimeError(f"géométrie invalide : {len(faces) - len(whole.polygons)} faces rejetées")
    recalc_outward(whole)
    obj = add_object("whole", whole)
    activate(obj)
    whole.uv_layers.new(name="UVMap")
    bpy.ops.object.mode_set(mode="EDIT")
    bpy.ops.mesh.select_all(action="SELECT")
    bpy.ops.uv.smart_project(angle_limit=math.radians(spec.get("uv_angle", 66)), island_margin=0.006, area_weight=0.6, correct_aspect=True)
    bpy.ops.object.mode_set(mode="OBJECT")
    cut = spec.get("cut")
    band = PASTE_BAND if cut else 0.0
    uv = whole.uv_layers.active
    coords = np.empty(len(whole.loops) * 2, np.float32)
    uv.data.foreach_get("uv", coords)
    coords[1::2] *= 1 - band
    uv.data.foreach_set("uv", coords)
    finish(whole, max(p.sharp for p in parts))

    meshes, planes = {"whole": whole.copy()}, []
    body_verts, body_faces = shapes.merged([p for p in parts if p.body])
    tree = BVHTree.FromPolygons(body_verts, body_faces)
    if cut:
        knife, planes = cutter(cut, low, high, mats[-1])
        remain, piece, first = [], [], 0
        for p in parts:
            loops = slice(whole.polygons[first].loop_start, whole.polygons[first + len(p.faces) - 1].loop_start + whole.polygons[first + len(p.faces) - 1].loop_total)
            indices = [[whole.loops[li].vertex_index for li in whole.polygons[first + k].loop_indices] for k in range(len(p.faces))]
            base = min(min(f) for f in indices)
            sub = new_mesh(p.mat, p.verts, [tuple(i - base for i in f) for f in indices], mats, [names.index(p.mat)] * len(p.faces))
            layer = sub.uv_layers.new(name="UVMap")
            layer.data.foreach_set("uv", coords.reshape(-1, 2)[loops].ravel())
            sub.shade_smooth()
            first += len(p.faces)
            if p.cut == "whole":
                continue
            if not p.cut:
                remain.append(sub)
                continue
            part_obj = add_object("part", sub)
            level = 0.004 * (len(piece) % 8)
            for target, result in zip((remain, piece), split(part_obj, knife, planes, names.index("paste"))):
                if not p.body and len(result.polygons):
                    blend_accessory_ends(result, names.index("paste"), names.index(p.mat))
                lift_caps(result, names.index("paste"), level)
                target.append(result)
            bpy.data.objects.remove(part_obj)
        meshes["cut"] = joined(remain, "cut")
        if cut["type"] != "half" or cut.get("piece"):
            meshes["piece"] = joined(piece, "piece")
        for key in ("cut", "piece"):
            if key in meshes:
                finish(meshes[key], max(p.sharp for p in parts))
                meshes[key] = meshes[key].copy()

    work = work_root / spec["id"]
    work.mkdir(parents=True, exist_ok=True)
    np.savez_compressed(work / "surface.npz", **surface_dump(whole, names, planes, tree))

    scale = game_scale(max(high - low), spec.get("game_size"))
    gloss = {"power": 40, "strength": 1.0, "color": (0.35, 0.35, 0.35), **spec.get("gloss", {})}
    report = dict(id=spec["id"], cm=[round(v, 1) for v in high - low], units=[round(v * scale, 1) for v in high - low], tris={}, mass={})
    for key, mesh in meshes.items():
        mesh.transform(Matrix.Scale(scale, 4))
        if key == "piece":
            xs, ys, zs = zip(*[v.co for v in mesh.vertices])
            mesh.transform(Matrix.Translation((-(min(xs) + max(xs)) / 2, -(min(ys) + max(ys)) / 2, -min(zs))))
        mesh.calc_loop_triangles()
        report["tris"][key] = len(mesh.loop_triangles)
        suffix = "" if key == "whole" else f"_{key}"
        path = data_root / "meshes" / NAMESPACE / f"{spec['id']}{suffix}.nif"
        report["mass"][key] = write_nif(template, path, spec["id"] + suffix, mesh, spec["id"], gloss)
    (work / "report.json").write_text(json.dumps(report), "utf8")
    return report


def blend_accessory_ends(mesh, paste, own):
    """La coupe d'une bande ou d'une corde garde la matière de l'accessoire, pas celle de la pâte."""
    uv = mesh.uv_layers.active.data
    anchor = next((tuple(uv[p.loop_start].uv) for p in mesh.polygons if p.material_index != paste), None)
    for p in mesh.polygons:
        if p.material_index == paste and anchor:
            p.material_index = own
            for li in p.loop_indices:
                uv[li].uv = anchor


def main():
    template, data_root, work_root, *specs = sys.argv[sys.argv.index("--") + 1:]
    addon_utils.enable("io_scene_nifly", default_set=True)
    failed = 0
    for file in specs:
        spec = json.loads(pathlib.Path(file).read_text("utf8"))
        try:
            print("BUILT", json.dumps(build(spec, template, pathlib.Path(data_root), pathlib.Path(work_root))), flush=True)
        except Exception as e:
            failed += 1
            import traceback
            traceback.print_exc()
            print("FAILED", spec["id"], repr(e), flush=True)
    sys.exit(1 if failed else 0)


main()
