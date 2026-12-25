"""Tête de Barnabé : joues rondes, gros nez, yeux écarquillés, bouche ouverte sur le fromage, moustaches en guidon."""
import numpy as np

import poils
from sculpture import ball, blend, carve, chain, common, drum, egg, folded, limb, ripples, slab, vec

MOUTH, GAPE = vec(0, -18.4, 58.6), (8.2, 9, 5.6)
EYES = {-1: (vec(-6.7, -14.4, 75.2), 4.7), 1: (vec(6.7, -14.4, 75.6), 5.0)}      # l'œil gauche, plus rond, lui donne l'air fou
SKIN, FLUSH, LIPS, INSIDE = vec(0.72, 0.40, 0.27), vec(0.72, 0.10, 0.06), vec(0.60, 0.17, 0.12), vec(0.16, 0.012, 0.012)


def both(make):
    return [make(side) for side in (-1, 1)]


def head():
    flesh = blend(5, egg((0, -2, 72), (14.6, 14.4, 15)), *both(lambda s: egg((8.8 * s, -8.5, 62.5), (8.4 if s < 0 else 9.4, 8.6, 8.2))),
                  egg((0, -11.5, 59.6), (10, 9, 8.2)))
    flesh = blend(3, flesh, egg((0, -13.4, 51.6), (6.8, 6.4, 4.6)), egg((0, -5, 52.5), (13.5, 11.5, 6.5)))
    flesh = blend(2.6, flesh, egg((-9.6, -15.6, 67.6), (5.2, 4.2, 4.3)), egg((10.2, -15.4, 67), (6.2, 4.8, 5.2)),
                  chain(1, [(-11, -14.4, 80.5), (-5, -16.8, 81.5), (0, -16.6, 80), (5, -16.8, 82), (11, -14.4, 81)], [2.2, 2.6, 2.0, 2.6, 2.2]))
    flesh = carve(2.2, flesh, *both(lambda s: egg((6.7 * s, -19.5, 75.3), (4.9, 4.2, 4.5))))
    flesh = blend(2.2, flesh, limb((0, -16.5, 78), (0, -21, 71.5), 1.9, 3.3), ball((0, -23.4, 69.4), 5.1), *both(lambda s: ball((4.3 * s, -20.4, 67.8), 2.7)))
    flesh = carve(1.0, flesh, *both(lambda s: egg((2.1 * s, -23.6, 64.9), (1.2, 1.7, 1.4))))
    flesh = carve(1.6, flesh, *both(lambda s: chain(0.5, [(6.2 * s, -21.5, 69.5), (9.5 * s, -20.2, 63.5), (10.4 * s, -18, 58.5)], [0.3, 0.75, 0.2])),
                  *both(lambda s: limb((12.2 * s, -14.2, 76), (15 * s, -11, 78), 0.35, 0.1)), *both(lambda s: limb((12.4 * s, -14, 74.4), (15.4 * s, -10.4, 74.2), 0.35, 0.1)))
    lids = [lid(s) for s in (-1, 1)]
    flesh = blend(0.7, flesh, *lids)
    flesh = blend(2.0, carve(1.2, flesh, egg(MOUTH, GAPE)), lips())
    return blend(1.5, flesh, *both(ear))


def lips():
    return chain(0.8, [(-9.4, -16.6, 61.6), (-6.4, -19.4, 55.6), (0, -20.7, 53.3), (6.4, -19.4, 55.6), (9.4, -16.6, 61.6)], [0.6, 1.1, 1.4, 1.1, 0.6])


def lid(side):
    """Paupières : une coque autour de l'œil, fendue largement."""
    center, radius = EYES[side]
    cheek = egg(center + vec(0.6 * side, -5, -1.35 * radius), (radius * 1.5, 8, radius * 0.78))      # elle remonte la paupière du bas : il sourit des yeux
    opening = carve(1.2, egg(center + vec(0, -6, 0.5), (radius * 0.97, 7, radius * (0.66 if side < 0 else 0.84))), cheek)
    return carve(0.5, common(0.4, ball(center, radius + 0.85), lambda p: 0.1 - np.linalg.norm(p - center, axis=1) + radius,
                             lambda p: p[:, 1] - center[1] - 0.5), opening)


