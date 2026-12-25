"""Installateur FOMOD (MO2, Vortex) : fichiers communs, page de remerciement, une case par patch, selon l'état du mod visé."""
from dataclasses import dataclass
from xml.etree import ElementTree as ET

MODULE = "Additional Cheese"
AUTHOR = "HexAnti"
XSI = "http://www.w3.org/2001/XMLSchema-instance"
IMAGE = "fomod/images/banner.jpg"
# Sans le mod visé, le patch n'aurait pas son master et le jeu planterait au lancement : la case est alors grisée.
CHOICE_WITHOUT_TARGET = "NotUsable"
CHOICE_BY_TARGET_STATE = {"Active": "Recommended", "Inactive": "Optional"}


@dataclass(frozen=True)
class Patch:
    plugin: str       # fichier livré
    target: str       # plugin du mod visé
    label: str
    text: str

    @property
    def folder(self):
        """Dossier du patch dans l'archive : le plugin et ses fichiers de langue."""
        return f"patches/{self.plugin.removesuffix('.esp')}"


PATCHES = (
    Patch("AdditionalCheese - USSEP.esp", "unofficial skyrim special edition patch.esp", "Unofficial Skyrim Special Edition Patch",
          "Keeps the cell fixes of USSEP in the places where cheeses were added."),
    Patch("AdditionalCheese - JKs Skyrim.esp", "JKs Skyrim.esp", "JK's Skyrim",
          "Adds cheeses to the stalls and tables that JK's Skyrim brings to the cities. Without it both mods still work together."),
)


def node(parent, tag, text=None, **attributes):
    element = ET.SubElement(parent, tag, attributes)
    element.text = text
    return element


def serialize(root):
    ET.indent(root)
    return ET.tostring(root, encoding="utf-8", xml_declaration=True)


def info(version):
    root = ET.Element("fomod")
    for tag, text in (("Name", MODULE), ("Author", AUTHOR), ("Version", version)):
        node(root, tag, text)
    return serialize(root)


def module_config(common, patches, version):
    """common : entrées racine (nom, est_un_dossier) toujours installées ; patches : ceux que l'archive contient."""
    root = ET.Element("config", {"xmlns:xsi": XSI, "xsi:noNamespaceSchemaLocation": "http://qconsulting.ca/fo3/ModConfig5.0.xsd"})
    node(root, "moduleName", MODULE)
    node(root, "moduleImage", path=IMAGE)
    required = node(root, "requiredInstallFiles")
    for name, is_folder in common:
        node(required, "folder" if is_folder else "file", source=name, destination=name)
    steps = ordered(root, "installSteps")
    thanks_option(step_options(steps, "Thanks", "Thanks", "SelectAll"), version)
    if patches:
        options = step_options(steps, "Compatibility", "Tick the mods you use", "SelectAny")
        for patch in patches:
            patch_option(options, patch)
    return serialize(root)


def ordered(parent, tag):
    return node(parent, tag, order="Explicit")


def step_options(steps, step_name, group_name, group_type):
    """Ajoute une étape à un seul groupe et rend la liste d'options de ce groupe."""
    step = node(steps, "installStep", name=step_name)
    group = node(ordered(step, "optionalFileGroups"), "group", name=group_name, type=group_type)
    return ordered(group, "plugins")


def option(parent, label, text):
    plugin = node(parent, "plugin", name=label)
    node(plugin, "description", text)
    return plugin


def thanks_option(parent, version):
    """Case cochée et grisée (Required), qui n'installe rien."""
    plugin = option(parent, "Thanks", f"Thank you for installing {MODULE} {version}: 100 real cheeses for your Skyrim. Enjoy your meal!")
    node(plugin, "image", path=IMAGE)
    node(node(plugin, "typeDescriptor"), "type", name="Required")


def patch_option(parent, patch):
    plugin = option(parent, patch.label, patch.text)
    node(node(plugin, "files"), "folder", source=patch.folder, destination="")
    choice = node(node(plugin, "typeDescriptor"), "dependencyType")
    node(choice, "defaultType", name=CHOICE_WITHOUT_TARGET)
    patterns = node(choice, "patterns")
    for state, kind in CHOICE_BY_TARGET_STATE.items():
        pattern = node(patterns, "pattern")
        node(node(pattern, "dependencies", operator="And"), "fileDependency", file=patch.target, state=state)
        node(pattern, "type", name=kind)
