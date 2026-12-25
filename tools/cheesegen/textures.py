"""Synthèse des textures : matières en couches évaluées en 3D (cm) sur la surface, sans raccord entre îlots UV.

python textures.py <dossier work> <spec.json> ...     → work/<id>/d.png et n.png (normale DirectX, brillance dans l'alpha)
"""
import json
import pathlib
import sys

import numpy as np
from PIL import Image, ImageColor
from scipy import ndimage
from scipy.spatial import cKDTree
from scipy.special import ndtri

import presets

CELL = 6                     # voxels par maille de bruit
_volume = None


# --- bruit ----------------------------------------------------------------------------------------------------------------

def noise_volume(folder):
    """Volume de bruit périodique, généré une fois puis relu par tous les processus."""
    global _volume
    path = pathlib.Path(folder) / "noise.npy"
    if not path.exists():
        lattice = np.random.default_rng(20261225).standard_normal((32, 32, 32)).astype(np.float32)
        volume = ndimage.zoom(lattice, CELL, order=3, mode="grid-wrap", grid_mode=True)
        np.save(path, (volume / volume.std()).astype(np.float32))
    _volume = np.load(path)


def smooth(low, high, x):
    span = np.subtract(high, low)
    t = np.clip((x - low) / np.where(span == 0, 1e-6, span), 0, 1).astype(np.float32)
    return t * t * (3 - 2 * t)


def fbm(p, size, seed=0, octaves=4, gain=0.55):
    """Bruit fractal centré, écart-type 1 ; size est la taille du motif principal, en cm.

    Chaque octave mêle deux lectures tournées et de pas différents : la période du volume ne se voit plus."""
    rng = np.random.default_rng(seed + 1)
    total, weight, amp, scale = np.zeros(len(p), np.float32), 0.0, 1.0, CELL / size
    for _ in range(octaves):
        for pitch in (1.0, 1.283):
            q, _ = np.linalg.qr(rng.standard_normal((3, 3)))
            coords = (p @ q.astype(np.float32)) * scale * pitch + rng.uniform(0, 192, 3).astype(np.float32)
            total += amp * ndimage.map_coordinates(_volume, coords.T, order=1, mode="grid-wrap")
            weight += amp * amp
        amp, scale = amp * gain, scale * 2.03
    return total / np.sqrt(weight)


def covered(field, cover, soft=0.5):
    """Masque qui occupe la fraction cover de la surface."""
    t = ndtri(np.clip(1 - cover, 1e-4, 1 - 1e-4))
    return smooth(t - soft / 2, t + soft / 2, field)


# --- surface ----------------------------------------------------------------------------------------------------------------

class Region:
    """Points d'une matière : position, normale, profondeur sous la croûte, et repères cylindriques."""

    def __init__(self, p, n, rd, height, radius, texel, flat):
        self.p, self.n, self.rd, self.height, self.radius, self.texel, self.flat = p, n, rd, height, radius, texel, flat
        self.theta = np.arctan2(p[:, 1], p[:, 0])
        self.r = np.hypot(p[:, 0], p[:, 1])

    def warped(self, amount, size, seed):
        if not amount:
            return self.p
        return self.p + amount * np.stack([fbm(self.p, size, seed + 31 * k, 2) for k in range(3)], 1)

    def face(self, name):
        if self.flat:
            return np.ones(len(self.p), np.float32)
        up = self.n[:, 2]
        top, bottom = smooth(0.55, 0.85, up), smooth(0.55, 0.85, -up)
        return {"top": top, "bottom": bottom, "side": 1 - top - bottom, "ends": top + bottom, "exposed": 1 - bottom}[name]

    def scatter(self, gap, seed, k=1, snap=False):
        """Points semés près de la surface (un par maille), ou sur elle avec snap. Rend les plus proches de chaque texel."""
        gap = max(gap, 2.2 * self.texel)
        low = self.p.min(0) - 2 * gap
        cells, owner = np.unique(((self.p - low) / gap).astype(np.int64), axis=0, return_index=True)
        if snap:
            rng = np.random.default_rng(seed + 5)
            points = self.p[np.minimum(owner + rng.integers(0, max(int(gap / self.texel), 1), len(owner)), len(self.p) - 1)]
            distance, index = cKDTree(points).query(self.p, k=k)
            return points, distance.reshape(len(self.p), k).astype(np.float32), index.reshape(len(self.p), k), rng
        around = np.stack(np.meshgrid(*[[-1, 0, 1]] * 3, indexing="ij"), -1).reshape(-1, 3)
        cells = np.unique((cells[:, None] + around[None]).reshape(-1, 3), axis=0)
        rng = np.random.default_rng(seed + 5)
        points = (low + (cells + rng.uniform(0.1, 0.9, cells.shape)) * gap).astype(np.float32)
        distance, index = cKDTree(points).query(self.p, k=k)
        if k == 1:
            distance, index = distance[:, None], index[:, None]
        return points, distance.astype(np.float32), index, rng

    def sheet(self, size=1.0):
        """Coordonnées à plat (a, b) : flanc déroulé, ou plan xy sur le dessus."""
        flat_top = self.face("ends") > 0.5 if not self.flat else np.ones(len(self.p), bool)
        a = np.where(flat_top, self.p[:, 0], self.theta * self.radius)
        b = np.where(flat_top, self.p[:, 1], self.p[:, 2])
        return a / size, b / size


