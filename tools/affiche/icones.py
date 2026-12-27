"""Images du jeu qui servent d'icônes aux régions et aux effets, d'après icones.json.

python tools/affiche/icones.py [--lanceur <commande>]      → work/icones/<identifiant>.png

Rien de tout cela n'est versionné. work/affiche/jeu doit contenir, extraits des archives du jeu :
  carte/<marqueur>.svg                les marqueurs de Interface/map.swf, exportés en SVG par JPEXS (image 50, pleine opacité)
  meshes/interface/intperkskydome.nif et textures/interface/intconstellationimages.dds : le ciel des compétences
  meshes/magic/maginv*.nif, meshes/clutter/potions/*.nif et leurs textures : les objets montrés par les menus
  textures/interface/books/constellation/*.png : les dessins du livre des pierres dressées

Sources : « carte » un marqueur, « competence » le rang d'une constellation dans l'anneau du menu, « objet » un modèle, « livre » un dessin.
"""
import argparse
import io
import json
import math
import os
import pathlib
import sys

import numpy as np
from PIL import Image, ImageDraw

import commun

GAME, BUILT = commun.DATA / "work" / "affiche" / "jeu", commun.DATA / "work" / "icones"
SOURCES = commun.read_json(pathlib.Path(__file__).with_name("icones.json"))
SIZE = 256
SKY = "meshes/interface/intperkskydome.nif"


def load(size):
    """{identifiant: image RGBA} de toutes les icônes, à size pixels de côté."""
    if missing := [name for name in SOURCES if not (BUILT / f"{name}.png").exists()]:
        raise SystemExit(f"Icônes à construire (python tools/affiche/icones.py) : {', '.join(missing)}")
    return {name: Image.open(BUILT / f"{name}.png").convert("RGBA").resize((size, size), Image.LANCZOS) for name in SOURCES}


