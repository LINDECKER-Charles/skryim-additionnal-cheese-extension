"""Éléments de décor modélisés en procédural : relief, gradins, bois, bougies, ciel."""
import math
import random

import bpy
import numpy as np
from mathutils import Vector, noise as perlin

import commun
import matieres

U = commun.UNIT


def link(obj):
    bpy.context.scene.collection.objects.link(obj)
    return obj


def mesh_object(name, verts, faces, material, smooth=True):
    data = bpy.data.meshes.new(name)
    data.from_pydata(verts, [], faces)
    data.materials.append(material)
    data.shade_smooth() if smooth else data.shade_flat()
    return link(bpy.data.objects.new(name, data))


def grid(name, xs, ys, heights, material):
    """Relief sur une grille ; écrit par tableaux, car une montagne compte plus de 600 000 sommets."""
    rows, cols = len(ys), len(xs)
    points = np.stack([*np.meshgrid(xs, ys), heights], -1).reshape(-1, 3).astype(np.float32)
    first = (np.arange(rows - 1)[:, None] * cols + np.arange(cols - 1)).ravel()
    corners = np.stack([first, first + 1, first + cols + 1, first + cols], -1).astype(np.int32)
    data = bpy.data.meshes.new(name)
    data.vertices.add(len(points))
    data.vertices.foreach_set("co", points.ravel())
    data.loops.add(corners.size)
    data.loops.foreach_set("vertex_index", corners.ravel())
    data.polygons.add(len(corners))
    data.polygons.foreach_set("loop_start", np.arange(0, corners.size, 4, dtype=np.int32))
    data.update(calc_edges=True)
    data.materials.append(material)
    data.shade_smooth()
    return link(bpy.data.objects.new(name, data))


def lattice_noise(x, y, seed):
    """Bruit de gradient 2D sur des tableaux, entre -1 et 1 environ."""
    angles = np.random.default_rng(seed).uniform(0, math.tau, (256, 256))
    xi, yi = np.floor(x).astype(int), np.floor(y).astype(int)
    fx, fy = x - xi, y - yi
    ease = lambda t: t * t * t * (t * (t * 6 - 15) + 10)

    def corner(dx, dy):
        a = angles[(yi + dy) % 256, (xi + dx) % 256]
        return np.cos(a) * (fx - dx) + np.sin(a) * (fy - dy)

    u, v = ease(fx), ease(fy)
    low = corner(0, 0) * (1 - u) + corner(1, 0) * u
    high = corner(0, 1) * (1 - u) + corner(1, 1) * u
    return (low * (1 - v) + high * v) * 1.5


def fractal(x, y, seed, octaves=5):
    return sum(lattice_noise(x * 2 ** k, y * 2 ** k, seed + k) * 0.5 ** k for k in range(octaves))


def ridged(x, y, seed, octaves=9):
    """Relief en crêtes : octaves repliées, chaque crête nourrit la suivante ; les creux restent lisses."""
    total, weight, amplitude = 0.0, 1.0, 0.5
    for k in range(octaves):
        signal = (1 - np.abs(lattice_noise(x * 2.03 ** k, y * 2.03 ** k, seed + k))) ** 2 * weight
        total, weight, amplitude = total + signal * amplitude, np.clip(signal * 2, 0, 1), amplitude * 0.5
    return total


def mountain_range(name, distance, width, depth, height, seed, peaks, material, cols=1500, rows=420, base=0.0):
    """Chaîne de montagnes ; peaks = [(x relatif, hauteur relative, largeur relative)] dessine la ligne de crête."""
    xs, ys = np.meshgrid(np.linspace(-width / 2, width / 2, cols), np.linspace(distance, distance + depth, rows))
    warp = fractal(xs / height * 1.1, ys / height * 1.1, seed + 40, 3) * 0.05
    u, v = xs / width + warp, (ys - distance) / depth
    crest = np.max([h * np.exp(-(np.abs(u - c) / w) ** 1.15 - (np.abs(v - 0.5 - warp) / 0.3) ** 1.3) for c, h, w in peaks], axis=0)
    relief = ridged(xs / height * 1.5, ys / height * 1.5, seed)
    heights = height * (crest * (0.62 + 0.5 * relief) + 0.05 * relief) + base
    return grid(name, xs[0], ys[:, 0], heights, material)


