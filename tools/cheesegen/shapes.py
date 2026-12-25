"""Géométrie procédurale des fromages : chaque fonction rend une ou plusieurs Part fermées, en centimètres, posées sur z = 0."""
import math
import random
from dataclasses import dataclass, field

from mathutils import Euler, Vector, noise
from mathutils.bvhtree import BVHTree

TAU = math.tau


@dataclass
class Part:
    verts: list
    faces: list
    mat: str = "rind"
    body: bool = True          # faux : accessoire (corde, boîte, feuille), exclu du rebond « distance à la croûte »
    cut: bool | str = True     # faux : le couteau passe à travers sans l'entamer (plat, feuille posée dessous) ; "whole" : absent de l'entamé et de la part
    sharp: float = 50.0        # angle au-delà duquel une arête reste vive


# --- courbes -----------------------------------------------------------------------------------------------------------

def catmull(points, count, closed=False):
    """Courbe de Catmull-Rom rééchantillonnée à pas constant."""
    pts = [Vector(p) for p in points]
    n = len(pts)
    at = (lambda i: pts[i % n]) if closed else (lambda i: pts[min(max(i, 0), n - 1)])
    dense = []
    for i in range(n if closed else n - 1):
        a, b, c, d = at(i - 1), at(i), at(i + 1), at(i + 2)
        for k in range(16):
            t = k / 16
            dense.append(0.5 * ((2 * b) + (c - a) * t + (2 * a - 5 * b + 4 * c - d) * t * t + (3 * b - a - 3 * c + d) * t ** 3))
    dense.append(at(0) if closed else pts[-1])
    lengths = [0.0]
    for p, q in zip(dense, dense[1:]):
        lengths.append(lengths[-1] + (q - p).length)
    out, j = [], 0
    for k in range(count):
        target = lengths[-1] * k / (count if closed else count - 1)
        while j < len(lengths) - 2 and lengths[j + 1] < target:
            j += 1
        span = lengths[j + 1] - lengths[j] or 1
        out.append(dense[j].lerp(dense[j + 1], (target - lengths[j]) / span))
    return out


def arc(cx, cz, radius, start, stop, steps):
    return [(cx + radius * math.cos(math.radians(start + (stop - start) * k / steps)),
             cz + radius * math.sin(math.radians(start + (stop - start) * k / steps))) for k in range(steps + 1)]


# --- solides de révolution ----------------------------------------------------------------------------------------------

def wheel_profile(d, h, edge=0.5, bulge=0.0, taper=1.0, dish=0.0, dish_width=0.75, dome=0.0, hole=0.0, side=4, **_):
    """Profil (r, z) d'une meule : arête arrondie, talon bombé ou creusé (bulge), dessus en cuvette (dish) ou en dôme."""
    low, high = d / 2, d / 2 * taper
    edge = min(edge, h * 0.49, high * 0.6)
    inner = hole / 2

    def top(r):
        t = min(r / max(high - edge, 1e-6), 1)
        return h + dome * (1 - t * t) - dish * max(0.0, 1 - (t / dish_width) ** 4 if t < dish_width else 0.0)

    points = [(inner, 0), (inner + (low - edge - inner) * 0.6, 0)] + arc(low - edge, edge, edge, -90, 0, 3)
    for k in range(1, side):
        s = k / side
        points.append((low + (high - low) * s + bulge * low * (1 - (2 * s - 1) ** 2), edge + (h - 2 * edge) * s))
    points += arc(high - edge, h - edge, edge, 0, 90, 3)
    for f in ((0.85, 0.7, 0.5, 0.25) if dish or dome else (0.55,)):
        r = inner + (high - edge - inner) * f
        points.append((r, top(r)))
    return points + [(inner, top(inner))]


