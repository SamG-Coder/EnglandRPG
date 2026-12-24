"""New shirts for a finished man, checked without fitting anybody."""

import hashlib
import json
import struct
import tempfile
import unittest
from pathlib import Path
from unittest import mock

import belt
import numpy as np
import reshirt
from mesh import write_item

H = 0.0146
FIT = {"asset": "resident", "covers": "resident"}


def triangle(folder, slot, name, layer, at):
    """An item of one face as large as a hand, before his chest."""
    v = np.zeros((3, 16), "<f4")
    v[:, :3] = np.array([[0, 0, 0], [0.08, 0, 0], [0, 0, 0.08]]) + at
    v[:, 5] = -1.0
    return write_item(folder, slot, name, [(layer, v, np.array([[0, 1, 2]]))])


def dressed(folder, *, cote=False, belted=True):
    """A man of a few faces who owns two shirts, with contact fields."""
    folder.mkdir()
    slots = [("body", "resident", "skin", 0.0), ("shirt", "linen-shirt", "cloth", -0.02)]
    slots.append(("aketon", "quilted-aketon", "cloth", -0.06))
    if belted:
        slots.append(("shirt", "belted-shirt", "cloth", -0.03))
        slots.append(("sword-belt", "sword-belt", "cloth", -0.04))
        slots.append(("sword-buckle", "sword-buckle", "metal", -0.05))
    if cote:
        slots.append(("cote", "blue-wool-cote", "cloth", -0.04))
    items = [triangle(folder, slot, name, layer, [0.0, y, 1.2]) for slot, name, layer, y in slots]
    for item in items[2:]:
        item["worn"] = False
    for item in items[1:]:
        (folder / f"{item['asset']}.cloth").write_bytes(b"old")
        (folder / f"{item['asset']}.cover").write_bytes(b"old")
    (folder / "flesh.hgf").write_bytes(b"flesh")
    path = folder / "resident.json"
    path.write_text(json.dumps(dict(items=items, motion=dict(stature=H))))
    inner = np.zeros(reshirt.anatomy.SHAPE, np.uint8)
    for k, bit in enumerate((4, 8, 16, 32)):
        inner[100, 40, 60 + k] = bit
    with mock.patch("builtins.print"):
        reshirt.anatomy.finish(path, inner)
    return {p.name: p.read_bytes() for p in folder.iterdir()}


def anew(folder, _, belted):
    """What the fitting would do, with cloth that lies elsewhere."""
    slots = [("shirt", "linen-shirt", "cloth", 1.4)]
    if belted:
        slots.append(("shirt", "belted-shirt", "cloth", 1.3))
        slots += [("sword-belt", "sword-belt", "cloth", 1.0), ("sword-buckle", "sword-buckle", "metal", 1.0)]
    for _, name, *_ in slots:
        for end in ("bin", "cloth", "cover"):
            if (folder / f"{name}.{end}").exists():
                raise AssertionError(f"The old {name}.{end} is still there")
        (folder / f"{name}.cloth").write_bytes(b"new")
    return [triangle(folder, slot, name, layer, [0.0, -0.02, z]) for slot, name, layer, z in slots]