# --- couches ------------------------------------------------------------------------------------------------------------------
# Chaque couche rend (masque 0..1, relief 0..1 ou None = masque, indice de couleur ou None)

def layer_noise(s, o, seed):
    p = s.warped(o.get("warp", 0), o.get("size", 1) * 1.5, seed + 90) * np.array(o.get("stretch", (1, 1, 1)), np.float32)
    return covered(fbm(p, o.get("size", 1), seed, o.get("octaves", 6), 0.66), o.get("cover", 0.5), o.get("soft", 1.4)), None, None


def layer_grain(s, o, seed):
    return covered(fbm(s.p, max(o.get("size", 0.1), 2.5 * s.texel), seed, 2), o.get("cover", 0.5), o.get("soft", 1.6)), None, None


def layer_spots(s, o, seed):
    """Taches ou grains ronds : size (diamètre), density (part des mailles occupées), jitter (dispersion des tailles)."""
    size = max(o.get("size", 0.5), 3 * s.texel)
    p = s.p
    s2 = s if not o.get("ragged") else Region(s.warped(o["ragged"] * size, size * 0.8, seed + 40), s.n, s.rd, s.height, s.radius, s.texel, s.flat)
    points, d, i, rng = s2.scatter(size * o.get("gap", 1.4), seed, snap=o.get("snap", False))
    alive = rng.random(len(points)) < o.get("density", 0.5)
    radius = size / 2 * (1 + o.get("jitter", 0.4) * rng.uniform(-1, 1, len(points)))
    q = d[:, 0] / np.maximum(radius[i[:, 0]], 1e-6)
    mask = smooth(1, 1 - o.get("soft", 0.35), q) * alive[i[:, 0]]
    return mask.astype(np.float32), mask * np.sqrt(np.clip(1 - q * q, 0, 1)), i[:, 0]


def layer_flakes(s, o, seed):
    """Brins, graines, éclats d'herbe : length × width, orientés au hasard dans le plan de la surface (align = z ou h pour les coucher)."""
    length, width = max(o.get("length", 1), 5 * s.texel), max(o.get("width", 0.2), 2.2 * s.texel)
    points, d, i, rng = s.scatter(length * o.get("gap", 0.55), seed, k=6)
    alive = rng.random(len(points)) < o.get("density", 0.6)
    turn = rng.standard_normal((len(points), 3)).astype(np.float32)
    if o.get("align") == "z":
        turn = turn * 0.25 + np.array([0, 0, 1], np.float32)
    elif o.get("align") == "h":
        turn[:, 2] *= 0.15
    scale = 1 + o.get("jitter", 0.35) * rng.uniform(-1, 1, len(points))
    best, owner = np.full(len(s.p), 9.0, np.float32), np.zeros(len(s.p), np.int64)
    for k in range(6):
        j = i[:, k]
        axis = turn[j] - (turn[j] * s.n).sum(1, keepdims=True) * s.n
        axis /= np.linalg.norm(axis, axis=1, keepdims=True) + 1e-6
        delta = s.p - points[j]
        delta = delta - (delta * s.n).sum(1, keepdims=True) * s.n
        along = (delta * axis).sum(1)
        across = np.sqrt(np.clip((delta * delta).sum(1) - along ** 2, 0, None))
        q = np.hypot(along / (length / 2 * scale[j]), across / (width / 2 * scale[j]))
        q = np.where(alive[j], q, 9)
        closer = q < best
        best, owner = np.where(closer, q, best), np.where(closer, j, owner)
    mask = smooth(1, 0.65, best)
    return mask, mask * np.sqrt(np.clip(1 - best * best, 0, 1)), owner


