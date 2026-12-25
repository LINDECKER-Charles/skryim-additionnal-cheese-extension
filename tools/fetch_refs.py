"""Collecte des photos de référence libres (Wikipédia et Wikimedia Commons) pour chaque fromage du catalogue.

Les images vont dans work/refs/<id>/ (jamais versionnées) ; seul le manifeste catalog/refs.json l'est.
Découverte par les pages publiques, l'API ne sert qu'aux licences, par lots de 50 : elle n'accorde aux clients
anonymes qu'une requête toutes les 40 s environ. Une relance reprend là où la collecte s'est arrêtée.
Usage : python tools/fetch_refs.py [id ...]
"""
import hashlib
import html
import io
import json
import pathlib
import re
import sys
import time
import urllib.error
import urllib.parse
import urllib.request
from concurrent.futures import ThreadPoolExecutor

from PIL import Image

ROOT = pathlib.Path(__file__).resolve().parent.parent
REFS, MANIFEST = ROOT / "work" / "refs", ROOT / "catalog" / "refs.json"
EXCLUDED = ROOT / "catalog" / "photos_exclues.json"      # titres jugés hors sujet, par fromage
AGENT = {"User-Agent": "cheese-ref-fetcher/1.0 (non-commercial reference board)"}
PER_CHEESE, WIDTH, BATCH = 2, 960, 13
FILE = re.compile(r'href="(?:(?:https?:)?//[^/"]+)?/wiki/[^":/]+:([^"?#]+\.jpe?g)"', re.I)
CATEGORY = re.compile(r'commons\.wikimedia\.org/wiki/(Category:[^"?#]+)"')
SKIP = re.compile(r"(\bmap\b|karte|carte|mapa|logo|flag|icon|commons|coat|blason|wappen|question|edit|symbol|portal|crystal|nuvola|disambig|folder|label|diagram|principales aoc|locator|location|région|province)", re.I)


class Host:
    """Accès espacé à un hôte, un appel à la fois, qui respecte Retry-After."""

    def __init__(self, delay):
        self.delay, self.next = delay, 0.0

    def get(self, url):
        for _ in range(8):
            time.sleep(max(0.0, self.next - time.time()))
            self.next = time.time() + self.delay
            try:
                with urllib.request.urlopen(urllib.request.Request(url, headers=AGENT), timeout=30) as r:
                    return r.read()
            except urllib.error.HTTPError as e:
                if e.code not in (429, 503):
                    raise
                pause = min(int(e.headers.get("Retry-After") or 10), 90) + 2
                print(f"   {e.code}, pause de {pause} s : {url[:90]}", flush=True)
                self.next = time.time() + pause
        raise RuntimeError(f"débit refusé : {url[:110]}")


PAGES, FILES, API = Host(1.2), Host(4.0), Host(2.0)      # cadences acceptées, mesurées en décembre 2026


def page(host, title):
    try:
        return PAGES.get(f"https://{host}/wiki/{urllib.parse.quote(title.replace(' ', '_'), safe=':/(),')}").decode("utf8", "replace")
    except urllib.error.HTTPError:
        return ""


def files_in(markup):
    names = [urllib.parse.unquote(html.unescape(n)).replace("_", " ") for n in FILE.findall(markup)]
    return [n for n in dict.fromkeys(names) if not SKIP.search(n)]


def discover(cheese):
    """Noms de fichiers Commons, photos de catégorie et d'article alternées."""
    articles, categories = [], []
    for ref in cheese["wikipedia"]:
        lang, title = ref.split(":", 1)
        if title.startswith("Liste"):
            continue
        markup = page(f"{lang}.wikipedia.org", title)
        articles += files_in(markup)[:2]
        categories += [urllib.parse.unquote(html.unescape(c)) for c in CATEGORY.findall(markup)]
    if not categories:
        categories = [f"Category:{ref.split(':', 1)[1]}" for ref in cheese["wikipedia"][:1]]
    members = [f for c in list(dict.fromkeys(categories))[:2] for f in files_in(page("commons.wikimedia.org", c))[:PER_CHEESE + 3]]
    return list(dict.fromkeys(articles + members))[:PER_CHEESE + 4]


def download(name):
    key = name.replace(" ", "_")
    digest = hashlib.md5(key.encode()).hexdigest()
    tail = f"{digest[0]}/{digest[:2]}/{urllib.parse.quote(key)}"
    for url in (f"https://thumb.wikimedia.org/wikipedia/commons/thumb/{tail}/{WIDTH}px-{urllib.parse.quote(key)}", f"https://upload.wikimedia.org/wikipedia/commons/{tail}"):
        try:
            image = Image.open(io.BytesIO(FILES.get(url))).convert("RGB")
            image.thumbnail((WIDTH, WIDTH))
            return image
        except (urllib.error.HTTPError, OSError):
            continue
    return None


