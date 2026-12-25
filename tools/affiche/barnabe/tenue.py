"""Tenue de Barnabé : manteau vert mousse doublé de safran, manches retroussées, tablier de cuir, culotte brune, sabots."""
import numpy as np

from sculpture import ball, blend, carve, chain, common, egg, folded, grown, layer, limb, ring, ripples, unit, vec

from .mains import ELBOWS

SHOULDERS = {-1: vec(-22, 1, 46), 1: vec(22, 1, 46)}
KNEES = {s: vec(19.5 * s, -29, 4.0) for s in (-1, 1)}
ANKLES = {s: vec(21.5 * s, -32, -15.5) for s in (-1, 1)}
ARM_AXES = {-1: unit((0.32, -0.80, 0.50)), 1: unit((0.18, -0.22, 0.96))}      # avant-bras, à la sortie de la manche


def both(make):
    return [make(side) for side in (-1, 1)]


def trunk():
    return blend(9, egg((0, 0, 22), (28.5, 25.5, 24.5)), egg((0, 1.5, 44), (22, 15, 12)))


def coat():
    wrinkles, drape = ripples(3, 15, stretch=(1, 1, 2.2)), ripples(4, 8, stretch=(2.2, 1, 1))
    arms = [chain(4, [SHOULDERS[s], SHOULDERS[s] * 0.45 + ELBOWS[s] * 0.55 + vec(1.6 * s, 0, 0), ELBOWS[s]], [9.6, 9.0, 8.4]) for s in (-1, 1)]

    def relief(p):
        low = np.clip((30 - p[:, 2]) / 30, 0, 1)
        arm = np.clip((np.abs(p[:, 0]) - 20) / 8, 0, 1)
        return 0.2 * wrinkles(p) * (0.35 + low) + 0.45 * drape(p) * arm
    skirt = common(1.5, egg((0, 5, -1), (35, 27, 8.5)), lambda p: -2.6 - p[:, 2])
    body = blend(5, grown(trunk(), 1.3), blend(0, *arms))
    ends = [common(0.5, limb(ELBOWS[s], ELBOWS[s] + ARM_AXES[s] * 6, 9.8), lambda p, s=s: 0.4 - (p - ELBOWS[s]) @ ARM_AXES[s]) for s in (-1, 1)]
    return carve(0.6, folded(carve(0.8, blend(4, body, skirt), egg((0, -12, 57), (9.5, 14, 9))), relief), *ends)


def cuffs():
    """Doublure safran retournée sur le bras, en deux rouleaux."""
    rolls, creases = [], ripples(8, 7)
    for s in (-1, 1):
        elbow, along = ELBOWS[s], ARM_AXES[s]
        rolls += [ring(elbow + along * 0.8, along, 7.3, 2.4), ring(elbow + along * 4.0, along, 6.8, 2.0)]
    return folded(blend(0.6, *rolls), lambda p: 0.2 * creases(p))


def collar():
    """Foulard safran roulé autour du cou, noué de côté."""
    creases = ripples(14, 7, stretch=(1, 1, 0.7))
    roll = blend(1.5, ring((0, -4.5, 50.4), (0, -0.42, 1), 13.0, 3.3), egg((2.5, -18.4, 45.4), (3.4, 2.7, 2.9)))
    ends = [chain(1, [(2.5, -19, 44.6), (1.6, -21.6, 41.4), (-0.6, -24.4, 37.4)], [1.4, 2.3, 1.5]), chain(1, [(3.0, -19, 44.6), (5.0, -21.8, 40.8), (5.6, -25.0, 35.6)], [1.4, 2.4, 1.5])]
    return folded(blend(1.0, roll, *ends), lambda p: 0.34 * creases(p))


def lap():
    """Ventre et cuisses réunis : ce sur quoi le tablier repose."""
    return blend(7, grown(trunk(), 1.3), *both(lambda s: limb((12 * s, -8, 4.5), KNEES[s], 10.8, 9.2)))


def breeches():
    creases = ripples(21, 6, stretch=(1, 2.4, 1))
    legs = both(lambda s: chain(3, [(12 * s, -6, 4), KNEES[s], KNEES[s] + vec(0.4 * s, -1.2, -6.5)], [10.6, 9.0, 7.0]))
    return folded(blend(2, *legs), lambda p: 0.32 * creases(p))


def apron_region(p):
    """Contour du tablier vu de face : négatif à l'intérieur."""
    x, z = np.abs(p[:, 0]), p[:, 2]
    half = np.interp(z, (-8, 0, 12, 24, 31, 35, 47), (15.5, 18.5, 20.5, 19.5, 13.5, 10.6, 9.6))
    return np.maximum.reduce([(x - half) * 0.85, z - 44.0, -4.5 - z, p[:, 1] + 2])


def apron():
    wear = ripples(31, 7)
    skin = lap()
    sheet = common(0.7, layer(skin, 0.7, 2.0), apron_region)
    straps = [common(0.4, layer(coat(), -0.4, 1.0), lambda p, s=s: np.abs(p[:, 0] * s - 8.6 - np.clip(p[:, 2] - 41, 0, 14) * 0.5) - 1.8, lambda p: 40.0 - p[:, 2]) for s in (-1, 1)]
    waist = common(0.4, layer(skin, 0.5, 1.7), lambda p: np.abs(p[:, 2] - 25.5 + 0.05 * p[:, 1]) - 1.5)
    pocket = common(0.6, layer(skin, 1.6, 2.9), lambda p: np.maximum.reduce([np.abs(p[:, 0]) - 10.5 + 0.02 * (p[:, 2] - 14) ** 2 * (p[:, 2] < 14), p[:, 2] - 19.5, 6.0 - p[:, 2], p[:, 1]]))
    return folded(blend(0, sheet, *straps, waist, pocket), lambda p: 0.12 * wear(p))


