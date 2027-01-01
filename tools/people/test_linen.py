"""Checks for the linen that linen.py lays on a head, without a solver run."""

import unittest

import linen
import numpy as np


def cloth(rows=40, columns=60, step=6.0):
    a, b = np.meshgrid(np.arange(rows) * step, np.arange(columns) * step, indexing="ij")
    return np.stack((b, np.zeros_like(a), -a), -1), np.stack((b, a), -1)


class Linen(unittest.TestCase):
    def test_a_crease_that_shows_the_back_of_the_hem_is_opened(self):
        p, _ = cloth()
        row, column = np.indices(p.shape[:2])
        pinch = np.exp(-(((row - 20) / 1.6) ** 2) - (column / 6) ** 2)
        p[..., 2] -= 16.0 * pinch
        p[..., 1] -= 5.0 * pinch
        self.assertTrue(linen.sharp(p).any())
        q = linen.eased(p)
        self.assertFalse(linen.sharp(q).any())
        np.testing.assert_allclose(q[:, 40:], p[:, 40:], atol=1e-6)

    def test_a_wimple_does_not_come_through_the_veil_above_it(self):
        veil, _ = cloth()
        low = cloth(20, 30)[0] + (60.0, 3.0, -60.0)
        n = linen.smooth(veil)
        # The veil looks to one side, and a corner of the wimple stands out there.
        low[:, :, 1] = -8.0 * n[0, 0, 1]
        low[12:, 20:, 1] = 9.0 * n[0, 0, 1]
        p, _ = linen.beneath(low, (veil, None, n))
        self.assertLessEqual((p[..., 1] * n[0, 0, 1]).max(), -2.9)
        np.testing.assert_allclose(p[:6, :10], low[:6, :10], atol=0.01)

    def test_cloth_that_falls_in_soft_folds_is_left_as_it_is(self):
        p, _ = cloth()
        p[..., 1] = 12 * np.sin(p[..., 0] / 30)
        np.testing.assert_array_equal(linen.eased(p), p)

    def test_the_hem_is_as_wide_as_a_fingernail_and_lies_on_the_cloth(self):
        p, c = cloth()
        q, d, lift = linen.hemmed(p, c)
        np.testing.assert_allclose(q[0], p[0])
        np.testing.assert_allclose(q[-1], p[-1])
        self.assertEqual(q.shape[:2], lift.shape)
        self.assertTrue(lift[0].all() and lift[:, -1].all())
        self.assertFalse(lift[10:-10, 10:-10].any())
        self.assertLess(abs(d[1, 5, 1] - d[0, 5, 1]), linen.HEM + 1.0)

    def test_a_cloth_has_two_sides_as_thick_as_linen_and_no_hole(self):
        p, c = cloth(8, 9)
        v, t = linen.cloth(p, c, linen.smooth(p), np.full(p.shape, 0.5))
        count = 72
        far = np.linalg.norm(v[:count, :3] - v[count : 2 * count, :3], axis=1)
        np.testing.assert_allclose(far, linen.THICK, atol=1e-4)
        place = np.unique(np.round(v[:, :3], 3), axis=0, return_inverse=True)[1]
        edges = np.sort(np.concatenate([place[t[:, [k, (k + 1) % 3]]] for k in range(3)]), axis=1)
        self.assertTrue((np.unique(edges, axis=0, return_counts=True)[1] == 2).all())


class Tangled(unittest.TestCase):
    def test_a_tangled_cloth_is_told_from_one_that_lies_well(self):
        a, b = np.meshgrid(np.linspace(0, 200, 60), np.linspace(0, 200, 60), indexing="ij")
        well = np.stack((a, b, 12 * np.sin(a / 14)), -1)
        self.assertLess(linen.folded({"left": well}), linen.SMOOTH)
        rough = well + np.random.default_rng(3).normal(0, 6, well.shape) * (b > 150)[..., None]
        self.assertGreater(linen.folded({"left": well, "right": rough}), linen.SMOOTH)


if __name__ == "__main__":
    unittest.main()