def layer_holes(s, o, seed):
    """Yeux de la pâte : size (diamètre), density, jitter ; squash < 1 les écrase en fentes. Relief négatif conseillé."""
    size, squash = max(o.get("size", 0.8), 3.5 * s.texel), o.get("squash", 1.0)
    p = s.warped(o.get("ragged", 0.12) * size, size, seed + 60)
    q3 = Region(p / np.array([1, 1, squash], np.float32), s.n, s.rd, s.height, s.radius, s.texel, s.flat)
    points, d, i, rng = q3.scatter(size * o.get("gap", 1.6), seed, k=2)
    alive = rng.random(len(points)) < o.get("density", 0.5)
    radius = size / 2 * (1 - o.get("jitter", 0.6) * rng.random(len(points)) ** 1.5)
    q = np.where(alive[i], d / np.maximum(radius[i], 1e-6), 9)
    nearest = q.argmin(1)
    q = q[np.arange(len(q)), nearest]
    return smooth(1.0, 0.8, q), np.sqrt(np.clip(1 - q * q, 0, 1)), i[np.arange(len(i)), nearest]


def layer_cracks(s, o, seed):
    """Fissures : mailles déformées, d'épaisseur variable, présentes sur la fraction cover de la surface."""
    size = o.get("size", 2)
    bent = s.warped(o.get("warp", 0.35) * size, size, seed + 20) + 0.06 * size * np.stack([fbm(s.p, size * 0.25, seed + 25 + k, 2) for k in range(3)], 1)
    _, d, i, _ = Region(bent, s.n, s.rd, s.height, s.radius, s.texel, s.flat).scatter(size, seed, k=2)
    width = max(o.get("width", 0.1), 1.4 * s.texel) * np.clip(0.75 + 0.5 * fbm(s.p, size * 0.6, seed + 28, 2), 0.15, 2)
    line = smooth(1, 0.15, (d[:, 1] - d[:, 0]) / 2 / width)
    return line * covered(fbm(s.p, size * 1.4, seed + 29, 3), o.get("cover", 0.55), 1.0), None, i[:, 0]


def layer_wrinkles(s, o, seed):
    """Plis vermiculés de geotrichum : le masque marque les creux ; relief positif = crêtes saillantes."""
    p = s.warped(o.get("warp", 0.35) * o.get("size", 0.8), o.get("size", 0.8) * 1.6, seed + 70) * np.array(o.get("stretch", (1, 1, 1)), np.float32)
    ridge = np.clip(np.abs(fbm(p, o.get("size", 0.8), seed, o.get("octaves", 2))) / o.get("width", 0.7), 0, 1)
    return (1 - ridge) ** o.get("sharp", 1.5), ridge ** 0.7, None


def layer_veins(s, o, seed):
    """Veines fines là où le bruit s'annule, limitées à des zones (cover). Persillé : à combiner avec spots."""
    size = o.get("size", 2)
    p = s.warped(o.get("warp", 0.4) * size, size * 0.8, seed + 80) * np.array(o.get("stretch", (1, 1, 1)), np.float32)
    line = 1 - np.clip(np.abs(fbm(p, size, seed, 3)) / max(o.get("width", 0.15), 1e-3), 0, 1)
    zone = covered(fbm(s.p, size * o.get("zone", 1.8), seed + 11, 2), o.get("cover", 0.6), 0.9)
    return smooth(0, 0.7, line) * zone, None, None