def ear(side):
    turn = np.array(((np.cos(0.5 * side), -np.sin(0.5 * side), 0), (np.sin(0.5 * side), np.cos(0.5 * side), 0), (0, 0, 1)), np.float32)
    shell = egg((16 * side, -1, 69.5), (3.0, 4.2, 5.6), turn)
    return blend(0.8, carve(1.2, shell, egg((18.4 * side, -3.2, 70), (2.2, 3.0, 4.0), turn)), ball((15.6 * side, -3.4, 64.8), 1.7))


def skin_tint(points):
    """Teint d'homme en plein froid : pommettes, nez et oreilles rouges, bouche sombre."""
    flush = np.zeros(len(points))
    for center, reach, amount in (((-9.8, -18, 67.4), 5.2, 0.85), ((10.4, -18, 66.8), 6.0, 0.9), ((0, -26, 69), 5.6, 0.95), ((-17, -1, 70), 5, 0.7), ((17, -1, 70), 5, 0.7), ((0, -18, 52.0), 4.5, 0.6)):
        flush = np.maximum(flush, amount * np.exp(-((points - vec(*center)) ** 2).sum(1) / reach ** 2))
    around = np.minimum(*(np.linalg.norm(points - EYES[s][0], axis=1) - EYES[s][1] for s in (-1, 1)))
    flush = np.maximum(flush, 0.35 * np.exp(-np.maximum(around, 0) ** 2 / 1.5))
    color = SKIN + (FLUSH - SKIN) * flush[:, None]
    color += (LIPS - color) * np.clip(1.1 - lips()(points) / 0.7, 0, 1)[:, None]
    hollow = np.clip((egg(MOUTH, GAPE)(points) * -1 + 0.9) / 1.2, 0, 1) * (points[:, 1] > -21.2)
    return color + (INSIDE - color) * hollow[:, None]


def teeth():
    upper = [slab((x, -18.7 + 0.055 * x * x, 63.3), (1.02, 0.75, 1.5 if abs(x) < 2 else 1.25), rounding=0.45) for x in np.arange(-5.5, 5.6, 2.2)]
    lower = [slab((x, -17.9 + 0.06 * x * x, 55.0), (0.9, 0.7, 1.1), rounding=0.4) for x in np.arange(-4.0, 4.1, 2.0)]
    return blend(0.25, *upper, *lower)


def tongue():
    return carve(1.0, egg((0.8, -13.5, 55.4), (5.2, 6.4, 2.1)), limb((0.8, -20, 57.8), (0.8, -10, 57.8), 0.5))


def whiskers():
    """Chaque moustache part du nez, plonge, puis remonte en guidon et s'enroule."""
    def path(s):
        return [(0.6 * s, -22.2, 65.6), (5 * s, -24.8, 66.0), (11 * s, -24.4, 65.0), (17.5 * s, -21.6, 65.4), (23.5 * s, -18.6, 68.6), (26.8 * s, -17.2, 73.6),
                (25.4 * s, -17.4, 78.4), (21.8 * s, -18.2, 79.4), (19.8 * s, -19, 76.8), (21.4 * s, -19.4, 74.8)]
    return both(path), [(0, 1.0), (0.12, 2.5), (0.3, 3.0), (0.5, 2.1), (0.7, 1.2), (0.88, 0.7), (1, 0.25)]


def brows():
    return [[(-1.6, -21.0, 81.2), (-5.5, -21.6, 84.2), (-10, -18.6, 84.0), (-13.8, -13.5, 80.4)], [(1.8, -21.0, 82.4), (5.8, -21.4, 86.2), (10.4, -18.2, 86.2), (14.4, -13, 81.8)]], \
        [(0, 0.25), (0.15, 1.2), (0.4, 1.7), (0.7, 1.4), (1, 0.4)]


def temples():
    """Touffes qui s'échappent du chapeau autour des oreilles."""
    paths = []
    for s in (-1, 1):
        for y, z, out in ((-7, 82, 1.0), (-3.5, 83, 1.35), (1, 83, 1.5), (5, 82, 1.3), (-8.5, 79, 0.6), (3, 78, 1.2), (7, 77, 1.1)):
            paths.append([(11.5 * s, y, z + 4), (14.0 * s, y, z),
                          (s * (15.4 + 2.2 * out), y - 0.8, z - 2.5), (s * (17.5 + 3.4 * out), y - 1.4, z - 6.5), (s * (16.8 + 5 * out), y - 2.4, z - 10), (s * (18.6 + 5.4 * out), y - 2.6, z - 10.8)])
    return paths, [(0, 1.2), (0.3, 1.9), (0.5, 1.9), (0.8, 1.0), (1, 0.2)]


