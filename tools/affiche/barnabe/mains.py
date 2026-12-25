"""Les deux gestes de Barnabé : la droite porte le morceau à la bouche, la gauche brandit une fourchette à fromage."""
import numpy as np

from sculpture import ball, blend, carve, chain, drum, egg, limb, slab, unit, vec

from .visage import SKIN, FLUSH

ELBOWS = {-1: vec(-41.5, -8, 33), 1: vec(39.5, -5, 31)}
BITE = vec(-0.6, -17.6, 58.4)                           # le morceau entre dans la bouche ici


class Frame:
    """Repère local : trois axes et une origine."""

    def __init__(self, origin, x, y):
        self.origin, self.x = vec(*origin), unit(x)
        self.y = unit(np.asarray(y) - self.x * (self.x @ y))
        self.z = np.cross(self.x, self.y)
        self.axes = np.stack([self.x, self.y, self.z], 1).astype(np.float32)

    def at(self, a, b, c):
        return self.origin + self.axes @ vec(a, b, c)

    def local(self, points):
        return (points - self.origin) @ self.axes


# Morceau : x de la croûte vers la pointe, y vers la caméra, z vers le bas ou le haut selon la main.
_along = unit((17, 6.6, 4.6))
WEDGE = Frame(BITE - _along * 18, _along, (0, -1, 0.12))
THICK, HALF, LENGTH = 3.4, 8.0, 34.0
FORK = Frame((43, -17, 58), (0.16, -0.10, 1.0), (0.1, -1, 0))        # x le long du manche, y vers la caméra


def up(z):
    """Le troisième axe du morceau pointe vers le bas : la main raisonne en hauteur."""
    return z * np.sign(WEDGE.z[2])


def wedge():
    """Pointe de fromage à trous, déjà croquée par le bout et sur le dessus."""
    def block(p):
        q = WEDGE.local(p)
        slope = HALF / LENGTH
        sides = (np.abs(q[:, 2]) - HALF + slope * q[:, 0]) / np.hypot(1, slope)
        return np.maximum.reduce([sides, np.abs(q[:, 1]) - THICK, q[:, 0] - 19.6, -q[:, 0] - 0.5 * np.cos(q[:, 2] / HALF)])
    bites = [drum(WEDGE.at(x, 0, up(z)), WEDGE.y, r, 6) for x, z, r in ((20.4, 2.3, 2.5), (20.2, -1.7, 2.6), (13.2, 7.2, 2.7), (16.8, 5.6, 2.3))]
    rng, holes = np.random.default_rng(5), []
    for x, z, r in ((5.0, -4.6, 1.4), (6.6, -0.6, 1.2), (9.2, 1.4, 1.6), (12.6, -1.8, 1.4), (15.6, 0.8, 0.9), (4.0, 4.2, 1.3), (9.6, -4.2, 0.9), (16.2, -2.6, 0.8), (2.2, 0.6, 0.8)):
        holes.append(ball(WEDGE.at(x, THICK + rng.uniform(-0.2, 0.35) * r, up(z)), r))
    return carve(0.25, lambda p: block(p) - 0.12, *bites, *holes)


def wedge_tint(points):
    rind = np.clip((1.0 - WEDGE.local(points)[:, 0]) / 0.5, 0, 1)[:, None]
    return vec(0.90, 0.58, 0.13) * (1 - rind) + vec(0.52, 0.17, 0.035) * rind


def nail(tip, before, outward):
    """Ongle : une plaque fine posée au dos de la dernière phalange."""
    along = unit(tip - before)
    normal = unit(outward - along * (along @ outward))
    turn = np.stack([along, np.cross(normal, along), normal], 1).astype(np.float32)
    return egg(tip + along * 0.25 + normal * 1.12, (1.25, 1.05, 0.42), turn)


def forearm(side, wrist):
    elbow = ELBOWS[side]
    bulge = elbow + (wrist - elbow) * 0.32 + vec(1.0 * side, 0, 0.5)
    return chain(3, [elbow, bulge, elbow + (wrist - elbow) * 0.75, wrist], [6.0, 6.5, 4.9, 4.1])