def revolve(profile, seg, folds=None):
    """Révolution autour de z. folds = {count, depth, top} creuse des plis de linge, plus marqués vers le haut."""
    verts, rings = [], []
    height = max(z for _, z in profile) or 1
    hollow = profile[0][0] > 1e-6 and profile[-1][0] > 1e-6
    for r, z in profile:
        if r <= 1e-6:
            rings.append([len(verts)])
            verts.append((0, 0, z))
            continue
        ring = []
        for k in range(seg):
            a, factor = TAU * k / seg, 1.0
            if folds:
                fade = max(0.0, z / height - folds.get("from", 0.0)) / max(1e-6, 1 - folds.get("from", 0.0))
                wave = abs(math.sin(a * folds["count"] / 2 + 0.6 * math.sin(a * 3) + folds.get("twist", 0) * z / height))
                factor -= folds["depth"] * fade ** folds.get("power", 1.0) * (1 - wave)
            ring.append(len(verts))
            verts.append((r * factor * math.cos(a), r * factor * math.sin(a), z))
        rings.append(ring)
    faces = []
    pairs = list(zip(rings, rings[1:])) + ([(rings[-1], rings[0])] if hollow else [])
    for low, high in pairs:
        for k in range(seg):
            n = (k + 1) % seg
            if len(low) == 1 and len(high) == 1:
                continue
            if len(low) == 1:
                faces.append((low[0], high[n], high[k]))
            elif len(high) == 1:
                faces.append((low[k], low[n], high[0]))
            else:
                faces.append((low[k], low[n], high[n], high[k]))
    return verts, faces


def lathe(s):
    if "profile" in s:
        curve = catmull([(r, 0, z) for r, z in s["profile"]], s.get("rows", 16))
        profile = [(max(p.x, 0), p.z) for p in curve]
        for end in (0, -1):
            if s["profile"][end][0] == 0:
                profile[end] = (0, profile[end][1])
    else:
        profile = wheel_profile(**{k: v for k, v in s.items() if k != "type"})
    folds = s.get("folds")
    seg = s.get("segments", max(28, folds["count"] * 4 if folds else 0))
    verts, faces = revolve(profile, min(seg, 64), folds)
    if s.get("squash"):
        verts = [(x, y * s["squash"], z) for x, y, z in verts]
    return [Part(verts, faces)]


def log(s):
    """Bûche couchée selon x. flat aplatit la face posée, taper amincit un bout, sag creuse des étranglements de corde."""
    length, radius, edge = s["l"], s["d"] / 2, min(s.get("edge", 0.6), s["d"] * 0.45)
    rows, taper = s.get("rows", 8), s.get("taper", 1.0)
    profile = [(0, 0), ((radius - edge) * 0.6, 0)] + arc(radius - edge, edge, edge, -90, 0, 3)
    pinch = s.get("pinch", [])
    stations = sorted({k / rows for k in range(1, rows)} | {min(max(p + o, 0.02), 0.98) for p in pinch for o in (-0.035, 0, 0.035)})
    for t in stations:
        near = min((abs(t - p) for p in pinch), default=1)
        profile.append((radius * (1 - s.get("pinch_depth", 0.08) * (near < 0.01)), edge + (length - 2 * edge) * t))
    profile += arc(radius - edge, length - edge, edge, 0, 90, 3) + [((radius - edge) * 0.6, length), (0, length)]
    verts, faces = revolve([(r * (1 + (taper - 1) * z / length), z) for r, z in profile], s.get("segments", 20))
    floor = -radius * (1 - s.get("flat", 0.12))
    out = [(z - length / 2, x, max(y * s.get("squash", 1.0), floor) - floor) for x, y, z in verts]
    return [Part(out, faces)]


# --- solides à contour --------------------------------------------------------------------------------------------------

def rounded_rect(l, w, corner, per_corner=4, per_side=3):
    corner = min(corner, l / 2 - 1e-3, w / 2 - 1e-3)
    points = []
    for cx, cy, start in ((l / 2 - corner, w / 2 - corner, 0), (corner - l / 2, w / 2 - corner, 90),
                          (corner - l / 2, corner - w / 2, 180), (l / 2 - corner, corner - w / 2, 270)):
        points += arc(cx, cy, corner, start, start + 90, per_corner)
    dense = []
    for p, q in zip(points, points[1:] + points[:1]):
        dense.append(p)
        if math.dist(p, q) > max(l, w) * 0.3:
            dense += [(p[0] + (q[0] - p[0]) * k / per_side, p[1] + (q[1] - p[1]) * k / per_side) for k in range(1, per_side)]
    return dense


