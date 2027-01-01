"""Hair of one head on another: places along it, tubes, cuts and what lies below cloth."""

import unittest

import numpy as np
import strands


def straight(root, way, long):
    s = np.linspace(0, long, strands.RINGS)[:, None]
    return np.asarray(root, float) + s * np.asarray(way, float)


class Strands(unittest.TestCase):
    def test_tubes_are_what_the_game_reads(self):
        line = np.stack([straight((0, -100, 1650 + k), (0, -0.6, 0.8), 20) for k in range(4)])
        p, v, t = strands.tubes(line, np.full(4, 0.06), np.full((4, 3), 0.1), 5, np.zeros(16), 100)
        self.assertEqual((len(p), len(v), len(t)), (4 * 6 * 3, 4 * 6 * 3, 4 * 5 * 6))
        self.assertEqual((t.min(), t.max()), (100, 100 + len(p) - 1))
        pattern = np.array([0, 1, 3, 3, 1, 4, 1, 2, 4, 4, 2, 5, 2, 0, 5, 5, 0, 3])
        pieces = t.reshape(-1, 18)
        self.assertTrue((pieces - pieces[:, :1] == pattern).all())
        ring = p.reshape(4, 6, 3, 3)
        self.assertTrue(np.allclose(np.linalg.norm(ring[:, 0] - ring[:, 0].mean(1, keepdims=True), axis=2), 0.06))
        # It ends thin.
        self.assertLess(np.linalg.norm(ring[0, -1] - ring[0, -1].mean(0), axis=1).max(), 0.03)

    def test_a_bowl_cuts_what_hangs_below_it_and_nothing_else(self):
        rim = (-100.0, 100.0), (1600.0, 1600.0)
        down, up = straight((60, 0, 1620), (0, 0, -1), 40), straight((60, 0, 1620), (0, 0, 1), 40)
        below = straight((60, 0, 1590), (0, 0, -1), 20)
        line, keep = strands.cut_round(np.stack((down, up, below)), rim)
        self.assertEqual(keep.tolist(), [True, True, False])
        self.assertGreater(line[0, :, 2].min(), 1594)
        self.assertTrue(np.allclose(line[1], up))

    def test_hair_below_a_hat_is_left_out(self):
        cloth = np.full((181, 360), np.inf)
        cloth[:40] = 110.0
        top = straight(strands.MIDDLE + (0, 0, 95), (0, 1, 0), 10)
        side = straight(strands.MIDDLE + (90, 0, -20), (0, 0, -1), 20)
        line, keep = strands.under(np.stack((top, side)), cloth)
        self.assertEqual(keep.tolist(), [False, True])
        self.assertTrue(np.allclose(line[1], side))

    def test_a_hair_belongs_to_one_thing(self):
        root = np.array([(0, 0, 1700), (20, -100, 1500), (30, -105, 1618), (60, -40, 1590), (30, -100, 1600)], float)
        kind = strands.kinds(root, np.array((25.0, 6.0, 7.0, 12.0, 6.0)))
        self.assertEqual([strands.KINDS[k] for k in kind], ["head", "beard", "brow", "head", "down"])

    def test_a_line_of_hair_that_goes_back(self):
        r = np.random.default_rng(1)
        root = np.column_stack((r.uniform(-75, 75, 20000), np.full(20000, -80.0), r.uniform(1650, 1720, 20000)))
        gone = strands.receding(root, 20.0)
        self.assertTrue(gone[root[:, 2] < 1654].all())
        self.assertFalse(gone[root[:, 2] > 1690].any())
        temple, middle = (abs(abs(root[:, 0]) - 46) < 6), abs(root[:, 0]) < 6
        self.assertGreater(gone[temple].mean(), gone[middle].mean())

    def brows(self):
        r = np.random.default_rng(4)
        x = np.concatenate([s * r.uniform(12, 52, 3000) for s in (1, -1)])
        root = np.column_stack((x, np.full(6000, -100.0), 1620 + r.uniform(-4, 4, 6000)))
        return root[:, None] + np.linspace(0, 6, strands.RINGS)[None, :, None] * np.array([0, -0.5, 0.5])

    def test_a_brow_goes_up_and_gets_thinner_on_both_sides_alike(self):
        line = self.brows()
        new, keep = strands.browed(line, np.random.default_rng(1), up=2.0, thin=0.5)
        self.assertTrue(keep.all())
        self.assertAlmostEqual(new[:, 0, 2].mean() - line[:, 0, 2].mean(), 2.0, delta=0.3)
        self.assertAlmostEqual(np.ptp(new[:, 0, 2]) / np.ptp(line[:, 0, 2]), 0.5, delta=0.15)
        # A hair is moved and not bent.
        self.assertTrue(np.allclose(np.diff(new, axis=1), np.diff(line, axis=1)))

    def test_a_scar_parts_the_left_brow_only(self):
        line = self.brows()
        _, keep = strands.browed(line, np.random.default_rng(1), scar=4.5)
        left = line[:, 0, 0] > 0
        self.assertTrue(keep[~left].all())
        self.assertTrue(0.03 < (~keep[left]).mean() < 0.25)


if __name__ == "__main__":
    unittest.main()
