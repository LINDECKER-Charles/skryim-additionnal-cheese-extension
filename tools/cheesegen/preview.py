"""Aperçu : relit les NIF exportés, y pose les textures produites et rend entier + entamé + part sur une même image.

blender --background --python preview.py -- <dossier Data> <dossier work> <id> ...
"""
import json
import math
import pathlib
import sys

import addon_utils
import bpy
from mathutils import Matrix, Vector

NAMESPACE = "additionalcheese"
SPECS = pathlib.Path(__file__).resolve().parent.parent.parent / "catalog" / "specs"
# Rotation (degrés) qui amène la face coupée vers la caméra, selon le type de coupe.
TURN = {"wedge": {"_piece": 72}, "slice": {"_cut": -58, "_piece": 58}, "half": {"_piece": 160}}


def setup():
    scene = bpy.context.scene
    scene.render.engine = "CYCLES"
    scene.cycles.samples, scene.cycles.use_denoising, scene.cycles.max_bounces = 40, True, 4
    preferences = bpy.context.preferences.addons["cycles"].preferences
    for kind in ("OPTIX", "CUDA"):
        try:
            preferences.compute_device_type = kind
            preferences.get_devices()
            for d in preferences.devices:
                d.use = d.type == kind
            scene.cycles.device = "GPU"
            break
        except TypeError:
            continue
    scene.render.use_persistent_data = True
    scene.render.image_settings.file_format = "JPEG"
    scene.render.image_settings.quality = 90
    scene.view_settings.view_transform = "Standard"
    world = bpy.data.worlds.new("w")
    world.use_nodes = True
    world.node_tree.nodes["Background"].inputs[0].default_value = (0.75, 0.8, 0.9, 1)
    world.node_tree.nodes["Background"].inputs[1].default_value = 0.55
    scene.world = world


def keep(obj):
    obj["keep"] = 1
    bpy.context.scene.collection.objects.link(obj)
    return obj


def plain(name, color, rough):
    m = bpy.data.materials.new(name)
    m.use_nodes = True
    b = m.node_tree.nodes["Principled BSDF"]
    b.inputs["Base Color"].default_value, b.inputs["Roughness"].default_value = (*color, 1), rough
    return m


def textured(folder):
    m = bpy.data.materials.new("cheese")
    m.use_nodes = True
    tree, b = m.node_tree, m.node_tree.nodes["Principled BSDF"]
    diffuse, packed = tree.nodes.new("ShaderNodeTexImage"), tree.nodes.new("ShaderNodeTexImage")
    diffuse.image = bpy.data.images.load(str(folder / "d.png"))
    packed.image = bpy.data.images.load(str(folder / "n.png"))
    packed.image.colorspace_settings.name = "Non-Color"
    packed.image.alpha_mode = "CHANNEL_PACKED"
    split, join, flip = tree.nodes.new("ShaderNodeSeparateColor"), tree.nodes.new("ShaderNodeCombineColor"), tree.nodes.new("ShaderNodeMath")
    flip.operation, flip.inputs[0].default_value = "SUBTRACT", 1
    bump, rough = tree.nodes.new("ShaderNodeNormalMap"), tree.nodes.new("ShaderNodeMapRange")
    rough.inputs["To Min"].default_value, rough.inputs["To Max"].default_value = 0.95, 0.18
    link = tree.links.new
    link(diffuse.outputs["Color"], b.inputs["Base Color"])
    link(packed.outputs["Color"], split.inputs[0])
    link(split.outputs[0], join.inputs[0])
    link(split.outputs[1], flip.inputs[1])
    link(flip.outputs[0], join.inputs[1])
    link(split.outputs[2], join.inputs[2])
    link(join.outputs[0], bump.inputs["Color"])
    link(bump.outputs[0], b.inputs["Normal"])
    link(packed.outputs["Alpha"], rough.inputs["Value"])
    link(rough.outputs[0], b.inputs["Roughness"])
    return m


def load(path):
    bpy.ops.object.select_all(action="DESELECT")
    bpy.context.view_layer.objects.active = None
    before = set(bpy.data.objects)
    bpy.ops.import_scene.pynifly(filepath=str(path))
    made = [o for o in bpy.data.objects if o not in before]
    mesh = next(o for o in made if o.type == "MESH" and not o.name.startswith("bhk"))
    data = mesh.data.copy()
    data.transform(mesh.matrix_world)
    for o in made:
        bpy.data.objects.remove(o)
    return data


