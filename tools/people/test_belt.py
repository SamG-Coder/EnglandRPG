"""The belt over the shirt, checked without fitting anybody."""

import json
import tempfile
import unittest
from pathlib import Path
from types import SimpleNamespace
from unittest import mock

import belt
import numpy as np
from wardrobe import cote, dress, girdle, hang, shirt


class Belt(unittest.TestCase):
    def test_strands_are_hidden_only_where_both_shirts_hide_them(self):
        loose = np.array([[2, 10], [20, 30], [40, 41]])
        gathered = np.array([[0, 4], [6, 25], [30, 40]])
        np.testing.assert_array_equal(belt.both(loose, gathered), [[2, 4], [6, 10], [20, 25]])
        self.assertEqual(belt.both(loose, np.zeros((0, 2), int)).shape, (0, 2))
        np.testing.assert_array_equal(belt.both(loose, loose), loose)

    def test_the_gathered_shirt_hides_only_what_the_loose_one_hides_too(self):
        resident = {"items": [{"slot": "shirt", "asset": "linen-shirt"}]}
        new = [{"slot": "shirt", "asset": "belted-shirt"}, {"slot": "sword-belt", "asset": "sword-belt"}]
        with tempfile.TemporaryDirectory() as tmp, mock.patch.object(belt, "gathered", return_value=iter(new)):
            folder = Path(tmp)
            np.array([[0, 12], [30, 42]], "<u4").tofile(folder / "linen-shirt.cover")
            np.array([[6, 36]], "<u4").tofile(folder / "belted-shirt.cover")
            self.assertEqual(belt.belt(folder, resident), new)
            runs = [np.fromfile(folder / f"{name}.cover", "<u4").tolist() for name in ("linen-shirt", "belted-shirt")]
        self.assertEqual(runs, [[0, 12, 30, 42], [6, 12, 30, 36]])

    def test_the_strap_does_not_take_the_place_of_the_girdle(self):
        self.assertFalse({"girdle", "buckle", *dress.CHOICES} & set(belt.STRAP.values()))
        with tempfile.TemporaryDirectory() as tmp:
            folder = Path(tmp)
            for end in ("bin", "cloth", "cover"):
                (folder / f"iron-buckle.{end}").write_bytes(b"iron")
            item = belt.renamed(folder, {"slot": "buckle", "asset": "iron-buckle", "vertices": 3})
            self.assertEqual(item, {"slot": "sword-buckle", "asset": "sword-buckle", "vertices": 3})
            self.assertEqual({p.stem for p in folder.iterdir()}, {"sword-buckle"})

    def test_a_belt_gathers_the_same_shirt_at_its_own_height(self):
        h = 14.6
        man = SimpleNamespace(h=h)
        with (
            mock.patch.object(hang, "Folds", return_value="open"),
            mock.patch.object(hang, "Belt", return_value="gathered") as strap,
            mock.patch.object(hang, "hang", side_effect=StopIteration) as hung,
        ):
            for waist in (None, cote.level(h)):
                with self.assertRaises(StopIteration):
                    shirt.fit(man, waist)
        (loose, *_), (belted, *_) = (call.args for call in hung.call_args_list)
        self.assertEqual(loose, belted)
        *_, folds, depth = hung.call_args_list[0].args
        self.assertEqual((folds, depth), ("open", loose.flare))
        *_, folds, depth = hung.call_args_list[1].args
        # A little more of the shirt than the way there is above the belt.
        self.assertEqual(folds, "gathered")
        self.assertAlmostEqual(depth, shirt.pit(h) - cote.level(h) + shirt.BLOUSE)
        self.assertEqual(strap.call_args.args[1:3], (cote.level(h), 0.5 * girdle.WIDTH))

    def test_nothing_of_the_finished_man_changes(self):
        items = [
            {"slot": "body", "asset": "resident"},
            {"slot": "aketon", "asset": "aketon", "hides": ["shirt", "girdle"], "worn": False},
        ]
        new = [{"slot": "shirt", "asset": "belted-shirt"}]
        with tempfile.TemporaryDirectory() as tmp, mock.patch.object(belt, "belt", return_value=new):
            man, dest = Path(tmp) / "man", Path(tmp) / "belted"
            man.mkdir()
            (man / "resident.json").write_text(json.dumps({"items": items}))
            (man / "resident.bin").write_bytes(b"skin")
            (man / "armour.hga").write_bytes(b"baked for the first manifest")
            resident = belt.add(man, dest)
            self.assertEqual(resident["items"][0], items[0])
            self.assertEqual(resident["items"][1]["hides"], ["shirt", "girdle", "sword-belt", "sword-buckle"])
            self.assertEqual(resident["items"][2], {**new[0], "worn": False})
            self.assertEqual((dest / "resident.bin").read_bytes(), b"skin")
            self.assertFalse((dest / "armour.hga").exists())
            self.assertEqual(json.loads((man / "resident.json").read_text()), {"items": items})
            with self.assertRaises(FileExistsError):
                belt.add(man, dest)


if __name__ == "__main__":
    unittest.main()