OUTLINES = {
    "heart": [(0, -1), (0.45, -0.62), (0.86, -0.12), (1, 0.34), (0.86, 0.72), (0.52, 0.86), (0.2, 0.76), (0, 0.52),
              (-0.2, 0.76), (-0.52, 0.86), (-0.86, 0.72), (-1, 0.34), (-0.86, -0.12), (-0.45, -0.62)],
    "sheep": [(-1, 0.42), (-0.82, 0.72), (-0.56, 0.7), (-0.4, 0.5), (0, 0.62), (0.45, 0.6), (0.82, 0.48), (1, 0.16), (0.9, -0.12), (0.8, -0.3),
              (0.78, -0.86), (0.54, -0.86), (0.48, -0.36), (0, -0.4), (-0.3, -0.36), (-0.36, -0.86), (-0.6, -0.86), (-0.62, -0.2), (-0.72, 0.18)],
    "stag": [(-0.95, 0.38), (-0.72, 0.56), (-0.78, 0.98), (-0.6, 0.72), (-0.42, 1), (-0.42, 0.62), (-0.3, 0.42), (0.1, 0.32), (0.62, 0.34), (0.92, 0.22),
             (0.8, -0.1), (0.86, -0.92), (0.66, -0.92), (0.56, -0.24), (0, -0.2), (-0.16, -0.92), (-0.36, -0.92), (-0.42, -0.1), (-0.58, 0.24)],
    "teardrop": [(0, 1), (0.2, 0.66), (0.56, 0.24), (0.84, -0.2), (0.8, -0.62), (0.46, -0.92), (0, -1), (-0.46, -0.92), (-0.8, -0.62), (-0.84, -0.2),
                 (-0.56, 0.24), (-0.2, 0.66)],
    "triangle": [(0, 1), (0.5, 0.2), (0.96, -0.62), (0.86, -0.82), (0, -0.86), (-0.86, -0.82), (-0.96, -0.62), (-0.5, 0.2)],
    "leaf": [(-1, 0), (-0.72, 0.3), (-0.3, 0.46), (0.2, 0.42), (0.66, 0.22), (1, 0), (0.66, -0.22), (0.2, -0.42), (-0.3, -0.46), (-0.72, -0.3)],
}


def outline_of(s):
    if s["type"] == "box":
        return rounded_rect(s["l"], s["w"], s.get("corner", 0.4))
    raw = OUTLINES[s["outline"]] if isinstance(s["outline"], str) else s["outline"]
    points = [(p.x, p.y) for p in catmull([(x, y, 0) for x, y in raw], s.get("points", 44), closed=True)]
    if sum(a[0] * b[1] - b[0] * a[1] for a, b in zip(points, points[1:] + points[:1])) < 0:
        points.reverse()
    xs, ys = [p[0] for p in points], [p[1] for p in points]
    fx, fy = s["l"] / (max(xs) - min(xs)), s["w"] / (max(ys) - min(ys))
    return [((x - (max(xs) + min(xs)) / 2) * fx, (y - (max(ys) + min(ys)) / 2) * fy) for x, y in points]


def loft(s):
    """Contour extrudé en hauteur : pavés, pyramides, cœurs, poissons... pillow bombe le dessus (contours convexes seulement)."""
    outline, h, edge = outline_of(s), s["h"], min(s.get("edge", 0.4), s["h"] * 0.49)
    taper, bulge, pillow = s.get("taper", 1.0), s.get("bulge", 0.0), s.get("pillow", 0.0)
    n = len(outline)
    normals = []
    for i in range(n):
        (ax, ay), (bx, by) = outline[i - 1], outline[(i + 1) % n]
        size = math.hypot(bx - ax, by - ay) or 1
        normals.append(((by - ay) / size, (ax - bx) / size))
    # Dans un passage étroit (cou, patte, encoche), l'arrondi s'arrête avant le bord d'en face.
    run = [0.0]
    for i in range(n):
        run.append(run[-1] + math.dist(outline[i], outline[(i + 1) % n]))

    def narrow(i):      # deux points proches à vol d'oiseau mais éloignés le long du contour se font face
        for j in range(n):
            straight, along = math.dist(outline[i], outline[j]), abs(run[i] - run[j])
            if j != i and min(along, run[n] - along) > 1.8 * straight:
                yield 0.42 * straight

    room = [min(narrow(i), default=1e9) for i in range(n)]
    room = [min(room[i - 1], room[i], room[(i + 1) % n]) for i in range(n)]
    rows = [(edge * (1 - math.sin(math.radians(a))), edge * (1 - math.cos(math.radians(a)))) for a in (0, 30, 60, 90)]
    middle = [(-bulge * min(s["l"], s["w"]) / 2 * (1 - (2 * k / 4 - 1) ** 2), edge + (h - 2 * edge) * k / 4) for k in range(1, 4)]
    rows += middle + [(inset, h - z) for inset, z in reversed(rows)]
    verts, rings = [], []

    def ring(inset, z, shrink=1.0):
        scale = (1 + (taper - 1) * min(z / h, 1)) * shrink
        rings.append(list(range(len(verts), len(verts) + n)))
        verts.extend(((x - nx * min(inset, r)) * scale, (y - ny * min(inset, r)) * scale, z) for (x, y), (nx, ny), r in zip(outline, normals, room))

    for inset, z in rows:
        ring(inset, z)
    if pillow:
        for f in (0.8, 0.5, 0.22):
            ring(edge * f, h + pillow * (1 - f * f), f)
    faces = [(a[k], a[(k + 1) % n], b[(k + 1) % n], b[k]) for a, b in zip(rings, rings[1:]) for k in range(n)]
    return [Part(verts, faces + [tuple(reversed(rings[0])), tuple(rings[-1])])]