def layer_mold(s, o, seed):
    """Persillé : poches irrégulières reliées par des veines, en grappes ; relief en creux. cover = part bleue, size = taille des poches."""
    size = o.get("size", 0.9)
    p = s.warped(0.55 * size, size * 0.9, seed + 80)
    zone = fbm(s.p, size * 3.2, seed + 11, 2)
    pockets = covered(fbm(p, size, seed, 4, 0.6) + 0.55 * zone, o.get("cover", 0.22), 0.45)
    thread = smooth(0.55, 1, 1 - np.abs(fbm(p, size * 1.7, seed + 5, 3)) / o.get("width", 0.16)) * smooth(-0.6, 0.6, zone)
    mask = np.maximum(pockets, 0.75 * thread) * (0.72 + 0.28 * covered(fbm(s.p, size * 0.22, seed + 17, 2), 0.6, 1.2))
    return mask, np.maximum(pockets, 0.4 * thread), None


def layer_needles(s, o, seed):
    """Traces verticales de piquage du persillé."""
    rng = np.random.default_rng(seed)
    axis = s.p[:, 0] * rng.uniform(0.6, 1) + s.p[:, 1] * rng.uniform(0.6, 1) + 0.12 * fbm(s.p, 1.5, seed, 2)
    period = o.get("gap", 2.5)
    line = smooth(o.get("width", 0.12), 0, np.abs((axis / period) % 1 - 0.5) * period)
    return line * covered(fbm(s.p, 2.5, seed + 3, 2), o.get("cover", 0.6), 0.8), None, None


def layer_rings(s, o, seed):
    """Sillons ou stries horizontales : period, width (part creuse 0..1), wobble."""
    z = s.p[:, 2] + o.get("wobble", 0.03) * fbm(s.p, 2.5, seed, 2) + o.get("shift", 0)
    wave = 0.5 + 0.5 * np.cos(2 * np.pi * z / o.get("period", 1))
    return smooth(1 - o.get("width", 0.4), 1, wave), None, None


def layer_stripes(s, o, seed):
    """Empreintes de clayette : lignes parallèles sur le dessus ; cross = vrai pour une grille."""
    a = np.radians(o.get("angle", 0))
    x, y = s.p[:, 0] * np.cos(a) + s.p[:, 1] * np.sin(a), s.p[:, 1] * np.cos(a) - s.p[:, 0] * np.sin(a)
    wobble, period = o.get("wobble", 0.04) * fbm(s.p, 2, seed, 2), o.get("period", 1)
    line = lambda t: smooth(1 - o.get("width", 0.3), 1, 0.5 + 0.5 * np.cos(2 * np.pi * (t + wobble) / period))
    return np.maximum(line(x), line(y)) if o.get("cross") else line(x), None, None


def layer_weave(s, o, seed):
    """Empreinte tressée. style : cloth (toile), basket (jonc), herring (chevrons), diamond (losanges)."""
    size = max(o.get("size", 0.6), 5 * s.texel)
    a, b = s.sheet(size)
    jitter = o.get("wobble", 0.06) * fbm(s.p, size * 3, seed, 2)
    a, b, style = a + jitter, b + jitter, o.get("style", "basket")
    if style == "cloth":
        relief = 0.5 + 0.25 * (np.sin(2 * np.pi * a) + np.sin(2 * np.pi * b))
    elif style == "herring":
        column = np.floor(a / 2)
        slope = np.where(column % 2 == 0, 1, -1) * ((a / 2) % 1) * 2
        relief = np.abs(np.sin(np.pi * (b * 1.2 + slope))) * np.sin(np.pi * ((a / 2) % 1)) ** 0.35
    elif style == "diamond":
        relief = np.minimum(np.abs(np.sin(np.pi * (a + b) / 2)), np.abs(np.sin(np.pi * (a - b) / 2))) ** 0.6
    else:
        i, j = np.floor(a), np.floor(b * 2)
        over = (i + j) % 2 == 0
        relief = np.where(over, np.sin(np.pi * (a % 1)) ** 0.5, 0.35) * np.sin(np.pi * ((b * 2) % 1)) ** 0.5
    return 1 - relief.astype(np.float32), relief, None


