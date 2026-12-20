"""Analytic regressions for tools/check_terrain.py and the relief fit."""
import unittest

import numpy as np

from check_terrain import facets, profile, report
from holding_quarries import _fit_patch


class TerrainTests(unittest.TestCase):
    def test_unbroken_ramp_at_multiple_spacings(self):
        for pitch in (.125, .25, .5):
            y, x = np.mgrid[:33, :47]*pitch
            plane = .3*x-.4*y+13.
            grade, rms, rise = profile(plane, pitch, 1., 3)
            np.testing.assert_allclose(grade, .5)
            np.testing.assert_allclose(rms, 0., atol=1.e-12)
            np.testing.assert_allclose(rise, 0., atol=1.e-12)
        with self.assertRaises(ValueError):
            profile(plane, .5, .75)

    def test_both_sides_of_a_crease(self):
        y, x = np.mgrid[-5:6, -5:6]
        for sign in (1., -1.):
            z = 11.+.3*y+.4*x+sign*abs(x)
            grade, rms, rise = profile(z, 1., 2.)
            self.assertAlmostEqual(grade[3, 3], .5)
            self.assertAlmostEqual(rms[3, 3], np.sqrt(8.)/3.)
            self.assertAlmostEqual(rise[3, 3], -sign)
            self.assertAlmostEqual(rms[0, 0], 0.)

    def test_rank_signed_spikes_with_spacing(self):
        y, x = np.mgrid[:31, :41]
        h = np.zeros_like(x, dtype=float)
        h[8, 6] = 3.
        h[18, 31] = -4.
        _, _, rise = profile(h, 1., 2.)
        scores = report(x[2:-2, 2:-2], y[2:-2, 2:-2], rise, 2, 5.)
        self.assertEqual(scores["peaks"], [(31., 18., -4.), (6., 8., 3.)])

    def test_unequal_triangles_and_winding(self):
        points = np.array([[0., 0., 0.], [4., 0., 0.], [0., 3., 3.], [2., -6., 6.]])
        faces = np.array([[0, 1, 2], [1, 0, 3]])
        _, grades, mid, depth = facets(points, faces)
        np.testing.assert_allclose(grades, 1.)
        np.testing.assert_allclose(mid, [[2., 0., 0.]])
        np.testing.assert_allclose(depth, [4./3.])
        points[3, 2] *= -1.
        np.testing.assert_allclose(facets(points, faces)[3], 0.)
        with self.assertRaises(ValueError):
            facets(points, faces[:, ::-1])

    def test_earthwork_fit_preserves_surroundings(self):
        y, x = np.mgrid[:40, :36]
        z = .15*x-.35*y+12.
        hole = (x-17)**2+(y-23)**2 < 10**2
        cut = z.copy()
        cut[hole] -= 24.
        fitted = _fit_patch(cut, hole)
        np.testing.assert_array_equal(fitted[~hole], z[~hole])
        np.testing.assert_allclose(fitted[hole], z[hole], atol=.0001)


if __name__ == "__main__":
    unittest.main()
