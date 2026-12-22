"""Wear marks and hand stitches on synthetic cloth, without a resident."""

import unittest

import numpy as np
from mesh import vertex
from wardrobe import leather, wear
from wardrobe.seams import running

TINT = np.array([0.4, 0.3, 0.2])


def block(low, high, step):
    """A lattice of cloth points through part of a garment, in millimetres."""
    axes = [np.arange(a, b, step) for a, b in zip(low, high, strict=True)]
    p = np.stack(np.meshgrid(*axes, indexing="ij"), -1).reshape(-1, 3)
    n = np.broadcast_to([0.0, -1.0, 0.0], p.shape)
    return vertex(p * 0.001, n, TINT, 1.0, wear.CLOTH)


class Wear(unittest.TestCase):
    def test_marks_stay_valid_and_keep_the_dye(self):
        v = block((-330, -240, 560), (331, 230, 1500), 23.0)
        # Wool gets back the light that its loose fibres take.
        for kind, nap in ((wear.shirt, 1.0), (wear.cote, 1.09), (wear.hose, 1.05)):
            with self.subTest(kind=kind.__name__):
                marked = v.copy()
                kind(marked, 0.0)
                # Only roughness, reflection and tint may change.
                kept = [0, 1, 2, 4, 5, 6, 11, 12, 13, 14, 15]
                np.testing.assert_array_equal(marked[:, kept], v[:, kept])
                ratio = marked[:, 8:11] / TINT / nap
                self.assertGreater(ratio.min(), 0.35)
                self.assertLess(ratio.max(), 1.5)
                # The reflection left over is the share free of soil.
                self.assertGreaterEqual(marked[:, 7].min(), 0.079 * wear.CLOTH)
                self.assertLessEqual(marked[:, 7].max(), 1.0001 * wear.CLOTH)
                self.assertLessEqual(marked[:, 3].max(), 1.0)
                np.testing.assert_allclose(ratio.mean(0), 1.0, atol=0.09)

    def test_marks_follow_the_height_of_the_wearer(self):
        v = block((-60, -200, 560), (61, -90, 1500), 17.0)
        small = v.copy()
        small[:, 2] *= 1456.0 / 1500.0
        wear.hose(v, 0.0)
        wear.hose(small, -44.0)
        np.testing.assert_allclose(small[:, 7:11], v[:, 7:11], atol=2.0e-5)

    def test_boots_are_dusty_at_the_sole_and_scuffed_at_the_toe(self):
        v = block((60, -215, 0), (110, 80, 190), 6.0)
        v[:, 3], v[:, 7] = 0.95, wear.LEATHER
        wear.boot(v, False)
        dust = 1.0 - v[:, 7] / wear.LEATHER
        height = v[:, 2] * 1000.0
        self.assertGreater(dust[height < 6].mean(), 4.0 * dust[height > 120].mean())
        # The engine takes no roughness above one.
        self.assertGreater(v[height < 30, 3].max(), 0.96)
        self.assertLessEqual(v[:, 3].max(), 1.0)

    def test_mud_dries_close_to_the_ground(self):
        shoe = block((60, -215, -20), (110, 80, 190), 5.0)
        wear.boot(shoe, True)
        soil = 1.0 - shoe[:, 7] / wear.LEATHER
        height = shoe[:, 2] * 1000.0
        self.assertGreater(soil[height < -12].mean(), 0.45)
        self.assertLess(soil[height > 110].mean(), 0.05)

    def test_mud_merges_at_the_edge_and_thins_out_above(self):
        p = block((-150, -200, 0), (151, 100, 60), 7.0)[:, :3] * 1000.0
        cover = [wear._splash(p, 15, np.full(len(p), low)).mean() for low in (0.0, 0.3, 0.6, 1.0)]
        self.assertEqual(cover[0], 0.0)
        self.assertTrue(all(a < b for a, b in zip(cover, cover[1:], strict=False)), cover)
        self.assertLess(cover[2], 0.25)
        self.assertGreater(cover[3], 0.60)

    def test_stitches_differ_and_match_the_cloth_around_them(self):
        line = np.stack((np.linspace(0.0, 200.0, 401), np.zeros(401), np.zeros(401)), -1)
        up = np.broadcast_to([0.0, 0.0, 1.0], line.shape)
        _, v, _ = running(line, up, TINT, 4.0, 0.3)
        middle = v.reshape(-1, 5, 7, 16)[:, 2]
        shade = middle[:, 0, 8] / TINT[0]
        self.assertGreater(shade.std(), 0.03)
        self.assertLess(abs(shade.mean() - 0.64), 0.04)
        girth = np.ptp(middle[..., 1], axis=1)
        self.assertGreater(np.ptp(girth), 0.0)


class Creases(unittest.TestCase):
    def test_emboss_matches_the_slope_of_the_relief(self):
        x, y = np.meshgrid(np.arange(0.0, 40.0, 0.8), np.arange(0.0, 30.0, 1.1))
        points = np.stack((x, y, np.zeros_like(x)), -1)
        normal = np.broadcast_to([0.0, 0.0, 1.0], points.shape)
        n = leather.emboss(points, normal, 0.2 * x - 0.1 * y)
        np.testing.assert_allclose(n[..., 0] / n[..., 2], -0.2, atol=1.0e-9)
        np.testing.assert_allclose(n[..., 1] / n[..., 2], 0.1, atol=1.0e-9)

    def test_wrinkles_stay_where_the_shoe_bends(self):
        x, h = np.meshgrid(np.linspace(60.0, 120.0, 60), np.linspace(20.0, 260.0, 200))
        points = np.stack((x, h, np.full_like(x, 40.0)), -1)
        normal = np.broadcast_to([0.0, 0.0, 1.0], points.shape)
        colour, rough = np.ones(points.shape), np.full(x.shape, 0.9)
        n, tint, r = leather.flexed(points, normal, colour, rough)
        still = h > 175.0
        np.testing.assert_allclose(n[still], normal[still], atol=1.0e-9)
        bend = (h > 70.0) & (h < 110.0)
        self.assertGreater((1.0 - n[bend][:, 2]).max(), 0.002)
        self.assertLess(tint[bend].min(), 0.9)
        self.assertLessEqual(r.max(), 1.0)