# --- brins, tresses, rubans ---------------------------------------------------------------------------------------------

def tube(path, section, closed=False, up=Vector((0, 0, 1)), radii=None, outs=None):
    """Balaye une section [(largeur, épaisseur)] le long d'un chemin ; la largeur suit up, ou l'épaisseur suit outs point par point."""
    path = [Vector(p) for p in path]
    n, m, verts = len(path), len(section), []
    for i, p in enumerate(path):
        before = path[i - 1] if i or closed else p
        after = path[(i + 1) % n] if i < n - 1 or closed else p
        tangent = (after - before).normalized()
        out = outs[i] - tangent * outs[i].dot(tangent) if outs else tangent.cross(up)
        out = out.normalized() if out.length > 1e-4 else tangent.orthogonal().normalized()
        width = out.cross(tangent).normalized()
        k = radii[i] if radii else 1.0
        verts += [tuple(p + width * a * k + out * b * k) for a, b in section]
    faces = [(i * m + k, i * m + (k + 1) % m, ((i + 1) % n) * m + (k + 1) % m, ((i + 1) % n) * m + k)
             for i in range(n if closed else n - 1) for k in range(m)]
    if not closed:
        faces += [tuple(reversed(range(m))), tuple(range((n - 1) * m, n * m))]
    return verts, faces


def round_section(r, n=6, flat=1.0):
    return [(r * math.cos(TAU * k / n), r * flat * math.sin(TAU * k / n)) for k in range(n)]


def ribbon_section(width, thick):
    w, t = width / 2, thick / 2
    return [(w, -t * 0.5), (w, t * 0.5), (w * 0.8, t), (-w * 0.8, t), (-w, t * 0.5), (-w, -t * 0.5), (-w * 0.8, -t), (w * 0.8, -t)]


def braid(s):
    """style braid : natte à trois brins ; style rope : torons torsadés."""
    length, d, count = s["l"], s["d"], s.get("strands", 3)
    turns, rope, steps = s.get("turns", 3), s.get("style") == "rope", s.get("steps", 30)
    radius = s.get("strand", d * (0.24 if not rope else 0.27))
    spread, parts = d / 2 - radius, []
    for k in range(count):
        path, radii, phase = [], [], TAU * k / count
        for i in range(steps + 1):
            t = i / steps
            fade = min(1, min(t, 1 - t) * 7 + s.get("pinch", 0.3))
            a = TAU * turns * t + phase
            y, z = (math.cos(a), math.sin(a)) if rope else (math.sin(a), 0.5 * math.sin(2 * a))
            path.append((length * (t - 0.5), y * spread * fade * (1 if rope else 1.25), z * spread * fade))
            radii.append(0.65 + 0.35 * fade)
        verts, faces = tube(path, round_section(radius, s.get("sides", 6)), radii=radii)
        parts.append(Part(verts, faces))
    return grounded(parts)