def on_lap(points, height=2.1):
    """Projette des points vus de face sur le tablier."""
    skin, p = lap(), points.copy()
    for _ in range(60):
        p[:, 1] += np.clip(skin(p) - height, -3, 3) * 0.8
    return p


def stitches():
    """Gros fil clair le long du bord du tablier et de la poche."""
    outline = [(-8.4, 42.4), (8.4, 42.4), (9.0, 35.4), (12.0, 31), (18.0, 24), (18.9, 12), (17.2, 1.5)]
    pocket = [(-9.2, 18.2), (9.2, 18.2)]
    paths = [outline, [(-x, z) for x, z in outline[1:]], pocket]
    shapes = []
    for path, height in zip(paths, (2.0, 2.0, 2.9)):
        path = np.array(path, float)
        steps = np.r_[0, np.cumsum(np.linalg.norm(np.diff(path, axis=0), axis=1))]
        starts = np.arange(0.6, steps[-1] - 1.2, 2.1)
        ends = [np.stack([np.interp(starts + d, steps, path[:, 0]), np.full(len(starts), -45.0), np.interp(starts + d, steps, path[:, 1])], 1).astype(np.float32) for d in (0, 1.2)]
        shapes += [limb(a, b, 0.24) for a, b in zip(*(on_lap(e, height) for e in ends))]
    return blend(0, *shapes)


def brass():
    """Boucles des bretelles et boutons."""
    spots = on_lap(np.array([(-9.2, -40, 41.6), (9.2, -40, 41.6)], np.float32), 2.6)
    rings = [ring(p, (0.1 * np.sign(p[0]), -1, 0.35), 2.0, 0.42) for p in spots]
    return blend(0, *rings, *(ball(p, 0.8) for p in spots))


def stockings():
    ribs = lambda p: 0.10 * np.sin(np.arctan2(p[:, 1] + 32, np.abs(p[:, 0]) - 20.5) * 26)
    legs = both(lambda s: chain(2, [KNEES[s] + vec(0.4 * s, -1.4, -6), KNEES[s] + vec(1.2 * s, -1.2, -11), ANKLES[s]], [6.2, 6.4, 4.8]))
    bands = both(lambda s: ring(KNEES[s] + vec(0.5 * s, -1.3, -7.6), (0.06 * s, -0.1, 1), 7.0, 1.7))
    return folded(blend(0.6, *legs, *bands), ribs)


def stocking_tint(points):
    """Rayures crème et safran."""
    stripe = np.clip(np.sin((points[:, 2] + 0.12 * points[:, 1]) * 1.9) * 4 + 0.5, 0, 1)[:, None]
    return vec(0.80, 0.70, 0.50) * (1 - stripe) + vec(0.72, 0.30, 0.02) * stripe


class Clog:
    """Repère d'un sabot : u du talon vers la pointe, tournée vers l'extérieur pour qu'on en voie le profil, v en travers, z en hauteur."""

    def __init__(self, side):
        self.origin = ANKLES[side] + vec(0.4 * side, 0.5, 0)
        self.u = unit((0.80 * side, -0.60, 0))
        self.v = np.cross((0, 0, 1), self.u).astype(np.float32)

    def at(self, u, v, z):
        return self.origin + self.u * u + self.v * v + vec(0, 0, z)

    def turn(self):
        return np.stack([self.u, self.v, vec(0, 0, 1)], 1).astype(np.float32)


def clog(side):
    """Sabot de bois : coque évidée, semelle à talon, pointe relevée, filet gravé sur le cou-de-pied."""
    at, turn = Clog(side).at, Clog(side).turn()
    shell = blend(4, egg(at(-1.5, 0, -5.4), (7.6, 6.2, 5.6), turn), egg(at(8, 0, -6.6), (9.0, 6.4, 4.7), turn),
                  chain(2.5, [at(12, 0, -7.4), at(18.2, 0, -5.6), at(21.4, 0, -1.4), at(21.6, 0, 1.6)], [4.4, 2.7, 1.5, 0.6]))
    sole = blend(0.8, common(0.6, grown(shell, 0.5), lambda p: np.abs(p[:, 2] - at(0, 0, -10.6)[2]) - 1.0),
                 common(0.6, egg(at(-3.6, 0, -11.4), (5.0, 5.2, 4), turn), lambda p: np.abs(p[:, 2] - at(0, 0, -12.2)[2]) - 1.2))
    body = blend(0.4, common(0.6, shell, lambda p: at(0, 0, -11.4)[2] - p[:, 2]), sole)
    opening = blend(2, egg(at(-1.2, 0, 0.6), (6.6, 5.4, 6.0), turn), egg(at(3.4, 0, 0.8), (4.4, 4.4, 4.4), turn))
    groove = common(0, layer(shell, -0.35, 1), lambda p: np.abs((p - at(9.4, 0, 0)) @ Clog(side).u) - 0.4)
    rim = common(0.5, layer(opening, -0.9, 0.5), layer(shell, -1.5, 0.7))
    return blend(0.3, carve(0.3, body, opening, groove), rim)


def clogs():
    return blend(0, *both(clog))
