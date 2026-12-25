"""Moustaches, sourcils et cheveux : des mèches de courbes qui suivent un tracé."""
import bpy
import numpy as np

STEPS = 28


def curve(points, count=STEPS):
    """Tracé lissé qui passe par tous les points."""
    p = np.array(points, float)
    p = np.vstack([2 * p[0] - p[1], p, 2 * p[-1] - p[-2]])
    out = []
    for s in np.linspace(0, len(p) - 3, count):
        k = min(int(s), len(p) - 4)
        t = s - k
        a, b, c, d = p[k:k + 4]
        out.append(0.5 * (2 * b + (c - a) * t + (2 * a - 5 * b + 4 * c - d) * t * t + (3 * b - a - 3 * c + d) * t ** 3))
    return np.array(out)


def frames(path):
    """Deux directions perpendiculaires au tracé en chaque point, sans torsion."""
    along = np.gradient(path, axis=0)
    along /= np.linalg.norm(along, axis=1)[:, None]
    first = np.cross(along[0], (0.3, 0.2, 1.0))
    sides = []
    for t in along:
        first = first - t * (first @ t)
        first /= np.linalg.norm(first)
        sides.append(first)
    sides = np.array(sides)
    return sides, np.cross(along, sides)


def lock(path, profile, count, seed, twist=0.8, mess=0.12, short=0.25):
    """Mèche : count brins répartis dans l'épaisseur profile = [(part du tracé, rayon)], plus ou moins longs."""
    rng, path = np.random.default_rng(seed), curve(path)
    side, up = frames(path)
    t = np.linspace(0, 1, STEPS)
    radius = np.interp(t, *zip(*profile))
    strands = []
    for _ in range(count):
        angle, spread = rng.uniform(0, 2 * np.pi) + twist * t, np.sqrt(rng.uniform(0.02, 1))
        wave = mess * np.sin(t * rng.uniform(4, 9) + rng.uniform(0, 6)) * np.minimum(t * 4, 1)
        offset = side * ((np.cos(angle) * spread + wave) * radius)[:, None] + up * ((np.sin(angle) * spread + wave * rng.uniform(-1, 1)) * radius)[:, None]
        strand, reach = path + offset, np.linspace(0, 1 - short * rng.uniform(0, 1) ** 2, STEPS)
        strands.append(np.stack([np.interp(reach, t, strand[:, i]) for i in range(3)], -1))
    return np.array(strands)


def hair_object(name, locks, material, scale, thickness=0.08):
    strands = np.concatenate(locks)
    data = bpy.data.hair_curves.new(name)
    data.add_curves([STEPS] * len(strands))
    data.points.foreach_set("position", (strands.reshape(-1, 3) * scale).astype(np.float32).ravel())
    taper = thickness * scale * np.interp(np.linspace(0, 1, STEPS), (0, 0.6, 1), (1, 0.9, 0.15))
    data.points.foreach_set("radius", np.tile(taper, len(strands)).astype(np.float32))
    data.materials.append(material)
    obj = bpy.data.objects.new(name, data)
    bpy.context.scene.collection.objects.link(obj)
    return obj