def strand(s):
    """Brin à trajet libre lissé : path [[x, y, z], ...], d (diamètre), tip (finesse des bouts), closed."""
    count = s.get("steps", max(8, len(s["path"]) * 4))
    path = catmull(s["path"], count, s.get("closed", False))
    n, tip = len(path), s.get("tip", 1.0)
    radii = [tip + (1 - tip) * min(1, 5 * min(i, n - 1 - i) / n) for i in range(n)]
    return [Part(*tube(path, round_section(s["d"] / 2, s.get("sides", 6), s.get("flat", 1.0)), s.get("closed", False), radii=radii))]


def spiral(s):
    """Ruban enroulé : double=vrai pour la double volute en S du parenica."""
    thick, height, turns, gap = s["thick"], s["h"], s.get("turns", 3), s.get("gap", 1.08)
    pitch, steps = thick * gap, s.get("steps", 22)
    r0 = pitch * 0.6
    reach = r0 + pitch * turns
    arm = []
    for i in range(int(turns * steps) + 1):
        a = TAU * i / steps
        arm.append((math.cos(a - TAU * turns) * (r0 + pitch * a / TAU), math.sin(a - TAU * turns) * (r0 + pitch * a / TAU), height / 2))
    if s.get("double", True):
        left = [(x - reach, y, z) for x, y, z in arm]
        path = left + [(-x, -y, z) for x, y, z in reversed(left[:-1])]
    else:
        path = arm
    verts, faces = tube(path, ribbon_section(height, thick * 0.96))
    return grounded([Part(verts, faces)])


def yarn(s):
    """Pelote de cordon aplati : un noyau et des tours plaqués dessus, chacun passant sur les précédents ; le dernier bout reste libre."""
    a, c, rng = s["d"] / 2, s["h"] / 2, random.Random(s.get("seed", 3))
    width, thick, loops, steps = s.get("ribbon", 1.8), s.get("thick", 0.5), s.get("loops", 7), 24
    core = [(math.sin(math.pi * k / 8) * (a - thick), c - math.cos(math.pi * k / 8) * (c - thick)) for k in range(9)]
    core[0], core[-1] = (0, core[0][1]), (0, core[-1][1])
    parts, section = [Part(*revolve(core, 16))], [(width / 2 * x, thick / 2 * y) for x, y in round_section(1, 8)]
    for i in range(loops):
        turn, lean = i * 2.4 + rng.uniform(-0.25, 0.25), math.acos(1 - (i + 0.5) / loops)      # axes répartis en spirale d'or
        axis = Vector((math.sin(lean) * math.cos(turn), math.sin(lean) * math.sin(turn), math.cos(lean)))
        u = axis.orthogonal().normalized()
        v, sway, phase = axis.cross(u), s.get("sway", 0.16), rng.uniform(0, TAU)
        inset, last = thick * (1.15 - 0.65 * i / max(1, loops - 1)), i == loops - 1
        path, outs = [], []
        for k in range(steps):
            t = TAU * k / steps * (0.9 if last else 1) + phase
            n = (u * math.cos(t) + v * math.sin(t) + axis * sway * math.sin(2 * t + phase)).normalized()
            path.append((n.x * (a - inset), n.y * (a - inset), c + n.z * (c - inset)))
            outs.append(Vector((n.x / a, n.y / a, n.z / c)).normalized())
        ends = [min(1.0, 0.45 + 0.3 * min(k, steps - 1 - k)) for k in range(steps)] if last else None
        parts.append(Part(*tube(path, section, closed=not last, radii=ends, outs=outs)))
    return grounded(parts)