def snow_ledge(material, flat=15.0, edge=17.0, width=70.0, front=-60.0, seed=5):
    """Corniche de neige : plane sous le tas, ondulée au premier plan, elle plonge dans le vide derrière lui."""
    xs, ys = np.meshgrid(np.linspace(-width, width, 700), np.linspace(front, 60, 600))
    rim = edge + 2.2 * fractal(xs / 11, ys / 40, seed)
    away = np.clip((np.hypot(xs, ys + 2) - flat) / 14, 0, 1)
    heights = away * (0.9 * fractal(xs / 13, ys / 13, seed + 9) + 0.35 * np.abs(xs) / 14) + 0.05 * fractal(xs, ys, seed + 20, 3) - 0.3
    heights -= np.clip(ys - rim, 0, None) ** 1.5 * 0.9
    return grid("corniche", xs[0], ys[:, 0], heights, material)


def box(name, center, size, material, bevel=0.03, rotation=0.0):
    x, y, z = (v / 2 for v in size)
    verts = [(sx * x, sy * y, sz * z) for sx in (-1, 1) for sy in (-1, 1) for sz in (-1, 1)]
    obj = mesh_object(name, verts, [(0, 1, 3, 2), (4, 6, 7, 5), (0, 4, 5, 1), (2, 3, 7, 6), (0, 2, 6, 4), (1, 5, 7, 3)], material, smooth=False)
    obj.location, obj.rotation_euler.z = center, rotation
    if bevel:
        soften = obj.modifiers.new("chanfrein", "BEVEL")
        soften.width, soften.segments = bevel, 3
    return obj


def deck(half_width, front, back, plank, material, seed=3):
    """Plancher de grosses planches inégales ; le dessus est à la cote zéro."""
    rng, y = random.Random(seed), front
    while y < back:
        width = plank * rng.uniform(0.85, 1.15)
        reach = half_width * rng.uniform(0.94, 1.04)
        thick = 0.42
        board = box("planche", (rng.uniform(-0.3, 0.3), y + width / 2, -thick / 2 - rng.uniform(0.0, 0.012)), (2 * reach, width - 0.035, thick), material, 0.035)
        board.rotation_euler.z = rng.uniform(-0.003, 0.003)
        y += width


def lathe(name, profile, material, segments=64):
    verts = [(r * math.cos(math.tau * s / segments), r * math.sin(math.tau * s / segments), z) for r, z in profile for s in range(segments)]
    faces = [(k * segments + s, k * segments + (s + 1) % segments, (k + 1) * segments + (s + 1) % segments, (k + 1) * segments + s)
             for k in range(len(profile) - 1) for s in range(segments)]
    return mesh_object(name, verts, faces, material)


def light(kind, name, location, energy, color, target=None, **settings):
    lamp = bpy.data.lights.new(name, kind)
    lamp.energy, lamp.color = energy, color
    for key, value in settings.items():
        setattr(lamp, key, value)
    obj = link(bpy.data.objects.new(name, lamp))
    obj.location = location
    if target is not None:
        obj.rotation_euler = (Vector(target) - obj.location).to_track_quat("-Z", "Y").to_euler()
    return obj


