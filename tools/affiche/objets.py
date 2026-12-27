"""blender -b --python objets.py -- <fichiers du jeu> <sortie> <modèle...> : objets des menus du jeu, un PNG chacun, vus de face.

Un sort est rendu en lumière sur fond noir, une potion sur fond transparent. Le matériau d'effet suit celui du moteur : couleur lue dans une
palette, couleurs de sommet, atténuation selon l'angle, fusion additive. Les systèmes de particules ne sont pas rendus.
"""
import json
import math
import os
import pathlib
import sys

import bpy
import numpy as np
from mathutils import Vector

TOOLKIT = json.loads(pathlib.Path(os.environ["LOCALAPPDATA"], "SkyrimAIToolkit", "toolkit.json").read_text("utf-8-sig"))
sys.path.insert(0, str(pathlib.Path(TOOLKIT["tools"]["pynifly"]).parent))
from pyn.pynifly import NifFile  # noqa: E402

PALETTE_COLOR, PALETTE_ALPHA, FALLOFF = 1 << 4, 1 << 5, 1 << 6      # Shader_Flags_1
FACING = np.array([[1, 0, 0], [0, 0, -1], [0, 1, 0]])               # un nœud « billboard » tourne son axe Z vers la caméra


def studio():
    scene = bpy.context.scene
    scene.render.engine, scene.view_settings.view_transform = "CYCLES", "Standard"
    scene.render.resolution_x = scene.render.resolution_y = 512
    scene.render.image_settings.color_mode = "RGBA"
    scene.cycles.samples, scene.cycles.transparent_max_bounces, scene.cycles.use_denoising = 64, 96, True
    scene.world = bpy.data.worlds.new("fond")
    scene.world.use_nodes = True
    return scene


def placement(shape):
    """Repère du modèle entier, et si la forme est cachée."""
    matrix, hidden, billboard, node = np.eye(4), False, False, shape
    while node is not None:
        if node.parent is not None or node is shape:
            local = np.eye(4)
            local[:3, :3] = np.array([list(r) for r in node.transform.rotation]).reshape(3, 3) * node.transform.scale
            local[:3, 3] = list(node.transform.translation)
            matrix = local @ matrix
        hidden |= bool(node.flags & 1)
        billboard |= "Billboard" in (node.blockname or "")
        node = node.parent
    if billboard:
        matrix[:3, :3] = FACING * np.linalg.norm(matrix[:3, 0])
    return matrix, hidden


class Nodes:
    """Raccourcis pour monter un matériau."""

    def __init__(self, material):
        material.use_nodes = True
        self.tree = material.node_tree
        self.tree.nodes.clear()

    def add(self, kind, *inputs, **settings):
        node = self.tree.nodes.new(f"ShaderNode{kind}")
        for key, value in settings.items():
            setattr(node, key, value)
        for socket, value in zip(node.inputs, inputs):
            self.feed(socket, value)
        return node

    def feed(self, socket, value):
        if isinstance(value, bpy.types.NodeSocket):
            self.tree.links.new(value, socket)
        elif value is not None:
            socket.default_value = value

    def math(self, operation, *values):
        return self.add("Math", *values, operation=operation).outputs[0]

    def product(self, first, second):
        return self.add("MixRGB", 1.0, first, second, blend_type="MULTIPLY").outputs[0]


def picture(game, name, space="Non-Color"):
    image = bpy.data.images.load(str(pathlib.Path(game, name.lower().replace("\\", "/"))), check_existing=True)
    image.colorspace_settings.name, image.alpha_mode = space, "CHANNEL_PACKED"
    return image


def light_material(game, shape, material):
    """BSEffectShaderProperty."""
    nodes, settings = Nodes(material), shape.shader.properties
    red, green, blue, opacity = settings.Emissive_Color
    scaled = nodes.add("Mapping", nodes.add("UVMap").outputs[0], None, None, (settings.UV_Scale_U or 1, settings.UV_Scale_V or 1, 1))
    texture = nodes.add("TexImage", scaled.outputs[0], image=picture(game, shape.textures["Diffuse"]))
    vertex = nodes.add("VertexColor", layer_name="sommets")
    alpha = nodes.math("MULTIPLY", vertex.outputs[1], opacity)
    if settings.Shader_Flags_1 & FALLOFF:
        view = nodes.add("NewGeometry")
        cosine = nodes.math("ABSOLUTE", nodes.add("VectorMath", view.outputs["Normal"], view.outputs["Incoming"], operation="DOT_PRODUCT").outputs["Value"])
        start, stop = sorted([(settings.falloffStartAngle, settings.falloffStartOpacity), (settings.falloffStopAngle, settings.falloffStopOpacity)])
        fade = nodes.add("MapRange", cosine, start[0], stop[0], start[1], stop[1], interpolation_type="SMOOTHSTEP")
        alpha = nodes.math("MULTIPLY", alpha, fade.outputs[0])
    palette = picture(game, shape.textures["Greyscale"]) if shape.textures.get("Greyscale") else None

    def shade(across, down):
        at = nodes.add("CombineXYZ", across, nodes.math("SUBTRACT", 1.0, down))
        return nodes.add("TexImage", at.outputs[0], image=palette, extension="EXTEND")

    if palette and settings.Shader_Flags_1 & PALETTE_COLOR:
        row = nodes.math("MULTIPLY", nodes.add("SeparateColor", vertex.outputs[0]).outputs[0], red)
        color = shade(nodes.add("SeparateColor", texture.outputs[0]).outputs[1], row).outputs[0]
    else:
        color = nodes.product(nodes.product(texture.outputs[0], vertex.outputs[0]), (red, green, blue, 1))
    alpha = shade(texture.outputs[1], alpha).outputs[1] if palette and settings.Shader_Flags_1 & PALETTE_ALPHA else nodes.math("MULTIPLY", texture.outputs[1], alpha)
    emission = nodes.add("Emission", color, nodes.math("MULTIPLY", alpha, settings.Emissive_Mult))
    clear = nodes.add("BsdfTransparent")
    additive = shape.has_alpha_property and shape.alpha_property.properties.flags >> 5 & 15 == 0      # destination conservée : la lumière s'ajoute
    mixed = nodes.add("AddShader", emission.outputs[0], clear.outputs[0]) if additive else nodes.add("MixShader", alpha, clear.outputs[0], emission.outputs[0])
    nodes.add("OutputMaterial", mixed.outputs[0])