def layer_line(s, o, seed):
    """Ligne horizontale (cendre) à la fraction z de la hauteur."""
    offset = s.p[:, 2] - o.get("z", 0.5) * s.height + o.get("wobble", 0.15) * fbm(s.p, 2.5, seed, 3)
    return smooth(o.get("width", 0.15), o.get("width", 0.15) * 0.35, np.abs(offset)), None, None


def layer_rim(s, o, seed):
    """Dégradé sous la croûte, dans la tranche : depth en cm ; invert pour le cœur."""
    depth = s.rd + o.get("wobble", 0.2) * o.get("depth", 0.5) * fbm(s.p, max(1.0, o.get("depth", 0.5) * 2), seed, 3)
    mask = smooth(o.get("depth", 0.5) * (1 + o.get("soft", 0.6)), o.get("depth", 0.5) * (1 - o.get("soft", 0.6)), depth)
    return (1 - mask if o.get("invert") else mask), None, None


def layer_carve(s, o, seed):
    """Motifs ciselés en frise. rows : [{z, h, count, motif}] avec motif = diamond, chevron, line, sun, tooth."""
    relief = np.zeros(len(s.p), np.float32)
    for row in o["rows"]:
        v = (s.p[:, 2] / s.height - row["z"]) * s.height / (row["h"] / 2)
        u = ((s.theta / (2 * np.pi) * row.get("count", 12)) % 1) * 2 - 1
        inside = np.abs(v) < 1
        kind = row.get("motif", "diamond")
        if kind == "line":
            shape = 1 - np.abs(v)
        elif kind == "chevron":
            shape = 1 - np.abs((v + np.abs(u) * 2) % 1 - 0.5) * 2
        elif kind == "tooth":
            shape = np.where(v > 2 * np.abs(u) - 1, 1.0, 0.0)
        elif kind == "sun":
            shape = np.where(np.hypot(u, v) < 0.95, 0.5 + 0.5 * np.cos(np.arctan2(v, u) * 8), 0)
        else:
            shape = np.clip(1.15 - np.abs(u) - np.abs(v), 0, 0.5) * 2
        relief = np.maximum(relief, shape * inside)
    return smooth(0.1, 0.6, relief), relief, None


def layer_emblem(s, o, seed):
    """Motif posé au centre du dessus. motif : blossom, sun, ring, cross, leaf."""
    turn = np.radians(o.get("angle", 0))
    x, y = s.p[:, 0] - o.get("at", (0, 0))[0], s.p[:, 1] - o.get("at", (0, 0))[1]
    r, a, size, kind = np.hypot(x, y) / o.get("size", 2), np.arctan2(y, x) + turn, o.get("size", 2), o.get("motif", "blossom")
    if kind == "blossom":
        petal = np.abs(((a / (2 * np.pi) * 5) % 1) * 2 - 1)
        edge = 0.42 + 0.58 * np.sqrt(np.clip(1 - petal ** 2, 0, 1)) - 0.16 * np.exp(-(petal / 0.16) ** 2)
        shape, relief = smooth(edge, edge * 0.93, r), 1 - 0.6 * np.exp(-((petal - 1) / 0.2) ** 2)
    elif kind == "sun":
        edge = 0.72 + 0.28 * np.cos(a * o.get("rays", 12))
        shape, relief = smooth(edge, edge * 0.9, r), None
    elif kind == "ring":
        shape, relief = smooth(o.get("width", 0.14), 0, np.abs(r - 0.85)), None
    elif kind == "cross":
        shape, relief = smooth(0.2, 0.14, np.minimum(np.abs(np.sin(a)), np.abs(np.cos(a))) * r) * (r < 1), None
    else:
        u, v = r * np.cos(a), r * np.sin(a)
        shape = smooth(0.42, 0.36, np.abs(v) / np.sqrt(np.clip(1 - u * u, 1e-4, 1)) * 1.0) * (np.abs(u) < 1)
        relief = 1 - 0.7 * smooth(0.05, 0.01, np.abs(v)) - 0.4 * smooth(0.25, 0.0, np.abs(((np.abs(v) * 3 - u * 2) % 0.5) - 0.25))
    mask = (shape * s.face("top")).astype(np.float32)
    return mask, None if relief is None else mask * relief, None


