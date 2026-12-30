"""Fonds de carte et pastilles de la galerie : où le mod pose et vend ses fromages.

Le relief vient du décor lointain du jeu, à extraire dans work/affiche/jeu/textures/terrain/<monde>/ : les textures <monde>.16.<x>.<y>.dds
et leurs normales _n.dds. Une carte y est donc à l'échelle, contrairement aux cartes dessinées du jeu.
compositions/lieux.json donne chaque lieu du jeu, ses coordonnées dans son monde et ses cellules.
"""
import collections
import functools
import re

import numpy as np
from PIL import Image, ImageFilter

import commun
import titre
from icones import GAME

BUILT = commun.DATA / "work" / "cartes"
CELL = 4096                                  # côté d'une case d'extérieur, en unités de jeu
WORLDS = {"tamriel": "tamriel", "solstheim": "dlc2solstheimworld"}
SUN = np.array([-0.55, 0.62, 0.56])          # est, hauteur, nord : lumière du nord-ouest, celle des cartes
DOT, RIM = (245, 196, 81), (38, 26, 14)


@functools.lru_cache
def mosaic(world, suffix=""):
    """Toutes les tuiles d'un monde en une image, la case de son coin nord-ouest et ses pixels par case ; assemblée une fois, puis relue."""
    folder, tiles, side = WORLDS[world], {}, 256
    for path in (GAME / "textures" / "terrain" / folder).glob(f"{folder}.16.*.dds"):
        if found := re.fullmatch(rf"{folder}\.16\.(-?\d+)\.(-?\d+){suffix}\.dds", path.name):
            tiles[int(found[1]), int(found[2])] = path
    if not tiles:
        raise SystemExit(f"Relief de {world} absent de {GAME}")
    west, north, built = min(x for x, _ in tiles), max(y for _, y in tiles) + 16, BUILT / f"{world}{suffix}.png"
    if not built.exists():
        whole = Image.new("RGB", ((max(x for x, _ in tiles) - west + 16) * side // 16, (north - min(y for _, y in tiles)) * side // 16))
        for (x, y), path in tiles.items():
            whole.paste(Image.open(path).convert("RGB").resize((side, side)), ((x - west) * side // 16, (north - y - 16) * side // 16))
        BUILT.mkdir(parents=True, exist_ok=True)
        whole.save(built, compress_level=1)
    return Image.open(built).convert("RGB"), west, north, side / 16


class Map:
    """Morceau de monde posé dans une page : box en pixels, center en cases, scale en pixels par case."""

    def __init__(self, world, box, center, scale):
        self.world, self.box, self.scale = world, box, scale
        self.west = center[0] - (box[2] - box[0]) / 2 / scale
        self.north = center[1] + (box[3] - box[1]) / 2 / scale

    def at(self, position):
        """Pixel d'une position de jeu."""
        return self.box[0] + (position[0] / CELL - self.west) * self.scale, self.box[1] + (self.north - position[1] / CELL) * self.scale

    def crop(self, suffix=""):
        whole, west, north, side = mosaic(self.world, suffix)
        size = self.box[2] - self.box[0], self.box[3] - self.box[1]
        x, y = (self.west - west) * side, (north - self.north) * side
        return whole.resize(size, Image.LANCZOS, (x, y, x + size[0] * side / self.scale, y + size[1] * side / self.scale))

    def relief(self, light=1.0):
        """Le sol éclairé, assombri et un peu désaturé pour que les pastilles ressortent."""
        ground, normal = np.asarray(self.crop(), np.float32) / 255, np.asarray(self.crop("_n"), np.float32) / 127.5 - 1
        shade = (normal @ (SUN / np.linalg.norm(SUN))).clip(0, 1)[..., None] / 0.62
        lit = ground ** 1.1 * shade ** 1.3 * light
        lit = lit / (1 + 0.95 * lit.max(2, keepdims=True) ** 2)      # la neige garde son relief et laisse lire les noms
        return Image.fromarray((255 * lit * np.array([1.0, 0.96, 0.92])).clip(0, 255).astype(np.uint8))


def places():
    return commun.read_json(commun.ROOT / "tools" / "affiche" / "compositions" / "lieux.json")


def tally(placements):
    """[(lieu, nombre de fromages posés)] du plus fourni au moins fourni ; refuse une cellule sans lieu."""
    known = places()
    owner = {cell: index for index, place in enumerate(known) for cell in place["cells"]}
    if lost := {p["cell"] for p in placements} - set(owner):
        raise SystemExit(f"Cellules absentes de lieux.json : {', '.join(sorted(lost))}")
    return [(known[index], count) for index, count in collections.Counter(owner[p["cell"]] for p in placements).most_common()]


def radius(count, unit):
    """L'aire de la pastille suit le nombre."""
    return max(unit * count ** 0.5, 4)


def overlap(a, b):
    return max(0, min(a[2], b[2]) - max(a[0], b[0])) * max(0, min(a[3], b[3]) - max(a[1], b[1]))


def spots(page, ground, items, unit, named, crests, camps=(), tent=None):
    """Pastilles de items = [(nom, position, nombre)], puis les noms des lieux d'au moins named, là où rien ne les gêne.

    crests : {nom: blason} mis devant le nom ; camps : lieux suivis de l'image tent.
    """
    discs = [(name, ground.at(position), count, radius(count, unit)) for name, position, count in items]
    layer = Image.new("L", page.image.size)
    for _, (x, y), _, r in discs:
        layer.paste(255, (round(x - r), round(y - r + 3), round(x + r), round(y + r + 5)))
    page.image.paste((6, 5, 8), (0, 0), layer.filter(ImageFilter.GaussianBlur(5)).point(lambda v: int(v * 0.55)))
    for _, at, _, r in discs:
        page.disc(at, r + 2, RIM)
        page.disc(at, r, DOT)
    boxes = [(x - r - 2, y - r - 2, x + r + 2, y + r + 2) for _, (x, y), _, r in discs]
    for name, (x, y), count, r in discs:
        if r >= 17:
            page.text((x, y), str(count), min(max(r * 0.95, 18.5), 34), 800, RIM, shadow=0)
        if count < named or not name:
            continue
        crest, size = crests.get(name), 30 if name in crests else 23
        wide, tall = titre.font(size, 700).getlength(name), size * 1.05
        full = wide + (tall * 1.25 if crest else 0) + (tall if name in camps else 0)
        side, up = r + 7 + full / 2, r + 4 + tall / 2
        around = ((0, up), (0, -up), (side, 0), (-side, 0)) + tuple((a * side * k, b * up) for k in (0.35, 0.8) for a in (1, -1) for b in (1, -1))
        choices = [(x + dx, y + dy) for dx, dy in around]
        left, top, right, bottom = ground.box
        frame = lambda c: (c[0] - full / 2, c[1] - tall / 2, c[0] + full / 2, c[1] + tall / 2)
        cost = lambda c: sum(overlap(frame(c), b) for b in boxes) + 9e9 * (frame(c)[0] < left + 8 or frame(c)[2] > right - 8 or frame(c)[1] < top or frame(c)[3] > bottom - 6)
        best = min(choices, key=cost)
        if cost(best) > full * tall * 0.12:
            print(f"CHECK nom serré : {name}")
        clear = frame(best)
        boxes.append((clear[0] - 8, clear[1] - 6, clear[2] + 8, clear[3] + 6))
        if crest:
            page.icon(crest, (best[0] - full / 2 + tall * 0.55, best[1]), round(tall * 1.3))
        start = best[0] - full / 2 + (tall * 1.25 if crest else 0)
        page.text((start, best[1]), name, size, 700, anchor="lm")
        if name in camps:
            page.icon(tent, (start + wide + tall * 0.6, best[1]), round(tall * 1.1))
