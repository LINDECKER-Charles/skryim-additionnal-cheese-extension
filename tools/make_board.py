"""Assemble la planche de validation hors ligne dans dist/planche/ : rendu, photos réelles, fiche et crédits de chaque fromage.

Usage : python tools/make_board.py
"""
import json
import pathlib
import shutil

from PIL import Image, ImageOps

ROOT = pathlib.Path(__file__).resolve().parent.parent
OUT, BUILD = ROOT / "dist" / "planche", ROOT / "work" / "build"
TILE = (420, 300)


def read(path, default):
    return json.loads(path.read_text("utf8")) if path.exists() else default


def strip(files, target):
    """Photos d'un même fromage côte à côte, recadrées au même format."""
    image = Image.new("RGB", (TILE[0] * len(files), TILE[1]))
    for k, file in enumerate(files):
        image.paste(ImageOps.fit(Image.open(file).convert("RGB"), TILE), (k * TILE[0], 0))
    image.save(target, quality=82)


def main():
    if OUT.exists():
        shutil.rmtree(OUT)
    for folder in ("rendu", "photo"):
        (OUT / folder).mkdir(parents=True)
    refs, remarks, excluded = (read(ROOT / "catalog" / f"{name}.json", {}) for name in ("refs", "remarks", "photos_exclues"))
    cards, absent = [], []
    for cheese in read(ROOT / "catalog" / "cheeses.json", []):
        cid = cheese["id"]
        preview, report = BUILD / cid / "preview.jpg", read(BUILD / cid / "report.json", {})
        if not preview.exists():
            absent.append(cid)
            continue
        shutil.copy(preview, OUT / "rendu" / f"{cid}.jpg")
        photos = [p for p in refs.get(cid, []) if p["titre"] not in excluded.get(cid, []) and (ROOT / p["fichier"]).exists()]
        if photos:
            strip([ROOT / p["fichier"] for p in photos], OUT / "photo" / f"{cid}.jpg")
        cards.append({**{k: cheese[k] for k in ("id", "reel", "nom_jeu", "pays", "lait", "silhouette", "dimensions_cm")},
                      "tris": report.get("tris", {}).get("whole", "?"), "remarque": remarks.get(cid, ""), "lien": cheese.get("lien", ""),
                      "photos": [{k: p.get(k, "") for k in ("titre", "page", "auteur", "licence")} for p in photos]})
    data = json.dumps(cards, ensure_ascii=False).replace("</", "<\\/")
    page = (ROOT / "tools" / "board" / "template.html").read_text("utf8").replace("/*DATA*/[]", data)
    (OUT / "index.html").write_text(page, "utf8")
    print(f"{len(cards)} fromages dans {OUT / 'index.html'}" + (f" ; sans rendu : {absent}" if absent else ""))


if __name__ == "__main__":
    main()