def hair_locks():
    paths, thick = whiskers()
    locks = [poils.lock(p, thick, 3200, 3 + i, twist=1.6, mess=0.10) for i, p in enumerate(paths)]
    stray = [(t, r * 1.25) for t, r in thick]
    locks += [poils.lock(p, stray, 130, 43 + i, twist=2.4, mess=0.35, short=0.7) for i, p in enumerate(paths)]
    paths, thick = brows()
    locks += [poils.lock(p, thick, 620, 13 + i, twist=0.5, mess=0.35, short=0.7) for i, p in enumerate(paths)]
    paths, thick = temples()
    return locks + [poils.lock(p, thick, 420, 23 + i, twist=1.2, mess=0.35, short=0.5) for i, p in enumerate(paths)]


def hair_cores():
    """Volumes pleins sous les poils : ils ferment le regard entre les brins."""
    shapes = []
    for paths, thick, share in ((*whiskers(), 0.72), (*brows(), 0.6)):
        for p in paths:
            line = poils.curve(p, 24)
            radii = np.interp(np.linspace(0, 1, 24), *zip(*thick)) * share
            shapes.append(chain(0.4, line, radii))
    return blend(0, *shapes)


def ripples_of(height, wavelength):
    relief = ripples(2, wavelength)
    return lambda p: height * relief(p)


def hat_hollow():
    return egg((0, -2, 72), (15.4, 15.2, 15.8))


HAT = vec(1.2, 0.5, 89.5)
HAT_AXIS = vec(0.17, -0.10, 1.0) / np.linalg.norm((0.17, -0.10, 1.0))


def hat():
    """Chapeau : une meule évidée, une part déjà coupée sur le devant."""
    side = np.cross(HAT_AXIS, (0, -1, 0))
    side /= np.linalg.norm(side)
    front = np.cross(side, HAT_AXIS)
    front *= np.sign(-front[1])
    wheel = drum(HAT, HAT_AXIS, 19.5, 6.2, 1.6)

    def slice_(p):
        q = p - HAT
        x, y, z = q @ side * np.sign(side[0]), q @ front, q @ HAT_AXIS
        angle = np.arctan2(x, y)
        r = np.hypot(x, y)
        gap = r * np.sin(np.clip(np.abs(angle - 0.62) - 0.36, -1.2, 1.2))
        return np.maximum(gap, np.maximum(-1.6 - z, 3.0 - r))
    rng = np.random.default_rng(12)
    holes = []
    for angle, sign in ((0.62 - 0.36, -1), (0.62 + 0.36, 1)):
        for _ in range(7):
            r, z = rng.uniform(7, 17), rng.uniform(-0.6, 4.6)
            holes.append(ball(HAT + side * np.sign(side[0]) * r * np.sin(angle) + front * r * np.cos(angle) + HAT_AXIS * z, rng.uniform(0.6, 1.4)))
    return carve(0.3, carve(0.6, wheel, hat_hollow(), slice_), *holes)


def crumbs(count=16):
    """Miettes collées au menton et à la lèvre."""
    rng, flesh = np.random.default_rng(9), head()
    spots = np.stack([rng.uniform(-7, 6, count), np.full(count, -30.0), rng.uniform(48, 54, count)], 1).astype(np.float32)
    for _ in range(50):
        spots[:, 1] += np.clip(flesh(spots), -2, 2) * 0.8
    return folded(blend(0.2, *(egg(s, size * rng.uniform(0.6, 1.1, 3)) for s, size in zip(spots, rng.uniform(0.2, 0.6, count)))), ripples_of(0.10, 1.1))


def hat_tint(points):
    """Croûte dorée dehors, pâte claire partout où le couteau est passé."""
    depth = -drum(HAT, HAT_AXIS, 19.5, 6.2, 1.6)(points)
    paste = np.clip((depth - 0.35) / 0.4, 0, 1)[:, None]
    return vec(0.62, 0.22, 0.045) * (1 - paste) + vec(0.86, 0.56, 0.16) * paste


def hat_band():
    return common(0.3, drum(HAT - HAT_AXIS * 4.1, HAT_AXIS, 20.0, 1.7, 0.4), lambda p: 18.8 - np.linalg.norm(np.cross(p - HAT, HAT_AXIS), axis=1))
