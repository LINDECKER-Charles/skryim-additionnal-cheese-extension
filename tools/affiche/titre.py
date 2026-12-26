"""Finitions et titre : étalonnage léger, voile sombre sous le texte, composition typographique, exports."""
import pathlib

import numpy as np
from PIL import Image, ImageDraw, ImageFilter, ImageFont

import commun

FONT = pathlib.Path(__file__).resolve().parent / "polices" / "GrenzeGotisch.ttf"      # SIL Open Font License 1.1, voir OFL.txt
TITLE, LINE = "Additional Cheese", "100 real cheeses for Skyrim"
CREAM, HONEY, SOFT = (255, 244, 219), (232, 168, 84), (243, 228, 200)
WEB_LIMIT = 1_500_000


def font(size, weight):
    face = ImageFont.truetype(str(FONT), round(size))
    face.set_variation_by_axes([weight])
    return face


def bloom(image, strength=0.16):
    """Halo doux des flammes et des reflets les plus clairs."""
    small = image.resize((image.width // 4, image.height // 4), Image.LANCZOS)
    bright = Image.fromarray((np.clip(np.asarray(small, np.float32) - 205, 0, None) * 5).clip(0, 255).astype(np.uint8))
    halo = sum(np.asarray(bright.filter(ImageFilter.GaussianBlur(image.width * r)).resize(image.size, Image.BICUBIC), np.float32) for r in (0.004, 0.014))
    base = np.asarray(image, np.float32) / 255
    return Image.fromarray(((1 - (1 - base) * (1 - np.clip(halo / 255 * strength, 0, 1))) * 255).astype(np.uint8))


def vignette(image, strength=0.3):
    ys, xs = np.mgrid[-1:1:image.height * 1j, -1:1:image.width * 1j].astype(np.float32)
    shade = 1 - strength * np.clip((xs ** 2 + ys ** 2) / 2, 0, 1)[..., None] ** 1.5
    return Image.fromarray((np.asarray(image, np.float32) * shade).astype(np.uint8))


def letters(size, draw_text):
    mask = Image.new("L", size)
    draw_text(ImageDraw.Draw(mask))
    return mask


def engrave(image, heading, under, size, top, bottom):
    """Peint deux masques de texte : le titre en or, de top à bottom, et le reste en crème, sur une ombre large puis serrée."""
    both = Image.fromarray(np.maximum(np.asarray(heading), np.asarray(under)))
    for radius, opacity in ((0.03, 0.55), (0.004, 0.6)):                 # lisible sur l'aurore
        shadow = both.filter(ImageFilter.GaussianBlur(size * radius * 8)).point(lambda v: min(255, int(v * 1.5 * opacity)))
        image.paste((6, 10, 26), mask=shadow)
    ramp = np.clip((np.arange(image.height) - top) / (bottom - top), 0, 1)[:, None, None] ** 1.6
    gold = Image.fromarray(np.broadcast_to(np.array(CREAM) * (1 - ramp) + np.array(HONEY) * ramp, (image.height, image.width, 3)).astype(np.uint8))
    image.paste(gold, mask=heading)
    image.paste(SOFT, mask=under)
    return image


def write(image, settings):
    """Pose le titre ; settings = [x, y, largeur] du bloc en fractions d'image, ancré au centre ou à gauche."""
    width, height = image.size
    x, y, span = settings["x"] * width, settings["y"] * height, settings["width"] * width
    left = settings.get("align") == "left"
    rows = settings.get("rows", [TITLE])
    size = 100 * span / max(font(100, 800).getlength(row) for row in rows)
    title, line = font(size, 800), font(size * settings.get("line", 0.34), 500)
    leading, anchor = size * 0.86, "ls" if left else "ms"
    foot = y + leading * (len(rows) - 1)

    def draw_title(d):
        for i, row in enumerate(rows):
            d.text((x, y + i * leading), row, font=title, anchor=anchor, fill=255)

    def draw_line(d):
        d.text((x, foot + size * 0.52), LINE, font=line, anchor=anchor, fill=255)

    heading, under = letters(image.size, draw_title), letters(image.size, draw_line)
    return engrave(image, heading, under, size, y - size * 0.75, foot + size * 0.1)


def save_web(image, path, limit=WEB_LIMIT):
    """JPEG de la meilleure qualité qui tienne sous la limite."""
    for quality in range(92, 60, -2):
        image.save(path, quality=quality, optimize=True, progressive=True)
        if path.stat().st_size < limit:
            break


def export(image, name):
    target, web = commun.ROOT / "dist" / "affiche" / f"{name}.png", commun.ROOT / "docs" / "images" / f"{name}.jpg"
    for path in (target, web):
        path.parent.mkdir(parents=True, exist_ok=True)
    image.save(target, optimize=True)
    light = image.resize((1600, round(1600 * image.height / image.width)), Image.LANCZOS) if image.width > 1600 else image
    save_web(light, web)
    print(f"EXPORTED {target.relative_to(commun.ROOT)} {image.size}, {web.relative_to(commun.ROOT)} {web.stat().st_size // 1024} Ko")


def finish(name, rendered):
    settings = commun.composition(name)["title"]
    return write(vignette(bloom(Image.open(rendered).convert("RGB"))), settings)


def compose(name, rendered):
    export(finish(name, rendered), name)
