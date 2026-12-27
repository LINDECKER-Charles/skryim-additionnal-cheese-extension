"""Assemble la page des effets, un seul fichier hors ligne : vignettes, icônes, polices et valeurs du catalogue.

Usage : python tools/effets/make_effects.py [--previews work/build] [--icons work/icones] [--out dist/effets/index.html]

Les icônes des effets et des régions sont celles du jeu, construites par tools/affiche/icones.py.
"""
import argparse
import base64
import io
import json
import pathlib
from concurrent.futures import ProcessPoolExecutor

import numpy as np
from PIL import Image

HERE = pathlib.Path(__file__).resolve().parent
ROOT = HERE.parent.parent
VARIANTS = ("whole", "cut", "piece")
NICHE = np.array([122, 118, 117], np.float32)      # teinte du fond des rendus, reprise par la niche de la page
THUMB, MARGIN, FEATHER = (280, 176), 14, 18
ICON = 96


def read(name):
    return json.loads((ROOT / "catalog" / f"{name}.json").read_text("utf8"))


def data_uri(content, mime):
    return f"data:{mime};base64,{base64.b64encode(content).decode()}"


def cheese_mask(pixels, background):
    """Pixels de fromage. L'ombre portée garde la teinte du fond : seuls comptent un écart de teinte, un éclat ou un noir franc."""
    shade = pixels.sum(2, keepdims=True) / background.sum()
    light = (pixels - background).mean(2)
    return (np.abs(pixels - background * shade).max(2) > 9) | (light > 14) | (light < -75)


def split(mask, count):
    """Bornes horizontales des modèles : les colonnes les plus vides entre deux fromages posés côte à côte."""
    filled = np.convolve(mask.sum(0), np.ones(5) / 5, "same")
    columns = np.where(filled > 3)[0]
    first, last = columns[0], columns[-1]
    filled[:first + 40] = filled[last - 40:] = np.inf
    edges = []
    for _ in range(count - 1):
        start = end = int(np.argmin(filled))
        while filled[end + 1] <= filled[start] + 1:
            end += 1
        edges.append((start + end) // 2)
        filled[max(0, start - 50):end + 50] = np.inf
    return [first, *sorted(edges), last]


def crop(pixels, mask, left, right, background):
    """Un modèle recadré sur le fond de la niche, bords fondus pour qu'aucune ombre ne soit tranchée."""
    inside = mask[:, left:right]
    rows, columns = np.where(inside.sum(1) > 3)[0], np.where(inside.sum(0) > 3)[0]
    top, bottom = max(rows[0] - MARGIN, 0), min(rows[-1] + 2 * MARGIN, pixels.shape[0])
    start, stop = left + max(columns[0] - MARGIN, 0), min(left + columns[-1] + MARGIN, right)
    tile = pixels[top:bottom, start:stop] * (NICHE / background)
    height, width = tile.shape[:2]
    across, down = (np.minimum(np.arange(n), np.arange(n)[::-1]) / FEATHER for n in (width, height))
    ground = 1 - inside[top:bottom, start - left:stop - left]
    fade = 1 - np.clip(np.minimum(down[:, None], across), 0, 1)
    tile += (NICHE - tile) * (fade * ground)[..., None]
    image = Image.fromarray(np.clip(tile, 0, 255).astype(np.uint8))
    scale = min(THUMB[0] / width, THUMB[1] / height)
    image = image.resize((round(width * scale), round(height * scale)), Image.LANCZOS)
    buffer = io.BytesIO()
    image.save(buffer, "WEBP", quality=80, method=6)
    return data_uri(buffer.getvalue(), "image/webp")


def thumbnails(preview, variants):
    pixels = np.asarray(Image.open(preview).convert("RGB")).astype(np.float32)
    background = np.median(np.concatenate([pixels[:12].reshape(-1, 3), pixels[-12:].reshape(-1, 3)]), 0)
    mask = cheese_mask(pixels, background)
    edges = split(mask, len(variants))
    return {v: crop(pixels, mask, a, b, background) for v, a, b in zip(variants, edges, edges[1:])}


def icons(folder, effects, holds):
    """Une classe CSS par effet et par région ; refuse celui qui n'a pas d'icône."""
    names = [*effects, *(f"r-{h}" for h in holds)]
    if missing := [n for n in names if not (folder / f"{n}.png").exists()]:
        raise SystemExit(f"Icônes à construire (python tools/affiche/icones.py) : {', '.join(missing)}")
    rules = []
    for name in names:
        buffer = io.BytesIO()
        Image.open(folder / f"{name}.png").convert("RGBA").resize((ICON, ICON), Image.LANCZOS).save(buffer, "WEBP", quality=85, method=6)
        rules.append(f".j-{name} {{ background-image: url({data_uri(buffer.getvalue(), 'image/webp')}); }}")
    return "\n".join(rules)


def main():
    parser = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    parser.add_argument("--previews", type=pathlib.Path, default=ROOT / "work" / "build")
    parser.add_argument("--icons", type=pathlib.Path, default=ROOT / "work" / "icones")
    parser.add_argument("--out", type=pathlib.Path, default=ROOT / "dist" / "effets" / "index.html")
    args = parser.parse_args()

    food, terroir, sheets = read("effets"), read("terroir"), read("cheeses")
    pictures = icons(args.icons, food["effets"], terroir["holds"])
    servings = {s["id"]: food["fromages"][s["id"]] for s in sheets}
    order = {cid: [v for v in VARIANTS if v in servings[cid]["variantes"]] for cid in servings}
    with ProcessPoolExecutor(4) as pool:
        images = dict(zip(order, pool.map(thumbnails, [args.previews / c / "preview.jpg" for c in order], order.values(), chunksize=5)))

    data = {
        "familles": food["familles"],
        "effets": {k: {f: e[f] for f in ("famille", "libelle", "affichage")} for k, e in food["effets"].items()},
        "regions": {k: h["nom"] for k, h in terroir["holds"].items()},
        "fromages": [{
            "id": s["id"], "reel": s["reel"], "clin": servings[s["id"]]["clin"],
            "region": terroir["cheeses"][s["id"]]["hold"], "rarete": terroir["cheeses"][s["id"]]["rarete"],
            "variantes": {v: {**servings[s["id"]]["variantes"][v], "image": images[s["id"]][v]} for v in order[s["id"]]},
        } for s in sheets],
    }
    page = (HERE / "template.html").read_text("utf8").replace("<!--ICONES-->", (HERE / "icons.svg").read_text("utf8")).replace("/*ICONES DU JEU*/", pictures)
    for font in ("titre", "texte", "texte-gras"):
        page = page.replace(f"/*{font}*/", data_uri((HERE / "fonts" / f"{font}.woff2").read_bytes(), "font/woff2"))
    page = page.replace("/*DATA*/{}", json.dumps(data, ensure_ascii=False).replace("</", "<\\/"))
    args.out.parent.mkdir(parents=True, exist_ok=True)
    args.out.write_text(page, "utf8", newline="\n")
    print(f"{len(sheets)} fromages, {len(food['effets'])} effets, {args.out.stat().st_size / 1e6:.1f} Mo : {args.out}")


if __name__ == "__main__":
    main()
