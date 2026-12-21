"""Fitting and cloth attachments on synthetic sections without an exterior."""

import unittest

import numpy as np
from wardrobe import fit
from wardrobe.cord import line
from wardrobe.panels import Pattern
from wardrobe.weave import Weave


class Fit(unittest.TestCase):
    def test_round_sections_keep_their_clearance_at_a_sloping_hem(self):
        a = np.arange(96) * np.pi / 48
        dirs = np.column_stack([np.cos(a), np.sin(a)])
        rings = np.vstack(
            [np.column_stack([dirs * 35.0, np.full(len(a), z)]) for z in range(0, 50, 4)]
        )
        levels = np.arange(4, 44, 4)
        field = fit.ring_field(
            rings, levels, np.zeros((len(levels), 2)), dirs, np.full(len(levels), 6.0)
        )
        hem = fit.interpolate(field, levels, np.array([25.0 + np.sin(a) * 10.0]))
        np.testing.assert_allclose(np.linalg.norm(hem, axis=-1), 41.0, atol=1.0e-6)
        with self.assertRaises(ValueError):
            fit.ring_field(
                rings, levels + 100.0, np.zeros((len(levels), 2)), dirs, np.zeros(len(levels))
            )

    def test_laces_share_tension_across_the_full_turned_ply(self):
        grid = np.array(
            [[[0.0, 0.0, 0.0], [10.0, 0.0, 0.0]], [[0.0, 10.0, 0.0], [10.0, 10.0, 0.0]]]
        )
        pattern = Pattern()
        pattern.add(grid, 10, 10)
        pattern.sew()
        weave = Weave(pattern, pattern.base, np.zeros(4), np.zeros(4))
        path = np.column_stack([np.full(7, 5.0), np.arange(7) * 8.0, np.full(7, 3.0)])
        draw = weave.lace(line(path, 1.0, [0.3, 0.24, 0.12]), path, [0, 0, 1], 1.0)
        self.assertEqual(len(weave.attachments[0]), len(draw[1]))
        self.assertTrue((weave.attachments[0][:, :4] < len(weave.data)).all())
        np.testing.assert_array_equal(weave.data[4:, 3].reshape(7, 2)[[0, 1, -2, -1]], 0.0)
        self.assertGreater(weave.data[:, 3].max(), 0.0)
        np.testing.assert_allclose(weave.data[4:, 4:7], np.tile([0.0, -1.0, 0.0], (14, 1)))
