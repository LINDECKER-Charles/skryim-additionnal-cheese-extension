"""Compile les scripts du mod et range scripts, sources et traductions sous un dossier Data.

Usage : python tools/papyrus/compile.py [--data <dossier Data>]      → dist/Data par défaut

Le compilateur et les sources vanilla et SKSE viennent de la configuration du toolkit. Les ébauches de tools/papyrus/stubs déclarent
les fonctions de SkyUI que le menu appelle ; elles servent à la compilation et ne sont jamais livrées.
"""
import argparse
import json
import os
import pathlib
import shutil
import struct
import subprocess
import sys

ROOT = pathlib.Path(__file__).resolve().parents[2]
SOURCES = ROOT / "papyrus" / "source"
STUBS = ROOT / "tools" / "papyrus" / "stubs"
TRANSLATIONS = ROOT / "interface" / "translations"
FLAGS = "TESV_Papyrus_Flags.flg"
PLUGIN = "AdditionalCheese"
NAMES_AT = 16        # en-tête d'un .pex : signature, version, jeu et date, puis trois textes précédés de leur longueur
ASSORTMENT = SOURCES / "ACE_Assortment.psc"
# Sans fichier pour sa langue, le jeu affiche les clés brutes : ces langues reçoivent la version anglaise.
UNTRANSLATED = ("CHINESE", "CZECH", "GERMAN", "ITALIAN", "JAPANESE", "POLISH", "RUSSIAN", "SPANISH")


def table(kind, name, values, *parameters):
    """Fonction Papyrus globale rendant values[index] ; l'index se calcule sur les paramètres."""
    signature = ", ".join(f"Int {p}" for p in parameters)
    index = parameters[0] if len(parameters) == 1 else f"{parameters[0]} * (MaxLevel() + 1) + {parameters[1]}"
    lines = [f"\tvalues[{i}] = {json.dumps(v)}" for i, v in enumerate(values)]
    return "\n".join([f"{kind} Function {name}({signature}) Global", f"\t{kind}[] values = new {kind}[{len(values)}]", *lines, f"\tReturn values[{index}]", "EndFunction"])


def constant(name, value):
    return f"Int Function {name}() Global\n\tReturn {value}\nEndFunction"


def assortment(catalog):
    """Source de ACE_Assortment : des constantes compilées, donc à jour après une mise à jour, là où une propriété resterait figée dans la sauvegarde."""
    types, defaults, places = catalog["types"], catalog["reglages"], catalog["places"]
    column = lambda key: [t[key] for t in types.values()]
    return "\n\n".join([
        "Scriptname ACE_Assortment Hidden\n{Assortiment de chaque type de commerce, écrit par tools/papyrus/compile.py depuis catalog/marchands.json.}",
        constant("TypeCount", len(types)),
        constant("MaxLevel", len(next(iter(types.values()))["tirages"]) - 1),
        constant("DefaultQuantity", defaults["quantite"]),
        constant("DefaultImport", defaults["ailleurs"]),
        constant("DefaultFine", defaults["fins"]),
        constant("PortBonus", places["port"]["ailleurs"]),
        constant("CapitalBonus", places["capitale"]["ailleurs"]),
        table("String", "TypeId", list(types), "aiType"),
        table("Int", "Draws", [d for draws in column("tirages") for d in draws], "aiType", "aiLevel"),
        table("Int", "WholeShare", column("entiers"), "aiType"),
        table("Int", "FineBonus", column("fins"), "aiType"),
        table("Int", "ImportBonus", column("ailleurs"), "aiType"),
        table("Int", "HerbShare", column("herbes"), "aiType"),
        table("Bool", "HasFullTerroir", column("terroir_complet"), "aiType"),
        table("Bool", "IsCaravan", [t == "caravane" for t in types], "aiType"),
    ]) + "\n"


def toolkit():
    config = pathlib.Path(os.environ["LOCALAPPDATA"], "SkyrimAIToolkit", "toolkit.json")
    return json.loads(config.read_text(encoding="utf-8"))


def compile_script(source, output, tools):
    imports = ";".join(str(p) for p in (SOURCES, STUBS, tools["skseSources"], tools["papyrusSources"]))
    run = subprocess.run([tools["papyrusCompiler"], source.name, f"-f={FLAGS}", f"-i={imports}", f"-o={output}"], cwd=SOURCES, capture_output=True, text=True, errors="replace")
    if run.returncode or not (output / f"{source.stem}.pex").exists():
        sys.exit(f"{source.name} :\n{run.stdout}{run.stderr}")


def anonymous(blob):
    """Vide les noms d'utilisateur et de machine que le compilateur inscrit après celui de la source ; le jeu ne les lit pas."""
    ends = [NAMES_AT]
    for _ in range(3):
        ends.append(ends[-1] + 2 + struct.unpack_from(">H", blob, ends[-1])[0])
    return blob[:ends[1]] + bytes(4) + blob[ends[3]:]


def install_translations(target):
    target.mkdir(parents=True, exist_ok=True)
    for file in TRANSLATIONS.glob(f"{PLUGIN}_*.txt"):
        shutil.copyfile(file, target / file.name)
    for language in UNTRANSLATED:
        if not (TRANSLATIONS / f"{PLUGIN}_{language}.txt").exists():
            shutil.copyfile(TRANSLATIONS / f"{PLUGIN}_ENGLISH.txt", target / f"{PLUGIN}_{language}.txt")


def main():
    parser = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    parser.add_argument("--data", type=pathlib.Path, default=ROOT / "dist" / "Data")
    data = parser.parse_args().data.resolve()

    catalog = json.loads((ROOT / "catalog" / "marchands.json").read_text(encoding="utf-8"))
    ASSORTMENT.write_text(assortment(catalog), encoding="utf-8", newline="\n")

    scripts, sources = data / "Scripts", data / "Scripts" / "Source"
    sources.mkdir(parents=True, exist_ok=True)
    tools = toolkit()
    for source in sorted(SOURCES.glob("*.psc")):
        compile_script(source, scripts, tools)
        compiled = scripts / f"{source.stem}.pex"
        compiled.write_bytes(anonymous(compiled.read_bytes()))
        shutil.copyfile(source, sources / source.name)
        print(source.stem)
    install_translations(data / "Interface" / "translations")


if __name__ == "__main__":
    main()
