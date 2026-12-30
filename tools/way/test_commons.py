"""python tools/way/test_commons.py: the land between the houses."""
import sys
import unittest
from pathlib import Path

import numpy as np

sys.path[:0] = [str(Path(__file__).parent), str(Path(__file__).parent.parent/'city'), str(Path(__file__).parent.parent)]
import commons  # noqa: E402
import weeds  # noqa: E402


class Commons(unittest.TestCase):
    def test_no_corner_of_the_old_ground_comes_through_the_cover(self):
        rng = np.random.default_rng(2)
        it = commons.Commons.__new__(commons.Commons)
        it.lower, it.size = np.zeros(2), np.array([41, 41])
        v = np.column_stack([rng.uniform(1., 19., (400, 2)), rng.uniform(0., .2, 400)])
        it.land = type('Land', (), dict(old=type('Old', (), dict(v=v))))
        it.z = it.over(np.full((41, 41), .05))
        self.assertGreaterEqual((it.top(*v[:, :2].T)[0]-v[:, 2]).min(), 0.)

    def test_a_molehill_is_a_heap_that_ends_in_the_ground(self):
        for k in range(3):
            v, f = commons.molehill(np.random.default_rng(k)).arrays()
            far = np.hypot(*v[:, :2].T)
            self.assertTrue(.10 < v[:, 2].max() < .19)
            self.assertLess(v[far > .95*far.max(), 2].max(), 0.)
            a, b, c = (v[f[:, k], :3] for k in range(3))
            self.assertGreater(np.cross(b-a, c-a)[:, 2].min(), 0.)

    def test_every_use_has_its_plants(self):
        for table in (commons.TURF, commons.TUFTS, commons.WEEDS):
            self.assertTrue(set(table) <= set(range(1, commons.TOFT)))
        for kinds in commons.WEEDS.values():
            self.assertTrue(set(kinds) <= set(weeds.KINDS))
            self.assertLess(sum(kinds.values()), 1.)


if __name__ == '__main__':
    unittest.main()
