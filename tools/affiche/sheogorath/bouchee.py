"""La part de fromage qu'il mange : un modèle du mod, à sa taille, entamé par la pointe. Repère local : x de la croûte vers la pointe entamée, à l'origine ; z l'épaisseur de la meule."""
import bpy
import numpy as np

import commun

from .modele import coordinates, write
from .pose import unit

MODEL = "leyden_piece"
BITES = ((0.3, 2.3, 2.5), (-0.2, -2.2, 2.6), (-2.2, 0.3, 2.2))       # recul depuis la pointe, hauteur, rayon : trois coups de dents

RINDLESS = 2.0                                                       # demi-hauteur de la face coupée où la texture ne montre que de la pâte


def portion():
    """Objet de la part, en unités du jeu."""
    with bpy.data.libraries.load(str(commun.LIBRARY)) as (_, target):
        target.objects = [MODEL]
    obj = target.objects[0]
    bpy.context.scene.collection.objects.link(obj)
    obj.modifiers.clear()                    # le maillage exact du mod : le lisser décalerait la texture de la face coupée
    write(obj.data, framed(coordinates(obj.data) / commun.UNIT))
    grain = paste_map(obj.data)
    for back, height, radius in BITES:
        bite(obj, (back, 0, height), radius, grain)
    points = coordinates(obj.data)
    write(obj.data, points - (points[:, 0].max(), 0, 0))
    obj.data.set_sharp_from_angle(angle=np.radians(38))          # l'entame garde ses arêtes : sans elles, son bord prend un faux reflet
    return obj


def baked(obj):
    """Fige les modificateurs dans le maillage."""
    bpy.context.view_layer.update()
    mesh = bpy.data.meshes.new_from_object(obj.evaluated_get(bpy.context.evaluated_depsgraph_get()))
    obj.modifiers.clear()
    obj.data = mesh


def framed(points):
    """Points dans le repère local. La pointe est l'ancien centre de la meule : le coin à égale distance de toute la croûte."""
    flat, turns = points[:, :2], np.linspace(0, 2 * np.pi, 720, endpoint=False)
    corners = flat[(flat @ np.stack([np.cos(turns), np.sin(turns)])).argmax(0)]
    outline = np.concatenate([a + (b - a) * np.linspace(0, 1, 2 + int(np.linalg.norm(b - a) * 10))[:, None] for a, b in zip(corners, np.roll(corners, -1, 0)) if (a != b).any()])
    reach = np.linalg.norm(outline[None] - corners[:, None], axis=2)
    rind = reach > reach.max(1, keepdims=True) * 0.97
    best = rind.sum(1).argmax()
    along = unit(corners[best] - outline[rind[best]].mean(0))
    flat = flat - corners[best]
    return np.stack([flat @ along, flat @ (-along[1], along[0]), points[:, 2] - (points[:, 2].min() + points[:, 2].max()) / 2], 1)


def paste_map(mesh):
    """Application affine de la face coupée vers la texture du mod : la pâte mise à nu en reprend le dessin."""
    sides = [f for f in mesh.polygons if abs(f.normal.z) < 0.2 and f.normal.y > 0.7]
    loops = [i for f in sides for i in f.loop_indices]
    places = np.array([mesh.vertices[mesh.loops[i].vertex_index].co for i in loops])
    drawn = np.array([mesh.uv_layers.active.data[i].uv for i in loops])
    return np.linalg.lstsq(np.stack([places[:, 0], places[:, 2], np.ones(len(places))], 1), drawn, rcond=None)[0]


def bite(obj, center, radius, grain):
    """Creuse un coup de dents dans toute la largeur."""
    bpy.ops.mesh.primitive_cylinder_add(vertices=64, radius=radius, depth=30, location=center, rotation=(np.pi / 2, 0, 0))
    tool = bpy.context.object
    bpy.ops.object.transform_apply()
    tool.data.materials.append(obj.data.materials[0])
    tool.data.uv_layers.active.name = obj.data.uv_layers.active.name
    for loop, texel in zip(tool.data.loops, tool.data.uv_layers.active.data):
        place = tool.data.vertices[loop.vertex_index].co
        texel.uv = np.array((place.y + center[0] - 6, np.clip(place.z, -RINDLESS, RINDLESS), 1)) @ grain
    cut = obj.modifiers.new("coup de dents", "BOOLEAN")
    cut.operation, cut.object, cut.solver = "DIFFERENCE", tool, "EXACT"
    baked(obj)
    bpy.data.objects.remove(tool)
