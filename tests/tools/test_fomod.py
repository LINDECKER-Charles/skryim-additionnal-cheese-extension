import pathlib
import sys
import tempfile
import unittest
import zipfile
from xml.etree import ElementTree as ET

sys.path.insert(0, str(pathlib.Path(__file__).resolve().parents[2] / "tools"))

import fomod
import package

COMMON = [("AdditionalCheese.esp", False), ("meshes", True)]
VERSION = "9.8.7"


def config(patches=()):
    return ET.fromstring(fomod.module_config(COMMON, patches, VERSION))


def tags(element):
    return [child.tag for child in element]


def steps(root):
    return root.findall("installSteps/installStep")


class ModuleConfigTest(unittest.TestCase):
    def test_config_follows_schema_order_and_declares_image(self):
        root = config(fomod.PATCHES)
        self.assertEqual(["moduleName", "moduleImage", "requiredInstallFiles", "installSteps"], tags(root))
        self.assertEqual(fomod.IMAGE, root.find("moduleImage").get("path"))

    def test_thanks_is_the_only_step_without_patches(self):
        self.assertEqual(["Thanks"], [step.get("name") for step in steps(config())])

    def test_thanks_comes_before_compatibility(self):
        self.assertEqual(["Thanks", "Compatibility"], [step.get("name") for step in steps(config(fomod.PATCHES))])

    def test_thanks_option_is_required_and_installs_nothing(self):
        for patches in ((), fomod.PATCHES):
            with self.subTest(patches=len(patches)):
                groups = steps(config(patches))[0].findall("optionalFileGroups/group")
                self.assertEqual(["SelectAll"], [group.get("type") for group in groups])
                (plugin,) = groups[0].findall("plugins/plugin")
                self.assertEqual("Thanks", plugin.get("name"))
                self.assertEqual(["description", "image", "typeDescriptor"], tags(plugin))
                self.assertEqual(fomod.IMAGE, plugin.find("image").get("path"))
                self.assertEqual("Required", plugin.find("typeDescriptor/type").get("name"))
                self.assertIn(f"{fomod.MODULE} {VERSION}", plugin.findtext("description"))

    def test_patch_choice_follows_the_state_of_its_target(self):
        plugins = steps(config(fomod.PATCHES))[1].findall("optionalFileGroups/group/plugins/plugin")
        for patch, plugin in zip(fomod.PATCHES, plugins, strict=True):
            with self.subTest(patch=patch.label):
                self.assertEqual(["description", "files", "typeDescriptor"], tags(plugin))
                choice = plugin.find("typeDescriptor/dependencyType")
                self.assertEqual("NotUsable", choice.find("defaultType").get("name"))
                choices = {}
                for pattern in choice.findall("patterns/pattern"):
                    dependency = pattern.find("dependencies/fileDependency")
                    self.assertEqual(patch.target, dependency.get("file"))
                    choices[dependency.get("state")] = pattern.find("type").get("name")
                self.assertEqual({"Active": "Recommended", "Inactive": "Optional"}, choices)


class PackageTest(unittest.TestCase):
    def setUp(self):
        folder = tempfile.TemporaryDirectory()
        self.addCleanup(folder.cleanup)
        self.root = pathlib.Path(folder.name)
        data = package.DATA
        self.write(data / package.PLUGIN, rb"additionalcheese\cheese.nif")
        self.write(data / "meshes/additionalcheese/cheese.nif", rb"textures\additionalcheese\cheese.dds")
        self.write(data / "textures/additionalcheese/cheese.dds")
        self.write(data / "scripts/cheese.pex")
        self.write("papyrus/source/cheese.psc")
        for file in package.ICON:
            self.write(data / file)
        self.localized(package.PLUGIN)
        for patch in fomod.PATCHES:
            self.write(data / patch.plugin)
            self.localized(patch.plugin)

    def localized(self, plugin):
        for language in range(package.STRING_FILES // 3):
            for kind in ("STRINGS", "DLSTRINGS", "ILSTRINGS"):
                self.write(package.DATA / "Strings" / f"{pathlib.PurePath(plugin).stem}_{language}.{kind}")

    def write(self, path, content=b"x"):
        target = self.root / path
        target.parent.mkdir(parents=True, exist_ok=True)
        target.write_bytes(content)

    def test_installer_sources_match_archive_entries(self):
        self.write(package.BANNER)
        summary = package.package(self.root, VERSION)
        with zipfile.ZipFile(self.root / "dist" / summary["archive"]) as archive:
            entries = set(archive.namelist())
            root = ET.fromstring(archive.read("fomod/ModuleConfig.xml"))
        files = {element.get("source") for element in root.iter("file")}
        folders = tuple(element.get("source") + "/" for element in root.iter("folder"))
        images = {element.get("path") for tag in ("moduleImage", "image") for element in root.iter(tag)}
        self.assertLessEqual(files | images, entries)
        for folder in folders:
            self.assertTrue(any(entry.startswith(folder) for entry in entries), folder)
        for entry in entries:
            if not entry.startswith("fomod/"):
                self.assertTrue(entry in files or entry.startswith(folders), entry)

    def test_strings_follow_their_plugin(self):
        self.write(package.BANNER)
        summary = package.package(self.root, VERSION)
        with zipfile.ZipFile(self.root / "dist" / summary["archive"]) as archive:
            names = [pathlib.PurePosixPath(name) for name in archive.namelist() if name.endswith("STRINGS")]
        owners = {"Strings": package.PLUGIN} | {f"{patch.folder}/Strings": patch.plugin for patch in fomod.PATCHES}
        self.assertEqual(package.STRING_FILES * len(owners), len(names))
        for name in names:
            self.assertEqual(pathlib.PurePath(owners[str(name.parent)]).stem, name.stem.rsplit("_", 1)[0])

    def test_missing_banner_fails_before_writing_the_archive(self):
        with self.assertRaises(SystemExit) as failure:
            package.package(self.root, VERSION)
        self.assertIn(package.BANNER.as_posix(), str(failure.exception.code))
        self.assertEqual([], list(self.root.rglob("*.zip")))

    def test_missing_icon_is_reported(self):
        self.write(package.BANNER)
        (self.root / package.DATA / package.ICON[0]).unlink()
        with self.assertRaises(SystemExit) as failure:
            package.package(self.root, VERSION)
        self.assertIn(package.ICON[0].as_posix(), str(failure.exception.code))


if __name__ == "__main__":
    unittest.main()