def fan(s):
    """Feuille plissée en éventail (rushan), posée à plat : h est la hauteur des plis au bord, l le rayon."""
    pleats, opening, r0, r1 = s.get("pleats", 11), math.radians(s.get("angle", 110)), s["l"] * 0.12, s["l"]
    thick, depth, columns = s.get("thick", 0.25), s["h"], pleats * 4
    verts, rows = [], 5
    for side in (1, -1):
        for i in range(columns + 1):
            a = -opening / 2 + opening * i / columns
            fold = 0.5 + 0.5 * math.sin(TAU * i / 4 + 0.6 * math.sin(i * 0.9))
            for j in range(rows + 1):
                t = j / rows
                r = r0 + (r1 - r0) * t + (0.03 * s["l"] * math.sin(i * 1.7) if j == rows else 0)
                verts.append((r * math.sin(a), r * math.cos(a) - s["l"] * 0.5, depth * fold * (0.45 + 0.55 * t) + side * thick / 2))
    w, base = rows + 1, (columns + 1) * (rows + 1)
    faces = []
    for i in range(columns):
        for j in range(rows):
            q = (i * w + j, i * w + j + 1, (i + 1) * w + j + 1, (i + 1) * w + j)
            faces += [q, tuple(base + v for v in reversed(q))]
    border = [i * w for i in range(columns + 1)] + [columns * w + j for j in range(1, w)] + [i * w + rows for i in range(columns - 1, -1, -1)] + [j for j in range(rows - 1, 0, -1)]
    faces += [(a, b, base + b, base + a) for a, b in zip(border, border[1:] + border[:1])]
    return grounded([Part(verts, faces, sharp=60)])


def frill(s):
    """Corolle raclée de Tête de Moine : un disque froncé, de plus en plus ondulé vers le bord."""
    radius, waves, amp, thick, seg = s["d"] / 2, s.get("waves", 9), s.get("amp", 1.2), s.get("thick", 0.22), 54
    rings, verts = (0.12, 0.4, 0.7, 1.0), []
    for side in (1, -1):
        for f in rings:
            for k in range(seg):
                a = TAU * k / seg
                ripple = math.sin(waves * a + 2.2 * f) + 0.4 * math.sin((waves * 2 + 1) * a)
                r = radius * f * (1 + 0.1 * f * math.sin((waves - 2) * a))
                verts.append((r * math.cos(a), r * math.sin(a), s["h"] * f ** 0.8 + amp * f ** 1.6 * ripple + side * thick / 2))
    size, faces = len(rings) * seg, []
    for j in range(len(rings) - 1):
        for k in range(seg):
            n = (k + 1) % seg
            q = (j * seg + k, (j + 1) * seg + k, (j + 1) * seg + n, j * seg + n)
            faces += [q, tuple(size + v for v in reversed(q))]
    for j, order in ((0, -1), (len(rings) - 1, 1)):
        for k in range(seg):
            q = (j * seg + k, size + j * seg + k, size + j * seg + (k + 1) % seg, j * seg + (k + 1) % seg)
            faces.append(q[::order])
    return [Part(verts, faces, sharp=80)]


# --- assemblage ---------------------------------------------------------------------------------------------------------

def grounded(parts):
    floor = min(v[2] for p in parts for v in p.verts)
    for p in parts:
        p.verts = [(x, y, z - floor) for x, y, z in p.verts]
    return parts


def placed(parts, at=(0, 0, 0), rot=(0, 0, 0), scale=1.0):
    turn, shift = Euler([math.radians(a) for a in rot]).to_matrix(), Vector(at)
    for p in parts:
        p.verts = [tuple(turn @ (Vector(v) * scale) + shift) for v in p.verts]
    return parts


def group(s):
    """Compose des formes : {shape, at, rot, scale, mat, body, cut, repeat: {count, at, rot, jitter, spin}} ; angles en degrés."""
    out, rng = [], random.Random(s.get("seed", 1))
    for item in s["parts"]:
        repeat = item.get("repeat", {"count": 1})
        for i in range(repeat["count"]):
            shift, turn, jitter = repeat.get("at", (0, 0, 0)), repeat.get("rot", (0, 0, 0)), repeat.get("jitter", 0)
            parts = placed(build_shape(item["shape"]), (0, 0, 0), item.get("rot", (0, 0, 0)), item.get("scale", 1.0))
            at = [a + i * b + rng.uniform(-jitter, jitter) * (k < 2) for k, (a, b) in enumerate(zip(item.get("at", (0, 0, 0)), shift))]
            spin = [i * t for t in turn]
            spin[2] += rng.uniform(-1, 1) * repeat.get("spin", 0)
            for p in placed(parts, at, spin):
                p.mat, p.body, p.cut = item.get("mat", p.mat), item.get("body", p.body), item.get("cut", p.cut)
                out.append(p)
    return out


SHAPES = dict(lathe=lathe, box=loft, prism=loft, log=log, braid=braid, strand=strand, spiral=spiral, yarn=yarn, fan=fan, frill=frill, group=group)


