"""Soldiers of the company: what they may wear, and hoods that lie upon a jack."""

import itertools
import unittest

import numpy as np
import soldiers
from traits import TRAITS


class Hood:
    def __init__(self, v):
        self.v = v

    def save(self):
        pass


class Two:
    stature = 0.0

    def __init__(self, hood, jack):
        self.things = {"hood": [Hood(hood)], "aketon": [Hood(jack)]}

    def pieces(self, *slots):
        return [p for s in slots for p in self.things[s]]


def shell(radius, count=70):
    """A quarter of a ball round the place between the shoulders."""
    a, b = np.meshgrid(np.linspace(-0.9, 0.9, count), np.linspace(-0.2, 0.9, count))
    way = np.column_stack((np.sin(a.ravel()) * np.cos(b.ravel()), -np.cos(a.ravel()) * np.cos(b.ravel()), np.sin(b.ravel())))
    v = np.zeros((count * count, 16))
    v[:, :3], v[:, 4:7] = way * radius + (0, 0.01, 1.18), way
    return v


class Soldiers(unittest.TestCase):
    def test_they_wear_what_archers_wear(self):
        self.assertEqual(len(soldiers.CLOTHES), 10)
        for p in soldiers.CLOTHES:
            self.assertIn("apron", p.without)
            # Whoever wears the jack wears a hood: the collar of the watch is open there.
            if "man-of-the-watch" in p.takes:
                self.assertIn("cote", p.without)
                self.assertTrue(any("hood" in slots for slots in p.takes.values()))

    def test_ten_heads_from_ten_men(self):
        self.assertEqual(len(soldiers.HEADS), len({p.base for p in soldiers.HEADS}))
        self.assertEqual(len(soldiers.HEADS), len(soldiers.CLOTHES))
        for p in soldiers.HEADS:
            self.assertTrue(20 <= p.age <= 50, p.base)
            self.assertLessEqual(set(p.traits), set(TRAITS))
            self.assertLessEqual(max(map(abs, p.traits.values())), 1.0)
        for a, b in itertools.combinations(soldiers.HEADS, 2):
            far = np.linalg.norm([a.traits.get(k, 0) - b.traits.get(k, 0) for k in TRAITS])
            self.assertGreater(far, 1.8, (a.base, b.base))

    def test_ages_beards_and_sick(self):
        looks = [p.looks for p in soldiers.HEADS]
        self.assertEqual(sum(p.sick > 0 for p in soldiers.HEADS), 2)
        self.assertEqual(sum(k.get("grey", 0) > 0.5 for k in looks), 2)
        self.assertEqual(sum(k.get("beard") == "whole" for k in looks), 2)
        self.assertGreaterEqual(sum(p.stubble > 0.3 for p in soldiers.HEADS), 3)
        self.assertTrue(any(k.get("cut", 1) < 0.4 for k in looks))

    def test_a_hood_comes_out_of_the_jack_without_a_tear(self):
        def after(radius):
            who = Two(shell(radius), shell(0.200))
            soldiers.over(who, "hood", "aketon", gap=0.009)
            return np.linalg.norm(who.things["hood"][0].v[:, :3] - (0, 0.01, 1.18), axis=1).reshape(70, 70)

        out = after(0.190)
        self.assertGreater(out.min(), 0.205)
        self.assertLess(out.max(), 0.214)
        self.assertLess(max(abs(np.diff(out, axis=0)).max(), abs(np.diff(out, axis=1)).max()), 0.001)
        self.assertLess(abs(after(0.225) - 0.225).max(), 1e-6)

    def test_what_lies_below_a_hood_stays_there(self):
        who = Two(shell(0.200), shell(0.203))
        soldiers.tucked(who, "hood", "aketon", gap=0.006)
        out = np.linalg.norm(who.things["aketon"][0].v[:, :3] - (0, 0.01, 1.18), axis=1)
        self.assertTrue(np.allclose(out, 0.194))
        self.assertTrue(np.allclose(who.things["hood"][0].v, shell(0.200)))

    def test_sleeves_reach_over_the_wrists(self):
        def arm(low, high, aside, sleeve):
            z = np.repeat(np.linspace(low, high, 80), 24)
            turn = np.tile(np.linspace(0, 6.2, 24), 80)
            v = np.concatenate([np.column_stack((s * (0.3 + aside) + 0.03 * np.cos(turn), 0.03 * np.sin(turn), z)) for s in (1, -1)])
            out = np.zeros((len(v), 16))
            out[:, :3], out[:, 15] = v, sleeve
            return Hood(out)

        who = Two(None, None)
        body, coat = arm(0.65, 0.835, 0.0, 0), arm(0.851, 1.3, 0.012, 1)
        body.item = coat.item = {}
        far = [Hood(p.v.copy()) for p in (body, coat)]
        for p in far:
            p.item = {"far": True}
        who.things = {"body": [body, far[0]], "cote": [coat, far[1]], "aketon": [], "shirt": []}
        soldiers.cuffed(who, over=0.055)
        for p in (coat, far[1]):
            self.assertAlmostEqual(p.v[:, 2].min(), 0.780, places=3)
            self.assertAlmostEqual(p.v[:, 2].max(), 1.3, places=3)
            right = p.v[(p.v[:, 0] > 0) & (p.v[:, 2] < 0.84)]
            self.assertAlmostEqual(right[:, 0].mean(), 0.3, places=2)

    def test_a_new_dye_leaves_nothing_of_the_old_one(self):
        v = np.zeros((400, 16))
        v[:, 8:11] = np.where(np.arange(400)[:, None] % 2, (0.2, 0.02, 0.02), (0.06, 0.06, 0.09))
        cloth = Hood(v)
        soldiers.redyed(cloth, (0.05, 0.06, 0.07))
        share = v[:, 8:11] / (0.05, 0.06, 0.07)
        self.assertTrue(np.allclose(share, share[:, :1]))


if __name__ == "__main__":
    unittest.main()