def glass_material(game, shape, material):
    nodes = Nodes(material)
    texture = nodes.add("TexImage", image=picture(game, shape.textures["Diffuse"], "sRGB"))
    vertex = nodes.add("VertexColor", layer_name="sommets")
    surface = nodes.add("BsdfPrincipled")
    nodes.feed(surface.inputs["Base Color"], nodes.product(texture.outputs[0], vertex.outputs[0]))
    surface.inputs["Roughness"].default_value = 0.22
    if shape.has_alpha_property:
        nodes.feed(surface.inputs["Alpha"], nodes.math("MULTIPLY", texture.outputs[1], vertex.outputs[1]))
    nodes.add("OutputMaterial", surface.outputs[0])


def build(scene, game, shape):
    """Pose la forme dans la scène ; rend ses sommets, ou None si elle ne se voit pas."""
    if not len(shape.tris) or not shape.shader or not shape.textures.get("Diffuse"):
        return None
    matrix, hidden = placement(shape)
    if hidden:
        return None
    points, triangles, uv = np.asarray(shape.verts, float) @ matrix[:3, :3].T + matrix[:3, 3], np.asarray(shape.tris, int), np.asarray(shape.uvs, float)
    mesh = bpy.data.meshes.new(shape.name)
    mesh.from_pydata(points.tolist(), [], triangles.tolist())
    corners = uv[triangles.ravel()]
    mesh.uv_layers.new().data.foreach_set("uv", np.column_stack([corners[:, 0], 1 - corners[:, 1]]).ravel())
    colors = np.asarray(shape.colors, float) if len(shape.colors or []) == len(points) else np.ones((len(points), 4))
    mesh.color_attributes.new("sommets", "FLOAT_COLOR", "POINT").data.foreach_set("color", colors.ravel())
    mesh.shade_smooth()
    material = bpy.data.materials.new(shape.name)
    (light_material if shape.shader.blockname == "BSEffectShaderProperty" else glass_material)(game, shape, material)
    mesh.materials.append(material)
    scene.collection.objects.link(bpy.data.objects.new(shape.name, mesh))
    return points


def link(scene, name, data, rotation, location=(0, 0, 0)):
    thing = bpy.data.objects.new(name, data)
    thing.rotation_euler, thing.location = rotation, location
    scene.collection.objects.link(thing)
    return thing


def shoot(scene, points, spell, path):
    low, high = points.min(0), points.max(0)
    size = max(high[0] - low[0], high[2] - low[2])
    lens = bpy.data.cameras.new("camera")
    lens.type, lens.ortho_scale, lens.clip_end = "ORTHO", size * (0.9 if spell else 1.12), size * 10
    scene.camera = link(scene, "camera", lens, (math.pi / 2, 0, 0), Vector((low + high) / 2) + Vector((0, -size * 4, 0)))
    ambient = scene.world.node_tree.nodes["Background"]
    ambient.inputs[0].default_value, ambient.inputs[1].default_value = (0.5, 0.55, 0.65, 1), 0 if spell else 0.8
    scene.render.film_transparent = not spell
    for rotation, energy in () if spell else (((0.8, -0.5, 0), 4), ((1.2, 0.9, 0), 2)):
        sun = bpy.data.lights.new("soleil", "SUN")
        sun.energy = energy
        link(scene, "soleil", sun, rotation)
    scene.render.filepath = str(path)
    bpy.ops.render.render(write_still=True)


def main():
    game, out, *models = sys.argv[sys.argv.index("--") + 1:]
    scene = studio()
    for model in models:
        for thing in list(bpy.data.objects):
            bpy.data.objects.remove(thing)
        nif = NifFile(str(pathlib.Path(game, "meshes", f"{model}.nif")))
        points = [p for shape in nif.shapes if (p := build(scene, game, shape)) is not None]
        nif.close()
        if not points:
            raise SystemExit(f"{model} : rien à montrer")
        shoot(scene, np.concatenate(points), model.startswith("magic/"), pathlib.Path(out, f"{pathlib.PurePath(model).name}.png"))
        print("OBJET", model, flush=True)


if __name__ == "__main__":
    main()
