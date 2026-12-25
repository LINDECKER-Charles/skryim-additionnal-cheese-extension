"""Planche-contact : aperçus (et première photo de référence) de plusieurs fromages.  python sheet.py <sortie.jpg> [--refs] <id> ..."""
import pathlib
import sys

from PIL import Image, ImageDraw, ImageFont, ImageOps

ROOT = pathlib.Path(__file__).resolve().parent.parent.parent
out, *ids = [a for a in sys.argv[1:] if a != "--refs"]
refs = "--refs" in sys.argv
font, W, H, R = ImageFont.truetype("arial.ttf", 18), 660, 390, 390
columns = 1 if refs else 2
sheet = Image.new("RGB", ((W + (2 * R if refs else 0)) * columns, H * -(-len(ids) // columns)), "black")
for k, cid in enumerate(ids):
    x, y = (k % columns) * W, (k // columns) * H
    preview = ROOT / "work" / "build" / cid / "preview.jpg"
    if preview.exists():
        sheet.paste(Image.open(preview).resize((W, H)), (x, y))
    if refs:
        for i, photo in enumerate(sorted((ROOT / "work" / "refs" / cid).glob("*.jpg"))[:2]):
            sheet.paste(ImageOps.pad(Image.open(photo), (R, H)), (W + i * R, y))
    ImageDraw.Draw(sheet).text((x + 8, y + 6), cid, fill="white", font=font)
sheet.save(out, quality=88)
