"""Synthetic display checks. No native captures, renderer, or external assets."""
from types import SimpleNamespace
import unittest

import numpy as np

import check_display_motion as display


class DisplayTest(unittest.TestCase):
    def test_pooled_linear_target_and_bytes(self):
        # Mean linear RGB is 2 before applying a 2/3 shoulder and sRGB.
        a = np.zeros((1, 1, 3), "f")
        b = np.full_like(a, 3.)
        self.assertAlmostEqual(float(display.target(a, b, 0)[0, 0]), 213.1817775, places=4)
        rgb = np.array([[[0., 1., 3.]]], "f")
        rgba = np.array([[[0, 188, 225, 255]]], "u1")
        value = display.check_display(rgba, rgb, 0, 0)[0, 0]
        self.assertAlmostEqual(float(value), 188*.7152+225*.0722, places=4)
        # A two-level red error is below half a luma level. Test channels separately.
        for corrupt in ([2, 188, 225, 255], [0, 188, 225, 0], [225, 188, 0, 255]):
            with self.assertRaises(ValueError):
                display.check_display(np.array([[corrupt]], "u1"), rgb, 0, 1)

    def test_strict_counts_and_signed_changes(self):
        t = np.full((1, 8), 21, "u1")
        start = np.full(t.shape, 110., "f")
        change = np.array([[20, -21, 40, -41, 80, -81, 110, 0]], "f")
        truth = np.array([[0, 0, 0, 0, 0, 0, 110, 7]], "f")
        row = display.compare(24, 25, (t, start, start), (t, start+change, start+truth))
        m = row["scores"]["canopy"]
        self.assertEqual((m["above20"], m["above40"], m["above80"]), (5, 3, 1))
        self.assertEqual(m["abs_sum"], 20+21+40+41+80+81+7)
        self.assertEqual(row["worst"][0], [5, 0, 21, 21, 110., 29., 110., 110., -81.])
        self.assertEqual(row["scores"]["bright"]["n"], 1)
        self.assertEqual(row["scores"]["quiet"]["n"], 6)

    def test_hold_and_workgroup_seams(self):
        t = np.full((8, 8), 21, "u1")
        t[0, 0] = 2
        u = t.copy()
        u[0, 1] = 2
        u[0, 2] = 19
        x = np.full(t.shape, 75., "f")
        y = x.copy()
        y[0, :3] += 100.
        y[1, 1] += 100.
        pairs = ((24, 25), (170, 181), (181, 182))
        rows = [display.compare(i, j, (t, x, x), (u, y, x)) for i, j in pairs]
        self.assertEqual([s["kind"] for s in rows], ["moving", "held_span", "held_adjacent"])
        m = display.moving_totals(rows)
        self.assertEqual([m[g]["n"] for g in ("all", "room", "canopy", "tile", "inside",
                                              "leaf_both")], [64, 1, 63, 27, 36, 61])
        self.assertEqual([m[g]["above80"] for g in ("all", "tile", "inside")], [4, 2, 1])
        self.assertEqual(display.moving_totals(rows[1:]), {})

    def test_complete_support_and_seed_ranges(self):
        held = [170, 181, 182]
        f = SimpleNamespace(path="test", frames=range(183), report=dict(keyframes=held, seed=1))
        self.assertEqual(display.indices(display.HELD), held)
        self.assertEqual(display.indices(display.MOVING),
                         [24, 25, 58, 59, 67, 68, 77, 78, 103, 104, 117, 118, 124, 125])
        self.assertEqual([display.ref_index(i) for i in held], [15, 15, 15])
        display.retained(f, held)
        with self.assertRaises(ValueError):
            display.retained(f, display.indices(display.PAIRS))
        for keys in ([170, 182], [170, 181, 181, 182], [182, 181, 170], [170, 181, 182, 183]):
            f.report["keyframes"] = keys
            with self.assertRaises(ValueError):
                display.retained(f, held)
        a = SimpleNamespace(report=dict(seed=184, samples=4096))
        b = SimpleNamespace(report=dict(seed=4280, samples=8192))
        display.intervals(f, [a, b])
        for seed in (-1, 183, 4279, 2**32-8191):
            b.report["seed"] = seed
            with self.assertRaises(ValueError):
                display.intervals(f, [a, b])


if __name__ == "__main__":
    unittest.main()