def bounds(data):
    xs, ys, zs = zip(*[v.co for v in data.vertices])
    return Vector((min(xs), min(ys), min(zs))), Vector((max(xs), max(ys), max(zs)))


def render(cid, data_root, work, floor, camera):
    for o in list(bpy.data.objects):
        if o.get("keep") is None:
            bpy.data.objects.remove(o)
    material, shown, x = textured(work / cid), [], 0.0
    cut = json.loads((SPECS / f"{cid}.json").read_text("utf8")).get("cut") or {}
    for suffix in ("", "_cut", "_piece"):
        path = data_root / "meshes" / NAMESPACE / f"{cid}{suffix}.nif"
        if not path.exists():
            continue
        data = load(path)
        data.materials.clear()
        data.materials.append(material)
        data.transform(Matrix.Rotation(math.radians(TURN.get(cut.get("type"), {}).get(suffix, 0)), 4, "Z"))
        low, high = bounds(data)
        obj = bpy.data.objects.new(cid + suffix, data)
        bpy.context.scene.collection.objects.link(obj)
        width = high.x - low.x
        obj.location = (x - low.x, -(low.y + high.y) / 2 - (0 if suffix != "_piece" else (high.y - low.y) * 0.2), -low.z)
        x += width * 1.12 + 1
        shown.append((obj, low, high))
    corners = [o.location + Vector((a.x if i & 1 else b.x, a.y if i & 2 else b.y, a.z if i & 4 else b.z)) for o, a, b in shown for i in range(8)]
    low, high = (Vector(f(c[i] for c in corners) for i in range(3)) for f in (min, max))
    center = (low + high) / 2
    direction = Vector((0.0, -1, 0.62)).normalized()
    camera.rotation_euler = (-direction).to_track_quat("-Z", "Y").to_euler()
    turn = camera.rotation_euler.to_matrix().inverted()
    spans = [turn @ (c - center) for c in corners]
    camera.data.type = "ORTHO"
    middle = Vector(((min(s.x for s in spans) + max(s.x for s in spans)) / 2, (min(s.y for s in spans) + max(s.y for s in spans)) / 2, 0))
    half = max(max(s.x for s in spans) - min(s.x for s in spans), (max(s.y for s in spans) - min(s.y for s in spans)) * 880 / 520)
    camera.data.ortho_scale = half * 1.08
    camera.location = center + turn.inverted() @ middle + direction * 200
    floor.location.z = -0.02
    # PyNifly change caméra et résolution en important le marqueur d'inventaire.
    scene = bpy.context.scene
    scene.camera, scene.render.resolution_x, scene.render.resolution_y, scene.render.resolution_percentage = camera, 880, 520, 100
    bpy.context.scene.render.filepath = str(work / cid / "preview.jpg")
    bpy.ops.render.render(write_still=True)
    print("PREVIEW", cid, flush=True)


def main():
    data_root, work, *ids = sys.argv[sys.argv.index("--") + 1:]
    addon_utils.enable("io_scene_nifly", default_set=True)
    for o in list(bpy.data.objects):
        bpy.data.objects.remove(o)
    setup()
    camera = keep(bpy.data.objects.new("camera", bpy.data.cameras.new("camera")))
    camera.data.clip_end = 1000
    key = keep(bpy.data.objects.new("key", bpy.data.lights.new("key", "SUN")))
    key.data.energy, key.data.angle, key.rotation_euler = 3.0, 0.25, (math.radians(48), 0, math.radians(-38))
    mesh = bpy.data.meshes.new("floor")
    mesh.from_pydata([(-900, -900, 0), (900, -900, 0), (900, 900, 0), (-900, 900, 0)], [], [(0, 1, 2, 3)])
    mesh.materials.append(plain("floor", (0.17, 0.15, 0.14), 0.9))
    floor = keep(bpy.data.objects.new("floor", mesh))
    for cid in ids:
        render(cid, pathlib.Path(data_root), pathlib.Path(work), floor, camera)


main()
