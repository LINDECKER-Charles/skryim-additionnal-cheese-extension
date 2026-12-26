"""Écrit l'icône d'inventaire des fromages et la règle qui la leur attribue.

Usage : python tools/icone/icone.py [--data <dossier Data>]      → dist/Data par défaut

SkyUI n'a pas d'icône de fromage. Inventory Interface Information Injector, s'il est installé, remplace l'icône des objets qui portent
le mot-clé du mod par celle-ci ; sans lui, les deux fichiers sont inertes.
"""
import argparse
import json
import math
import pathlib
import struct
import zlib

ROOT = pathlib.Path(__file__).resolve().parents[2]
KEYWORD = "ACE_FoodTypeCheese"      # posé par ConsumableFactory.cs
LABEL = "ace_cheese"
COLOR = "#f2c55c"
SWF = pathlib.PurePath("Interface", "AdditionalCheese", "icons.swf")
RULES = pathlib.PurePath("SKSE", "Plugins", "InventoryInjector", "AdditionalCheese.json")
SCHEMA = "https://raw.githubusercontent.com/Exit-9B/InventoryInjector/main/docs/InventoryInjector.schema.json"

STAGE = 128                         # côté de la scène, comme les autres jeux d'icônes de SkyUI
TWIPS = 20
WHITE = b"\xff\xff\xff"             # la règle donne la couleur
END, SHOW_FRAME, DEFINE_SHAPE, DO_ACTION, PLACE_OBJECT, DEFINE_SPRITE, FRAME_LABEL, FILE_ATTRIBUTES = 0, 1, 2, 12, 26, 39, 43, 69
STOP = b"\x07\x00"


def ellipse(x, y, rx, ry):
    """Trou : tracé à rebours des contours pleins, en huit arcs."""
    at = lambda i, k=1.0: (x + rx * k * math.cos(-i * math.pi / 8), y + ry * k * math.sin(-i * math.pi / 8))
    return [at(0), *((*at(i, 1 / math.cos(math.pi / 8)), *at(i + 1)) for i in range(1, 16, 2))]


# Un contour est un point de départ puis des segments : (x, y) pour une droite, (cx, cy, x, y) pour une courbe.
CHEESE = [
    [(6, 60), (84, 21), (89, 19, 94, 21), (118, 31, 122, 60)],                                             # dessus
    [(6, 69), (122, 69), (122, 104), (122, 109, 117, 109), (11, 109), (6, 109, 6, 104)],                   # tranche
    ellipse(88, 43, 12, 7), ellipse(36, 88, 11, 11), ellipse(84, 92, 9, 9),
]


class Bits:
    def __init__(self):
        self.text = ""

    def unsigned(self, value, size):
        self.text += f"{value:0{size}b}" if size else ""
        return self

    def signed(self, value, size):
        return self.unsigned(value & ((1 << size) - 1), size)

    def bytes(self):
        padded = self.text + "0" * (-len(self.text) % 8)
        return int(padded or "0", 2).to_bytes(len(padded) // 8, "big")


def width(*values):
    """Bits nécessaires pour écrire ces entiers signés."""
    return max(max(v, ~v).bit_length() for v in values) + 1


def rectangle(left, right, top, bottom):
    size = width(left, right, top, bottom)
    bits = Bits().unsigned(size, 5)
    for value in (left, right, top, bottom):
        bits.signed(value, size)
    return bits.bytes()


def tag(code, body=b""):
    return struct.pack("<HI", code << 6 | 63, len(body)) + body


def edge(bits, start, segment):
    """Ajoute un segment et rend son point d'arrivée, en vingtièmes de pixel."""
    points = [start, *zip(segment[::2], segment[1::2])]
    steps = [b - a for p, q in zip(points, points[1:]) for a, b in zip(p, q)]
    size = max(width(*steps), 2)
    bits.unsigned(0b11 if len(steps) == 2 else 0b10, 2).unsigned(size - 2, 4)
    if len(steps) == 2:
        bits.unsigned(1, 1)
    for step in steps:
        bits.signed(step, size)
    return points[-1]


def shape(number, contours):
    """Forme blanche. Le plein est à droite du tracé : contours dans le sens des aiguilles d'une montre, trous à rebours."""
    contours = [[tuple(round(v * TWIPS) for v in part) for part in contour] for contour in contours]
    flat = [v for contour in contours for part in contour for v in part]
    bits = Bits().unsigned(1, 4).unsigned(0, 4)
    for start, *segments in contours:
        size = width(*start)
        bits.unsigned(0b00101, 6).unsigned(size, 5).signed(start[0], size).signed(start[1], size).unsigned(1, 1)
        at = start
        for segment in segments:
            at = edge(bits, at, segment)
        if at != start:
            edge(bits, at, start)
    bits.unsigned(0, 6)
    bounds = rectangle(min(flat[::2]), max(flat[::2]), min(flat[1::2]), max(flat[1::2]))
    return tag(DEFINE_SHAPE, struct.pack("<H", number) + bounds + b"\x01\x00" + WHITE + b"\x00" + bits.bytes())


def place(number, depth, visible=True):
    matrix = b"\x00"
    fade = b"" if visible else Bits().unsigned(0b01, 2).unsigned(10, 4).signed(256, 10).signed(256, 10).signed(256, 10).signed(0, 10).bytes()
    return tag(PLACE_OBJECT, struct.pack("<BHH", 0b0110 if visible else 0b1110, depth, number) + matrix + fade)


def movie(label, contours):
    """Première image vide, seconde étiquetée. Un carré transparent donne à l'icône la même emprise que toutes les autres."""
    square = [[(0, 0), (STAGE, 0), (STAGE, STAGE), (0, STAGE)]]
    body = rectangle(0, STAGE * TWIPS, 0, STAGE * TWIPS) + struct.pack("<HH", 24 << 8, 2) + b"".join([
        tag(FILE_ATTRIBUTES, bytes(4)), tag(DO_ACTION, STOP),
        shape(1, square), place(1, 1, visible=False), tag(SHOW_FRAME),
        shape(2, contours), tag(DEFINE_SPRITE, struct.pack("<HH", 3, 1) + place(2, 1) + tag(SHOW_FRAME) + tag(END)),
        tag(FRAME_LABEL, label.encode() + b"\x00"), place(3, 2), tag(SHOW_FRAME), tag(END),
    ])
    return b"CWS\x0a" + struct.pack("<I", len(body) + 8) + zlib.compress(body, 9)


def rules():
    return {"$schema": SCHEMA, "rules": [{
        "match": {"formType": "Potion", "keywords": [KEYWORD]},
        "assign": {"iconSource": SWF.relative_to("Interface").as_posix(), "iconLabel": LABEL, "iconColor": COLOR},
    }]}


def main():
    parser = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    parser.add_argument("--data", type=pathlib.Path, default=ROOT / "dist" / "Data")
    data = parser.parse_args().data.resolve()
    for file, content in ((SWF, movie(LABEL, CHEESE)), (RULES, (json.dumps(rules(), indent=2) + "\n").encode())):
        (data / file).parent.mkdir(parents=True, exist_ok=True)
        (data / file).write_bytes(content)
        print(file.as_posix(), len(content), "octets")


if __name__ == "__main__":
    main()