def eating_hand():
    """Quatre doigts devant le morceau, le pouce sur le dessus."""
    at, fingers, nails = lambda x, y, z: WEDGE.at(x, y, up(z)), [], []
    for z, reach, r in ((2.6, -3.0, 1.75), (-0.8, -2.2, 1.85), (-4.1, -2.6, 1.75), (-7.0, -4.0, 1.5)):
        line = [at(-9.0, 3.6, z * 0.86), at(-3.4 + reach * 0.4, THICK + 3.0, z), at(2.0 + reach, THICK + 2.5, z), at(4.6 + reach, THICK + r - 0.25, z)]
        fingers.append(chain(0.7, line, [r + 0.35, r + 0.1, r, r - 0.18]))
        nails.append(nail(line[-1], line[-2], WEDGE.y))
    thumb = [at(-11.6, 0.4, 4.0), at(-7.0, 0.2, 9.0), at(-2.4, 0.2, 10.0), at(1.8, 0.4, 9.4)]
    fingers.append(chain(0.8, thumb, [2.7, 2.3, 2.0, 1.75]))
    nails.append(nail(thumb[-1], thumb[-2], WEDGE.y * 0.75 + at(0, 0, 1) - at(0, 0, 0)))
    wrist = at(-19.0, 0.4, -6.0)
    turn = WEDGE.axes
    palm = blend(3, egg(at(-11.4, 1.0, -1.8), (5.0, 3.3, 7.0), turn), egg(at(-14.4, 0.4, -3.8), (4.6, 3.5, 5.2), turn))
    return blend(1.3, blend(2.2, palm, forearm(-1, wrist)), *fingers), nails


def fork_hand():
    """Poing fermé sur le manche, pouce pointé vers les dents."""
    def around(angle, radius, height):
        a = np.radians(angle)
        return FORK.at(height, radius * np.sin(-a), -radius * np.cos(a) * np.sign(FORK.z[0]) * -1)
    fingers, nails = [], []
    for height, r in ((4.9, 1.75), (1.6, 1.85), (-1.7, 1.75), (-4.8, 1.55)):
        line = [around(25, 4.9, height), around(-45, 5.0, height + 0.2), around(-115, 4.2, height + 0.2), around(-170, 3.0, height)]
        fingers.append(chain(0.7, line, [r + 0.35, r + 0.1, r, r - 0.15]))
    thumb = [around(120, 4.4, 1.5), around(178, 4.3, 5.6), around(-140, 3.4, 9.0), around(-118, 3.0, 12.4)]
    fingers.append(chain(0.8, thumb, [2.7, 2.2, 1.9, 1.7]))
    nails.append(nail(thumb[-1], thumb[-2], FORK.y))
    wrist = around(80, 3.6, -13.5)
    palm = blend(3, egg(around(70, 4.2, 0), (6.6, 3.0, 5.0), FORK.axes), egg(around(75, 3.9, -5.0), (5.0, 3.2, 4.4), FORK.axes))
    return blend(1.3, blend(2.4, palm, forearm(1, wrist)), *fingers), nails


def hand_tint(points):
    """Mains de travailleur : jointures et doigts plus rouges que l'avant-bras."""
    reach = np.minimum(np.linalg.norm(points - WEDGE.at(2, 5, 0), axis=1), np.linalg.norm(points - FORK.at(3, 4, 0), axis=1))
    return SKIN + (FLUSH - SKIN) * (0.10 + 0.32 * np.exp(-(reach / 9.0) ** 2))[:, None]


def fork_handle():
    return blend(0.4, limb(FORK.at(-9.5, 0, 0), FORK.at(9.5, 0, 0), 1.35, 1.1), ball(FORK.at(-10, 0, 0), 1.7))


def fork_metal():
    tines = [chain(0.2, [FORK.at(15.5, 0, 0), FORK.at(18, 0, 1.7 * s), FORK.at(27.5, 0, 1.7 * s)], [0.5, 0.45, 0.16]) for s in (-1, 1)]
    return blend(0.3, limb(FORK.at(9, 0, 0), FORK.at(16, 0, 0), 0.75, 0.5), *tines)


def morsel():
    """Le dé de fromage piqué, déjà choisi pour la bouchée suivante."""
    turn = FORK.axes @ np.array(((0.96, -0.2, 0.19), (0.24, 0.94, -0.24), (-0.13, 0.28, 0.95)), np.float32)
    cube = slab(FORK.at(24.2, 0, 0), (3.9, 3.7, 4.1), turn, 0.5)
    holes = [ball(FORK.at(24.2 + a, 3.8, c), r) for a, c, r in ((1.6, -1.8, 1.0), (-1.7, 1.3, 1.2), (1.9, 1.9, 0.6), (-1.6, -2.3, 0.6))]
    return carve(0.2, cube, *holes)

