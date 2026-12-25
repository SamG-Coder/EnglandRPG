"""Checks of the head cloths of the women and of the women of York, on a
made-up head and without an export."""

import json
import tempfile
import unittest
from collections import Counter
from pathlib import Path

import crowd
import numpy as np
import townswomen
import woman
from wardrobe import dress, kerchief, kirtle

HERE = Path(__file__).parents[2]
CHEST = 1440.0


def ball(middle, half, count=60):
    """Points and directions of an egg."""
    a, b = np.meshgrid(np.linspace(0.02, np.pi - 0.02, count), np.linspace(0, 2 * np.pi, 2 * count, endpoint=False))
    n = np.stack((np.sin(a) * np.cos(b), np.sin(a) * np.sin(b), np.cos(a)), -1).reshape(-1, 3)
    return middle + n * half, n


def bust():
    """Head and neck as two eggs, then the shoulders as a flat third one."""
    head = ball(np.array([0.0, -10.0, 1622.0]), np.array([76.0, 92.0, 112.0]))
    neck = ball(np.array([0.0, 10.0, 1500.0]), np.array([52.0, 54.0, 120.0]))
    return [np.concatenate(k) for k in zip(head, neck, strict=True)], ball(np.array([0.0, 14.0, CHEST - 90.0]), np.array([190.0, 92.0, 104.0]), 120)[0]


def hairs(roots, steps):
    """Tubes of rings of three corners from each root through its steps."""
    ring = 0.05 * np.array([[1.0, 0.0, 0.0], [-0.5, 0.8, 0.0], [-0.5, -0.8, 0.0]])
    path = roots[:, None] + steps
    v = np.zeros((*path.shape[:2], 3, 16), "<f4")
    v[..., :3] = 0.001 * (path[:, :, None] + ring)
    tube = np.array([0, 1, 3, 3, 1, 4, 1, 2, 4, 4, 2, 5, 2, 0, 5, 5, 0, 3])
    n, m = path.shape[:2]
    first = 3 * (m * np.arange(n)[:, None] + np.arange(m - 1))
    return v.reshape(-1, 16), (first[..., None] + tube).reshape(-1, 3).astype("<u4")


