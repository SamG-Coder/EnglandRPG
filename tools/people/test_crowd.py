"""Checks of the clothes of the market and of the many people made from a few,
on made-up cloth and heads, without the local bake."""

import json
import tempfile
import unittest
from pathlib import Path

import complexion
import crowd
import numpy as np
from wardrobe import cote, dress, robe, tuck


def corners(count):
    v = np.zeros((count, 16), "<f4")
    v[:, 6] = 1.0
    v[:, 7] = 0.028
    return v


def strand(root, tip, colour, start, pieces=4):
    """A tube of rings of three corners, as the light forms have it."""
    share = np.linspace(0.0, 1.0, pieces + 1)[:, None]
    middle = np.array(root) * (1.0 - share) + np.array(tip) * share
    ring = 1e-4 * np.array([[0.0, 0.0, 0.0], [1.0, 0.0, 0.0], [0.0, 1.0, 0.0]])
    v = corners(3 * (pieces + 1))
    v[:, :3] = (middle[:, None] + ring).reshape(-1, 3)
    v[:, 8:11] = colour
    tube = np.array([0, 1, 3, 3, 1, 4, 1, 2, 4, 4, 2, 5, 2, 0, 5, 5, 0, 3])
    t = (start + 3 * np.arange(pieces)[:, None] + tube).reshape(-1, 3)
    return v, t


