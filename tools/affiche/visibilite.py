"""Contrôle de visibilité : chaque fromage doit se reconnaître dans l'image.

blender --background --python visibilite.py -- <composition>     code 1 si un fromage est trop caché

Passe d'identifiants à la moitié de la taille finale : chaque triangle est rempli dans un tampon de profondeur, sans matière ni moteur de
rendu. La part visible compare les pixels restants à ceux du même fromage seul devant la caméra. Les bougies comptent comme obstacles ; le
paysage est derrière le tas, et les flocons, plus petits qu'un pixel ou deux, sont ignorés.
"""
import pathlib
import sys

import bpy
import numpy as np

sys.path.insert(0, str(pathlib.Path(__file__).resolve().parent))
import commun  # noqa: E402
import controle  # noqa: E402
import montagne  # noqa: E402
import scene as studio  # noqa: E402

SCALE = 0.5                  # taille de la passe par rapport à l'image finale
MIN_SHARE = 0.33             # part visible ; le plancher en pixels de l'image finale est dans la composition (frame.min_pixels)
LIGHT = np.array((-0.5, -0.6, 0.62))


class IndexBuffer:
    """Identifiant, inverse de la profondeur et modelé sommaire de chaque pixel."""

    def __init__(self, camera, width, height):
        self.size = np.array((width, height))
        matrix = camera.calc_matrix_camera(bpy.context.evaluated_depsgraph_get(), x=width, y=height) @ camera.matrix_world.inverted()
        self.projection = np.array(matrix)
        self.index, self.near, self.relief = (np.zeros((height, width), kind) for kind in (np.int32, np.float32, np.float32))

    def draw(self, number, points, triangles):
        """Dessine un objet ; rend le nombre de pixels qu'il couvrirait seul."""
        clip = np.c_[points, np.ones(len(points))] @ self.projection.T
        inverse = 1 / clip[:, 3]
        flat = (clip[:, :2] * inverse[:, None] * (1, -1) + 1) / 2 * self.size
        low = np.clip(np.floor(flat.min(0)).astype(int), 0, self.size)
        high = np.clip(np.ceil(flat.max(0)).astype(int), 0, self.size)
        own_near = np.zeros((*(high - low)[::-1],), np.float32)
        own_relief = np.zeros_like(own_near)
        normals = np.cross(points[triangles[:, 1]] - points[triangles[:, 0]], points[triangles[:, 2]] - points[triangles[:, 0]])
        shades = normals @ LIGHT / np.maximum(np.linalg.norm(normals, axis=1), 1e-9)
        for corners, shade in zip(triangles, shades):
            fill(own_near, own_relief, flat[corners] - low, inverse[corners], shade)
        window = np.s_[low[1]:high[1], low[0]:high[0]]
        front = own_near > self.near[window]
        self.near[window][front], self.index[window][front], self.relief[window][front] = own_near[front], number, own_relief[front]
        return self.lone_area(flat, triangles) if (flat.min(0) < 0).any() or (flat.max(0) > self.size).any() else int(np.count_nonzero(own_near))

    @staticmethod
    def lone_area(flat, triangles):
        """Surface totale d'un objet que le bord de l'image coupe : ce qui sort du cadre compte comme caché."""
        shifted = flat - np.floor(flat.min(0))
        near = np.zeros((*np.ceil(shifted.max(0)).astype(int)[::-1],), np.float32)
        unused = np.zeros_like(near)
        for corners in triangles:
            fill(near, unused, shifted[corners], np.ones(3), 0.0)
        return int(np.count_nonzero(near))


def fill(near, relief, corners, inverse, shade):
    """Remplit un triangle dans un tampon local ; l'inverse de la profondeur est linéaire à l'écran."""
    x0, y0 = np.maximum(np.floor(corners.min(0)).astype(int), 0)
    x1, y1 = np.minimum(np.ceil(corners.max(0)).astype(int), near.shape[::-1])
    (ax, ay), (bx, by), (cx, cy) = corners
    area = (bx - ax) * (cy - ay) - (by - ay) * (cx - ax)
    if x1 <= x0 or y1 <= y0 or abs(area) < 1e-9:
        return
    xs, ys = np.arange(x0, x1) + 0.5, (np.arange(y0, y1) + 0.5)[:, None]
    b = ((xs - ax) * (cy - ay) - (ys - ay) * (cx - ax)) / area
    c = ((bx - ax) * (ys - ay) - (by - ay) * (xs - ax)) / area
    depth = inverse[0] * (1 - b - c) + inverse[1] * b + inverse[2] * c
    window = np.s_[y0:y1, x0:x1]
    front = (b >= 0) & (c >= 0) & (b + c <= 1) & (depth > near[window])
    near[window][front], relief[window][front] = depth[front], shade


def main():
    name = commun.script_args()[0]
    bpy.ops.wm.read_factory_settings(use_empty=True)
    plan, pile = commun.composition(name), controle.Pile(name)
    settings = plan["frame"]
    camera = studio.frame(settings, round(settings["size"][0] * SCALE))
    montagne.candles(plan["stage"])
    bpy.context.view_layer.update()
    render = bpy.context.scene.render
    buffer = IndexBuffer(camera, render.resolution_x, render.resolution_y)
    alone = [buffer.draw(i + 1, *pile.placed(i)) for i in range(len(pile))]
    for obj in bpy.context.scene.objects:
        if obj.type == "MESH":
            points, triangles = controle.geometry(obj.data)
            matrix = np.array(obj.matrix_world)
            buffer.draw(0, points @ matrix[:3, :3].T + matrix[:3, 3], triangles)
    seen = np.bincount(buffer.index.ravel(), minlength=len(pile) + 1)[1:]
    rows = []
    for i in pile.main:
        pixels, share = round(seen[i] / SCALE ** 2), float(seen[i]) / max(alone[i], 1)
        hidden = pixels < settings["min_pixels"] or share < MIN_SHARE
        rows.append({"id": pile.cheese(i), "modele": pile.entries[i]["model"], "pixels": pixels, "part": round(share, 2), "défauts": ["caché"] if hidden else []})
    rows.sort(key=lambda r: r["part"])
    np.savez_compressed(commun.WORK / f"carte_{name}.npz", indices=buffer.index, relief=buffer.relief, modeles=[e["model"] for e in pile.entries])
    counts, shares = [r["pixels"] for r in rows], [r["part"] for r in rows]
    sys.exit(controle.report("visibilite", name, rows, {"pixels min": min(counts), "pixels médian": int(np.median(counts)), "part min": min(shares),
                                                        "part médiane": round(float(np.median(shares)), 2)}))


if __name__ == "__main__":
    main()