PARAMS = {
    "lathe": "profile rows d h edge bulge taper dish dish_width dome hole side segments folds squash",
    "log": "l d edge rows taper pinch pinch_depth segments flat squash",
    "box": "l w h corner edge taper bulge pillow",
    "prism": "outline l w h edge taper bulge pillow points",
    "braid": "l d strands turns style strand steps pinch sides",
    "strand": "path d tip steps sides flat closed",
    "spiral": "thick h turns gap steps double",
    "yarn": "d h ribbon thick loops seed sway",
    "fan": "l h pleats angle thick",
    "frill": "d h waves amp thick",
    "group": "parts seed",
}


def build_shape(s):
    kind = s.get("type")
    if kind not in SHAPES:
        raise ValueError(f"forme inconnue : {kind} (connues : {', '.join(SHAPES)})")
    unknown = set(s) - {"type", "irregular"} - set(PARAMS[kind].split())
    if unknown:
        raise ValueError(f"paramètres inconnus pour {kind} : {sorted(unknown)} (connus : {PARAMS[kind]})")
    return SHAPES[kind](s)


# --- accessoires ajustés à la surface du fromage --------------------------------------------------------------------------

class Surface:
    """Sonde radiale : distance axe → surface, à une hauteur et un angle donnés."""

    def __init__(self, parts):
        verts, faces = merged([p for p in parts if p.body])
        self.tree = BVHTree.FromPolygons(verts, faces)
        self.top = max(v[2] for v in verts)
        self.reach = 3 * max(math.hypot(v[0], v[1]) for v in verts) + 1

    def radius(self, angle, z):
        ray = Vector((-math.cos(angle), -math.sin(angle), 0))
        hit = self.tree.ray_cast(Vector((0, 0, z)) - ray * self.reach, ray)
        return math.hypot(hit[0].x, hit[0].y) if hit[0] else 0.0

    def meridian(self, angle, elevation):
        middle = Vector((0, 0, self.top / 2))
        ray = Vector((math.cos(angle) * math.cos(elevation), math.sin(angle) * math.cos(elevation), math.sin(elevation)))
        hit = self.tree.ray_cast(middle + ray * self.reach, -ray)
        return (hit[0] or middle), ray


def merged(parts):
    verts, faces = [], []
    for p in parts:
        base = len(verts)
        verts += p.verts
        faces += [tuple(base + i for i in f) for f in p.faces]
    return verts, faces


def sleeve(surface, e):
    """Bande plaquée sur le flanc entre z0 et z1 (fractions de hauteur) : jonc, sangle, linge, écorce, boîte."""
    z0, z1, off = e["z"][0] * surface.top, e["z"][1] * surface.top, e.get("thick", 0.15)
    rows, seg = e.get("rows", 2), e.get("segments", 40)
    fixed = max(surface.radius(TAU * k / 32, z0 + (z1 - z0) * j / 4) for k in range(32) for j in range(5)) if e.get("rigid") else None
    verts = []
    levels = [(z0, -0.12)] + [(z0 + (z1 - z0) * j / rows, off) for j in range(rows + 1)] + [(z1, -0.12)]
    for z, lift in levels:
        for k in range(seg):
            a = TAU * k / seg
            r = (fixed or surface.radius(a, min(max(z, 0.02 * surface.top), 0.98 * surface.top))) + lift
            verts.append((r * math.cos(a), r * math.sin(a), z))
    n = len(levels)
    faces = [(j * seg + k, j * seg + (k + 1) % seg, ((j + 1) % n) * seg + (k + 1) % seg, ((j + 1) % n) * seg + k) for j in range(n) for k in range(seg)]
    return [Part(verts, faces, e.get("mat", "reed"), body=False, cut=e.get("cut", True))]


def bands(surface, e):
    half = e.get("width", 0.35) / surface.top / 2
    return [p for z in e["z"] for p in sleeve(surface, {**e, "z": (z - half, z + half), "rows": 1})]


