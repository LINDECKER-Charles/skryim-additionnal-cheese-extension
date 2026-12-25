"""Bibliothèque des fromages : relit les NIF du mod, lisse les silhouettes pour un rendu en gros plan et pose les matières.

blender --background --python modeles.py     → dist/affiche/intermediaires/fromages.blend
"""
import math
import pathlib
import sys

import addon_utils
import bmesh
import bpy
from mathutils import Matrix

sys.path.insert(0, str(pathlib.Path(__file__).resolve().parent))
import commun  # noqa: E402
from matieres import cheese_material  # noqa: E402

SHARP = math.radians(38)     # au-delà, l'arête est voulue : tranche, bord de pavé
MAX_CHORD = 0.03 * commun.UNIT      # écart entre facette et arrondi : moins d'un demi-pixel au premier plan de l'affiche finale


def import_nif(path):
    # PyNifly transforme l'import en clé de forme si un maillage actif a le même nombre de sommets.
    bpy.ops.object.select_all(action="DESELECT")
    bpy.context.view_layer.objects.active = None
    before = set(bpy.data.objects)
    bpy.ops.import_scene.pynifly(filepath=str(path))
    made = [o for o in bpy.data.objects if o not in before]
    source = next(o for o in made if o.type == "MESH" and not o.name.startswith("bhk"))
    data = source.data.copy()
    data.transform(Matrix.Scale(commun.UNIT, 4) @ source.matrix_world)
    for o in made:
        bpy.data.objects.remove(o)
    return data


def prepare(data):
    """Ressoude les coutures UV, marque les arêtes vives et recentre la base sur l'origine."""
    if data.has_custom_normals:
        data.attributes.remove(data.attributes["custom_normal"])
    bm = bmesh.new()
    bm.from_mesh(data)
    bmesh.ops.remove_doubles(bm, verts=bm.verts, dist=0.02 * commun.UNIT)
    crease = bm.edges.layers.float.get("crease_edge") or bm.edges.layers.float.new("crease_edge")
    for e in bm.edges:
        angle = e.calc_face_angle(math.pi) if len(e.link_faces) == 2 else math.pi
        e[crease] = min(1.0, max(0.0, (angle - SHARP) / 0.35))
    for f in bm.faces:
        f.smooth = True
    bm.to_mesh(data)
    bm.free()
    xs, ys, zs = zip(*(v.co for v in data.vertices))
    data.transform(Matrix.Translation((-(min(xs) + max(xs)) / 2, -(min(ys) + max(ys)) / 2, -min(zs))))


def smoothing_level(data):
    """Plus petit lissage dont les facettes restent invisibles : chaque niveau divise par quatre l'écart entre la corde et l'arc."""
    bm = bmesh.new()
    bm.from_mesh(data)
    curved = [e for e in bm.edges if len(e.link_faces) == 2 and e.calc_face_angle() < SHARP]
    chord = max(((a.calc_center_median() - b.calc_center_median()).length * e.calc_face_angle() / 8 for e in curved for a, b in [e.link_faces]), default=0)
    bm.free()
    return next((n for n in (1, 2) if chord / 4 ** n < MAX_CHORD), 2)


def main():
    addon_utils.enable("io_scene_nifly", default_set=True)
    for o in list(bpy.data.objects):
        bpy.data.objects.remove(o)
    kept = set()
    for cid in commun.cheese_ids():
        material = cheese_material(cid, commun.BUILD / cid)
        for suffix in ("", "_cut", "_piece"):
            path = commun.MESHES / f"{cid}{suffix}.nif"
            if not path.exists():
                continue
            data = import_nif(path)
            prepare(data)
            data.materials.clear()
            data.materials.append(material)
            data.name, data.use_fake_user = cid + suffix, True
            kept.add(data)
            obj = bpy.data.objects.new(cid + suffix, data)
            smooth = obj.modifiers.new("lissage", "SUBSURF")
            smooth.levels, smooth.render_levels = 0, smoothing_level(data)
            bpy.context.scene.collection.objects.link(obj)
    for data in list(bpy.data.meshes):
        if data not in kept:
            bpy.data.meshes.remove(data)
    commun.WORK.mkdir(parents=True, exist_ok=True)
    bpy.ops.wm.save_as_mainfile(filepath=str(commun.LIBRARY), compress=False)
    print("LIBRARY", len(kept), flush=True)


if __name__ == "__main__":
    main()