class Reshirt(unittest.TestCase):
    def setUp(self):
        tmp = tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.man, self.dest = Path(tmp.name) / "man", Path(tmp.name) / "new" / "man"

    def swap(self):
        with mock.patch.object(reshirt, "anew", side_effect=anew):
            return reshirt.add(self.man, self.dest)

    def test_only_what_belongs_to_the_shirts_changes(self):
        before = dressed(self.man)
        self.swap()
        after = {p.name: p.read_bytes() for p in self.dest.iterdir()}
        changed = {name for name in {*before, *after} if before.get(name) != after.get(name)}
        shirts = ("linen-shirt", "belted-shirt", "sword-belt", "sword-buckle")
        # The mock writes no covers, so the old ones have to be gone.
        fits = {f"{name}.{end}" for name in shirts for end in ("bin", "cloth", "cover")}
        fields = {"anatomy.hga", "clothes.hga", "armour.hga"}
        self.assertEqual(changed, {*fits, *fields, "resident.json"})
        self.assertEqual({p.name: p.read_bytes() for p in self.man.iterdir()}, before)

    def test_every_item_keeps_its_place_and_is_worn_as_before(self):
        dressed(self.man)
        old = json.loads((self.man / "resident.json").read_text())
        new = self.swap()
        self.assertEqual(new, json.loads((self.dest / "resident.json").read_text()))
        for a, b in zip(old["items"], new["items"], strict=True):
            self.assertEqual((a["slot"], a["asset"], a.get("worn")), (b["slot"], b["asset"], b.get("worn")))
        self.assertEqual(old["motion"], new["motion"])
        fresh = [{"slot": "shirt", "asset": "linen-shirt", "vertices": 9, "covers": "resident"}]
        was = [{"slot": "shirt", "asset": "linen-shirt", "vertices": 3, "worn": False}, FIT]
        self.assertEqual(list(reshirt.swapped(was, fresh)), [dict(fresh[0], worn=False), FIT])

    def test_the_contact_fields_show_the_new_shirt_round_the_same_body(self):
        dressed(self.man)
        self.swap()
        seal = hashlib.sha256((self.dest / "resident.json").read_bytes()).digest()
        grids = []
        for folder in (self.man, self.dest):
            raw = (folder / "anatomy.hga").read_bytes()
            grids.append(np.frombuffer(raw, np.uint8, offset=44).reshape(reshirt.anatomy.SHAPE))
        for name, kind in (("anatomy", b"HGA1"), ("clothes", b"HGC1"), ("armour", b"HGW1")):
            raw = (self.dest / f"{name}.hga").read_bytes()
            self.assertEqual(struct.unpack("<4s32sff", raw[:44]), (kind, seal, np.float32(H), 0.0))
        old, new = grids
        cloth = np.uint8(reshirt.anatomy.CLOTH)
        np.testing.assert_array_equal(old & ~cloth, new & ~cloth)
        up = reshirt.anatomy.START[2]
        self.assertFalse((old[int(1.4 / 0.008) - up :] & cloth).any())
        self.assertTrue((new[int(1.4 / 0.008) - up :] & cloth).any())

    def test_a_man_whose_fields_belong_to_other_clothes_is_refused(self):
        dressed(self.man)
        path = self.man / "resident.json"
        path.write_text(path.read_text() + " ")
        with self.assertRaisesRegex(ValueError, "other clothes"):
            self.swap()
        self.assertFalse(self.dest.parent.exists())

    def test_a_man_without_contact_fields_gets_none(self):
        dressed(self.man, belted=False)
        for path in self.man.glob("*.hga"):
            path.unlink()
        resident = self.swap()
        self.assertEqual([item["asset"] for item in resident["items"]], ["resident", "linen-shirt", "quilted-aketon"])
        self.assertFalse(list(self.dest.glob("*.hga")))

    def test_a_man_with_a_cote_is_refused(self):
        dressed(self.man, cote=True)
        with self.assertRaisesRegex(ValueError, "hang as one cloth"):
            self.swap()
        self.assertFalse(self.dest.parent.exists())

    def test_nothing_is_written_over_or_into_a_man(self):
        before = dressed(self.man)
        self.dest.mkdir(parents=True)
        with self.assertRaises(FileExistsError):
            self.swap()
        self.dest = self.man / "new" / "man"
        with self.assertRaisesRegex(ValueError, "outside"):
            self.swap()
        self.assertEqual({p.name: p.read_bytes() for p in self.man.iterdir()}, before)

    def test_both_shirts_and_the_strap_are_fitted_with_the_cut_of_today(self):
        made = []

        class Now:
            """A pool that does everything at once and here."""

            def __init__(self, _):
                pass

            def __enter__(self):
                return self

            def __exit__(self, *_):
                pass

            def submit(self, work, *args):
                return mock.Mock(result=lambda result=work(*args): result)

        def make(_, man, waist=None):
            made.append((man, waist))
            name = reshirt.shirt.NAME if waist is None else reshirt.shirt.BELTED
            return {"slot": "shirt", "asset": name}, "surface"

        man = mock.Mock(h=14.6)
        strap = [{"slot": "girdle", "asset": "leather-girdle"}, {"slot": "buckle", "asset": "iron-buckle"}]
        with (
            mock.patch.object(reshirt, "ProcessPoolExecutor", Now),
            mock.patch.object(belt, "wearer", return_value=(FIT, man)),
            mock.patch.object(belt.shirt, "make", side_effect=make),
            mock.patch.object(belt.coverage, "fit") as hidden,
            mock.patch.object(belt.cote, "gathers", return_value="ring"),
            mock.patch.object(belt.girdle, "make", return_value=strap),
            mock.patch.object(belt, "trim") as trim,
            tempfile.TemporaryDirectory() as tmp,
        ):
            items = reshirt.anew(Path(tmp), {}, True)
            one = reshirt.anew(Path(tmp), {}, False)
        names = ["linen-shirt", "belted-shirt", "sword-belt", "sword-buckle"]
        self.assertEqual([item["asset"] for item in items], names)
        self.assertEqual([item["asset"] for item in one], names[:1])
        self.assertEqual(made, [(man, None), (man, belt.cote.level(14.6)), (man, None)])
        self.assertEqual([call.args[1][1]["asset"] for call in hidden.call_args_list], [*names[:2], names[0]])
        trim.assert_called_once_with(Path(tmp), items[1], items[0])


if __name__ == "__main__":
    unittest.main()
