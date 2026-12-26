import json
import pathlib
import struct
import sys
import unittest
import zlib

ROOT = pathlib.Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT / "tools"))

from icone import icone


def area(contour):
    """Aire signée, positive dans le sens des aiguilles d'une montre puisque y descend."""
    points = [part[-2:] for part in contour]
    return sum(x * v - u * y for (x, y), (u, v) in zip(points, points[1:] + points[:1])) / 2


def tags(body):
    while body:
        head, size = struct.unpack_from("<HI", body)
        yield head >> 6, body[6:6 + size]
        body = body[6 + size:]


class IconTest(unittest.TestCase):
    def test_solids_and_holes_turn_in_opposite_directions(self):
        self.assertEqual([1, 1, -1, -1, -1], [1 if area(contour) > 0 else -1 for contour in icone.CHEESE])

    def test_drawing_stays_on_the_stage(self):
        self.assertTrue(all(0 <= value <= icone.STAGE for contour in icone.CHEESE for part in contour for value in part))

    def test_movie_has_an_empty_frame_then_the_labelled_one(self):
        movie = icone.movie("essai", icone.CHEESE)
        body = zlib.decompress(movie[8:])
        self.assertEqual((b"CWS", len(body) + 8), (movie[:3], struct.unpack_from("<I", movie, 4)[0]))
        stage = icone.rectangle(0, icone.STAGE * icone.TWIPS, 0, icone.STAGE * icone.TWIPS)
        self.assertTrue(body.startswith(stage))
        self.assertEqual(2, struct.unpack_from("<H", body, len(stage) + 2)[0])
        found = list(tags(body[len(stage) + 4:]))
        codes = [code for code, _ in found]
        self.assertEqual((2, icone.END), (codes.count(icone.SHOW_FRAME), codes[-1]))
        self.assertIn((icone.DO_ACTION, icone.STOP), found)
        self.assertGreater(codes.index(icone.FRAME_LABEL), codes.index(icone.SHOW_FRAME))
        self.assertIn((icone.FRAME_LABEL, b"essai\0"), found)

    def test_rule_targets_the_keyword_of_the_plugin(self):
        (rule,) = icone.rules()["rules"]
        self.assertEqual([icone.KEYWORD], rule["match"]["keywords"])
        self.assertIn(icone.KEYWORD, json.loads((ROOT / "catalog" / "formids.json").read_text(encoding="utf-8")))


if __name__ == "__main__":
    unittest.main()
