"""Galerie de la page Nexus et du README, dans docs/images/nexus.

python tools/affiche/galerie.py [banniere|coupes|collection|effets|monde|carte ...] [--essai] [--vues <dossier>] [--travail <dossier>] [--lanceur <commande>]

Sans nom, toutes les images. Lit la bibliothèque de fromages d'affiche.py (étape « modeles ») et le catalogue, d'où viennent noms, effets et
chiffres. « monde » assemble des vues déjà rendues, prises dans --vues. Depuis un worktree, la variable CHEESE_DATA désigne le dépôt qui porte
dist/ et work/. Un rendu dont la partition n'a pas changé est repris de --travail.
"""
import argparse
import collections
import hashlib
import json
import math
import pathlib
import re

import numpy as np
from PIL import Image, ImageDraw, ImageEnhance, ImageFilter, ImageOps

import carte
import commun
import icones
import titre
from affiche import Blender

HERE = pathlib.Path(__file__).resolve().parent
OUT = commun.ROOT / "docs" / "images" / "nexus"
HEADER = (1400, 396)
PER_ROW = 7
WIDE = 22                    # au-delà, la meule est montrée entamée plutôt qu'accompagnée de sa part
HEADING, SMALLEST = 250, 18
CREAM, SOFT, AMBER = (255, 246, 226), (214, 196, 166), (245, 196, 81)
NIGHT = (17, 20, 33)


class Catalog:
    def __init__(self, plan):
        read = lambda name: commun.read_json(commun.CATALOG / f"{name}.json")
        food, terroir, translated = read("effets"), read("terroir"), plan["names"]
        sheet = (commun.ROOT / "tools" / "effets" / "template.html").read_text("utf8")
        self.families = {f: re.search(rf"--{f}: (#\w+)", sheet)[1] for f in food["familles"]}      # les teintes de la planche des effets
        self.effects, self.servings, self.measures, self.placements = food["effets"], food["fromages"], read("mesures"), read("placements")
        ids = commun.cheese_ids()
        self.real = {c["id"]: translated.get(c["id"], c["reel"]) for c in read("cheeses")}
        self.names = {i: self.servings[i]["variantes"]["whole"]["nom"] for i in ids}
        self.regions = {r: [i for i in ids if terroir["cheeses"][i]["hold"] == r] for r in terroir["holds"]}

    def models(self, cid, poses):
        """Le fromage entier et sa part, ou la seule meule entamée quand elle est grande."""
        variants, (wide, *_), whole = self.servings[cid]["variantes"], self.measures[cid]["units"], poses.get(cid, [cid])
        if len(whole) > 1 or len(variants) == 1:
            return whole
        if wide > WIDE:
            return [f"{cid}_cut"]
        return [*whole, f"{cid}_piece" if "piece" in variants else f"{cid}_cut"]


class Studio:
    """Rendus Blender, repris tant que ni la partition, ni le code qui la joue, ni la bibliothèque de fromages n'ont changé."""

    def __init__(self, blender, work, draft):
        self.blender, self.work = blender, work
        self.quality = ["--largeur", 960, "--echantillons", 32] if draft else ["--largeur", 1920, "--echantillons", 384]
        work.mkdir(parents=True, exist_ok=True)

    def render(self, name, plan):
        """Image et repères, ramenés à la taille finale."""
        text = json.dumps(plan, ensure_ascii=False, sort_keys=True)
        code = "".join((HERE / f).read_text("utf8") for f in ("presentoir.py", "scene.py", "piles.py", "montagne.py", "decor.py", "matieres.py")).encode()
        state = repr((self.quality, commun.LIBRARY.stat().st_mtime_ns)).encode()
        stamp = hashlib.sha256(text.encode() + code + state).hexdigest()[:10]
        image = self.work / f"{name}_{stamp}.png"
        if not image.exists():
            score, partial = self.work / f"{name}_partition.json", self.work / f"{name}_en_cours.png"
            score.write_text(text, "utf8")
            self.blender.run("presentoir.py", score, partial, *self.quality)
            partial.with_suffix(".json").replace(image.with_suffix(".json"))
            partial.replace(image)
        found, size = commun.read_json(image.with_suffix(".json")), tuple(plan["size"])
        scale = size[0] / found["width"]
        for mark in found["marks"]:
            for key in ("label", "heading"):
                mark[key] = [v * scale for v in mark.get(key, [])]
            mark["models"] = {m: [v * scale for v in box] for m, box in mark["models"].items()}
        picture = Image.open(image)
        return picture if picture.size == size else picture.resize(size, Image.LANCZOS), found["marks"]


