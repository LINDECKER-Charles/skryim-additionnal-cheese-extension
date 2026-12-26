"""Piles de fromages : orientation de chacun, alignement le long des gradins, écartement avant la simulation.

Un élément s'écrit <id>[_cut|_piece][@lacet] ; « / » devant le pose debout, adossé à ce qui est derrière ; « + » le marque comme
exemplaire supplémentaire. Sans lacet, la tranche (ou la grande face) regarde la caméra.
"""
import math
import pathlib
import re
import sys

import bpy
from mathutils import Matrix, Vector
from mathutils.geometry import convex_hull_2d

sys.path.insert(0, str(pathlib.Path(__file__).resolve().parent))
import commun  # noqa: E402

U = commun.UNIT
ITEM = re.compile(r"(?P<extra>\+?)(?P<lean>/?)(?P<model>\w+?)(?:@(?P<yaw>-?\d+))?$")
LEAN = math.radians(72)
GAP = 0.03                   # jeu laissé entre deux fromages avant la simulation


def opening(model):
    """Direction, dans le repère du modèle, de ce qui mérite d'être vu."""
    cid, _, variant = model.rpartition("_")
    if variant not in ("cut", "piece"):
        return -90
    cut = commun.read_json(commun.CATALOG / "specs" / f"{cid}.json")["cut"]
    facing = 0 if cut["type"] == "slice" else cut.get("facing", -62)
    return facing + (180 if variant == "piece" and cut["type"] == "wedge" else 0)


class Item:
    """Un fromage orienté : sa rotation, son emprise au sol et sa hauteur, centrés sur l'origine."""

    def __init__(self, text, toward, rng):
        parts = ITEM.match(text)
        self.text, self.model, self.extra = text, parts["model"], bool(parts["extra"])
        swing = rng.choice((-1, 1)) * rng.uniform(14, 36) if self.model.endswith("_cut") else rng.uniform(-12, 12)
        yaw = float(parts["yaw"]) if parts["yaw"] else swing
        if parts["lean"]:
            self.turn = Matrix.Rotation(math.radians(toward + 90 + yaw), 4, "Z") @ Matrix.Rotation(LEAN, 4, "X")
        else:
            self.turn = Matrix.Rotation(math.radians(toward - opening(self.model) + yaw), 4, "Z")
        points = [self.turn @ v.co for v in bpy.data.objects[self.model].data.vertices]
        low, high = (Vector(f(p[i] for p in points) for i in range(3)) for f in (min, max))
        self.offset = Vector((-(low.x + high.x) / 2, -(low.y + high.y) / 2, -low.z))
        self.height = high.z - low.z
        flat = [(p + self.offset).to_2d() for p in points]
        self.outline = [flat[i] for i in convex_hull_2d(flat)]

    def reach(self, direction):
        """Étendue de part et d'autre du centre le long d'une direction horizontale."""
        return max(p.dot(direction) for p in self.outline)


class Stack:
    """Fromages posés les uns sur les autres ; se déplace d'un bloc tant que la physique n'a pas pris la main."""

    def __init__(self, texts, angle, inner, platform, rng, center=None):
        outward, z = Vector((math.sin(angle), -math.cos(angle))), platform.z * U
        self.items = [Item(t, -90 + math.degrees(angle) * 0.6, rng) for t in texts]
        depth, side = max(i.reach(-outward) for i in self.items), Vector((-outward.y, outward.x))
        self.inner, self.width = inner, 2 * max(i.reach(side) for i in self.items)
        self.axis = Vector((0, platform.y * U))
        self.center = center or self.axis + outward * (inner + depth + GAP if inner else 0)
        self.ledge, self.levels = (platform.radius - 1) * U, []
        for item in self.items:
            self.levels.append((z, z + item.height))
            z += item.height + GAP
        self.jitter = [Vector((rng.uniform(-0.1, 0.1), rng.uniform(-0.1, 0.1))) if len(texts) > 1 else Vector((0, 0)) for _ in texts]

    def outlines(self):
        for item, shift, (low, high) in zip(self.items, self.jitter, self.levels):
            yield [p + shift + self.center for p in item.outline], low, high


class Obstacle:
    """Une pièce du personnage ou de son trône, en tranches horizontales : les piles s'en écartent, elle ne bouge pas."""

    def __init__(self, points, slice_height=1.0):
        self.slices, low = [], min(p.z for p in points)
        while any(p.z >= low for p in points):
            flat = [p.to_2d() for p in points if low <= p.z < low + slice_height]
            if len(flat) > 3:
                self.slices.append(([flat[i] for i in convex_hull_2d(flat)], low, low + slice_height))
            low += slice_height



