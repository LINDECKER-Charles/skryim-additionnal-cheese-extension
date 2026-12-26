import importlib.util
import pathlib
import struct
import unittest

SCRIPT = pathlib.Path(__file__).resolve().parents[2] / "tools" / "papyrus" / "compile.py"
spec = importlib.util.spec_from_file_location("papyrus_compile", SCRIPT)
papyrus = importlib.util.module_from_spec(spec)
spec.loader.exec_module(papyrus)


def text(value):
    return struct.pack(">H", len(value)) + value


class AnonymousTests(unittest.TestCase):
    def test_vide_les_noms_et_garde_le_reste(self):
        header, body = bytes(range(16)), b"\x00\x02corps"
        blob = header + text(b"ACE_Script.psc") + text(b"quelqu'un") + text(b"SON-PC") + body
        self.assertEqual(papyrus.anonymous(blob), header + text(b"ACE_Script.psc") + text(b"") + text(b"") + body)

    def test_rejouer_ne_change_rien(self):
        blob = bytes(16) + text(b"A.psc") + text(b"") + text(b"") + b"corps"
        self.assertEqual(papyrus.anonymous(blob), blob)


if __name__ == "__main__":
    unittest.main()
