"""Synthetic mask tests. CPU only. Run with python -B beside check_bowl_lip.py."""
import unittest
from pathlib import Path
from types import SimpleNamespace
from unittest.mock import patch
import numpy as np

from check_bowl_lip import grade, masks, metric, sums, same_inputs


class Selector(unittest.TestCase):
    def setUp(self):
        self.tag = np.full((23, 23), 15, np.uint32)
        self.depth = np.ones_like(self.tag, np.float32)
        self.a = np.full((*self.tag.shape, 3), .008, np.float32)
        self.b = self.a.copy()
        self.c = (11, 11)

    def selection(self):
        return masks(self.tag, self.depth, self.a, self.b, 1.65, 15, 16)[2]['lip']

    def test_axial(self):
        self.assertFalse(self.selection().any())
        for i, j in [(0, 1), (0, -1), (1, 0), (-1, 0)]:
            for k in range(1, 8):
                self.depth.fill(1.)
                self.depth[11 + i*k, 11 + j*k] = .959
                self.assertEqual(self.selection()[self.c], k <= 6)

    def test_depth_and_diagonals(self):
        self.depth[13, 13] = .9
        self.depth[12, 11] = .961
        self.depth[16, 11] = 1.1
        self.assertFalse(self.selection()[self.c])
        self.depth[12, 11] = .94
        self.assertTrue(self.selection()[self.c])
        self.tag[10, 11] = 16
        self.assertFalse(self.selection()[self.c])

    def test_same_bowl_only(self):
        self.depth[11, 17] = .93
        self.assertTrue(self.selection()[self.c])
        self.tag[11, 17] = 16
        self.assertFalse(self.selection()[self.c])

    def test_reference_split_and_cross(self):
        self.depth[11, 17] = .93
        self.b[self.c] = .012
        self.assertFalse(self.selection()[self.c])
        self.a[self.c] = self.b[self.c] = .008
        self.assertTrue(self.selection()[self.c])
        self.a[11, 10] = self.b[11, 10] = .03
        self.assertFalse(self.selection()[self.c])
        self.a.fill(.020)
        self.b.fill(.020)
        self.assertFalse(self.selection()[self.c])

    def test_no_wrap(self):
        self.depth[:, -1] = .93
        self.assertFalse(self.selection()[:, :6].any())
        self.assertTrue(self.selection()[:, -7].any())
        self.depth.fill(1.)
        self.depth[0, :] = .93
        self.assertFalse(self.selection()[-6:, :].any())
        self.assertTrue(self.selection()[6, :].any())

    def test_invalid(self):
        self.depth[self.c] = np.nan
        with self.assertRaisesRegex(ValueError, 'depth'):
            self.selection()
        self.depth.fill(1.)
        self.a[0, 0, 0] = np.inf
        with self.assertRaisesRegex(ValueError, 'reference'):
            self.selection()

    def test_input_planes(self):
        a = np.zeros((4, 2, 3, 4), np.float32)
        b = a.copy()
        b[1] = 1
        same_inputs(a, b, 58)
        for k in (0, 2, 3):
            changed = b.copy()
            changed[k, 1, 1, 2] = -0.
            with self.assertRaisesRegex(ValueError, "at 58"):
                same_inputs(a, changed, 58)

    def test_additive(self):
        q = np.array([-41., 20., -20., 21., 40.])
        z = metric(sums(q[:2]) + sums(q[2:]))
        self.assertEqual(z, metric(sums(q)))
        self.assertEqual(z['over20'], 3)
        self.assertEqual(z['over40'], 1)

    @patch("check_bowl_lip.matched")
    @patch("check_bowl_lip.validate")
    def test_grade_keeps_both_film_names_and_consecutive_motion(self, validate, matched):
        self.depth[11, 14] = .94
        report = dict(parts=["Bowl | wood", "Crop | fruit"], seed=1, exposure=1.65)

        def film(name, flash=False):
            def load(i):
                p = np.zeros((4, *self.tag.shape, 4), np.float32)
                p[0, ..., :3] = p[1, ..., :3] = self.a
                p[2, ..., 2].view("<u4")[:] = 1
                p[3, ..., 3] = self.depth
                if flash and i == 59:
                    p[1, 11, 11, :3] = .2
                return p
            return SimpleNamespace(path=Path(name), report=report, load=load, w=23, h=23)

        a, b = film("live", True), film("trial")
        refs = film("ref1"), film("ref2")
        result = grade(a, refs, "room", (58, 59, 67), True, (b,))
        self.assertEqual(validate.call_count, 2)
        matched.assert_called_once_with(a, b)
        totals = result["totals"]
        self.assertEqual(set(totals), {"live", "trial"})
        self.assertEqual(totals["live"]["lip"]["over40"], 1)
        self.assertEqual(totals["trial"]["lip"]["over20"], 0)
        self.assertEqual(totals["live"]["motion"]["n"], self.tag.size)
        self.assertEqual(totals["live"]["motion"]["over40"], 1)
        self.assertEqual(totals["trial"]["motion"]["mae"], 0.)
        self.assertNotIn("motion", result["frames"][-1]["stats"]["live"])


if __name__ == '__main__':
    unittest.main()
