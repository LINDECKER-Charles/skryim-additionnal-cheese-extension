"""Sculpture par volumes : des distances signées qu'on fond, creuse et plisse, puis un maillage lisse.

Une forme est une fonction : points (N, 3) → distance à la surface, négative à l'intérieur.
"""
import bpy
import numpy as np
import openvdb

BLOCK = 16


def vec(*values):
    return np.array(values, np.float32)


def unit(v):
    v = np.asarray(v, np.float32)
    return v / np.linalg.norm(v)


def ball(center, radius):
    c = vec(*center)
    return lambda p: np.linalg.norm(p - c, axis=1) - radius


def egg(center, radii, turn=None):
    """Ellipsoïde ; turn = matrice 3×3 de ses axes, en colonnes."""
    c, r = vec(*center), vec(*radii)

    def shape(p):
        q = p - c if turn is None else (p - c) @ turn
        outer, inner = np.linalg.norm(q / r, axis=1), np.linalg.norm(q / (r * r), axis=1)
        return outer * (outer - 1) / np.maximum(inner, 1e-6)
    return shape


def limb(a, b, ra, rb=None):
    """Tronçon arrondi dont le rayon passe de ra à rb."""
    a, b, rb = vec(*a), vec(*b), ra if rb is None else rb
    axis = b - a
    length = float(axis @ axis)

    def shape(p):
        t = np.clip((p - a) @ axis / length, 0, 1)
        return np.linalg.norm(p - a - t[:, None] * axis, axis=1) - (ra + (rb - ra) * t)
    return shape


def slab(center, half, turn=None, rounding=0.0):
    c, h = vec(*center), vec(*half) - rounding

    def shape(p):
        q = np.abs(p - c if turn is None else (p - c) @ turn) - h
        return np.linalg.norm(np.maximum(q, 0), axis=1) + np.minimum(q.max(1), 0) - rounding
    return shape


def ring(center, axis, radius, thickness):
    c, n = vec(*center), unit(axis)

    def shape(p):
        q = p - c
        along = q @ n
        return np.hypot(np.sqrt(np.maximum((q * q).sum(1) - along ** 2, 0)) - radius, along) - thickness
    return shape


def drum(center, axis, radius, half, rounding=0.0):
    c, n = vec(*center), unit(axis)

    def shape(p):
        q = p - c
        along = q @ n
        x = np.sqrt(np.maximum((q * q).sum(1) - along ** 2, 0)) - radius + rounding
        y = np.abs(along) - half + rounding
        return np.hypot(np.maximum(x, 0), np.maximum(y, 0)) + np.minimum(np.maximum(x, y), 0) - rounding
    return shape


def smooth_min(a, b, k):
    if not k:
        return np.minimum(a, b)
    h = np.maximum(k - np.abs(a - b), 0) / k
    return np.minimum(a, b) - h * h * k / 4


def blend(k, *shapes):
    """Réunion fondue sur une largeur k."""
    def shape(p):
        d = shapes[0](p)
        for s in shapes[1:]:
            d = smooth_min(d, s(p), k)
        return d
    return shape


def carve(k, base, *tools):
    def shape(p):
        d = base(p)
        for t in tools:
            d = -smooth_min(-d, t(p), k)
        return d
    return shape


def common(k, *shapes):
    def shape(p):
        d = shapes[0](p)
        for s in shapes[1:]:
            d = -smooth_min(-d, -s(p), k)
        return d
    return shape


def grown(base, amount):
    return lambda p: base(p) - amount


def layer(base, low, high):
    """Couche posée sur une forme, entre deux hauteurs."""
    def shape(p):
        d = base(p)
        return np.maximum(d - high, low - d)
    return shape


def folded(base, relief):
    """Déplace la surface vers l'extérieur de relief(points)."""
    return lambda p: base(p) - relief(p)


def chain(k, points, radii):
    return blend(k, *(limb(a, b, ra, rb) for a, b, ra, rb in zip(points, points[1:], radii, radii[1:])))


def ripples(seed, wavelength, count=22, stretch=(1, 1, 1)):
    """Relief doux et irrégulier, d'amplitude proche de 1 ; stretch allonge les plis selon chaque axe."""
    rng = np.random.default_rng(seed)
    waves = rng.normal(size=(count, 3))
    waves /= np.linalg.norm(waves, axis=1)[:, None]
    waves *= (2 * np.pi / wavelength * rng.uniform(0.6, 1.7, count))[:, None] / vec(*stretch)
    phases = rng.uniform(0, 2 * np.pi, count)
    waves, phases = waves.astype(np.float32), phases.astype(np.float32)
    return lambda p: np.sin(p @ waves.T + phases).sum(1) * (2 / count) ** 0.5


def sampled(shape, low, high, step):
    """Grille de distances ; les blocs loin de la surface ne sont évalués qu'en leur centre."""
    count = np.ceil((high - low) / step / BLOCK).astype(int)
    grid = np.empty(count * BLOCK, np.float32)
    axes = [low[i] + step * (np.arange(count[i]) * BLOCK + (BLOCK - 1) / 2) for i in range(3)]
    centers = np.stack(np.meshgrid(*axes, indexing="ij"), -1).reshape(-1, 3).astype(np.float32)
    coarse = np.concatenate([shape(part) for part in np.array_split(centers, len(centers) // 60000 + 1)])
    reach = step * BLOCK * 1.5
    offsets = np.stack(np.meshgrid(*[np.arange(BLOCK)] * 3, indexing="ij"), -1).reshape(-1, 3) * step
    offsets = (offsets - offsets.mean(0)).astype(np.float32)
    for place, center, distance in zip(np.ndindex(*count), centers, coarse):
        window = tuple(slice(i * BLOCK, (i + 1) * BLOCK) for i in place)
        grid[window] = distance if abs(distance) > reach else shape(center + offsets).reshape((BLOCK,) * 3)
    return grid


def surface(shape, low, high, step):
    """Sommets et quadrilatères de la surface d'une forme, dans une boîte qui doit la contenir."""
    low, high = vec(*low), vec(*high)
    grid = sampled(shape, low, high, step)
    cut = [f"{'xyz'[axis]}{'<>'[end]}" for axis in range(3) for end in (0, 1) if np.take(grid, -end, axis).min() < 0]
    if cut:
        raise ValueError(f"forme coupée par sa boîte en {', '.join(cut)}")
    volume = openvdb.FloatGrid(99.0)
    volume.copyFromArray(grid)
    points, quads = volume.convertToQuads(0.0)
    return points * step + low, quads.astype(np.int32)


def mesh_object(name, points, faces, material, scale, colors=None):
    """Objet lisse ; colors(points) → RGB par sommet, lu par la matière sous le nom « teinte »."""
    data = bpy.data.meshes.new(name)
    data.vertices.add(len(points))
    data.vertices.foreach_set("co", (points * scale).astype(np.float32).ravel())
    data.loops.add(faces.size)
    data.loops.foreach_set("vertex_index", faces.ravel())
    data.polygons.add(len(faces))
    data.polygons.foreach_set("loop_start", np.arange(0, faces.size, faces.shape[1], dtype=np.int32))
    data.update(calc_edges=True)
    data.shade_smooth()
    data.materials.append(material)
    if colors:
        tint = data.color_attributes.new("teinte", "FLOAT_COLOR", "POINT")
        tint.data.foreach_set("color", np.c_[colors(points), np.ones(len(points))].astype(np.float32).ravel())
    obj = bpy.data.objects.new(name, data)
    bpy.context.scene.collection.objects.link(obj)
    return obj
