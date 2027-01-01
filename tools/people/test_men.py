"""Checks for what makes each man of the crowd somebody of his own. None of them
needs an export."""

import itertools
import unittest

import crowd
import heads
import men
import numpy as np

MEN = [p for p in crowd.PEOPLE if not p.woman]


class Bare:
    """Hair on a flat head, as much of heads.Body as the barber needs."""

    def __init__(self, roots, size=12.0, rings=5):
        run = np.linspace(0, size, rings)[:, None, None] * (0, -0.6, -0.8)
        ring = np.array(((0.05, 0, 0), (-0.05, 0, 0.05), (0, 0, -0.05)))
        self.p = np.concatenate([(np.array(r, float) + run + ring).reshape(-1, 3) for r in roots])
        tube = np.array(((0, 1, 3), (3, 1, 4), (1, 2, 4), (4, 2, 5), (2, 0, 5), (5, 0, 3)))
        one = (3 * np.arange(rings - 1)[:, None, None] + tube).reshape(-1, 3)
        self.t = np.concatenate([one + 3 * rings * k for k in range(len(roots))])
        self.v = np.zeros((len(self.p), 16), "f4")
        self.hair, self.item = [self.t], dict(sections=[dict(triangles=len(self.t))])

    def changed(self, p, v, t):
        self.p, self.v, self.t, self.hair = p, v, t, [t]


class Heads(unittest.TestCase):
    def test_a_name_always_has_the_same_looks_and_another_name_has_others(self):
        self.assertEqual(men.drawn("a", 30), men.drawn("a", 30))
        self.assertNotEqual(men.drawn("a", 30).traits, men.drawn("b", 30).traits)

    def test_no_place_goes_too_far_and_both_sides_are_alike(self):
        for p in MEN[:12]:
            with self.subTest(p.name):
                by = men.shift(men.of(p, "field").traits)
                self.assertLess(np.linalg.norm(by, axis=-1).max(), men.MOST)
                np.testing.assert_allclose(by, by[:, ::-1] * [-1, 1, 1], atol=1e-4)

    def test_the_eyes_stay_at_their_height_and_the_neck_does_not_move(self):
        row = abs(heads.ROWS - 508).argmin()
        for p in MEN[:12]:
            with self.subTest(p.name):
                by = men.shift(men.of(p, "field").traits)
                self.assertLess(abs(by[row][abs(abs(heads.COLUMNS) - 150) < 4].mean(0)[1:]).max(), 0.6)
                self.assertLess(np.linalg.norm(by[0], axis=-1).max(), 0.05)

    def test_nobody_has_the_head_of_another(self):
        seen = (heads.ROWS > 230) & (heads.ROWS < 680)
        shifts = {p.name: men.shift(men.of(p, "field").traits)[seen][:, abs(heads.COLUMNS) < 260] for p in MEN}
        body = {p.name: p.body for p in MEN}
        for a, b in itertools.combinations(shifts, 2):
            far = np.linalg.norm(shifts[a] - shifts[b], axis=-1).mean()
            # Whoever starts from another head differs by that already.
            self.assertGreater(far, 1.8 if body[a] == body[b] else 1.2, (a, b))


class Marks(unittest.TestCase):
    def test_a_broken_nose_bends_the_bridge_and_leaves_the_eyes(self):
        p = np.array([(0, -125, 1584), (0, -125, 1565), (32, -105, 1600), (0, -118, 1540)], float)
        by = men.broken(p, 1.0) - p
        self.assertGreater(by[0, 0], 2.0)
        self.assertLess(by[1, 0], 0.0)
        self.assertLess(abs(by[2:]).max(), 0.05)

    def test_bags_stand_out_below_both_eyes_alike(self):
        p = np.array([(32, -100, 1586), (-32, -100, 1586), (32, -100, 1600), (0, -120, 1586)], float)
        by = men.bagged(p, 1.0) - p
        self.assertLess(by[0, 1], -1.2)
        self.assertAlmostEqual(by[0, 1], by[1, 1])
        self.assertLess(abs(by[2:]).max(), 0.1)


class Hair(unittest.TestCase):
    ROOTS = (0, 40, 1700), (0, -118, 1545), (6, -105, 1500), (70, -40, 1540)  # crown, lip, chin, cheek

    def shaved(self, **looks):
        body = Bare(self.ROOTS)
        old = men.rims, men.features.browed
        men.rims, men.features.browed = lambda *_: None, lambda root, *_: np.zeros(len(root), bool)
        try:
            body.skin = None
            men.groomed(body, men.Looks(**looks), 1)
        finally:
            men.rims, men.features.browed = old
        return body

    def test_each_beard_leaves_its_part_and_the_hair_of_the_head(self):
        for kind, left in dict(whole=4, short=4, gone=1, lip=2, chin=3, long=4).items():
            with self.subTest(kind):
                self.assertEqual(len(np.unique(self.shaved(beard=kind).t)) // 15, left)

    def test_a_short_beard_is_shorter_and_a_long_one_longer(self):
        def size(kind):
            body = self.shaved(beard=kind)
            return np.linalg.norm(body.p[30:33].mean(0) - body.p[42:45].mean(0))

        self.assertAlmostEqual(size("short") / size("whole"), 0.42, places=2)
        self.assertGreater(size("long") / size("whole"), 1.5)

    def test_a_bald_crown_has_no_hair(self):
        self.assertEqual(len(np.unique(self.shaved(bald=40.0).t)) // 15, 3)

    def test_the_very_young_have_no_long_beards(self):
        for k in range(60):
            self.assertNotIn(men.drawn(f"boy {k}", 19).beard, ("long", "forked"))


if __name__ == "__main__":
    unittest.main()