class Linen(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.tmp = tempfile.TemporaryDirectory()
        cls.folder = Path(cls.tmp.name)
        cls.skin, cls.shoulders = bust()
        # One strand grows at the brow and goes back, one hangs as a plait.
        a = np.radians(np.linspace(68.0, 15.0, 17))
        back = np.stack((np.full(17, 10.0), -10.0 - 92.5 * np.sin(a), 1622.0 + 112.5 * np.cos(a)), -1)
        brow, back = back[:1], back - back[0]
        plait = np.array([[50.0, 40.0, 1560.0]])
        down = np.stack((np.zeros(9), np.zeros(9), np.linspace(0, -300, 9)), -1)
        (a, s), (b, t) = hairs(brow, back), hairs(plait, down)
        v, t = np.concatenate((a, b)), np.concatenate((s, t + len(a)))
        with (cls.folder / "her.bin").open("wb") as f:
            v.tofile(f)
            t.tofile(f)
        cls.first = len(a)
        cls.body = dict(asset="her", vertices=len(v), triangles=len(t), sections=[dict(layer="hair", triangles=len(t))])
        wear = ("wimple", "veil")
        cls.items = list(kerchief.make(cls.folder, cls.body, cls.skin, cls.shoulders, 0.0, wear))
        cls.items += list(kerchief.make(cls.folder, cls.body, cls.skin, cls.shoulders, 0.0, ("kerchief",)))

    @classmethod
    def tearDownClass(cls):
        cls.tmp.cleanup()

    def points(self, item):
        v = np.fromfile(self.folder / (item["asset"] + ".bin"), "<f4", 16 * item["vertices"]).reshape(-1, 16)
        return v[:, :3].astype(float) * 1000.0

    def test_linen_stays_outside_of_head_neck_and_shoulders(self):
        eggs = (
            ([0.0, -10.0, 1622.0], [76.0, 92.0, 112.0]),
            ([0.0, 10.0, 1500.0], [52.0, 54.0, 120.0]),
            ([0.0, 14.0, CHEST - 90.0], [190.0, 92.0, 104.0]),
        )
        for item in self.items:
            p = self.points(item)
            for middle, half in eggs:
                with self.subTest(item["asset"], half=half):
                    self.assertGreater(np.linalg.norm((p - middle) / half, axis=1).min(), 0.99)

    def test_the_face_stays_free_and_the_crown_is_covered(self):
        for item in self.items:
            p = self.points(item)
            face = (np.abs(p[:, 0]) < 40.0) & (p[:, 1] < -60.0) & (p[:, 2] > 1520.0) & (p[:, 2] < 1660.0)
            self.assertFalse(face.any(), item["asset"])
            if item["slot"] == "veil":
                self.assertGreater(p[:, 2].max(), 1735.0)

    def test_a_veil_ends_over_the_shoulders_and_a_wimple_goes_below_the_chin(self):
        wimple, veil = (self.points(item) for item in self.items[:2])
        self.assertGreater(veil[:, 2].min(), 1380.0)
        front = wimple[(np.abs(wimple[:, 0]) < 8.0) & (wimple[:, 1] < 0.0)]
        self.assertLess(front[:, 2].min(), 1420.0)
        self.assertLess(front[:, 2].max(), 1512.0)

    def test_plaits_are_pinned_up_and_the_hair_at_the_brow_shows_to_the_edge(self):
        for item in self.items:
            if not item.get("covers"):
                continue
            spans = np.fromfile(self.folder / (item["asset"] + ".cover"), "<u4").reshape(-1, 2)
            gone = np.zeros(self.body["vertices"], bool)
            for a, b in spans:
                self.assertEqual((a % 3, b % 3), (0, 0))
                gone[a:b] = True
            with self.subTest(item["asset"]):
                self.assertTrue(gone[self.first :].all())
                self.assertFalse(gone[:6].any())
                self.assertTrue(gone[self.first - 3 : self.first].all())

    def test_stretched_linen_spans_a_hollow_and_never_cuts_in(self):
        near = np.array([80.0, 60.0, 50.0, 52.0, 70.0, 90.0])
        out = kerchief.taut(near, 0.0)
        np.testing.assert_allclose(out, 80.0 + 2.0 * np.arange(6))
        self.assertTrue((kerchief.taut(near, 0.4) >= near).all())


class Clothes(unittest.TestCase):
    def test_head_cloths_go_with_a_kirtle_and_a_wimple_goes_below_a_veil(self):
        for pieces in townswomen.FITTED.values():
            self.assertTrue(dress.gown(pieces))
            self.assertTrue(set(pieces) <= set(dress.CHOICES))
        for wrong in (
            ["cote", "kerchief"],
            ["grey-kirtle", "wimple"],
            ["grey-kirtle", "kerchief", "veil"],
            ["grey-kirtle", "cote"],
        ):
            with self.subTest(wrong), self.assertRaises(ValueError):
                dress.gown(wrong)

    def test_a_stout_woman_gets_a_wider_kirtle_and_ellen_keeps_hers(self):
        class Her:
            h = 0.0

            def __init__(self, half):
                a = np.linspace(0, 2 * np.pi, 200, endpoint=False)
                rings = [np.column_stack((half * np.cos(a), 0.7 * half * np.sin(a), np.full(200, z))) for z in range(900, 1300, 5)]
                self.trunk = np.concatenate(rings)

        self.assertEqual(kirtle.size(Her(120.0)), (258.0, 222.0))
        chest, waist = kirtle.size(Her(190.0))
        self.assertGreater(chest, 270.0)
        self.assertGreater(waist, 270.0)
        self.assertEqual(kirtle.shape(0.0), kirtle.shape(0.0, 258.0, 222.0))


class York(unittest.TestCase):
    def test_every_trade_of_a_woman_in_york_has_somebody_who_looks_like_it(self):
        people = json.loads((HERE / "assets/life/york-people.json").read_text(encoding="utf-8"))["outsiders"]
        trades = {p["called"].removeprefix("the ") for p in people if p["sex"] == "f"}
        self.assertEqual(trades - {k for p in townswomen.PEOPLE for k in p.can}, set())

    def test_each_of_them_is_grown_up_and_no_two_are_alike(self):
        looks = [(p.body, str(p.dyes), p.head) for p in townswomen.PEOPLE]
        self.assertEqual(len(looks), len(set(looks)))
        names = [p.name for p in townswomen.PEOPLE]
        self.assertFalse(set(names) & {p.name for p in crowd.PEOPLE})
        for p in townswomen.PEOPLE:
            with self.subTest(p.name):
                self.assertTrue(p.woman)
                self.assertGreater(p.age, 20)
                self.assertLessEqual(abs(p.age - woman.WOMEN[p.face].age), 6)
                self.assertTrue(not p.hair or p.hair in crowd.HAIR)
                self.assertTrue(all(a in crowd.WORN and b in crowd.DYES for a, b in p.dyes.values()))
                worn = f"{next(iter(p.dyes.values()))[0]}-kirtle" if p.dyes else ""
                self.assertTrue(not worn or worn in townswomen.FITTED[p.body])

    def test_each_woman_of_the_city_gets_a_body_of_about_her_age(self):
        people = json.loads(townswomen.YORK.read_text(encoding="utf-8"))["outsiders"]
        bodies = townswomen.bodies(people)
        ages = {p["id"]: p["age"] for p in people if p["sex"] == "f"}
        self.assertEqual(bodies.keys(), ages.keys())
        self.assertLess(np.mean([abs(ages[k] - b.age) for k, b in bodies.items()]), 6.0)
        # The whole city has many more women than there are bodies, so they are shared out evenly.
        even = len(ages) / len(townswomen.PEOPLE)
        self.assertLessEqual(max(Counter(b.name for b in bodies.values()).values()), 1.5 * even)

    def test_no_woman_is_tanned_whatever_her_rank(self):
        for p in townswomen.PEOPLE:
            with self.subTest(p.name):
                self.assertIn(p.skin, ("pale", "weathered"))
                if p.skin == "weathered":
                    self.assertTrue({"hawker", "countrywoman"}.intersection(p.can))

    def test_every_body_is_used_and_the_heads_are_dressed_in_several_ways(self):
        self.assertEqual({p.face for p in townswomen.PEOPLE}, woman.WOMEN.keys() - {"ellen"})
        cloths = [frozenset({"kerchief", "veil", "wimple"}.intersection(townswomen.FITTED[p.body])) for p in townswomen.PEOPLE]
        self.assertGreaterEqual(len(set(cloths)), 4)
        self.assertLess(sum("linen-apron" in townswomen.FITTED[p.body] for p in townswomen.PEOPLE), 0.6 * len(cloths))


if __name__ == "__main__":
    unittest.main()