def separation(a, b):
    """Plus petit déplacement qui sépare deux contours convexes, ou None s'ils sont déjà disjoints."""
    best = None
    for outline in (a, b):
        for p, q in zip(outline, outline[1:] + outline[:1]):
            edge = q - p
            if edge.length < 1e-5:
                continue
            axis = Vector((edge.y, -edge.x)).normalized()
            overlap = min(max(v.dot(axis) for v in a) - min(v.dot(axis) for v in b), max(v.dot(axis) for v in b) - min(v.dot(axis) for v in a)) + GAP
            if overlap <= 0:
                return None
            if best is None or overlap < best.length:
                sign = 1 if sum(v.dot(axis) for v in b) / len(b) >= sum(v.dot(axis) for v in a) / len(a) else -1
                best = axis * overlap * sign
    return best


def spread_out(stacks, platforms, obstacles):
    """Écarte les piles qui se chevauchent, et les garde hors des gradins et des obstacles ; s'arrête quand plus rien ne se dénoue."""
    least, since = math.inf, 0
    for turn in range(400):
        clashes, strain = [], 0.0
        for i, a in enumerate(stacks):
            for b in stacks[i + 1:]:
                if (a.center - b.center).length > (a.width + b.width):
                    continue
                push = max((s for p, l1, h1 in a.outlines() for q, l2, h2 in b.outlines() if l1 < h2 and l2 < h1 for s in [separation(p, q)] if s),
                           key=lambda v: v.length, default=None)
                if push:
                    clashes.append(f"{a.items[0].model}/{b.items[0].model}")
                    strain += push.length
                    share = 0.5 if a.inner == b.inner else (0.8 if a.inner > b.inner else 0.2)      # la rangée extérieure cède
                    a.center -= push * share
                    b.center += push * (1 - share)
        for s in stacks:
            for push in (separation(p, q) for obstacle in obstacles for p, l1, h1 in obstacle.slices for q, l2, h2 in list(s.outlines()) if l1 < h2 and l2 < h1):
                if push:
                    clashes.append(f"personnage/{s.items[0].model}")
                    s.center += push
                    break
            away = s.center - s.axis
            if away.length > s.ledge:            # le centre de gravité reste au-dessus de son gradin ; le mur, corrigé ensuite, l'emporte
                s.center = s.axis + away * (s.ledge / away.length)
            for z, radius, y in platforms[1:]:
                axis, wall = Vector((0, y * U)), radius * U + GAP
                nearest = min((closest([p - axis for p in outline]).length for outline, low, _ in s.outlines() if z * U > low + 0.01), default=99)
                if nearest < wall:
                    s.center += (s.center - axis).normalized() * (wall - nearest)
        if strain < least * 0.98:
            least, since = strain, turn
        if not clashes or turn - since > 60:
            break
    print(f"SPREAD {turn + 1} tours, {len(clashes)} chevauchements : {', '.join(clashes)}", flush=True)


def closest(outline):
    """Point d'un contour le plus proche de l'axe du tas."""
    best = None
    for p, q in zip(outline, outline[1:] + outline[:1]):
        edge = q - p
        t = min(1, max(0, -p.dot(edge) / max(edge.length_squared, 1e-9)))
        point = p + edge * t
        if best is None or point.length < best.length:
            best = point
    return best


def ring(tier, platform, rng):
    """Aligne des piles le long d'un arc, dos au gradin suivant, serrées selon leur largeur."""
    inner, (start, end), texts = tier["inner"] * U, map(math.radians, tier["arc"]), [s.split() for s in tier["stacks"]]
    widths = [max(max(bpy.data.objects[ITEM.match(t)["model"]].dimensions[:2]) for t in stack) for stack in texts]
    total, travelled, stacks = sum(widths) - (widths[0] + widths[-1]) / 2, 0.0, []
    for i, stack in enumerate(texts):
        angle = start + (end - start) * travelled / total if len(texts) > 1 else (start + end) / 2
        stacks.append(Stack(stack, angle, inner, platform, rng))
        travelled += (widths[i] + widths[min(i + 1, len(texts) - 1)]) / 2
    print(f"TIER z={tier['z']} jeu {((end - start) * (inner + sum(widths) / len(widths) / 2) - total) / U:.0f}", flush=True)
    return stacks
