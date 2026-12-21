"""Camera and command contracts for matched stills. No renderer is started."""

import math
import tempfile
import unittest
from pathlib import Path

import look
from PIL import Image


class Look(unittest.TestCase):
    person = dict(yaw=0.0, origin=[0.0, 0.0, 0.0], motion=dict(stature=0.0))

    def test_each_view_settles_before_its_only_kept_frame(self):
        route, keys = look.shots(self.person, ["front", "face"])
        self.assertEqual(keys, [look.HOLD - 1, 2 * look.HOLD - 1])
        self.assertEqual([i for i, s in enumerate(route) if s["cut"]], [0, look.HOLD])

    def test_full_length_views_hold_the_head_and_both_boots(self):
        for name in ("front", "side", "back"):
            (shot, *_), _ = look.shots(self.person, [name])
            width = 2 * math.dist(shot["eye"], shot["aim"]) * math.tan(math.radians(shot["fov"]) / 2)
            half = width * 9 / 16 / 2
            self.assertGreater(shot["aim"][2] + half, 1.80)
            self.assertLess(shot["aim"][2] - half, -0.03)

    def test_neural_rendering_is_always_stated(self):
        for neural in (False, True):
            line = look.command(Path("a.exe"), Path("m.json"), Path("f"), [71], 2560, 1440, neural)
            self.assertEqual(line[line.index("--dlss-nr") + 1], "on" if neural else "off")
            self.assertEqual("--nr-intensity" in line, neural)

    def test_a_sheet_pairs_only_shared_views_of_one_size(self):
        with tempfile.TemporaryDirectory() as tmp:
            a, b = Path(tmp, "a"), Path(tmp, "b")
            for d, names in ((a, ("face", "hand")), (b, ("face", "boot"))):
                d.mkdir()
                for n in names:
                    Image.new("RGB", (32, 18)).save(d / f"{n}.png")
            look.against(a, b, Path(tmp, "sheet.png"))
            with Image.open(Path(tmp, "sheet.png")) as sheet:
                self.assertEqual(sheet.size, (72, 18))
            Image.new("RGB", (16, 9)).save(b / "face.png")
            with self.assertRaises(ValueError):
                look.against(a, b, Path(tmp, "other.png"))


if __name__ == "__main__":
    unittest.main()
