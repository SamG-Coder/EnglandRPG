"""Flat charts of cut panels, using synthetic sections without a resident."""

import unittest
from types import SimpleNamespace

import numpy as np
from wardrobe import chart, grainline, tailor
from wardrobe.panels import Pattern


def tube(rows, columns=33, radius=60.0, taper=0.0, turn=2.0 * np.pi):
    """A cone frustum, 5 mm between courses, open or closed by its last column."""
    angle, height = np.meshgrid(np.linspace(0.0, turn, columns), 5.0 * np.asarray(rows))
    r = radius + taper * height
    return np.stack((r * np.cos(angle), height, r * np.sin(angle)), -1)


def stretch(points, uv):
    """Ratio of flat to worn length along both directions of a grid."""
    return [
        np.linalg.norm(np.diff(uv, axis=a), axis=-1)
        / np.linalg.norm(np.diff(points, axis=a), axis=-1)
        for a in (0, 1)
    ]


class Charts(unittest.TestCase):
    def test_a_tapered_leg_lies_flat_without_stretch(self):
        grid = tube(np.arange(41), taper=0.12)
        for reverse in (False, True):
            draft = np.stack(np.meshgrid(np.arange(33.0), np.arange(41.0)), -1)
            uv = chart.relax(grid if not reverse else grid[:, ::-1], draft, reverse)
            for ratio in stretch(grid if not reverse else grid[:, ::-1], uv):
                np.testing.assert_allclose(ratio, 1.0, atol=0.012)
            # The warp still runs up the middle of the leg, unmirrored.
            along = np.diff(uv[:, 16], axis=0)
            self.assertLess(np.abs(along[:, 0]).max(), 0.05 * along[:, 1].min())
            self.assertGreater(np.diff(uv[20, :, 0]).min(), 0.0)

    def test_one_panel_runs_through_two_grids_and_opens_only_at_its_seam(self):
        pattern = Pattern()
        for rows in (range(9), range(8, 21)):
            pattern.add(tube(rows), 370.0, 5.0 * (len(rows) - 1), reverse=True)
        pattern.sew()
        whole = [np.ones((len(p.nodes) - 1, 32), bool) for p in pattern.cloth]
        low, high = chart.lay(pattern, [[(0, cells, -1)] for cells in whole])
        np.testing.assert_allclose(low[0].uv[-1], high[0].uv[0], atol=1.0e-9)
        for piece, (sheet,) in zip(pattern.cloth, (low, high), strict=True):
            for ratio in stretch(pattern.base[piece.nodes], sheet.uv):
                np.testing.assert_allclose(ratio, 1.0, atol=0.012)
            # Both sides of the open seam sit a full circumference apart.
            width = np.linalg.norm(sheet.uv[:, -1] - sheet.uv[:, 0], axis=-1)
            np.testing.assert_allclose(width, 2.0 * np.pi * 60.0, rtol=0.01)

    def test_refining_keeps_threads_straight_up_to_a_cut_edge(self):
        cells = np.zeros((6, 8), bool)
        cells[:, :5] = True
        u, v = np.meshgrid(3.0 * np.arange(9.0), 4.0 * np.arange(7.0))
        # Beyond the cut lies the chart of another panel, far away.
        uv = np.stack((u, v), -1)
        uv[:, 6:] += 900.0
        fine = chart.Sheet(cells, uv).refine(2)
        self.assertEqual(fine.cells.shape, (12, 16))
        used = fine.uv[:, :11]
        np.testing.assert_allclose(np.diff(used[..., 0], axis=1), 1.5, atol=1.0e-9)
        np.testing.assert_allclose(np.diff(used[..., 1], axis=0), 2.0, atol=1.0e-9)
        rest = chart.Sheet(~cells, uv).refine(2)
        one = chart.joined([fine, rest])
        np.testing.assert_array_equal(one[:, :10], fine.uv[:, :10])
        np.testing.assert_array_equal(one[:, 10:], rest.uv[:, 10:])

    def test_every_cell_of_a_shirt_is_cut_from_one_panel(self):
        shapes = [(30, tailor.BODY), (20, tailor.ARM), (20, tailor.ARM), (24, tailor.CHEST)]
        pattern = SimpleNamespace(
            cloth=[SimpleNamespace(nodes=np.empty((h + 1, w + 1))) for h, w in shapes]
        )
        cuts = grainline.cuts(pattern)
        for (h, w), parts in zip(shapes, cuts, strict=True):
            cover = np.sum([cells for _, cells, _ in parts], axis=0)
            np.testing.assert_array_equal(cover, np.ones((h, w)))
        panels = [{panel for panel, *_ in parts} for parts in cuts]
        self.assertEqual(panels[0], {grainline.FRONT, grainline.BACK})
        self.assertEqual(panels[1:3], [{grainline.LEFT}, {grainline.RIGHT}])
        self.assertEqual(panels[3], {0, 1, 2, 3})
        # The front and both sleeves match on the two sides of the body.
        upper = {panel: cells for panel, cells, _ in cuts[3]}
        np.testing.assert_array_equal(upper[2], upper[3][:, ::-1])