class Many(unittest.TestCase):
    def test_a_new_dye_leaves_dirt_thread_and_metal_as_they_are(self):
        old, new = np.array(crowd.WORN["green"]), np.array(crowd.DYES["madder"])
        v = corners(5)
        dirt = np.array([0.03, 0.025, 0.02])
        v[0, 8:11] = old
        v[1, 8:11] = 0.8 * old
        v[2, 8:11] = old + dirt
        v[3, 8:11] = (0.36, 0.29, 0.19)  # linen thread
        v[4, 8:11] = old
        v[4, 7] = 0.8  # metal
        before = v.copy()
        crowd.dyed(v, "green", "madder")
        np.testing.assert_allclose(v[0, 8:11], new, atol=1e-6)
        np.testing.assert_allclose(v[1, 8:11], 0.8 * new, atol=1e-6)
        self.assertTrue((v[2, 8:11] > new).all())
        np.testing.assert_array_equal(v[3:], before[3:])

    def test_a_beard_can_go_or_be_cut_and_the_hair_of_the_head_stays(self):
        head = strand((0.02, 0.05, 1.70), (0.02, 0.09, 1.66), (0.1, 0.05, 0.02), 0)
        beard = strand((0.02, -0.10, 1.50), (0.02, -0.12, 1.46), (0.1, 0.05, 0.02), 15)
        v, t = np.concatenate((head[0], beard[0])), np.concatenate((head[1], beard[1]))
        _, less = crowd.trimmed(v, t, "gone", 0.0)
        np.testing.assert_array_equal(less, head[1])
        cut_, same = crowd.trimmed(v, t, "short", 0.0)
        np.testing.assert_array_equal(same, t)
        np.testing.assert_array_equal(cut_[:15], v[:15])
        np.testing.assert_allclose(cut_[15:18], v[15:18], atol=1e-6)
        long, short = (np.linalg.norm(k[27, :3] - k[15, :3]) for k in (v, cut_))
        self.assertAlmostEqual(short / long, 0.42, places=3)

    def test_no_hair_is_brighter_than_white_however_dark_its_neighbours_are(self):
        dark = [strand((x, 0.05, 1.70), (x, 0.09, 1.66), (0.1, 0.05, 0.02), 15 * k) for k, x in enumerate((0.0, 0.01, 0.02))]
        grey = strand((0.03, 0.05, 1.70), (0.03, 0.09, 1.66), (0.5, 0.48, 0.45), 45)
        v, t = (np.concatenate(k) for k in zip(*dark, grey, strict=True))
        old = crowd.Person("old", "old", "commoner", (), "", 70, {}, "white")
        turned, _ = crowd.groomed(v, t, 0, old, 0.0)
        self.assertLessEqual(turned[:, 8:11].max(), 1.0)
        self.assertGreater(turned[:, 8:11].min(), 0.3)

    def test_grey_hairs_stay_but_a_pale_head_takes_the_colour(self):
        faces = np.zeros((0, 3), "<u4")
        dark = crowd.Person("b", "a", "craftsman", (), "", 30, hair="dark")
        for pale in (1, 4):
            hairs = [
                strand((0.02 * k, 0.05, 1.70), (0.02 * k, 0.09, 1.66), (0.4, 0.38, 0.35) if k < pale else (0.2, 0.1, 0.04), 15 * k)
                for k in range(4)
            ]
            v, t = (np.concatenate(k) for k in zip(*hairs, strict=True))
            new, _ = crowd.groomed(v, np.concatenate((faces, t)), 0, dark, 0.0)
            still = np.abs(new[:15, 8:11] - v[:15, 8:11]).max() < 1e-6
            self.assertEqual(still, pale == 1)
            np.testing.assert_allclose(new[-1, 8:11], crowd.HAIR["dark"], rtol=0.1)

    def test_white_hair_is_no_brighter_than_the_game_takes(self):
        white = crowd.Person("b", "a", "poor", (), "", 70, hair="white")
        hairs = [strand((0.02 * k, 0.05, 1.70), (0.02 * k, 0.09, 1.66), c, 15 * k) for k, c in enumerate(((0.1, 0.05, 0.02), (0.9, 0.9, 0.8)))]
        v, t = (np.concatenate(k) for k in zip(*hairs, strict=True))
        new, _ = crowd.groomed(v, t, 0, white, 0.0)
        self.assertLessEqual(new[:, 8:11].max(), 1.0)

    def test_each_person_is_known_by_one_name_and_differs_from_his_double(self):
        names = [p.name for p in crowd.PEOPLE]
        self.assertEqual(len(names), len(set(names)))
        looks = [(p.body, str(p.dyes), p.hair, p.beard) for p in crowd.PEOPLE]
        self.assertEqual(len(looks), len(set(looks)))
        for p in crowd.PEOPLE:
            with self.subTest(p.name):
                self.assertTrue(p.can)
                self.assertIn(p.beard, crowd.STYLES)
                self.assertIn(p.skin or crowd.SKINS[p.rank], complexion.TONES)
                self.assertTrue(not p.hair or p.hair in crowd.HAIR)
                self.assertTrue(all(a in crowd.WORN and b in crowd.DYES for a, b in p.dyes.values()))

    def test_a_person_keeps_every_file_that_he_does_not_change(self):
        with tempfile.TemporaryDirectory() as tmp:
            source, out = Path(tmp) / "a", Path(tmp) / "b"
            source.mkdir()
            items = []
            for slot, dye in (("boots", "grey"), ("cote", "green")):
                v = corners(3)
                v[:, 8:11] = crowd.WORN[dye]
                t = np.array([[0, 1, 2]], "<u4")
                (source / f"{slot}-near.bin").write_bytes(v.tobytes() + t.tobytes())
                section = dict(layer="cloth", triangles=1)
                items.append(dict(slot=slot, asset=f"{slot}-near", vertices=3, triangles=1, sections=[section]))
            (source / "wool.maps").write_bytes(b"threads")
            man = dict(motion=dict(stature=0.0), items=items)
            (source / "resident.json").write_text(json.dumps(man))
            person = crowd.Person("b", "a", "craftsman", ("baker",), "", 30, {"cote": ("green", "woad")})
            crowd.make(source, out, person)
            same = [(source / k).read_bytes() == (out / k).read_bytes() for k in ("boots-near.bin", "wool.maps")]
            self.assertEqual(same, [True, True])
            v = np.frombuffer((out / "cote-near.bin").read_bytes(), "<f4", 48).reshape(3, 16)
            np.testing.assert_allclose(v[:, 8:11], [crowd.DYES["woad"]] * 3, atol=1e-6)


    def test_his_skin_is_that_of_his_work(self):
        face = corners(3)
        face[:, :3] = [[0.0, -0.10, 1.60], [0.01, -0.10, 1.60], [0.0, -0.10, 1.61]]
        face[:, 8:11] = (1.0, 0.5, 0.4)
        hair, t = strand((0.02, 0.05, 1.70), (0.02, 0.09, 1.66), (0.1, 0.05, 0.02), 3)
        v, t = np.concatenate((face, hair)), np.concatenate(([[0, 1, 2]], t)).astype("<u4")
        sections = [dict(layer="skin", triangles=1), dict(layer="hair", triangles=len(t) - 1)]
        item = dict(slot="body", asset="body-near", vertices=len(v), triangles=len(t), sections=sections)
        with tempfile.TemporaryDirectory() as tmp:
            source = Path(tmp) / "a"
            source.mkdir()
            (source / "body-near.bin").write_bytes(v.tobytes() + t.tobytes())
            (source / "resident.json").write_text(json.dumps(dict(motion=dict(stature=0.0), items=[item])))
            for rank, own, tone in (("noble", "", "pale"), ("poor", "", "field"), ("clergy", "weathered", "weathered")):
                person = crowd.Person(rank, "a", rank, ("friar",), "", 30, skin=own)
                crowd.make(source, Path(tmp) / rank, person)
                new = np.fromfile(Path(tmp) / rank / "body-near.bin", "<f4", 16 * len(v)).reshape(-1, 16)
                np.testing.assert_allclose(new[:3, 8:11], [complexion.TONES[tone]] * 3, rtol=1e-5)
                np.testing.assert_allclose(new[3:, 8:11], hair[:, 8:11], rtol=1e-5)