class Page:
    """Image en cours de composition."""

    def __init__(self, image):
        self.image = image.convert("RGB")

    def title(self, text, line="", y=96, span=1500, size=92):
        """Titre de l'affiche, centré ; line passe dessous."""
        size = min(size, 100 * span / titre.font(100, 800).getlength(text))
        x, face, small = self.image.width / 2, titre.font(size, 800), titre.font(max(size * 0.4, 30), 500)
        heading = titre.letters(self.image.size, lambda d: d.text((x, y), text, font=face, anchor="ms", fill=255))
        under = titre.letters(self.image.size, lambda d: d.text((x, y + size * 0.52), line, font=small, anchor="ms", fill=255))
        titre.engrave(self.image, heading, under, size, y - size * 0.75, y + size * 0.1)

    def text(self, at, text, size, weight=600, color=CREAM, anchor="mm", span=None, shadow=0.8):
        """Ligne de texte sur une ombre serrée ; rapetisse pour tenir dans span."""
        face = titre.font(size, weight)
        if span and face.getlength(text) > span:
            size *= span / face.getlength(text)
            face = titre.font(size, weight)
        if size < SMALLEST:
            print(f"CHECK texte de {size:.0f} px : {text}")
        self.stamp(titre.letters(self.image.size, lambda d: d.text(at, text, font=face, anchor=anchor, fill=255)), color, shadow)
        return face.getlength(text)

    def icon(self, picture, at, size, shadow=0.8):
        """Icône du jeu, dans ses couleurs, centrée sur at."""
        picture = picture.resize((size, size), Image.LANCZOS)
        corner = round(at[0] - size / 2), round(at[1] - size / 2)
        if shadow:
            halo = Image.new("L", (size + 28, size + 28))
            halo.paste(picture.getchannel("A"), (14, 14))
            halo = halo.filter(ImageFilter.GaussianBlur(4)).point(lambda v: min(255, int(v * 1.6 * shadow)))
            self.image.paste((8, 6, 8), (corner[0] - 14, corner[1] - 12), halo)
        self.image.paste(picture, corner, picture)

    def medal(self, picture, at, radius, color):
        """Icône d'effet sur un fond de nuit cerclé de la teinte de sa famille."""
        self.disc(at, radius, color)
        self.disc(at, radius - 3, NIGHT)
        self.icon(picture, at, round(radius * 1.62), 0)

    def stamp(self, mask, color, shadow):
        box = mask.getbbox()
        if not box:
            return
        x0, y0, x1, y1 = max(box[0] - 14, 0), max(box[1] - 14, 0), min(box[2] + 14, mask.width), min(box[3] + 14, mask.height)
        mask = mask.crop((x0, y0, x1, y1))
        if shadow:
            self.image.paste((8, 6, 8), (x0, y0 + 2), mask.filter(ImageFilter.GaussianBlur(3)).point(lambda v: min(255, int(v * 1.8 * shadow))))
        self.image.paste(color, (x0, y0), mask)

    def disc(self, at, radius, color):
        """Pastille lissée : dessinée quatre fois trop grande."""
        side = round(radius * 2)
        mask = Image.new("L", (side * 4, side * 4))
        ImageDraw.Draw(mask).ellipse((0, 0, side * 4 - 1, side * 4 - 1), fill=255)
        self.image.paste(color, (round(at[0] - radius), round(at[1] - radius)), mask.resize((side, side), Image.LANCZOS))

    def bar(self, at, length, thick, color):
        """Barre à bout arrondi, posée sur sa ligne de départ."""
        mask = Image.new("L", (round(length) * 4, thick * 4))
        ImageDraw.Draw(mask).rounded_rectangle((0, 0, mask.width - 1, mask.height - 1), thick * 2 - 2, fill=255, corners=(False, True, True, False))
        self.image.paste((9, 9, 14), (round(at[0]) - 2, round(at[1]) - 2, round(at[0] + length) + 2, round(at[1]) + thick + 2))
        self.image.paste(color, (round(at[0]), round(at[1])), mask.resize((round(length), thick), Image.LANCZOS))

    def save(self, name, draft):
        path = (draft or OUT) / f"{name}.jpg"
        path.parent.mkdir(parents=True, exist_ok=True)
        titre.save_web(self.image, path)
        print(f"EXPORTED {path.name} {self.image.size} {path.stat().st_size // 1024} Ko", flush=True)


