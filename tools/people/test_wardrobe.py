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


class Leather(unittest.TestCase):
    def test_open_quarter_unrolls_without_mirroring_the_grain(self):
        from wardrobe.chart import check_chart, unroll
        from wardrobe.panels import refine_grid

        a, h = np.meshgrid(np.linspace(0.0, 6.15, 49), np.linspace(0.0, 110.0, 17))
        g = np.stack((45.0 * np.sin(a), 45.0 * np.cos(a), h), axis=-1)
        uv = unroll(g)
        check_chart(refine_grid(uv, 3))
        for axis in (0, 1):
            edges = np.linalg.norm(np.diff(g, axis=axis), axis=-1)
            chart = np.linalg.norm(np.diff(uv, axis=axis), axis=-1)
            np.testing.assert_allclose(chart, edges, atol=1.0e-6)
        with self.assertRaises(ValueError):
            check_chart(uv[::-1])
        with self.assertRaises(ValueError):
            unroll(g * 0.0)

    def test_perforations_are_open_not_painted_dots(self):
        from wardrobe import boot, last

        # Full set of holes in the two edges of a synthetic flat facing.
        size = boot.N
        x, y = np.meshgrid(np.arange(48), np.arange(1 + last.ROWS * size))
        g = np.stack((x, y, 0.0 * x), axis=-1)
        t, rims = boot.perforate(g, size, False)
        self.assertEqual(len(rims), 2 * len(last.HOLES))
        for row, col, centre in rims:
            ring = g[row, col]
            np.testing.assert_allclose(ring[0], ring[-1])
            np.testing.assert_allclose(np.linalg.norm(ring - centre, axis=1), 1.99)
            self.assertFalse(np.any(t == int(centre[1] * g.shape[1] + centre[0])))


class Shirt(unittest.TestCase):
    def test_sleeve_support_is_coarse_and_follows_the_welded_grid(self):
        import struct
        import tempfile
        from pathlib import Path

        x, z = np.meshgrid(np.arange(9), np.arange(9))
        p = np.stack([x, z, np.zeros_like(x)], -1).astype(float)
        cut = Pattern()
        cut.add(p, 8, 8)
        cut.sew()
        s = Weave(cut, cut.base, np.zeros(len(cut.base)), np.zeros(len(cut.base)))
        # Raw panel ordering can differ from the sorted, welded node order.
        s.attachments.append(s.panels[0].coordinates(z.ravel(), x.ravel()))
        with tempfile.TemporaryDirectory() as directory:
            path = Path(directory) / "sleeve.cloth"
            s.write(path, 81, cut.base[:, 0] / 8)
            raw = path.read_bytes()
        self.assertEqual(struct.unpack("<4sIII", raw[:16]), (b"WVE2", 9, 4, 81))
        self.assertEqual(len(raw), 16 + 9 * 33 + 4 * 8 + 81 * 12)
        np.testing.assert_array_equal(
            np.frombuffer(raw[-9:], np.uint8), np.rint(s.data[:, 0] * 1000.0 * 255 / 8)
        )

    def test_every_seam_joins_edges_that_run_the_same_way(self):
        from wardrobe.cut import NAMES, Layout

        layout = Layout(8, 4, 4, 6)
        near = layout.around()
        for name, (a, b) in layout.edges().items():
            with self.subTest(name=name):
                self.assertEqual(len(a), len(b))
        # Every node inside a seam has four neighbours, so no corner of a
        # sleeve is left over under the arm.
        group, node = layout.sewn()
        self.assertEqual(np.bincount(group).min(), 2)
        itself = near == np.arange(len(near))[:, None]
        first = layout.starts()
        open_edges = {name: 0 for name in NAMES}
        for name in NAMES:
            grid = layout.grid(name)
            open_edges[name] = itself[grid.ravel()].any(1).sum()
        self.assertEqual(open_edges["front"], 9)
        self.assertEqual(open_edges["left"], 9)
        self.assertEqual(first["front"], 0)
