"""Chaîne complète : specs → NIF + textures + aperçus, en processus parallèles.

python tools/cheesegen/build.py [id ...] [--jobs 6] [--dds] [--force] [--no-preview]
La géométrie n'est refaite que si la forme, la coupe ou les accessoires ont changé.
Tant que Skyrim tourne, aucun calcul ne démarre : tout attend la fermeture du jeu.
"""
import argparse
import hashlib
import json
import msvcrt
import os
import pathlib
import subprocess
import sys
import time
from concurrent.futures import ThreadPoolExecutor
from contextlib import contextmanager

HERE = pathlib.Path(__file__).resolve().parent
sys.path.insert(0, str(HERE))
import textures  # noqa: E402

ROOT = HERE.parent.parent
WORK, DATA, SPECS = ROOT / "work" / "build", ROOT / "dist" / "Data", ROOT / "catalog" / "specs"
NAMESPACE = "additionalcheese"
TEMPLATE = ROOT / "work" / "template" / "cheesewheel01a.nif"
TOOLKIT = json.loads(pathlib.Path(os.environ["LOCALAPPDATA"], "SkyrimAIToolkit", "toolkit.json").read_text("utf-8-sig"))
GEOMETRY_KEYS = ("shape", "cut", "extras", "gloss", "game_size", "uv_angle")


SLOTS = {"cpu": 14, "gpu": 3}
GAME, GAME_CHECK = "SkyrimSE.exe", 15      # secondes entre deux vérifications
seen = {"at": 0.0, "running": False}


def game_running():
    if time.time() - seen["at"] > GAME_CHECK:
        listing = subprocess.run(["tasklist", "/NH", "/FI", f"IMAGENAME eq {GAME}"], capture_output=True, text=True, errors="replace").stdout
        seen.update(at=time.time(), running=GAME.lower() in listing.lower())
    return seen["running"]


@contextmanager
def slot(kind):
    """Créneau de calcul commun à toutes les invocations de build.py : plusieurs peuvent tourner sans saturer la machine."""
    folder = WORK / ".slots"
    folder.mkdir(parents=True, exist_ok=True)
    while True:
        for n in range(0 if game_running() else SLOTS[kind]):
            handle = open(folder / f"{kind}{n}", "w")
            try:
                msvcrt.locking(handle.fileno(), msvcrt.LK_NBLCK, 1)
            except OSError:
                handle.close()
                continue
            try:
                yield
            finally:
                handle.close()
            return
        time.sleep(5 if game_running() else 0.2)


def run(command, tags, kind="cpu"):
    environment = {**os.environ, "BLENDER_USER_RESOURCES": TOOLKIT["blenderUser"], "PYTHONIOENCODING": "utf8", "OMP_NUM_THREADS": "2"}
    with slot(kind):
        done = subprocess.run([str(c) for c in command], capture_output=True, text=True, encoding="utf8", errors="replace", env=environment,
                              creationflags=subprocess.BELOW_NORMAL_PRIORITY_CLASS)
    lines = [line for line in done.stdout.splitlines() if line.startswith(tags)]
    if any(line.startswith("FAILED") for line in lines) or done.returncode:
        lines += ["ERREUR " + "\n".join((done.stdout + done.stderr).splitlines()[-25:])]
    return lines


def spread(items, jobs, command, tags, kind="cpu"):
    """Répartit les fromages entre processus ; rend les lignes utiles de chacun."""
    groups = [items[i::jobs] for i in range(jobs) if items[i::jobs]]
    with ThreadPoolExecutor(jobs) as pool:
        return [line for lines in pool.map(lambda g: run(command(g), tags, kind), groups) for line in lines]


def fingerprint(spec):
    code = b"".join((HERE / f).read_bytes() for f in ("shapes.py", "mesh.py"))
    return hashlib.sha256(json.dumps({k: spec.get(k) for k in GEOMETRY_KEYS}, sort_keys=True).encode() + code).hexdigest()


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("ids", nargs="*")
    parser.add_argument("--jobs", type=int, default=6)
    parser.add_argument("--dds", action="store_true")
    parser.add_argument("--force", action="store_true")
    parser.add_argument("--no-preview", action="store_true")
    args = parser.parse_args()
    ids = args.ids or sorted(p.stem for p in SPECS.glob("*.json"))
    WORK.mkdir(parents=True, exist_ok=True)
    textures.noise_volume(WORK)      # créé ici, une fois : les processus de texture ne font que le lire
    blender = [TOOLKIT["tools"]["blender"], "--background", "--threads", "2", "--python-exit-code", "1", "--python"]
    specs, failed, started = {i: json.loads((SPECS / f"{i}.json").read_text("utf8")) for i in ids}, [], time.time()

    stale = []
    for i in ids:
        mark = WORK / i / "geometry.sha"
        if args.force or not mark.exists() or mark.read_text() != fingerprint(specs[i]) or not (DATA / "meshes" / NAMESPACE / f"{i}.nif").exists():
            stale.append(i)
            for old in (DATA / "meshes" / NAMESPACE).glob(f"{i}*.nif"):
                if old.stem in (i, f"{i}_cut", f"{i}_piece"):
                    old.unlink()
    if stale:
        lines = spread(stale, min(args.jobs, len(stale)), lambda g: [*blender, HERE / "mesh.py", "--", TEMPLATE, DATA, WORK, *(SPECS / f"{i}.json" for i in g)], ("BUILT", "FAILED"))
        print("\n".join(lines))
        built = {json.loads(line[6:])["id"] for line in lines if line.startswith("BUILT")}
        for i in built:
            (WORK / i / "geometry.sha").write_text(fingerprint(specs[i]))
        failed += [i for i in stale if i not in built]
    ready = [i for i in ids if i not in failed]
    if ready:
        lines = spread(ready, min(args.jobs * 2, len(ready)), lambda g: [sys.executable, HERE / "textures.py", WORK, *(SPECS / f"{i}.json" for i in g)], ("TEXTURED", "FAILED", "ERREUR"))
        print("\n".join(lines))
        done = {line.split()[1] for line in lines if line.startswith("TEXTURED")}
        failed += [i for i in ready if i not in done]
        ready = [i for i in ready if i in done]
    if ready and args.dds:
        out = DATA / "textures" / NAMESPACE
        out.mkdir(parents=True, exist_ok=True)
        for i in ready:
            for source, name in (("d", i), ("n", f"{i}_n")):
                (WORK / i / f"{name}.png").write_bytes((WORK / i / f"{source}.png").read_bytes())
        files = [WORK / i / f"{name}.png" for i in ready for name in (i, f"{i}_n")]
        print("\n".join(spread(files, 2, lambda g: [TOOLKIT["tools"]["texconv"], "-nologo", "-f", "BC7_UNORM", "-m", "0", "-y", "-o", out, *g], ("FAILED",))))
        for f in files:
            f.unlink()
        failed += [i for i in ready if not (out / f"{i}.dds").exists() or not (out / f"{i}_n.dds").exists()]
    if ready and not args.no_preview:
        lines = spread(ready, min(3, len(ready)), lambda g: [*blender, HERE / "preview.py", "--", DATA, WORK, *g], ("PREVIEW", "FAILED"), "gpu")
        print("\n".join(line for line in lines if not line.startswith("PREVIEW")))
        failed += [i for i in ready if f"PREVIEW {i}" not in lines]
    print(f"{len(ids) - len(set(failed))}/{len(ids)} réussis en {time.time() - started:.0f} s" + (f" ; échecs : {sorted(set(failed))}" if failed else ""))
    sys.exit(1 if failed else 0)


if __name__ == "__main__":
    main()