def layer_fibers(s, o, seed):
    """Pâte filée ou bois : bruit étiré. axis : x, y, z ou around (tourne autour du fromage)."""
    size, stretch = o.get("size", 0.25), o.get("stretch", 10)
    axis = o.get("axis", "z")
    if axis == "around":
        p = np.stack([s.r, s.theta * s.radius / stretch, s.p[:, 2]], 1).astype(np.float32)
    else:
        p = s.p * np.array([1 / stretch if axis == k else 1 for k in "xyz"], np.float32)
    return covered(fbm(p, max(size, 2.2 * s.texel), seed, 3), o.get("cover", 0.5), o.get("soft", 1.4)), None, None


def layer_fill(s, o, seed):
    return np.ones(len(s.p), np.float32), None, None


LAYERS = {name[6:]: f for name, f in list(globals().items()) if name.startswith("layer_")}


# --- matière ----------------------------------------------------------------------------------------------------------------------

def rgb(value):
    return np.array(ImageColor.getrgb(value), np.float32) / 255


def shade(material, s, seed):
    """Empile les couches. Rend couleur sRGB, relief (cm) et rugosité."""
    base = material.get("base", "#d8c79a")
    color = np.tile(rgb(base), (len(s.p), 1))
    height, rough = np.zeros(len(s.p), np.float32), np.full(len(s.p), material.get("rough", 0.65), np.float32)
    color *= (1 + material.get("tone", 0.05) * fbm(s.p, max(s.radius * 0.7, 1), seed + 900, 3))[:, None]
    fine = fbm(s.p, max(s.radius * 0.05, 4 * s.texel), seed + 950, 3)
    detail = material.get("detail", 1.0)
    height += 0.006 * detail * s.radius / 8 * fine
    for k, o in enumerate(material.get("layers", [])):
        if o["type"] not in LAYERS:
            raise ValueError(f"couche inconnue : {o['type']} (connues : {', '.join(LAYERS)})")
        mask, relief, owner = LAYERS[o["type"]](s, o, seed + 101 * k + o.get("seed", 0))
        gate = np.ones(len(s.p), np.float32)
        if "face" in o:
            gate = gate * s.face(o["face"])
        if "z" in o and o["type"] != "line":
            z = s.p[:, 2] / s.height + 0.02 * fbm(s.p, s.radius * 0.5, seed + 7, 2)
            fade = o.get("fade", 0.08)
            gate = gate * smooth(o["z"][0] - fade, o["z"][0] + fade, z) * (1 - smooth(o["z"][1] - fade, o["z"][1] + fade, z))
        if "rd" in o:
            gate = gate * smooth(o["rd"][0], o["rd"][0] + 0.1, s.rd) * smooth(o["rd"][1], o["rd"][1] - 0.1, s.rd)
        mask, relief = mask * gate, (mask if relief is None else relief) * gate
        if "color" in o or "colors" in o:
            if "colors" in o:
                palette = np.stack([rgb(c) for c in o["colors"]])
                pick = owner if owner is not None else (np.abs(fbm(s.p, o.get("size", 1) * 2, seed + 13, 2)) * 97).astype(np.int64)
                tint = palette[(pick * 2654435761 % 4294967296 // 65536) % len(palette)]
            else:
                tint = rgb(o["color"])
            amount = (mask * o.get("mix", 1.0))[:, None]
            blend = o.get("blend", "mix")
            target = tint if blend == "mix" else color * tint if blend == "multiply" else 1 - (1 - color) * (1 - tint)
            color = color + (target - color) * amount
        height += relief * o.get("height", 0)
        if "rough" in o:
            rough += (o["rough"] - rough) * mask
    color *= (1 + 0.035 * detail * fine + 0.03 * detail * fbm(s.p, s.radius * 0.25, seed + 960, 4))[:, None]
    return color, height, np.clip(rough + 0.05 * fine, 0.05, 1)


# --- atlas ------------------------------------------------------------------------------------------------------------------------

def rasterize(data, size):
    """Triangles UV → cartes de position, normale, occlusion et matière."""
    pos, nrm = np.zeros((size, size, 3), np.float32), np.zeros((size, size, 3), np.float32)
    mat = np.full((size, size), -1, np.int32)
    uv = data["uv"].astype(np.float64) * size
    uv[..., 1] = size - uv[..., 1]
    for t in range(len(uv)):
        (x0, y0), (x1, y1), (x2, y2) = uv[t]
        area = (x1 - x0) * (y2 - y0) - (x2 - x0) * (y1 - y0)
        if abs(area) < 1e-9:
            continue
        c0, c1 = max(int(min(x0, x1, x2) - 1), 0), min(int(max(x0, x1, x2) + 2), size)
        r0, r1 = max(int(min(y0, y1, y2) - 1), 0), min(int(max(y0, y1, y2) + 2), size)
        if c0 >= c1 or r0 >= r1:
            continue
        gx, gy = np.meshgrid(np.arange(c0, c1) + 0.5, np.arange(r0, r1) + 0.5)
        b1 = ((gx - x0) * (y2 - y0) - (x2 - x0) * (gy - y0)) / area
        b2 = ((x1 - x0) * (gy - y0) - (gx - x0) * (y1 - y0)) / area
        slack = 0.75 / max(np.sqrt(abs(area)), 1)
        inside = (b1 >= -slack) & (b2 >= -slack) & (b1 + b2 <= 1 + slack)
        if not inside.any():
            continue
        rows, cols = np.nonzero(inside)
        w1, w2 = b1[inside][:, None], b2[inside][:, None]
        rows, cols = rows + r0, cols + c0
        pos[rows, cols] = data["pos"][t][0] * (1 - w1 - w2) + data["pos"][t][1] * w1 + data["pos"][t][2] * w2
        nrm[rows, cols] = data["nrm"][t][0] * (1 - w1 - w2) + data["nrm"][t][1] * w1 + data["nrm"][t][2] * w2
        mat[rows, cols] = data["mat"][t]
    nrm /= np.linalg.norm(nrm, axis=2, keepdims=True) + 1e-9
    return pos, nrm, mat


def paint_planes(data, pos, nrm, mat, depth, paste):
    size = len(mat)
    for i in range(int(data["planes"])):
        f = data[f"plane{i}_frame"]
        origin, axis, (s0, s1), (z0, z1), (u0, u1, v0, v1) = f[:3], f[3:6], f[6:8], f[8:10], f[10:14]
        cols = np.arange(int(np.ceil((u0 - 0.006) * size)), int((u1 + 0.006) * size))
        rows = np.arange(int(np.ceil((1 - v1 - 0.006) * size)), min(int((1 - v0 + 0.006) * size), size))
        cs, rs = np.meshgrid(cols, rows)
        a = ((cs + 0.5) / size - u0) / (u1 - u0)
        b = ((1 - (rs + 0.5) / size) - v0) / (v1 - v0)
        s, z = s0 + (s1 - s0) * a, z0 + (z1 - z0) * b
        pos[rs, cs] = origin + axis * s[..., None] + np.array([0, 0, 1], np.float32) * z[..., None]
        nrm[rs, cs] = np.array([-axis[1], axis[0], 0]) * (1 if i else -1)
        mat[rs, cs] = paste
        grid = data[f"plane{i}"]
        depth[rs, cs] = ndimage.map_coordinates(grid, [b * grid.shape[0] - 0.5, a * grid.shape[1] - 0.5], order=1, mode="nearest")


def differences(field, valid):
    """Dérivées par colonne et par ligne, décentrées au bord des îlots."""
    out = []
    for axis in (1, 0):
        ahead, behind = np.roll(field, -1, axis), np.roll(field, 1, axis)
        ok_a, ok_b = np.roll(valid, -1, axis) & valid, np.roll(valid, 1, axis) & valid
        if field.ndim == 3:
            ok_a, ok_b = ok_a[..., None], ok_b[..., None]
        total = ok_a.astype(np.float32) + ok_b
        out.append((np.where(ok_a, ahead - field, 0) + np.where(ok_b, field - behind, 0)) / np.maximum(total, 1))
    return out


def normal_map(pos, nrm, height, valid, strength):
    """Relief (cm) → normale tangente, convention DirectX (vert vers le bas), comme les textures du jeu."""
    pc, pr = differences(pos, valid)
    hc, hr = differences(height, valid)
    e, f, g = (pc * pc).sum(2), (pc * pr).sum(2), (pr * pr).sum(2)
    det = np.maximum(e * g - f * f, 1e-10)
    gradient = ((g * hc - f * hr) / det)[..., None] * pc + ((e * hr - f * hc) / det)[..., None] * pr
    size = np.linalg.norm(gradient, axis=2, keepdims=True)
    gradient *= np.minimum(1, 2.2 / np.maximum(size * strength, 1e-6)) * strength
    tangent = pc / np.sqrt(np.maximum(e, 1e-10))[..., None]
    down = pr - (pr * tangent).sum(2, keepdims=True) * tangent
    down /= np.linalg.norm(down, axis=2, keepdims=True) + 1e-9
    n = np.stack([-(gradient * tangent).sum(2), -(gradient * down).sum(2), np.ones(height.shape, np.float32)], 2)
    return n / np.linalg.norm(n, axis=2, keepdims=True)


def synthesize(spec, folder):
    data = np.load(folder / "surface.npz")
    size = spec.get("tex", 1024)
    pos, nrm, mat = rasterize(data, size)
    names, depth = [str(n) for n in data["names"]], np.zeros((size, size), np.float32)
    paint_planes(data, pos, nrm, mat, depth, names.index("paste"))
    valid = mat >= 0
    pc, pr = differences(pos, valid)
    texel = float(np.median(np.sqrt(np.linalg.norm(pc[valid], axis=1) * np.linalg.norm(pr[valid], axis=1))))
    top, radius = float(data["pos"][..., 2].max()), float(np.hypot(data["pos"][..., 0], data["pos"][..., 1]).max())

    color, height, rough = np.zeros((size, size, 3), np.float32), np.zeros((size, size), np.float32), np.ones((size, size), np.float32)
    seed = spec.get("seed", sum(map(ord, spec["id"])))
    for index, name in enumerate(names):
        where = mat == index
        if not where.any():
            continue
        material = presets.resolve(name, spec.get("materials", {}))
        surface = Region(pos[where], nrm[where], depth[where], top, radius, texel, name == "paste")
        color[where], height[where], rough[where] = shade(material, surface, seed + 1009 * index)

    weight = ndimage.gaussian_filter(valid.astype(np.float32), 5) + 1e-6
    hollow = ndimage.gaussian_filter(np.where(valid, height, 0), 5) / weight - height
    spread = max(float(np.std(hollow[valid])), 0.0015 * max(radius, 3))      # plancher : le micro-relief d'une croûte lisse ne se noircit pas
    color *= (1 - spec.get("cavity", 0.16) * np.clip(hollow / (2 * spread), -0.6, 1))[..., None]

    n = normal_map(pos, nrm, height, valid, spec.get("relief", 1.0))
    shine = np.clip(1 - rough, 0, 1) ** 1.3
    nearest = ndimage.distance_transform_edt(~valid, return_distances=False, return_indices=True)
    color, n, shine = color[tuple(nearest)], n[tuple(nearest)], shine[tuple(nearest)]
    Image.fromarray((np.clip(color, 0, 1) * 255 + 0.5).astype(np.uint8)).save(folder / "d.png")
    packed = np.concatenate([n * 0.5 + 0.5, shine[..., None]], 2)
    Image.fromarray((np.clip(packed, 0, 1) * 255 + 0.5).astype(np.uint8), "RGBA").save(folder / "n.png")
    return dict(texel_cm=round(texel, 3), remplissage=round(float(valid.mean()), 2))


def main():
    work = pathlib.Path(sys.argv[1])
    noise_volume(work)
    failed = 0
    for file in sys.argv[2:]:
        spec = json.loads(pathlib.Path(file).read_text("utf8"))
        try:
            print("TEXTURED", spec["id"], synthesize(spec, work / spec["id"]), flush=True)
        except Exception as e:
            failed += 1
            import traceback
            traceback.print_exc()
            print("FAILED", spec["id"], repr(e), flush=True)
    sys.exit(1 if failed else 0)


if __name__ == "__main__":
    main()
