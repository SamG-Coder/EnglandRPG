"""CPU-only checks of the angular timber mask and the paired change score."""
import unittest
from types import SimpleNamespace
from unittest.mock import patch
import numpy as np

import check_post_gradient as study


class Tests(unittest.TestCase):
    def setUp(self):
        col = np.array([670.25, 689.25])
        self.edges = np.zeros((2, 2, 3))
        self.edges[..., 0] = col/(study.W*.5)-1.
        self.edges[..., 1] = 1.
        self.edges[0, :, 2] = -1.01
        self.edges[1, :, 2] = 1.01
        self.axes = [[0, 0, 0, 1], [0, 1, 0, 0], [1, 0, 0, 0], [0, 0, 1, 0]]
        self.live = SimpleNamespace(report=dict(seed=1, scene='room'), frames=[dict(axes=self.axes)]*26)

    def test_jitter(self):
        for offset, first in [((0., 0.), 671), ((.25, .5), 670), ((.50, .5), 670)]:
            left, right = study.project(self.edges, self.axes, offset)
            np.testing.assert_array_equal(left, np.full(study.H, first))
            np.testing.assert_array_equal(right-left, np.full(study.H, 19))

    def test_bad_mask(self):
        bad = self.edges.copy()
        bad[1, :, 2] = .4
        with self.assertRaisesRegex(ValueError, 'scanlines'):
            study.project(bad, self.axes, (.3, .2))
        bad[:] = self.edges[:, :1]
        with self.assertRaisesRegex(ValueError, 'span'):
            study.project(bad, self.axes, (.3, .2))

    @patch('check_post_gradient.tangents')
    def test_padded_gradient(self, tangents):
        tangents.return_value = self.edges
        tags = np.full((study.H, study.W), 8, np.uint8)
        display = np.zeros_like(tags, np.float32)
        display[:, 689:] = 50.
        ref = display.copy()
        report, x = study.profile(self.live, 24, (tags, display, ref))
        self.assertEqual(report['live']['curve_dx']['over40'], 0)
        self.assertEqual(report['live']['padded_dx']['over40'], study.H)
        self.assertEqual(report['reference']['median_peak_rise'], 50.)
        self.assertEqual(report['error']['joint']['mae'], 0.)
        tags[10, x[10, 5]] = 7
        with self.assertRaisesRegex(ValueError, 'receiver'):
            study.profile(self.live, 24, (tags, display, ref))

    def test_displacement(self):
        x = np.tile(np.arange(12), (study.H, 1))
        y = x+30
        tags = np.full((study.H, 46), 8, np.uint8)
        a = np.zeros_like(tags, float)
        b = a.copy()
        b[:, :1] = 21.
        b[:, 36] = 40.
        s = study.displacement((tags, a, a), (tags, b, a), x, y)
        self.assertEqual(s['n'], 24*study.H)
        self.assertEqual(s['over20'], 2*study.H)
        self.assertEqual(s['over40'], 0)
        with self.assertRaisesRegex(ValueError, 'overlapping'):
            study.displacement((tags, a, a), (tags, b, a), x, x+11)


if __name__ == '__main__':
    unittest.main()
