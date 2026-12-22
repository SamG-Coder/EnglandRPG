"""Lids, film and cornea on small synthetic eyes, without a model pack."""

import unittest

import eyes
import numpy as np
from exterior import HEIGHT, SIDE, village
from grain import EYE_ROWS, HEAD, encoded, linear, smooth
from mesh import unit
from scipy.spatial import cKDTree
from skin import Paint
from test_skin import sheet


def ball(n, radius, reach):
    """The front of a globe as a charted mesh, reach metres to every side of
    its middle, and that middle on the origin."""
    p, _, faces = sheet(n, 2 * reach)
    p[:, :2] -= reach
    p[:, 2] = np.sqrt(radius**2 - np.square(p[:, :2]).sum(1)) - radius
    v = np.zeros((len(p), 14), "f4")
    v[:, :3], v[:, 4:7] = p, unit(p + (0, 0, radius))
    return v, faces


class Eyes(unittest.TestCase):
    def test_iris_keeps_the_colours_of_its_owner(self):
        # Green with a ring of gold round the pupil.
        green, gold = np.array(((0.078, 0.128, 0.068), (0.125, 0.104, 0.036)))
        y, x = np.mgrid[0:EYE_ROWS, 0:SIDE]
        far = np.hypot(x % 512 - 255.5, y - HEAD - 127.5)
        texels = np.zeros((EYE_ROWS, SIDE, 1, 4), "u1")
        texels[:, :, 0, :3] = encoded(np.where((far < 44)[:, :, None], gold, green) / 2)
        c, far = 2 * linear(eyes.eye_paint(texels, 5)[:, :, 0, :3]), far[HEAD:]
        for colour, low, high in ((gold, 27, 35), (green, 58, 72)):
            for eye in (x[HEAD:] < 512, x[HEAD:] >= 512):
                mean = c[eye & (far > low) & (far < high)].mean(0)
                np.testing.assert_allclose(mean / mean.sum(), colour / colour.sum(), atol=0.035)
        self.assertLess(c[far < 20].max(), 0.01)
        # The white is a little warm, never pure.
        white = c[(far > 110) & (far < 126)].mean(0)
        self.assertTrue(0.5 > white[0] > white[1] > white[2] > 0.25)

    def test_corner_of_the_eye_is_filled_without_moving_its_seam(self):
        # A hollow two millimetres deep between two level lids that meet, as
        # in the export.
        p, uv, faces = sheet(60, 6.0)
        p = p + (17.5, 1609.0, 100.0)
        between = np.clip(1 - np.square((p[:, 1] - 1612) / 2.6), 0, 1)
        p[:, 2] -= 2.0 * between * np.exp(-np.square((p[:, 0] - 19.8) / 0.7))
        n = np.tile((0.0, 0.0, 1.0), (len(p), 1))
        seam = np.minimum(p[:, 0] - 17.5, 3.0 - np.abs(p[:, 1] - 1612.0))
        rest = np.maximum(22.0 - p[:, 0], 0)  # the rim lies on the globe there
        q, m = eyes.caruncle(p, n, faces, np.maximum(seam, 0), rest)
        np.testing.assert_array_equal(q[seam <= 0], p[seam <= 0])
        np.testing.assert_array_equal(q[rest <= 0], p[rest <= 0])
        np.testing.assert_array_equal(q[p[:, 0] > 22.3], p[p[:, 0] > 22.3])
        middle = np.hypot(p[:, 0] - 19.85, p[:, 1] - 1612) < 0.8
        self.assertLess(p[middle, 2].min(), 98.1)
        self.assertGreater(q[middle, 2].min(), 99.8)
        np.testing.assert_allclose(np.linalg.norm(m, axis=1), 1, atol=1e-6)
        self.assertGreater(m[:, 2].min(), 0.1)

    def test_lid_rim_leaves_the_skin_in_its_own_colour_and_rests_on_the_globe(self):
        p, uv, faces = sheet(8, 0.004)
        v = np.zeros((len(p), 14), "f4")
        v[:, :3], v[:, 6] = p, 1
        tint = np.tile(np.array((0.47, 0.21, 0.15), "f4"), (len(p), 1))
        rim = v.copy()
        rim[:, 1] -= 0.004
        rim[:, 3] = 255
        # A globe two tenths of a millimetre behind the far edge.
        globe, round_ = ball(24, 0.0117, 0.006)
        globe[:, :3] += 0.002, -0.004, -0.0002
        globe[:, 3] = 2
        rim, films, white = eyes.lining(v, faces, tint, [(rim, faces), (globe, round_)])
        self.assertEqual(films, [])
        self.assertIsNone(white)
        c, rough = rim[:, 6:9], rim[:, 9]
        touching = p[:, 1] == 0.004
        np.testing.assert_allclose(c[touching], tint[touching], rtol=0.25)
        far = p[:, 1] < 0.0010
        # Redder and wetter where it rests on the globe.
        self.assertLess((c[far, 1] / c[far, 0]).mean(), 0.93 * tint[0, 1] / tint[0, 0])
        self.assertLess(rough[far].max(), 0.13)
        self.assertTrue((c > 0).all() and (c < 0.8).all())
        middle = (p[:, 1] == 0) & (np.abs(p[:, 0] - 0.002) < 0.0011)
        np.testing.assert_allclose(rim[middle, 2], -0.00035, atol=5e-5)
        # The shader finds the tears by the height over the globe.
        np.testing.assert_allclose(rim[middle, 10], -0.14, atol=0.04)
        self.assertGreater(rim[touching, 10].min(), 0.9)
        np.testing.assert_allclose(rim[touching, 2], 0, atol=1e-9)
        self.assertGreater(rim[:, 5].min(), 0.7)

    def test_film_over_the_white_is_taut_and_shades_like_a_globe(self):
        v, faces = ball(60, 0.0117, 0.0112 / np.sqrt(2) + 0.0001)
        v[:, 3] = 5
        n = v[:, 4:7].copy()
        # Turned outwards, with the step of the export at the outer corner.
        s, c = np.sin(np.radians(38)), np.cos(np.radians(38))
        n = (n @ np.array(((c, 0, -s), (0, 1, 0), (s, 0, c)))).astype("f4")
        step = 0.0008 * smooth(9.6, 10.4, n[:, 0] * 11.7)
        v[:, :3] = n * (0.0117 + step)[:, None] + (0.031, 1.61, 0.09)
        v[:, 4:7] = unit(n + 0.4 * np.sign(n[:, 1:2]) * (0, 1, 0))
        lid = np.tile((41.9, 0.0, 94.2), (90, 1))
        lid[:, 1] = np.linspace(1601, 1619, 90)
        place, normal = eyes.film(v, faces, cKDTree(lid))
        self.assertGreater(float((normal * n).sum(1).min()), np.cos(np.radians(7)))
        high = np.linalg.norm(place - (31, 1610, 90), axis=1) - 11.7
        out = n[:, 0] * 11.7
        row = np.flatnonzero((np.abs(n[:, 1]) < 0.02) & (out > 8.0) & (out < 10.7))
        row = row[np.argsort(out[row])]
        steep = [np.diff(h[row]) / np.diff(out[row]) for h in (step * 1000, high)]
        self.assertGreater(steep[0].max(), 1.4)
        self.assertLess(steep[1].max(), 0.8)
        np.testing.assert_allclose(high[out < 8.5], 0, atol=2e-2)
        self.assertGreater(high.min(), -0.02)

    def test_film_laps_over_the_rim_of_the_cornea(self):
        a = np.linspace(0, 2 * np.pi, 32, endpoint=False)
        turn = np.column_stack((np.cos(a), np.sin(a)))

        def rings(profile, turn=turn):
            n, profile = len(turn), list(profile)
            p = np.vstack([np.column_stack((r * turn, np.full(n, z))) for r, z in profile])
            i, k = np.arange(n), np.arange(len(profile) - 1)[:, None] * n
            j = (i + 1) % n
            one = np.stack((i + k, j + n + k, i + n + k), -1)
            two = np.stack((i + k, j + k, j + n + k), -1)
            return p, np.concatenate((one.reshape(-1, 3), two.reshape(-1, 3)))

        def dome(r):
            return np.sqrt(7.8**2 - r * r) - np.sqrt(7.8**2 - 36)

        r = np.array((0.0, 2.0, 4.0, 6.0))
        clear = rings([*zip(r, dome(r)), (6.02, -0.9), (4.0, 0.4), (0.0, 1.1)])
        white, _ = rings([(6.1, -0.8), (6.1, 0.15), (8.0, -1.1), (9.5, -2.3)])
        fine = np.linspace(0, 2 * np.pi, 128, endpoint=False)
        r = np.linspace(6.6, 9.5, 18)
        height = 0.15 - 1.25 * (r - 6.1) / 1.9 + 0.05 - 0.05 * np.maximum(r - 8, 0)
        place, t = rings(zip(r, height), np.column_stack((np.cos(fine), np.sin(fine))))
        v = np.zeros((len(place), 14), "f4")
        v[:, :3] = place / 1000
        v[:, 12:14] = (0.25, 1152 / HEIGHT) + place[:, :2] * 16 / (SIDE, HEIGHT)
        normal = eyes.turned(place, t, np.tile((0.0, 0.0, 1.0), (len(place), 1)))
        film, normal, chart, low = eyes.border(v, t, place, normal, clear, white)
        edge, outside = slice(0, 128), slice(128 * 12, None)
        np.testing.assert_allclose(np.hypot(*film[edge, :2].T), 6 - eyes.LAP, atol=0.03)
        np.testing.assert_allclose(film[outside], place[outside], atol=1e-9)
        # Above the cornea at its edge, and the white below it everywhere.
        over = film[edge, 2] - eyes.foremost(film[edge], *clear)
        self.assertGreater(over.min(), 0.005)
        self.assertLess(over.max(), 0.08)
        under = eyes.foremost(low[32:96], film, t) - low[32:96, 2]
        self.assertGreater(under[np.isfinite(under)].min(), 0.02)
        self.assertLess(np.abs(low[:32] - white[:32]).max(), 1e-9)
        # The paint of the border runs evenly around the iris.
        texel = (chart - (0.25, 1152 / HEIGHT)) * (SIDE, HEIGHT)
        np.testing.assert_allclose(np.hypot(*texel[edge].T), eyes.RIM, atol=0.01)
        self.assertGreater(float(normal[:, 2].min()), 0.6)

    def test_eye_surfaces_reach_their_own_side_only(self):
        rng = np.random.default_rng(3)
        rest = np.zeros((9, 14), "f4")
        rest[:4, 0], rest[4:8, 0] = 0.03, -0.03
        rest[:8, 3], rest[8, 3] = 5, 4  # the pupil is left alone
        films = [rng.normal(size=(4, 8)).astype("f4") for _ in range(2)]
        films[0][:, 0], films[1][:, 0] = -0.03, 0.03
        v = np.zeros((9, 16), "f4")
        Paint(None, None, None, None, films, None).lids(v, rest)
        want = np.vstack((films[1], films[0]))
        np.testing.assert_array_equal(v[:8, :3], village(want[:, :3]))
        np.testing.assert_array_equal(v[:8, 4:7], village(want[:, 3:6]))
        np.testing.assert_array_equal(v[:8, 12:14], want[:, 6:])
        self.assertEqual(float(np.abs(v[8]).max()), 0)

    def test_white_and_lid_carry_their_new_shape(self):
        rest = np.zeros((5, 14), "f4")
        rest[:, 3] = 4, 6, 6, 4, 6
        white = np.arange(15, dtype="f4").reshape(5, 3)
        v = np.full((5, 16), 0.5, "f4")
        Paint(None, None, None, None, [], white).lids(v, rest)
        np.testing.assert_array_equal(v[:, :3], village(white))
        self.assertTrue((v[:, 3:] == 0.5).all())
        rest[:, 3] = 255
        rim = np.zeros((5, 11), "f4")
        rim[:, 10] = -0.8, -0.6, 0.2, 1, 6
        Paint(None, None, None, rim, [], None).lids(v, rest)
        # Older fittings have 0.047 throughout, which means far from the globe.
        np.testing.assert_allclose(v[:, 7], (0.022, 0.022, 0.0345, 0.047, 0.047), atol=1e-6)


if __name__ == "__main__":
    unittest.main()
