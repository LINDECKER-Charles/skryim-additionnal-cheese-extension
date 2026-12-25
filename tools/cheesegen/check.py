"""Contrôle des fichiers livrés : maillages, textures DDS, chemins de textures, budgets de triangles, fraîcheur face aux fiches.

Usage : python tools/cheesegen/check.py [id ...]      (code de sortie 1 au premier défaut)
"""
import json
import pathlib
import re
import struct
import sys

ROOT = pathlib.Path(__file__).resolve().parent.parent.parent
MESHES, TEXTURES = (ROOT / "dist" / "Data" / kind / "additionalcheese" for kind in ("meshes", "textures"))
WORK, SPECS = ROOT / "work" / "build", ROOT / "catalog" / "specs"
MAX_TRIS, BC7 = 3500, (98, 99)      # DXGI_FORMAT_BC7_UNORM et sa variante sRGB
TEXTURE_PATH = re.compile(rb"textures[\\/][ -~]+?\.dds", re.I)


def dds_faults(path):
    if not path.exists():
        return [f"{path.name} absente"]
    head = path.read_bytes()[:148]
    height, width, mips = struct.unpack_from("<II", head, 12) + struct.unpack_from("<I", head, 28)
    faults = []
    if head[84:88] != b"DX10" or struct.unpack_from("<I", head, 128)[0] not in BC7:
        faults.append(f"{path.name} : format autre que BC7")
    if width & (width - 1) or height & (height - 1) or mips < max(width, height).bit_length():
        faults.append(f"{path.name} : {width}×{height}, {mips} niveaux")
    return faults


def faults_of(cid):
    spec, folder = SPECS / f"{cid}.json", WORK / cid
    report = json.loads((folder / "report.json").read_text("utf8"))
    faults = [fault for name in (cid, f"{cid}_n") for fault in dds_faults(TEXTURES / f"{name}.dds")]
    for variant, tris in report["tris"].items():
        mesh = MESHES / (f"{cid}.nif" if variant == "whole" else f"{cid}_{variant}.nif")
        if not mesh.exists():
            faults.append(f"{mesh.name} absent")
            continue
        named = {p.decode().lower().replace("/", "\\") for p in TEXTURE_PATH.findall(mesh.read_bytes())}
        if named != {f"textures\\additionalcheese\\{cid}{suffix}.dds" for suffix in ("", "_n")}:
            faults.append(f"{mesh.name} : textures {sorted(named)}")
        if tris > MAX_TRIS:
            faults.append(f"{mesh.name} : {tris} triangles")
    preview = folder / "preview.jpg"
    if not preview.exists() or preview.stat().st_mtime < spec.stat().st_mtime:
        faults.append("aperçu plus ancien que la fiche")
    return faults


def main():
    ids = sys.argv[1:] or [c["id"] for c in json.loads((ROOT / "catalog" / "cheeses.json").read_text("utf8"))]
    results = {cid: faults_of(cid) for cid in ids}
    for cid, faults in results.items():
        for fault in faults:
            print(f"{cid} : {fault}")
    bad = sum(1 for faults in results.values() if faults)
    print(f"{len(ids) - bad}/{len(ids)} fromages conformes")
    sys.exit(1 if bad else 0)


if __name__ == "__main__":
    main()