class Hair(unittest.TestCase):
    def test_a_beard_stays_behind_the_hood_and_keeps_its_length(self):
        x, z = np.meshgrid(np.arange(-60.0, 61.0, 4.0), np.arange(1400.0, 1521.0, 4.0))
        place = np.stack((x, np.full_like(x, -100.0), z), -1).reshape(-1, 3)
        cloth = place, np.broadcast_to([0.0, -1.0, 0.0], place.shape)
        ring = 0.05 * np.array([[1.0, 0.0, 0.0], [-0.5, 0.8, 0.0], [-0.5, -0.8, 0.0]])
        share = np.linspace(0.0, 1.0, 13)[:, None]
        through = np.array([0.0, -88.0, 1460.0]) + share * [0.0, -24.0, -10.0]
        clear = np.array([20.0, -60.0, 1460.0]) + share * [0.0, -20.0, -10.0]
        points = np.concatenate([(k[:, None] + ring).reshape(-1, 3) for k in (through, clear)])
        moved, changed = tuck.bent(points, np.array([0, 39]), np.array([39, 78]), cloth)
        self.assertGreater(moved[:39, 1].min(), -100.0)
        np.testing.assert_array_equal(moved[39:], points[39:])
        self.assertEqual(changed[13:].sum(), 0)
        step = [np.linalg.norm(np.diff(k[:39].reshape(-1, 3, 3).mean(1), axis=0), axis=1) for k in (points, moved)]
        np.testing.assert_allclose(step[1], step[0], atol=1e-6)


class Market(unittest.TestCase):
    def test_what_cannot_be_worn_together_is_refused(self):
        whole = ["hose", "boots", "gown", "girdle", "purse", "felt-hat"]
        self.assertEqual(dress.spread(whole), dress.spread(["cote"]))
        for choices in [
            ["gown"],
            ["gown", "cote", "girdle"],
            ["linen-apron"],
            ["cote", "girdle", "linen-apron"],
            ["cote", "linen-girdle", "purse"],
            ["patches"],
            ["coif", "felt-hat"],
            ["hood-up", "cote"],
        ]:
            with self.subTest(choices=choices), self.assertRaises(ValueError):
                dress.spread(choices)

    def test_a_long_garment_hangs_to_its_hem(self):
        for kind in (robe.GOWN, robe.HABIT):
            with self.subTest(kind.name):
                shape = robe.shape(kind, 0.0)
                self.assertGreater(shape.hem, shape.waist)
                self.assertAlmostEqual(cote.pit(0.0) - shape.length + 30.0, kind.hem)


if __name__ == "__main__":
    unittest.main()
