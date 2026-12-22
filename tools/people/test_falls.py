"""Routes, moments and sheets of recorded falls. No renderer is started."""

import json
import sys
import tempfile
import unittest
from pathlib import Path
from unittest import mock

import falls
from PIL import Image


class Falls(unittest.TestCase):
    def setUp(self):
        self.place = tempfile.TemporaryDirectory()
        self.addCleanup(self.place.cleanup)
        self.root = Path(self.place.name)
        self.routes = self.root / "routes"
        self.routes.mkdir()
        for name, count in (("back", 400), ("side", 300)):
            steps = [dict(cut=k == 0, name=name) for k in range(count)]
            (self.routes / f"{name}.json").write_text(json.dumps(steps))
        self.seen = {}

    def draw(self, line, cwd, check):
        """Stand in for the game: keep the route and paint the frames asked for."""
        value = lambda name: line[line.index(name) + 1]  # noqa: E731
        folder = Path(value("--sequence"))
        folder.mkdir()
        self.seen = dict(route=json.loads(Path(value("--route")).read_text()), line=line)
        size = int(value("--width")), int(value("--height"))
        if "--keyframes" not in line:
            pixels = [bytes([k % 256, 80, 60, 255]) for k in range(len(self.seen["route"]))]
            (folder / "preview.rgba").write_bytes(b"".join(p * size[0] * size[1] for p in pixels))
            return
        self.seen["keys"] = [int(k) for k in value("--keyframes").split(",")]
        for k in self.seen["keys"]:
            Image.new("RGB", size, (k % 256, 80, 60)).save(folder / f"{k:05}.png")

    def make(self, name, *extra):
        line = ["falls.py", "game.exe", "man.json", str(self.routes), str(self.root / name)]
        with (
            mock.patch.object(sys, "argv", [*line, *extra]),
            mock.patch.object(falls.subprocess, "run", self.draw),
        ):
            falls.main()
        return self.root / name

    def test_every_fall_shows_ten_moments_from_first_to_last(self):
        folder = self.make("new", "--width", "640", "--height", "360", "--cut", "300")
        self.assertEqual([i for i, s in enumerate(self.seen["route"]) if s["cut"]], [0, 400])
        keys = self.seen["keys"]
        self.assertEqual(keys, sorted(set(keys)))
        self.assertEqual([keys[0], keys[9]], [falls.HOLD, 399])
        self.assertEqual([keys[10], keys[19]], [400 + falls.HOLD, 699])
        for name in ("back", "side"):
            self.assertEqual(len(list(folder.glob(f"{name}-*.png"))), falls.COLUMNS)
            with Image.open(folder / f"{name}.jpg") as strip:
                self.assertEqual(strip.size, (1500, 150))
        self.assertFalse((self.root / "new.route.json").exists())

    def test_a_film_also_gives_the_strip_of_the_same_moments(self):
        with mock.patch.object(falls, "film") as film:
            folder = self.make("film", "--movies", "--width", "64", "--height", "36")
        self.assertEqual([c.args[1].name for c in film.mock_calls], ["back.mp4", "side.mp4"])
        self.assertEqual([c.args[2:4] for c in film.mock_calls], [(0, 400), (400, 300)])
        with Image.open(folder / "side-9.png") as last:
            self.assertEqual(last.getpixel((5, 5)), (699 % 256, 80, 60))
        with Image.open(folder / "back.jpg") as strip:
            self.assertEqual(strip.size, (180, 18))
        self.assertFalse((folder / "preview.rgba").exists())

    def test_chosen_falls_come_in_the_order_asked(self):
        self.make("some", "side", "--width", "640", "--height", "360", "--cut", "300")
        self.assertEqual({s["name"] for s in self.seen["route"]}, {"side"})

    def test_a_sheet_pairs_the_same_falls_of_two_builds(self):
        a, b, sheet = self.root / "a", self.root / "b", self.root / "sheet.jpg"
        for folder, names in ((a, ("back", "side")), (b, ("side",))):
            folder.mkdir()
            for name in names:
                Image.new("RGB", (100, 10)).save(folder / f"{name}.jpg")
        falls.against(a, b, sheet)
        with Image.open(sheet) as page:
            self.assertEqual(page.size, (100, 32))
        with self.assertRaises(ValueError):
            falls.against(self.routes, b, sheet)


if __name__ == "__main__":
    unittest.main()
