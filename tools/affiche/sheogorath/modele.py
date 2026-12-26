"""Relit le modèle du jeu : maillages pesés, squelette, expressions du visage.

Les fichiers viennent des archives officielles de Skyrim Special Edition, extraits à l'identique dans work/affiche/jeu (hors de git).
"""
import struct
import sys

import addon_utils
import bpy
import numpy as np

import commun

GAME = commun.ROOT / "work" / "affiche" / "jeu"
BODY = "meshes/actors/character/character assets"
SKELETON, HANDS, HANDS_HEAVY = f"{BODY}/skeleton.nif", f"{BODY}/malehands_0.nif", f"{BODY}/malehands_1.nif"
FACE = "meshes/actors/character/facegendata/facegeom/skyrim.esm/0002ac69.nif"
OUTFIT, BOOTS = "meshes/clothes/sheogorath/sheogorathoutfit.nif", "meshes/clothes/sheogorath/sheogorathboots.nif"
ANIMATIONS, ANIMATED_SKELETON = "meshes/actors/character/animations", f"{BODY}/skeleton.hkx"
FACE_MORPHS, EYE_MORPHS = f"{BODY}/malehead.tri", f"{BODY}/eyesmale.tri"
WEIGHT = 0.35                # corpulence de sa fiche DA15Sheogorath (02AC69:Skyrim.esm)


def game_file(path):
    found = GAME / path
    if not found.is_file():
        sys.exit(f"Fichier du jeu absent : {found}\nL'extraire de l'archive officielle de Skyrim Special Edition, au même chemin.")
    return found


def import_nif(path):
    """Objets créés par l'import d'un NIF ; rien n'est actif, sinon PyNifly en ferait une clé de forme."""
    addon_utils.enable("io_scene_nifly", default_set=True)
    bpy.ops.object.select_all(action="DESELECT")
    bpy.context.view_layer.objects.active = None
    before = set(bpy.data.objects)
    bpy.ops.import_scene.pynifly(filepath=str(game_file(path)))
    return [o for o in bpy.data.objects if o not in before]


class Part:
    """Un maillage du jeu en pose de repos : l'objet, ses sommets et leur poids par os."""

    def __init__(self, obj):
        self.name, self.object = obj.name.split(":")[0].split(".")[0], obj
        world = np.array(obj.matrix_world)
        self.points = coordinates(obj.data) @ world[:3, :3].T + world[:3, 3]
        self.bones = [g.name for g in obj.vertex_groups if g.name.startswith("NPC")]
        columns, self.weights = {g.index: self.bones.index(g.name) for g in obj.vertex_groups if g.name in self.bones}, np.zeros((len(self.points), len(self.bones)))
        for vertex in obj.data.vertices:
            for link in vertex.groups:
                if link.group in columns:
                    self.weights[vertex.index, columns[link.group]] = link.weight
        self.weights /= np.maximum(self.weights.sum(1, keepdims=True), 1e-6)


def coordinates(mesh):
    points = np.empty(len(mesh.vertices) * 3, np.float32)
    mesh.vertices.foreach_get("co", points)
    return points.reshape(-1, 3).astype(float)


def write(mesh, points):
    mesh.vertices.foreach_set("co", np.asarray(points, np.float32).ravel())
    mesh.update()


def parts(path):
    return {p.name: p for p in (Part(o) for o in import_nif(path) if o.type == "MESH" and not o.name.startswith("bhk"))}


def joints():
    """Articulations du squelette au repos : nom → (position, parent)."""
    armature = next(o for o in import_nif(SKELETON) if o.type == "ARMATURE")
    return {b.name: (np.array(b.head_local), b.parent.name if b.parent else None) for b in armature.data.bones}


def morphs(path):
    """Déplacements par sommet de chaque expression d'un fichier .tri."""
    blob = game_file(path).read_bytes()
    vertices, triangles, quads, _, _, uvs, _, count, _, added = struct.unpack_from("<10i", blob, 8)
    at, found = 64 + (vertices + added + triangles) * 12 + quads * 16 + uvs * 8 + triangles * 12 + quads * 16, {}
    for _ in range(count):
        size = struct.unpack_from("<i", blob, at)[0]
        name = blob[at + 4:at + 4 + size].rstrip(b"\0").decode("ascii")
        scale = struct.unpack_from("<f", blob, at + 4 + size)[0]
        found[name] = np.frombuffer(blob, "<i2", vertices * 3, at + 8 + size).reshape(-1, 3) * float(scale)
        at += 8 + size + vertices * 6
    if at != len(blob):
        raise ValueError(f"{path} : {len(blob) - at} octets non lus")
    return found


def expression(part, path, amounts):
    """Applique des expressions au maillage ; ses sommets doivent être ceux du fichier."""
    shapes = morphs(path)
    for name, amount in amounts.items():
        if name in shapes:
            if len(shapes[name]) != len(part.points):
                raise ValueError(f"{part.name} : {len(part.points)} sommets, {len(shapes[name])} dans {path}")
            part.points += shapes[name] * amount
