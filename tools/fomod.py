"""Installateur FOMOD (MO2, Vortex) : fichiers communs, plus une case par patch, cochée d'office si le mod visé est actif."""
from dataclasses import dataclass
from xml.etree import ElementTree as ET

MODULE = "Additional Cheese"
AUTHOR = "LINDECKER Charles"
WEBSITE = "https://github.com/LINDECKER-Charles/skryim-additionnal-cheese-extension"
XSI = "http://www.w3.org/2001/XMLSchema-instance"
IMAGE = "fomod/images/banner.jpg"


@dataclass(frozen=True)
class Patch:
    plugin: str       # fichier livré
    target: str       # plugin du mod visé
    label: str
    text: str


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
    for tag, text in (("Name", MODULE), ("Author", AUTHOR), ("Version", version), ("Website", WEBSITE)):
        node(root, tag, text)
    return serialize(root)


def module_config(common, patches, has_image):
    """common : entrées racine (nom, est_un_dossier) toujours installées ; patches : ceux que l'archive contient."""
    root = ET.Element("config", {"xmlns:xsi": XSI, "xsi:noNamespaceSchemaLocation": "http://qconsulting.ca/fo3/ModConfig5.0.xsd"})
    node(root, "moduleName", MODULE)
    if has_image:
        node(root, "moduleImage", path=IMAGE)
    required = node(root, "requiredInstallFiles")
    for name, is_folder in common:
        node(required, "folder" if is_folder else "file", source=name, destination=name)
    if patches:
        step = node(node(root, "installSteps", order="Explicit"), "installStep", name="Compatibility")
        group = node(node(step, "optionalFileGroups", order="Explicit"), "group", name="Tick the mods you use", type="SelectAny")
        options = node(group, "plugins", order="Explicit")
        for patch in patches:
            option(options, patch)
    return serialize(root)


def option(parent, patch):
    plugin = node(parent, "plugin", name=patch.label)
    node(plugin, "description", patch.text)
    node(node(plugin, "files"), "file", source=f"patches/{patch.plugin}", destination=patch.plugin)
    choice = node(node(plugin, "typeDescriptor"), "dependencyType")
    node(choice, "defaultType", name="Optional")
    pattern = node(node(choice, "patterns"), "pattern")
    node(node(pattern, "dependencies", operator="And"), "fileDependency", file=patch.target, state="Active")
    node(pattern, "type", name="Recommended")
