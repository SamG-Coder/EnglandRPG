"""CPU checks with known blade and handle bands. No files or GPU needed."""
from types import SimpleNamespace
import unittest

import numpy as np

from check_knife_shadow import geometry_key, scores


class ShadowTest(unittest.TestCase):
    def test_masks_signed_thresholds_and_floor(self):
        # Alternating blade and handle, one column per band, equal light.
        dy = np.array([0, 1, 2, 7, 8, 15, 16, 33])
        blade = np.array([1, 0]*4)
        ref = np.full(len(dy), .05)
        ref[2] = .001
        actual = ref.copy()
        actual[2] += .005
        actual[3] -= .005
        code = np.array([20, -20, 21, -21, 0, 0, 80, 1])
        table = np.column_stack([dy*0, dy*0, dy, dy, blade, actual, ref, ref*0, 100+code, 100+0*dy])
        rows = scores(table)
        self.assertEqual([rows[k]["pixels"] for k in rows], [8, 1, 1, 1, 1, 2, 2])
        self.assertEqual((rows["all"]["over20"], rows["all"]["under20"]), (2, 1))
        self.assertAlmostEqual(rows["blade_inner"]["abs_y"], .5)
        self.assertAlmostEqual(rows["haft_inner"]["bias"], -.1)
        self.assertAlmostEqual(rows["all"]["bias"], 0.)
        self.assertAlmostEqual(rows["all"]["abs_y"], .010/.36)
        self.assertEqual(rows["all"]["worst"][0][3], 16)
        with self.assertRaises(ValueError):
            scores(table[:4])

    def test_cache_dependencies(self):
        from unittest.mock import patch
        with patch("check_knife_shadow.digest", return_value="fixture"):
            live = SimpleNamespace(report={"parts": ["knife"], "seed": 1},
                                   frames=[{"step": {}, "axes": [1]}, {"step": {}, "axes": [2]}])
            key = geometry_key(live, [0])
            self.assertNotEqual(key, geometry_key(live, [1]))
            live.report["bark_response"] = "test"
            self.assertEqual(key, geometry_key(live, [0]))
            live.frames[0]["axes"][0] = -1
            self.assertNotEqual(key, geometry_key(live, [0]))
            live.frames[0]["axes"][0] = 1
            live.report["seed"] += 1
            self.assertNotEqual(key, geometry_key(live, [0]))


if __name__ == "__main__":
    unittest.main()
