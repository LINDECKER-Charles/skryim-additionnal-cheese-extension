"""Contrôle physique : aucun fromage posé ne flotte ni ne s'enfonce dans un voisin.

blender --background --python physique.py -- <composition>     code 1 si un seuil n'est pas tenu

Mesure sur les vrais maillages, pas sur les enveloppes de la simulation : profondeur de pénétration, et distance au plus proche appui.
"""
import functools
import pathlib
import sys

import numpy as np
from mathutils import Vector
from mathutils.bvhtree import BVHTree

sys.path.insert(0, str(pathlib.Path(__file__).resolve().parent))
import commun  # noqa: E402
import controle  # noqa: E402

U = commun.UNIT
MAX_DEPTH, MAX_GAP = 0.35, 0.35        # unités de jeu : 5 mm
REACH = 0.6                            # au-delà, un voisin n'est ni un appui ni un obstacle
RAY = Vector((0.31, 0.17, 0.93)).normalized()


def inside(tree, point):
    """Parité des traversées le long d'un rayon oblique."""
    count, origin = 0, point
    for _ in range(32):
        hit = tree.ray_cast(origin, RAY)[0]
        if hit is None:
            break
        count, origin = count + 1, hit + RAY * 1e-4
    return count % 2 == 1


class Contacts:
    """Compare chaque fromage à ses seuls voisins ; les arbres sont bâtis à la demande et les plus anciens libérés."""

    def __init__(self, pile, platforms):
        self.pile, self.platforms = pile, platforms
        bounds = [(p.min(0), p.max(0)) for p in (pile.placed(i)[0] for i in range(len(pile)))]
        self.low, self.high = (np.array(side) for side in zip(*bounds))
        self.tree = functools.lru_cache(maxsize=24)(self.build)

    def build(self, index):
        points, triangles = self.pile.placed(index)
        return BVHTree.FromPolygons(points.tolist(), triangles.tolist())

    def measure(self, index):
        """Pénétration la plus profonde, voisin concerné, et vide jusqu'au plus proche appui, en unités de jeu."""
        points, _ = self.pile.placed(index)
        near = np.flatnonzero((self.low[index] < self.high + 0.1).all(1) & (self.low < self.high[index] + 0.1).all(1))
        gap, depth, partner = self.ground(points), 0.0, ""
        for other in near[near != index]:
            tree = self.tree(int(other))
            close = (points > self.low[other] - REACH).all(1) & (points < self.high[other] + REACH).all(1)
            for point in map(Vector, points[close]):
                hit, normal, _, distance = tree.find_nearest(point, REACH)
                if hit is None:
                    continue
                if (point - hit).dot(normal) < 0 and inside(tree, point):
                    if distance > depth:
                        depth, partner = distance, self.pile.entries[other]["model"]
                else:
                    gap = min(gap, distance)
        return depth / U, partner, gap / U

    def ground(self, points):
        """Vide sous l'objet jusqu'au gradin qui le porte."""
        gap = 99.0
        for z, radius, y in self.platforms:
            above = points[(np.hypot(points[:, 0], points[:, 1] - y * U) <= radius * U) & (points[:, 2] > z * U - 0.1), 2] - z * U
            if len(above):
                gap = min(gap, max(0.0, float(above.min())))
        return gap


def main():
    name = commun.script_args()[0]
    pile = controle.Pile(name)
    contacts, rows = Contacts(pile, commun.composition(name)["platforms"]), []
    for i in pile.main:
        depth, partner, gap = contacts.measure(i)
        faults = [label for label, bad in (("interpénétré", depth > MAX_DEPTH), ("flotte", gap > MAX_GAP)) if bad]
        rows.append({"id": pile.cheese(i), "modele": pile.entries[i]["model"], "penetration": round(depth, 2), "avec": partner, "vide": round(gap, 2), "défauts": faults})
    sys.exit(controle.report("physique", name, rows, {"pénétration max": max(r["penetration"] for r in rows), "vide max": max(r["vide"] for r in rows)}))


if __name__ == "__main__":
    main()