class Candles:
    """Bougies de cire fondue, flamme en goutte et lumière chaude."""

    def __init__(self, seed=7, energy=14.0):
        self.random, self.energy = random.Random(seed), energy
        self.wax, self.flame = matieres.wax(), matieres.glow("flamme", (1.0, 0.42, 0.1), 28)
        self.wick = matieres.glow("meche", (0.02, 0.01, 0.005), 0.1)

    def add(self, x, y, z, radius, height):
        r, rng = radius, self.random
        lean = [rng.uniform(-0.06, 0.06) for _ in range(6)]
        profile = [(r * 1.5, 0), (r * 1.42, 0.03), (r * 1.08, 0.09)] + [(r * (1 + lean[k]), height * (0.2 + 0.15 * k)) for k in range(5)]
        profile += [(r * 1.0, height * 0.97), (r * 0.93, height), (r * 0.8, height * 0.985), (r * 0.5, height - r * 0.45), (0.0, height - r * 0.55)]
        body = lathe("bougie", profile, self.wax, 40)
        for v in body.data.vertices:
            a = math.atan2(v.co.y, v.co.x)
            drip = perlin.noise(Vector((math.cos(a) * 1.7 + x * 5, math.sin(a) * 1.7 + y * 5, v.co.z * 0.5 / max(height, 0.1))))
            v.co.x, v.co.y, v.co.z = v.co.x * (1 + 0.16 * drip), v.co.y * (1 + 0.16 * drip), v.co.z * (1 + 0.05 * drip * (v.co.z > height * 0.9))
        size = 0.32 + 0.1 * rng.random()
        flame = lathe("flamme", [(0.0, 0), (0.05, 0.04), (0.072, 0.11), (0.062, 0.2), (0.032, 0.31), (0.0, 0.42)], self.flame, 20)
        wick = lathe("meche", [(0.012, 0), (0.012, 0.14), (0, 0.14)], self.wick, 8)
        for part, lift in ((body, 0), (flame, height - r * 0.35), (wick, height - r * 0.55)):
            part.location = (x, y, z + lift)
        flame.scale = (size * 2.2,) * 3
        flame.visible_shadow = False
        glow = light("POINT", "lueur", (x, y, z + height + 0.2), self.energy, (1.0, 0.5, 0.18), shadow_soft_size=0.09)
        glow.visible_camera = False
        return body


def mist(name, y, z, width, height, material):
    """Nappe de brume : un voile vertical face à la caméra."""
    obj = mesh_object(name, [(-width / 2, y, z), (width / 2, y, z), (width / 2, y, z + height), (-width / 2, y, z + height)], [(0, 1, 2, 3)], material)
    layer = obj.data.uv_layers.new(name="UVMap")
    for loop, uv in zip(layer.data, ((0, 0), (1, 0), (1, 1), (0, 1))):
        loop.uv = uv
    obj.visible_shadow = False
    return obj


def only_lights(lamp, objects):
    """Réserve une lumière à quelques objets."""
    group = bpy.data.collections.new(f"éclairés par {lamp.name}")
    for o in objects:
        group.objects.link(o)
    lamp.light_linking.receiver_collection = group


def aurora_ribbon(points, height, material, tilt=0.25):
    """Ruban vertical qui suit une courbe lissée ; UV.x le long, UV.y vers le haut."""
    pts = [Vector(p) for p in points]
    curve = []
    for k in range(len(pts) - 1):
        p0, p1, p2, p3 = pts[max(k - 1, 0)], pts[k], pts[k + 1], pts[min(k + 2, len(pts) - 1)]
        for s in range(40):
            t = s / 40
            curve.append(0.5 * ((2 * p1) + (p2 - p0) * t + (2 * p0 - 5 * p1 + 4 * p2 - p3) * t * t + (3 * p1 - p0 - 3 * p2 + p3) * t ** 3))
    n, levels = len(curve), 12
    verts = [tuple(p + Vector((0, tilt * height * v / levels, height * v / levels))) for v in range(levels + 1) for p in curve]
    faces = [(v * n + i, v * n + i + 1, (v + 1) * n + i + 1, (v + 1) * n + i) for v in range(levels) for i in range(n - 1)]
    obj = mesh_object("aurore", verts, faces, material)
    layer = obj.data.uv_layers.new(name="UVMap")
    for loop in obj.data.loops:
        layer.data[loop.index].uv = ((loop.vertex_index % n) / (n - 1), (loop.vertex_index // n) / levels)
    return obj


def snowfall(count, low, high, seed=11, size=(0.012, 0.035)):
    """Flocons épars entre deux coins d'une boîte."""
    rng, material = random.Random(seed), matieres.glow("flocon", (0.7, 0.8, 1.0), 0.55)
    bpy.ops.mesh.primitive_ico_sphere_add(subdivisions=1, radius=1)
    first = bpy.context.object
    first.data.materials.append(material)
    first.hide_render = True
    for _ in range(count):
        flake = link(bpy.data.objects.new("flocon", first.data))
        flake.location = [rng.uniform(a, b) for a, b in zip(low, high)]
        flake.scale = (rng.uniform(*size),) * 3
