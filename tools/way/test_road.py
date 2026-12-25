"""Whether one can walk and ride along the whole road.
python tools/way/test_road.py"""

import sys
import unittest
from pathlib import Path

import numpy as np

sys.path[:0] = [str(Path(__file__).parent), str(Path(__file__).parent.parent/'city')]
import land  # noqa: E402
import path  # noqa: E402
import way  # noqa: E402

# a cell of the finest ground
CELL = .125


class Road(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.land = land.Land()
        cls.s = np.arange(2., way.LENGTH-2., CELL)
        # The bridge has a deck of its own above the ground.
        cls.s = cls.s[abs(cls.s-path.BRIDGE) > 19.]
        cls.far = np.arange(-1.625, 1.63, CELL)
        p, d = way.ROAD.at(cls.s)
        at = p[:, None]+cls.far[None, :, None]*np.stack([-d[:, 1], d[:, 0]], 1)[:, None]
        cls.z = cls.land.height(at[..., 0].ravel(), at[..., 1].ravel()).reshape(at.shape[:2])

    def worst(self, fall, what):
        """No place is steeper than 25 degrees. Says how far along the road the
        others are."""
        fall = np.degrees(np.arctan(fall))
        some = np.unique(self.s[np.where(fall > 25.)[0]]//5*5).astype(int).tolist()
        self.assertFalse(some, f'{what} the road, up to {fall.max():.1f} degrees')

    def test_nothing_across_the_road_is_steep(self):
        self.worst(abs(np.diff(self.z, axis=1))/CELL, 'across')

    def test_the_middle_and_the_lines_beside_it_can_be_walked(self):
        """The middle, and 0.75 m to both sides of it."""
        k = [int(np.argmin(abs(self.far-far))) for far in (-.75, 0., .75)]
        fall = abs(np.diff(self.z[:, k], axis=0))/CELL
        fall[np.diff(self.s) > 2.*CELL] = 0.
        full = np.zeros((len(fall), len(self.far)))
        full[:, k] = fall
        self.worst(full, 'along')

    def test_no_rut_comes_near_the_ford(self):
        some = abs(self.s-path.SPLASH) < path.RAMP
        for strand in path.STRANDS:
            self.assertEqual(strand.cut(self.s[some]).max(), 0.)
        # Nor is any hollow on its dry part as wide as one and deeper than 2 cm.
        hollow = .5*(self.z[:, 4:]+self.z[:, :-4])-self.z[:, 2:-2]
        water, = self.land.running(self.land.cross, 'level')
        dry = self.z[:, 2:-2] > water+.10
        self.assertLess(hollow[some][dry[some]].max(), .02)
        # It does find the ruts farther away.
        self.assertGreater(hollow[abs(abs(self.s-path.SPLASH)-20.) < 6.].max(), .03)


if __name__ == '__main__':
    unittest.main()