def search(cheese, tries=4):
    """Recherche plein texte sur Commons, pour les fromages sans article illustré. Souvent saturée : on insiste un peu."""
    terms = cheese.get("recherche") or re.sub(r"\s*\(.*?\)", "", cheese["reel"]) + " cheese"
    query = urllib.parse.urlencode(dict(action="query", format="json", formatversion=2, list="search", srnamespace=6, srlimit=8, srsearch=terms + " filetype:bitmap"))
    for _ in range(tries):
        answer = json.loads(API.get("https://commons.wikimedia.org/w/api.php?" + query))
        if "error" not in answer:
            names = [h["title"].split(":", 1)[1] for h in answer["query"]["search"]]
            return [n for n in names if re.search(r"\.jpe?g$", n, re.I) and not SKIP.search(n)]
        API.next = time.time() + 45
    print(f"   recherche refusée pour {cheese['id']} : {answer['error']['code']}", flush=True)
    return []


def add_photo(cid, photos, names):
    """Télécharge la prochaine photo exploitable et retire de la file les noms consommés."""
    while names:
        name = names.pop(0)
        image = download(name)
        if image is None or min(image.size) < 180:
            continue
        taken = {p["fichier"] for p in photos}
        file = next(f for k in range(99) if (f := REFS / cid / f"{k:02d}.jpg").relative_to(ROOT).as_posix() not in taken)
        file.parent.mkdir(parents=True, exist_ok=True)
        image.save(file, quality=88)
        photos.append(dict(titre=name.rsplit(".", 1)[0], page=f"https://commons.wikimedia.org/wiki/File:{urllib.parse.quote(name.replace(' ', '_'))}", fichier=file.relative_to(ROOT).as_posix()))
        return


def text(value):
    return html.unescape(re.sub(r"<[^>]+>", "", value or "")).strip()


def add_licences(manifest):
    """Auteur et licence des photos qui n'en ont pas encore."""
    missing = {p["page"].rsplit("/", 1)[1]: p for photos in manifest.values() for p in photos if "licence" not in p}
    titles = list(missing)
    for i in range(0, len(titles), 50):
        query = urllib.parse.urlencode(dict(action="query", format="json", formatversion=2, prop="imageinfo", iiprop="extmetadata", iiextmetadatafilter="Artist|LicenseShortName",
                                            titles="|".join(urllib.parse.unquote(t).replace("_", " ") for t in titles[i:i + 50])))
        for found in json.loads(API.get("https://commons.wikimedia.org/w/api.php?" + query))["query"]["pages"]:
            meta = (found.get("imageinfo") or [{}])[0].get("extmetadata", {})
            photo = missing.get(urllib.parse.quote(found["title"].replace(" ", "_"), safe=":").replace("File%3A", "File:"))
            if photo and meta:
                photo["auteur"], photo["licence"] = text(meta.get("Artist", {}).get("value"))[:120], text(meta.get("LicenseShortName", {}).get("value"))
        save(manifest)


def save(manifest):
    MANIFEST.write_text(json.dumps(manifest, ensure_ascii=False, indent=1, sort_keys=True), "utf8")


def main():
    catalogue = json.loads((ROOT / "catalog" / "cheeses.json").read_text("utf8"))
    manifest = json.loads(MANIFEST.read_text("utf8")) if MANIFEST.exists() else {}
    excluded = json.loads(EXCLUDED.read_text("utf8")) if EXCLUDED.exists() else {}
    for c in catalogue:
        manifest[c["id"]] = [p for p in manifest.get(c["id"], []) if p["titre"] not in excluded.get(c["id"], [])]
    turns = [c for k in range(BATCH) for c in catalogue[k::BATCH]]      # chaque lot de travail reçoit des photos dès le début
    todo = [c for c in turns if (c["id"] in sys.argv[1:] if sys.argv[1:] else len(manifest[c["id"]]) < PER_CHEESE)]

    def fresh(cid, names):
        known = {p["titre"] for p in manifest[cid]} | set(excluded.get(cid, []))
        return [n for n in dict.fromkeys(names) if n.rsplit(".", 1)[0] not in known]

    empty = [c for c in todo if not manifest[c["id"]]]
    for c in empty:      # d'abord ceux qui n'ont rien : recherche ciblée
        names = fresh(c["id"], c.get("photos", []) + discover(c)) or fresh(c["id"], search(c))
        print(f"{c['id']}, candidats : {names}", flush=True)
        while names and len(manifest[c["id"]]) < PER_CHEESE:
            add_photo(c["id"], manifest[c["id"]], names)
        save(manifest)
    print("sans photo :", [c["id"] for c in empty if not manifest[c["id"]]], flush=True)
    for c in todo:
        photos = manifest[c["id"]]
        if len(photos) < PER_CHEESE and c not in empty:
            add_photo(c["id"], photos, fresh(c["id"], c.get("photos", []) + discover(c)))
            save(manifest)
    add_licences(manifest)
    print("moins de 2 photos :", [c["id"] for c in catalogue if len(manifest.get(c["id"], [])) < 2])


if __name__ == "__main__":
    main()