def square(image, margin=0.02):
    """Cadre carré autour de ce qui se voit."""
    x0, y0, x1, y1 = image.getchannel("A").point(lambda v: 255 * (v > 20)).getbbox()
    side = round(max(x1 - x0, y1 - y0) * (1 + 2 * margin))
    framed = Image.new("RGBA", (side, side))
    framed.paste(image.crop((x0, y0, x1, y1)), ((side - x1 + x0) // 2, (side - y1 + y0) // 2))
    return framed.resize((SIZE, SIZE), Image.LANCZOS)


def glow(light):
    """Lumière sur fond noir → couleur et opacité, pour la poser sur n'importe quel fond."""
    light = np.asarray(light, np.float32)[..., :3]
    alpha = light.max(2, keepdims=True)
    return Image.fromarray(np.concatenate([light / np.maximum(alpha, 1) * 255, alpha], 2).clip(0, 255).astype(np.uint8), "RGBA")


def line_art(strength):
    """Trait clair d'opacité strength, comme les constellations du menu."""
    alpha = (np.asarray(strength, np.float32) * 1.35).clip(0, 255).astype(np.uint8)
    drawn = Image.new("RGBA", (alpha.shape[1], alpha.shape[0]), (226, 238, 255, 0))
    drawn.putalpha(Image.fromarray(alpha))
    return drawn


def markers(names):
    """Marqueurs de carte : le gris du jeu devient ivoire, son contour noir reste."""
    from playwright.sync_api import sync_playwright
    with sync_playwright() as p:
        browser = p.chromium.launch()
        page = browser.new_page(viewport={"width": 1200, "height": 1200})
        for name in names:
            source = (GAME / "carte" / f"{name}.svg").read_text("utf8").split("?>", 1)[-1]
            page.set_content(f"<style>body{{margin:0}}svg{{display:block;width:1200px;height:1200px}}</style>{source}")
            page.evaluate("""() => { const s = document.querySelector("svg"), w = parseFloat(s.getAttribute("width")), h = parseFloat(s.getAttribute("height"));
                s.setAttribute("viewBox", `0 0 ${w} ${h}`); s.removeAttribute("width"); s.removeAttribute("height"); }""")
            drawn = np.asarray(Image.open(io.BytesIO(page.screenshot(omit_background=True))).convert("RGBA"), np.float32)
            level = (drawn[..., :1] / 190).clip(0, 1)
            color = np.array([24, 20, 22]) * (1 - level) + np.array([255, 243, 214]) * level
            yield name, square(Image.fromarray(np.concatenate([color, drawn[..., 3:]], 2).astype(np.uint8), "RGBA"))
        browser.close()


def skills(ranks):
    """Constellations, découpées selon les formes mêmes du ciel des compétences."""
    toolkit = json.loads(pathlib.Path(os.environ["LOCALAPPDATA"], "SkyrimAIToolkit", "toolkit.json").read_text("utf-8-sig"))
    sys.path.insert(0, str(pathlib.Path(toolkit["tools"]["pynifly"]).parent))
    from pyn.pynifly import NifFile
    sheet = Image.open(GAME / "textures" / "interface" / "intconstellationimages.dds").convert("RGBA").getchannel("A")
    sky = NifFile(str(GAME / SKY))
    shapes = {s.name: s for s in sky.shapes}
    for rank in ranks:
        shape = shapes[f"cImage{rank:02}"]
        points = [(u * sheet.width, v * sheet.height) for u, v in shape.uvs]
        mask = Image.new("L", sheet.size)
        for triangle in shape.tris:
            ImageDraw.Draw(mask).polygon([points[i] for i in triangle], fill=255)
        drawn = line_art(np.asarray(sheet, np.float32) * (np.asarray(mask) > 0))
        yield rank, square(square(drawn).rotate(tilt(shape, points), Image.BICUBIC, expand=True))
    sky.close()


def tilt(shape, points):
    """Angle qui redresse une constellation : plusieurs sont couchées dans la texture, pas dans le ciel, vu de l'intérieur."""
    place, node = np.asarray(shape.verts, float), shape
    while node.parent is not None:
        turn = np.array([list(r) for r in node.transform.rotation]).reshape(3, 3)
        place, node = place @ turn.T * node.transform.scale + np.array(list(node.transform.translation)), node.parent
    ahead = place.mean(0) * (1, 1, 0)
    right = np.cross(ahead / np.linalg.norm(ahead), (0, 0, 1))
    seen = np.column_stack([place @ right, -place[:, 2], np.ones(len(place))])      # x vers la droite, y vers le bas, comme une image
    across = np.linalg.lstsq(seen, np.array(points), rcond=None)[0][0]
    print(f"TILT {shape.name} {np.round(across, 1)}")
    return math.degrees(math.atan2(across[1], across[0]))


def objects(names, blender):
    folder = BUILT / "objets"
    folder.mkdir(parents=True, exist_ok=True)
    blender.run("objets.py", GAME, folder, *names)
    for name in names:
        image = Image.open(folder / f"{pathlib.PurePath(name).name}.png")
        yield name, square(glow(image) if name.startswith("magic/") else image.convert("RGBA"))


def book(names):
    """Dessins à l'encre du livre, passés en trait clair."""
    for name in names:
        ink = np.asarray(Image.open(GAME / "textures" / "interface" / "books" / f"{name}.png").convert("RGBA"), np.float32)
        yield name, square(line_art(ink[..., 3] * (1 - ink[..., :3].mean(2) / 255) * 1.5))


def main():
    from affiche import Blender
    parser = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    parser.add_argument("--lanceur", default="", help="commande placée devant l'appel à Blender")
    blender = Blender(parser.parse_args().lanceur)
    makers = {"carte": markers, "competence": skills, "objet": lambda names: objects(names, blender), "livre": book}
    BUILT.mkdir(parents=True, exist_ok=True)
    for kind, make in makers.items():
        targets = {source[kind]: name for name, source in SOURCES.items() if kind in source}
        for key, image in make(list(targets)):
            image.save(BUILT / f"{targets[key]}.png")
        print(f"ICONES {kind} {len(targets)}", flush=True)


if __name__ == "__main__":
    main()
