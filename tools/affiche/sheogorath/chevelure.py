"""Cheveux, barbe et sourcils brin par brin : les plaques du jeu donnent la coiffure, le dessin de leur texture donne le sens du poil."""
import bpy
import numpy as np
from mathutils import Vector
from mathutils.bvhtree import BVHTree

GRID = 512                   # finesse à laquelle on lit le sens du poil
EDGE = 6                     # racines à la lisière d'une plaque, pour une ailleurs


def pixels(path):
    """Image en flottants, lignes du bas vers le haut comme l'axe V."""
    image = bpy.data.images.load(str(path), check_existing=True)
    values = np.empty(image.size[0] * image.size[1] * 4, np.float32)
    image.pixels.foreach_get(values)
    return values.reshape(image.size[1], image.size[0], 4)


def blurred(field, sigma):
    frequencies = [np.fft.fftfreq(n)[:, None] if axis == 0 else np.fft.rfftfreq(n)[None] for axis, n in enumerate(field.shape)]
    return np.fft.irfft2(np.fft.rfft2(field) * np.exp(-2 * (np.pi * sigma) ** 2 * (frequencies[0] ** 2 + frequencies[1] ** 2)), s=field.shape)


def grain(image, sigma=9.0):
    """Direction du poil en chaque point de la texture, au signe près : celle où la clarté varie le moins."""
    steps = [max(1, n // GRID) for n in image.shape[:2]]
    light = (image[..., :3].mean(-1) * image[..., 3])[::steps[0], ::steps[1]]
    down, along = np.gradient(light)
    xx, xy, yy = (blurred(a * b, sigma) for a, b in ((along, along), (along, down), (down, down)))
    angle = 0.5 * np.arctan2(2 * xy, xx - yy) + np.pi / 2
    return np.stack([np.cos(angle), np.sin(angle)], -1)


def looked_up(image, uv):
    height, width = image.shape[:2]
    return image[np.clip((uv[:, 1] % 1 * height).astype(int), 0, height - 1), np.clip((uv[:, 0] % 1 * width).astype(int), 0, width - 1)]


class Card:
    """Plaque de poils : triangles posés, texture, et sens du poil en chaque sommet, orienté vers toward(points)."""

    def __init__(self, mesh, points, texture, toward):
        mesh.calc_loop_triangles()
        loops = np.array([t.loops for t in mesh.loop_triangles])
        self.triangles, self.points = np.array([t.vertices for t in mesh.loop_triangles]), points
        flat = np.empty(len(mesh.loops) * 2, np.float32)
        mesh.uv_layers.active.data.foreach_get("uv", flat)
        self.uv, self.image = flat.reshape(-1, 2)[loops].astype(float), pixels(texture)
        corners = points[self.triangles]
        self.areas = np.linalg.norm(np.cross(corners[:, 1] - corners[:, 0], corners[:, 2] - corners[:, 0]), axis=1) / 2
        self.tree = BVHTree.FromPolygons(points.tolist(), self.triangles.tolist())
        self.flow = self.vertex_flow(corners, toward)

    def vertex_flow(self, corners, toward):
        a, b = self.uv[:, 1] - self.uv[:, 0], self.uv[:, 2] - self.uv[:, 0]
        area = a[:, 0] * b[:, 1] - a[:, 1] * b[:, 0]
        area = np.where(np.abs(area) < 1e-9, 1e-9, area)
        way = looked_up(grain(self.image), self.uv.mean(1))
        s, t = (way[:, 0] * b[:, 1] - way[:, 1] * b[:, 0]) / area, (way[:, 1] * a[:, 0] - way[:, 0] * a[:, 1]) / area
        flow = s[:, None] * (corners[:, 1] - corners[:, 0]) + t[:, None] * (corners[:, 2] - corners[:, 0])
        flow /= np.maximum(np.linalg.norm(flow, axis=1, keepdims=True), 1e-9)
        flow *= np.where((flow * toward(corners.mean(1))).sum(1) < 0, -1, 1)[:, None]
        _, same = np.unique(self.points.round(2), axis=0, return_inverse=True)
        total = np.zeros((same.max() + 1, 3))
        for corner in range(3):
            np.add.at(total, same.ravel()[self.triangles[:, corner]], flow * self.areas[:, None])
        total /= np.maximum(np.linalg.norm(total, axis=1, keepdims=True), 1e-9)
        return total[same.ravel()]

    def seeds(self, count, rng):
        """Racines tirées au hasard là où la texture montre du poil, plus serrées à la lisière : aucun brin venu d'amont ne la couvre."""
        chosen = rng.choice(len(self.areas), count * 3 * EDGE, p=self.areas / self.areas.sum())
        r, s = np.sqrt(rng.uniform(size=len(chosen))), rng.uniform(size=len(chosen))
        weights = np.stack([1 - r, r * (1 - s), r * s], 1)
        kept = looked_up(self.image, (self.uv[chosen] * weights[..., None]).sum(1))[:, 3] > rng.uniform(0.25, 0.75, len(chosen))
        chosen, weights = chosen[kept][:count * EDGE], weights[kept][:count * EDGE]
        roots = (self.points[self.triangles[chosen]] * weights[..., None]).sum(1)
        flow = (self.flow[self.triangles[chosen]] * weights[..., None]).sum(1)
        edge = np.zeros(len(roots), bool)
        for reach in (0.5, 1.0):
            hits = [self.tree.find_nearest(p) for p in (roots - flow * reach).tolist()]
            far, bare = np.array([h[3] for h in hits]) > 0.3, looked_up(self.image, self.uv[[h[2] for h in hits]].mean(1))[:, 3] < 0.3
            edge |= far | bare
        return roots[edge | (rng.uniform(size=len(roots)) < 1 / EDGE)]

    def follow(self, start, length, steps):
        """Chemin le long du poil à partir d'une racine, et la normale de la plaque à cette racine."""
        path, at, way, normal0 = [start], Vector(start), None, None
        for _ in range(steps - 1):
            hit, normal, index, distance = self.tree.find_nearest(at)
            if normal0 is None:
                normal0 = np.array(normal)
            if way is None or distance < length * 0.15:
                corners = self.points[self.triangles[index]]
                near = 1 / (np.linalg.norm(corners - np.array(hit), axis=1) + 1e-3)
                fresh = (self.flow[self.triangles[index]] * near[:, None]).sum(0)
                fresh /= max(np.linalg.norm(fresh), 1e-9)
                way = fresh if way is None or fresh @ way < 0 else way * 0.35 + fresh * 0.65
                at = Vector(hit)
            at = at + Vector(way) * (length / (steps - 1))
            path.append(np.array(at))
        return np.array(path), normal0


def strands(card, count, length, outward, seed, lift=(0.0, 0.1), clump=0.5, groups=0.03, mess=0.05, steps=14):
    """Brins d'une plaque : lift les écarte de la peau de la racine à la pointe, clump les rassemble en mèches."""
    rng = np.random.default_rng(seed)
    roots, t, made = card.seeds(count, rng), np.linspace(0, 1, steps)[:, None], []
    for root in roots:
        path, normal = card.follow(root, length * rng.uniform(0.6, 1.15), steps)
        normal = normal * (1 if normal @ outward(root) >= 0 else -1)
        made.append(path + normal * (lift[0] + (lift[1] - lift[0]) * t * rng.uniform(0.3, 1.2)))
    made = np.array(made)
    guides = made[rng.choice(len(made), max(2, int(len(made) * groups)), replace=False)]
    nearest = np.concatenate([np.argmin(np.linalg.norm(part[:, None] - guides[None, :, 0], axis=2), 1) for part in np.array_split(made[:, 0], len(made) // 2000 + 1)])
    pull = clump * t[None] ** 1.3
    made = made * (1 - pull) + (guides[nearest] + (made[:, :1] - guides[nearest][:, :1]) * 0.35) * pull
    waves = sum(np.sin(t[None] * rng.uniform(3, 11, (len(made), 1, 3)) + rng.uniform(0, 6.3, (len(made), 1, 3))) for _ in range(2))
    return made + waves * mess * np.minimum(t[None] * 3, 1)


def hair_object(name, curves, material, scale, thickness):
    count, steps = curves.shape[:2]
    data = bpy.data.hair_curves.new(name)
    data.add_curves([steps] * count)
    data.points.foreach_set("position", (curves.reshape(-1, 3) * scale).astype(np.float32).ravel())
    taper = thickness * scale * np.interp(np.linspace(0, 1, steps), (0, 0.6, 1), (1, 0.85, 0.12))
    data.points.foreach_set("radius", np.tile(taper, count).astype(np.float32))
    data.materials.append(material)
    obj = bpy.data.objects.new(name, data)
    bpy.context.scene.collection.objects.link(obj)
    return obj
