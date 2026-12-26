"""Contrôle dist/Data puis l'emballe en archive installable par un gestionnaire de mods.

Usage : python tools/package.py [version]      → dist/AdditionalCheese-<version>.zip
"""
import json
import pathlib
import re
import sys
import zipfile

import fomod
from icone import icone

ROOT = pathlib.Path(__file__).resolve().parent.parent
DATA = pathlib.PurePath("dist", "Data")
PLUGIN = "AdditionalCheese.esp"
BANNER = pathlib.PurePath("docs", "images", "banniere.jpg")
FOLDERS = ("meshes", "textures", "scripts", "interface", "strings", "skse")
ICON = (icone.SWF, icone.RULES)
STRING_FILES = 30      # dix langues, trois fichiers chacune (StringTables.cs)
STORED = {".dds"}      # BC7 : la compression coûte des minutes pour quelques pour cent
MODEL, TEXTURE = (re.compile(rb"%s[\\/][ -~]+?\.%s" % (prefix, suffix), re.I) for prefix, suffix in ((b"additionalcheese", b"nif"), (b"textures", b"dds")))


def missing_assets(data):
    """Modèles cités par le plugin et textures citées par ces modèles, absents de dist/Data."""
    models = {data / "meshes" / m.decode().replace("\\", "/") for m in MODEL.findall((data / PLUGIN).read_bytes())}
    if not models:
        return ["aucun modèle cité par le plugin"]
    textures = {data / t.decode().replace("\\", "/") for m in models if m.exists() for t in TEXTURE.findall(m.read_bytes())}
    return [str(p.relative_to(data)) for p in sorted(models | textures) if not p.exists()]


def missing_scripts(root):
    sources = {p.stem.lower() for p in (root / "papyrus" / "source").glob("*.psc")}
    return [f"scripts/{name}.pex" for name in sorted(sources - {p.stem.lower() for p in (root / DATA).glob("[sS]cripts/*.pex")})]


def strings(data, plugin):
    """Fichiers de langue d'un plugin : sans eux, le jeu affiche une erreur à la place de chaque nom."""
    return sorted((data / "Strings").glob(f"{pathlib.PurePath(plugin).stem}_*.*STRINGS", case_sensitive=False))


def missing_strings(data, plugins):
    return [f"Strings/{plugin} : {found} fichiers sur {STRING_FILES}" for plugin in plugins if (found := len(strings(data, plugin))) != STRING_FILES]


def missing_icon(data):
    return [file.as_posix() for file in ICON if not (data / file).is_file()]


def missing_banner(root):
    return [] if (root / BANNER).is_file() else [BANNER.as_posix()]


def package(root, version):
    """Emballe l'arborescence du dépôt `root` dans root/dist et rend le résumé de l'archive."""
    data = root / DATA
    if not (data / PLUGIN).exists():
        sys.exit(f"dist/Data/{PLUGIN} absent : lancer le générateur.")
    patches = [p for p in fomod.PATCHES if (data / p.plugin).exists()]
    if faults := missing_assets(data) + missing_scripts(root) + missing_icon(data) + missing_strings(data, [PLUGIN, *(p.plugin for p in patches)]) + missing_banner(root):
        sys.exit("Fichiers manquants :\n" + "\n".join(faults))
    optional = {file for patch in fomod.PATCHES for file in strings(data, patch.plugin)}
    files = [data / PLUGIN] + sorted(p for folder in data.iterdir() if folder.name.lower() in FOLDERS for p in folder.rglob("*") if p.is_file() and p not in optional)
    common = [(name, (data / name).is_dir()) for name in dict.fromkeys(f.relative_to(data).parts[0] for f in files)]
    target = root / "dist" / f"AdditionalCheese-{version}.zip"
    with zipfile.ZipFile(target, "w", zipfile.ZIP_DEFLATED, compresslevel=6) as archive:
        for file in files:
            archive.write(file, file.relative_to(data), zipfile.ZIP_STORED if file.suffix.lower() in STORED else None)
        for patch in patches:
            for file in (data / patch.plugin, *strings(data, patch.plugin)):
                archive.write(file, f"{patch.folder}/{file.relative_to(data).as_posix()}")
        archive.write(root / BANNER, fomod.IMAGE)
        archive.writestr("fomod/info.xml", fomod.info(version))
        archive.writestr("fomod/ModuleConfig.xml", fomod.module_config(common, patches, version))
    return {"archive": target.name, "fichiers": len(files), "patchs": [p.label for p in patches], "Mo": round(target.stat().st_size / 1e6, 1)}


def main():
    version = sys.argv[1] if len(sys.argv) > 1 else "1.0.0"
    print(json.dumps(package(ROOT, version), ensure_ascii=False))


if __name__ == "__main__":
    main()