def cord(surface, e):
    """Corde nouée au col ; loop ajoute l'anse de suspension, tail un brin qui pend."""
    r, z = e.get("radius", 0.25), e["z"] * surface.top
    ring = [(math.cos(TAU * k / 24) * (surface.radius(TAU * k / 24, z) + r * 0.5), math.sin(TAU * k / 24) * (surface.radius(TAU * k / 24, z) + r * 0.5), z) for k in range(24)]
    parts = [Part(*tube(ring, round_section(r), closed=True), e.get("mat", "cord"), body=False)]
    x, _, _ = ring[0]
    if e.get("loop"):
        size = e["loop"]
        path = catmull([(x, 0, z), (x * 0.9, 0, z + size * 0.55), (0, 0.2, z + size), (-x * 0.9, 0, z + size * 0.55), (-x, 0, z)], 18)
        parts.append(Part(*tube(path, round_section(r * 0.8), up=Vector((0, 1, 0))), e.get("mat", "cord"), body=False))
    if e.get("tail"):
        path = catmull([(0, -abs(x) - r * 0.6, z), (0.3, -surface.radius(-math.pi / 2, z - e["tail"] * 0.5) - r, z - e["tail"] * 0.5),
                        (0.1, -surface.radius(-math.pi / 2, z - e["tail"]) - r, z - e["tail"])], 10)
        parts.append(Part(*tube(path, round_section(r * 0.8), up=Vector((0, 1, 0))), e.get("mat", "cord"), body=False))
    return parts


def strings(surface, e):
    """Ficelles méridiennes qui passent par le dessus et le dessous."""
    r, parts = e.get("radius", 0.15), []
    for i in range(e["count"]):
        path = []
        for k in range(28):
            turn = TAU * k / 28
            hit, ray = surface.meridian(math.pi * i / e["count"] + (math.pi if math.cos(turn) < 0 else 0), math.asin(math.sin(turn) * 0.999))
            path.append(hit + ray * r * 0.5)
        across = Vector((-math.sin(math.pi * i / e["count"]), math.cos(math.pi * i / e["count"]), 0))
        parts.append(Part(*tube(path, round_section(r, 5), closed=True, up=across), e.get("mat", "cord"), body=False))
    return parts


def under(surface, e):
    """Support posé sous le fromage : feuille, plat, fond de boîte. Rehausse l'ensemble de son épaisseur."""
    kind, thick = e["type"], e.get("thick", 0.15)
    if kind == "leaf":
        part = loft({"type": "prism", "outline": e.get("outline", "leaf"), "l": e["l"], "w": e["w"], "h": thick, "edge": thick * 0.3, "points": 40})[0]
        part.verts = [(x, y, z + e.get("curl", 0.5) * (2 * math.hypot(x, y) / e["l"]) ** 3) for x, y, z in part.verts]
    else:
        d, h = e["d"], e["h"]
        profile = [(0, 0), (d * 0.36, 0), (d * 0.44, h * 0.25), (d / 2, h), (d / 2 - thick, h), (d * 0.42, h * 0.35), (d * 0.34, thick), (0, thick)]
        part = Part(*revolve(profile, 32))
    part.mat, part.body, part.cut = e.get("mat", kind), False, False
    return [part]


EXTRAS = dict(bands=bands, sleeve=sleeve, cord=cord, strings=strings, leaf=under, dish=under)


def shaken(parts, amount, size):
    """Irrégularité artisanale, commune à toutes les pièces pour que rien ne se décolle."""
    if not amount:
        return
    for p in parts:
        p.verts = [tuple(Vector(v) + (noise.noise_vector(Vector(v) * 2.6 / size + Vector((7.1, 3.3, 9.7))) * amount * size) * Vector((1, 1, min(1, v[2] * 4 / size))))
                   for v in p.verts]


def assemble(spec):
    parts = grounded(build_shape(spec["shape"]))
    size = max(max(v[i] for p in parts for v in p.verts) - min(v[i] for p in parts for v in p.verts) for i in range(3))
    surface, supports = Surface(parts), []
    for e in spec.get("extras", []):
        added = EXTRAS[e["type"]](surface, e)
        (supports if e["type"] in ("leaf", "dish") else parts).extend(added)
    shaken(parts, spec["shape"].get("irregular", 0.012), size)
    lift = max((e.get("raise", e.get("thick", 0.15)) for e in spec.get("extras", []) if e["type"] in ("leaf", "dish")), default=0)
    for p in parts:
        p.verts = [(x, y, z + lift) for x, y, z in p.verts]
    return grounded(parts + supports)