def wrap(text, face, span):
    """Coupe un texte en lignes, de longueurs aussi égales que possible."""
    lines = fill(text, face, span)
    while len(fill(text, face, span - 6)) == len(lines) > 1:
        span -= 6
    return fill(text, face, span)


def fill(text, face, span):
    lines = [""]
    for word in text.split():
        joined = f"{lines[-1]} {word}".strip()
        if face.getlength(joined) <= span:
            lines[-1] = joined
        else:
            lines.append(word)
    return lines


def dim(image, strength):
    return Image.fromarray((np.asarray(image.convert("RGB"), np.float32) * strength).astype(np.uint8))


class Gallery:
    def __init__(self, plan, studio, views, draft):
        self.plan, self.studio, self.views, self.draft = plan, studio, views, draft
        self.catalog, self.icons, self.size = Catalog(plan), icones.load(160), tuple(plan["size"])

    def horizon(self, name):
        image, _ = self.studio.render(name, {"kind": "horizon", "size": self.size, "frame": self.plan["horizons"][name]})
        return image

    def over_horizon(self, stand, name, blur=3, light=1.0):
        """Présentoir posé devant le ciel de l'affiche, un peu flou comme un arrière-plan."""
        page = dim(self.horizon(name), light).filter(ImageFilter.GaussianBlur(blur)).convert("RGBA")
        page.alpha_composite(stand.convert("RGBA"))
        return titre.vignette(titre.bloom(page.convert("RGB"), 0.1), 0.22)

    def banner(self):
        """L'image principale et l'en-tête : la bannière de l'affiche, telle quelle, réduite puis recadrée."""
        source = Image.open(commun.DATA / "dist" / "affiche" / "banniere.png").convert("RGB")
        Page(source.resize(self.size, Image.LANCZOS)).save("1-additional-cheese", self.draft)
        width, height, top = source.width, round(source.width * HEADER[1] / HEADER[0]), round(source.height * 0.012)
        Page(source.crop((0, top, width, top + height)).resize(HEADER, Image.LANCZOS)).save("header", self.draft)

    def cuts(self):
        plan = self.plan["cuts"]
        image, marks = self.studio.render("coupes", {"kind": "table", "size": self.size, **{k: plan[k] for k in ("frame", "stage", "items")}})
        page = Page(titre.vignette(titre.bloom(image.convert("RGB"))))
        total = sum(len(self.catalog.servings[i]["variantes"]) for i in self.catalog.names)
        page.title(plan["title"], f"{len(self.catalog.names)} cheeses, {total} items")
        for cid in plan["cheeses"]:
            boxes = [box for m in marks for model, box in m["models"].items() if model in (cid, f"{cid}_cut", f"{cid}_piece")]
            x = (min(b[0] for b in boxes) + max(b[2] for b in boxes)) / 2
            page.text((x, plan["names_at"]), self.catalog.names[cid], 40, 700)
            page.text((x, plan["names_at"] + 40), self.catalog.real[cid], 30, 500, SOFT)
        page.save(plan["name"], self.draft)

    def label(self, cid):
        """Largeur qu'il faut à l'étiquette d'un fromage."""
        return min(max(titre.font(24, 650).getlength(self.catalog.names[cid]), titre.font(21, 500).getlength(self.catalog.real[cid])) + 8, 236)

    def cell(self, cid):
        return {"models": self.catalog.models(cid, self.plan["poses"]), "label": self.label(cid)}

    def tag(self, page, mark, cid):
        """Étiquette du bandeau : le nom en jeu, et dessous le vrai fromage."""
        x0, y0, x1, y1 = mark["label"]
        page.text(((x0 + x1) / 2, y0 + (y1 - y0) * 0.33), self.catalog.names[cid], 24, 650, span=x1 - x0 - 10)
        page.text(((x0 + x1) / 2, y0 + (y1 - y0) * 0.73), self.catalog.real[cid], 21, 500, SOFT, span=x1 - x0 - 10)

    def collection(self):
        for board in self.plan["collection"]:
            rows, order, headings = [], [], {}
            for region in board["regions"]:
                members = sorted(self.catalog.regions[region], key=lambda i: -self.catalog.measures[i]["units"][2])
                count = math.ceil(len(members) / PER_ROW)
                for k in range(count):
                    shelf = members[len(members) * k // count:len(members) * (k + 1) // count]
                    if not k:
                        headings[len(order)] = region
                    rows.append({"heading": HEADING, "cells": [self.cell(i) for i in shelf]})
                    order += shelf
            image, marks = self.studio.render(board["name"], {"kind": "stand", "size": self.size, "band": 0.135, "rows": rows})
            page = Page(self.over_horizon(image, "crete"))
            page.title(board["title"], y=100, size=88)
            for index, (cid, mark) in enumerate(zip(order, marks, strict=True)):
                self.tag(page, mark, cid)
                if index in headings:
                    self.heading(page, mark, headings[index])
            page.save(board["name"], self.draft)

    def heading(self, page, mark, region):
        x, top, _, bottom = mark["heading"]
        middle, name, center = (max(top, 150) + bottom) / 2, self.plan["regions"][region], x + (HEADING - 20) / 2
        page.icon(self.icons[f"r-{region}"], (center, middle - 44), 92)
        lines = wrap(name, titre.font(38, 750), HEADING - 30)
        for k, line in enumerate(lines):
            page.text((center, middle + 24 + 34 * k), line, 38, 750, span=HEADING - 24)
        page.text((center, middle + 24 + 34 * len(lines)), f"{len(self.catalog.regions[region])} cheeses", 24, 500, SOFT)

    def effects(self):
        plan, catalog = self.plan["effects"], self.catalog
        combinations = {tuple(sorted(e["effet"] for e in s["variantes"]["whole"]["effets"])) for s in catalog.servings.values()}
        rows = [{"cells": [{"models": catalog.models(i, self.plan["poses"]), "label": 420} for i in plan["examples"]]}]
        image, marks = self.studio.render("effets", {"kind": "stand", "size": self.size, "band": plan["band"], "foot": plan["foot"], "rows": rows})
        page = Page(self.over_horizon(image, "sommet", 14, 0.62))
        page.title(plan["title"].format(effects=len(catalog.effects), combinations=len(combinations)))
        columns, left, top, pitch = plan["columns"], 70, 160, 80
        wide = (self.size[0] - 2 * left) / columns
        for index, (key, effect) in enumerate(sorted(catalog.effects.items(), key=lambda e: list(catalog.families).index(e[1]["famille"]))):
            x, y = left + wide * (index % columns), top + pitch * (index // columns) + 30
            page.medal(self.icons[key], (x + 32, y), 35, catalog.families[effect["famille"]])
            lines = wrap(effect["nom"], titre.font(25, 600), wide - 84)
            for k, line in enumerate(lines):
                page.text((x + 78, y + (k - (len(lines) - 1) / 2) * 25), line, 25, 600, anchor="lm", span=wide - 84)
        for cid, mark in zip(plan["examples"], marks, strict=True):
            self.tag(page, mark, cid)
            self.example(page, mark, cid)
        page.save(plan["name"], self.draft)

    def example(self, page, mark, cid):
        """Les effets du fromage entier, mot pour mot comme dans le jeu."""
        x0, _, x1, y = mark["label"]
        face, told = titre.font(24, 500), []
        for given in self.catalog.servings[cid]["variantes"]["whole"]["effets"]:
            effect = self.catalog.effects[given["effet"]]
            text = effect["description"].replace("<mag>", str(given.get("magnitude", ""))).replace("<dur>", str(given.get("duree", ""))).replace("<", "").replace(">", "")
            told.append((given["effet"], self.catalog.families[effect["famille"]], wrap(text, face, x1 - x0 - 110)))
        left, y = (x0 + x1 - max(face.getlength(line) for *_, lines in told for line in lines) - 56) / 2, y + 44
        for key, color, lines in told:
            middle = y + 13 * (len(lines) - 1)
            page.medal(self.icons[key], (left + 22, middle), 28, color)
            for line in lines:
                page.text((left + 62, y), line, 24, 500, anchor="lm")
                y += 26
            y += 24

    def world(self):
        for plan in self.plan["world"]:
            self.scenes(plan, commun.read_json(commun.CATALOG / f"{plan.get('placements', 'placements')}.json"))

    def scenes(self, plan, placements):
        """Six vues dans les décors du jeu ; places limite le total annoncé à ces types de lieux."""
        catalog, total = self.catalog, sum(p["place"] in plan.get("places", [p["place"]]) for p in placements)
        page = Page(titre.vignette(dim(self.horizon("sommet").convert("RGB").filter(ImageFilter.GaussianBlur(14)), 0.55)))
        page.title(plan["title"].format(count=f"{total:,}"), plan["line"])
        wide, tall, gap, columns = 600, 369, 24, 3
        left, top = (self.size[0] - columns * wide - (columns - 1) * gap) / 2, 176
        for index, view in enumerate(plan["views"]):
            if gone := set(view["cheeses"]) - {p["cheese"] for p in placements if p["cell"] == view["cell"]}:
                raise SystemExit(f"{view['file']} : plus posé dans cette cellule, vue à refaire : {', '.join(sorted(gone))}")
            x, y = round(left + (wide + gap) * (index % columns)), top + (tall + 82) * (index // columns)
            photo = Image.open(self.views / view["file"]).convert("RGB")
            photo = photo.crop([round(s * photo.size[i % 2]) for i, s in enumerate(view.get("box", (0, 0, 1, 1)))])
            photo = ImageEnhance.Color(photo).enhance(1.12)
            level = np.asarray(photo, np.float32) / 255 * view["light"]
            lifted = 255 * level * (1 + level / 1.7 ** 2) / (1 + level)      # Reinhard : éclaircit sans brûler les pâtes blanches
            page.image.paste((9, 9, 14), (x - 3, y - 3, x + wide + 3, y + tall + 3))
            page.image.paste(ImageOps.fit(Image.fromarray(lifted.clip(0, 255).astype(np.uint8)), (wide, tall), Image.LANCZOS), (x, y))
            page.text((x + wide / 2, y + tall + 24), view["caption"], 29, 700, span=wide)
            page.text((x + wide / 2, y + tall + 53), " · ".join(catalog.names[i] for i in view["cheeses"]), 22, 500, SOFT, span=wide)
        page.save(plan["name"], self.draft)

    def atlas(self):
        """Où les fromages sont posés, puis où ils se vendent : une pastille par lieu, les totaux par châtellerie."""
        placed, placements = self.plan["atlas"]["placed"], self.catalog.placements
        counts = carte.tally(placements)
        self.chart(placed, {"count": f"{len(placements):,}", "places": len(counts)}, counts, collections.Counter(p["hold"] for p in placements))

        sold, sellers = self.plan["atlas"]["sold"], commun.read_json(commun.CATALOG / "marchands.json")["marchands"]
        known, camps, towns = {place["name"]: place for place in carte.places()}, set(), collections.Counter()
        for seller in sellers:
            stops = [sold["towns"][stop] for stop in seller["lieu"].split(" et ") if stop in sold["towns"]]
            if seller["type"] == "caravane":
                camps.update(stops)
            elif seller["terroir"] != "itinerant":
                towns.update(stops)
        kinds = collections.Counter(seller["type"] for seller in sellers)
        self.chart(sold, {"count": len(sellers), "patched": sum("JK's" in s["nom"] for s in sellers), **kinds},
                   [(known[town], count) for town, count in towns.most_common()], collections.Counter(s["terroir"] for s in sellers), camps)

    def chart(self, plan, facts, counts, totals, camps=()):
        page, crests = Page(Image.new("RGB", self.size)), {city: self.icons[f"r-{hold}"] for city, hold in self.plan["cities"].items()}
        grounds = self.grounds(page, self.plan["atlas"]["maps"])
        page.title(plan["title"].format(**facts), plan["line"].format(**facts), y=92, span=1240, size=84)
        for world, ground in grounds.items():
            items = [(place["name"], place["at"], count) for place, count in counts if place["world"] == world]
            carte.spots(page, ground, items, plan["unit"], plan["named"], crests, camps, self.icons["r-caravane"])
        names = {**self.plan["regions"], "itinerant": plan.get("road")}
        self.ranking(page, plan["panel"], [(self.icons[f"r-{'caravane' if hold == 'itinerant' else hold}"], names[hold], n) for hold, n in totals.most_common()])
        self.scale(page, plan, facts)
        page.save(plan["name"], self.draft)

    def grounds(self, page, maps):
        """Le relief de chaque monde, Solstheim en médaillon."""
        grounds = {}
        for world, spot in maps.items():
            ground = grounds[world] = carte.Map(world, spot["box"], spot["center"], spot["scale"])
            x0, y0, x1, y1 = ground.box
            if world != "tamriel":
                page.image.paste((9, 9, 14), (x0 - 3, y0 - 3, x1 + 3, y1 + 3))
            page.image.paste(titre.vignette(ground.relief(spot["light"]), 0.35), (x0, y0))
            if "name" in spot:
                page.text((x0 + 16, y0 + 24), spot["name"], 26, 700, anchor="lm")
        return grounds

    def ranking(self, page, panel, rows):
        """Barres horizontales, une seule teinte : icône, nom, longueur, nombre."""
        left, top, right, step = panel["left"], panel["top"], panel["right"], panel["step"]
        largest = max(count for *_, count in rows)
        for index, (icon, name, count) in enumerate(rows):
            y = top + step * index
            page.icon(icon, (left + 24, y + 2), 50)
            page.text((left + 62, y - 11), name, 26, 700, anchor="lm")
            page.text((right, y - 11), str(count), 26, 700, anchor="rm")
            page.bar((left + 62, y + 9), (right - left - 62) * count / largest, 8, AMBER)

    def scale(self, page, plan, facts):
        """Légende des tailles, et la note qui l'accompagne."""
        x, y, legend = 44, 1008, plan["legend"]
        for count in legend["sizes"]:
            r = carte.radius(count, plan["unit"])
            x += r
            page.disc((x, y - r), r + 2, carte.RIM)
            page.disc((x, y - r), r, carte.DOT)
            page.text((x, y + 20), str(count), 22, 600)
            x += r + 26
        page.text((44, y + 50), legend["text"].format(**facts), 22, 600, anchor="lm")
        if "tent" in legend:
            page.icon(self.icons["r-caravane"], (58, y - 104), 36)
            page.text((82, y - 104), legend["tent"], 22, 600, anchor="lm")


def main():
    steps = {"banniere": Gallery.banner, "coupes": Gallery.cuts, "collection": Gallery.collection, "effets": Gallery.effects, "monde": Gallery.world, "carte": Gallery.atlas}
    parser = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    parser.add_argument("images", nargs="*", metavar="image", help=", ".join(steps))
    parser.add_argument("--essai", action="store_true", help="rendus rapides ; les images vont dans --travail")
    parser.add_argument("--travail", type=pathlib.Path, default=commun.DATA / "dist" / "affiche" / "galerie", help="rendus intermédiaires")
    parser.add_argument("--vues", type=pathlib.Path, help="dossier des vues dans les décors du jeu")
    parser.add_argument("--fils", type=int, default=0, help="fils de calcul de Blender")
    parser.add_argument("--lanceur", default="", help="commande placée devant chaque appel à Blender")
    args = parser.parse_args()
    if unknown := set(args.images) - set(steps):
        parser.error(f"inconnu : {', '.join(sorted(unknown))}")
    chosen = args.images or list(steps)
    if "monde" in chosen and not args.vues:
        parser.error("« monde » demande --vues")
    work = args.travail.resolve()
    studio = Studio(Blender(args.lanceur, args.fils), work, args.essai)
    gallery = Gallery(commun.read_json(HERE / "compositions" / "galerie.json"), studio, args.vues, work / "essais" if args.essai else None)
    for name in chosen:
        steps[name](gallery)


if __name__ == "__main__":
    main()
