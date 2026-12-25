"""Contrôle dist/Data puis l'emballe en archive installable par un gestionnaire de mods.

Usage : python tools/package.py [version]      → dist/AdditionalCheese-<version>.zip
"""
import json
import pathlib
import re
import sys
import zipfile

import fomod

ROOT = pathlib.Path(__file__).resolve().parent.parent
DATA = ROOT / "dist" / "Data"
PLUGIN = DATA / "AdditionalCheese.esp"
BANNER = ROOT / "docs" / "images" / "banniere.jpg"
FOLDERS = ("meshes", "textures", "scripts", "interface")
STORED = {".dds"}      # BC7 : la compression coûte des minutes pour quelques pour cent
MODEL, TEXTURE = (re.compile(rb"%s[\\/][ -~]+?\.%s" % (prefix, suffix), re.I) for prefix, suffix in ((b"additionalcheese", b"nif"), (b"textures", b"dds")))


def missing_assets():
    """Modèles cités par le plugin et textures citées par ces modèles, absents de dist/Data."""
    models = {DATA / "meshes" / m.decode().replace("\\", "/") for m in MODEL.findall(PLUGIN.read_bytes())}
    if not models:
        return ["aucun modèle cité par le plugin"]
    textures = {DATA / t.decode().replace("\\", "/") for m in models if m.exists() for t in TEXTURE.findall(m.read_bytes())}
    return [str(p.relative_to(DATA)) for p in sorted(models | textures) if not p.exists()]


def missing_scripts():
    sources = {p.stem.lower() for p in (ROOT / "papyrus" / "source").glob("*.psc")}
    return [f"scripts/{name}.pex" for name in sorted(sources - {p.stem.lower() for p in DATA.glob("[sS]cripts/*.pex")})]


def main():
    version = sys.argv[1] if len(sys.argv) > 1 else "1.0.0"
    if not PLUGIN.exists():
        sys.exit("dist/Data/AdditionalCheese.esp absent : lancer le générateur.")
    if faults := missing_assets() + missing_scripts():
        sys.exit("Fichiers manquants :\n" + "\n".join(faults))
    files = [PLUGIN] + sorted(p for folder in DATA.iterdir() if folder.name.lower() in FOLDERS for p in folder.rglob("*") if p.is_file())
    patches = [p for p in fomod.PATCHES if (DATA / p.plugin).exists()]
    common = [(name, (DATA / name).is_dir()) for name in dict.fromkeys(f.relative_to(DATA).parts[0] for f in files)]
    target = ROOT / "dist" / f"AdditionalCheese-{version}.zip"
    with zipfile.ZipFile(target, "w", zipfile.ZIP_DEFLATED, compresslevel=6) as archive:
        for file in files:
            archive.write(file, file.relative_to(DATA), zipfile.ZIP_STORED if file.suffix.lower() in STORED else None)
        for patch in patches:
            archive.write(DATA / patch.plugin, f"patches/{patch.plugin}")
        if BANNER.exists():
            archive.write(BANNER, fomod.IMAGE)
        archive.writestr("fomod/info.xml", fomod.info(version))
        archive.writestr("fomod/ModuleConfig.xml", fomod.module_config(common, patches, BANNER.exists()))
    print(json.dumps({"archive": target.name, "fichiers": len(files), "patchs": [p.label for p in patches], "Mo": round(target.stat().st_size / 1e6, 1)}, ensure_ascii=False))


if __name__ == "__main__":
    main()
