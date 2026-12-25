"""Reporte dans catalog/mesures.json la taille en jeu et la masse des modèles construits : le plugin se génère ainsi sans work/.

Usage : python tools/cheesegen/measures.py      (après build.py)
"""
import json
import pathlib

ROOT = pathlib.Path(__file__).resolve().parent.parent.parent


def main():
    ids = [c["id"] for c in json.loads((ROOT / "catalog" / "cheeses.json").read_text("utf8"))]
    reports = {cid: json.loads((ROOT / "work" / "build" / cid / "report.json").read_text("utf8")) for cid in ids}
    lines = [f' "{cid}": {json.dumps({k: r[k] for k in ("units", "mass")})}' for cid, r in sorted(reports.items())]
    (ROOT / "catalog" / "mesures.json").write_text("{\n" + ",\n".join(lines) + "\n}\n", "utf8")
    print(f"{len(ids)} fromages mesurés")


if __name__ == "__main__":
    main()
