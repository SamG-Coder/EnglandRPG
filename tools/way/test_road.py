"""Whether one can walk and ride along the whole road.
python tools/way/test_road.py"""

import sys
import unittest
from pathlib import Path

import numpy as np
from scipy import ndimage

sys.path[:0] = [str(Path(__file__).parent), str(Path(__file__).parent.parent/'city')]
import fence  # noqa: E402
import floor  # noqa: E402
import land  # noqa: E402
import path  # noqa: E402
import way  # noqa: E402
import wood  # noqa: E402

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

    def test_nothing_stands_in_the_way(self):
        """A rider needs 1.4 m on each side of the middle."""
        boxes = wood.stops(self.land, ([], *np.zeros((5, 0))))
        at = way.ROAD.at(np.arange(0., way.LENGTH, .25))[0]
        for x0, y0, x1, y1 in boxes:
            near = at[(abs(at[:, 0]-.5*(x0+x1)) < .5*(x1-x0)+2.) & (abs(at[:, 1]-.5*(y0+y1)) < .5*(y1-y0)+2.)]
            if len(near):
                away = np.maximum(abs(near-[.5*(x0+x1), .5*(y0+y1)])-[.5*(x1-x0), .5*(y1-y0)], 0.)
                self.assertGreater(np.hypot(*away.T).min(), 1.4, (x0, y0, x1, y1))

    def test_he_stays_within_the_hedges(self):
        """Nobody gets from the road to the rim of the map, where the ground ends."""
        boxes = wood.stops(self.land, ([], *np.zeros((5, 0))), closed=(9., way.LENGTH-9.))
        lo, hi = fence.Room(self.land).box(8.)
        cell = .25
        n = np.ceil((hi-lo)/cell).astype(int)
        shut = np.zeros(n, bool)
        for a, b, c, d in boxes:
            i, j = np.clip(np.floor((np.array([a, b])-lo)/cell).astype(int), 0, n), np.clip(np.ceil((np.array([c, d])-lo)/cell).astype(int), 0, n)
            shut[i[0]:j[0], i[1]:j[1]] = True
        # Nor does he wade through the river. shores.py says where it is deep.
        x, y = np.meshgrid(lo[0]+(np.arange(n[0])+.5)*cell, lo[1]+(np.arange(n[1])+.5)*cell, indexing='ij')
        shut |= abs(self.land.river.near(x.ravel(), y.ravel())[0]).reshape(x.shape) < 9.
        # He is 44 cm wide.
        free = ndimage.distance_transform_edt(~shut)*cell > .24
        ways, _ = ndimage.label(free)
        i, j = np.floor((way.ROAD.at(62.)[0]-lo)/cell).astype(int)
        his = ways == ways[i, j]
        self.assertGreater(his.sum()*cell**2, 2e4)
        for side in (his[:2], his[-2:], his[:, :2], his[:, -2:]):
            self.assertFalse(side.any())

    def test_no_side_stands_like_a_wall(self):
        """Up to 8 m beside the middle. Measured over half a metre, so that the
        edge of the turf and a single stone do not count. The banks of the river
        and what lies between the houses are walls on purpose."""
        s, far = np.arange(4., way.LENGTH-4., .25), np.arange(-8., 8.01, .25)
        s = s[(abs(s-path.BRIDGE) > 32.) & ((s < land.BUILT[0]) | (s > land.BUILT[1]))]
        p, d = way.ROAD.at(s)
        at = p[:, None]+far[None, :, None]*np.stack([-d[:, 1], d[:, 0]], 1)[:, None]
        z = self.land.height(at[..., 0].ravel(), at[..., 1].ravel()).reshape(at.shape[:2])
        fall = np.degrees(np.arctan(abs(z[:, 2:]-z[:, :-2])/.5))
        some = np.unique(s[np.where(fall > 52.)[0]]//5*5).astype(int).tolist()
        self.assertFalse(some, f'beside the road, up to {fall.max():.1f} degrees')

    def test_no_map_of_the_floor_comes_again_at_once(self):
        """One sees a map of half a metre as scales all over the road."""
        for make in (floor.litter, floor.loam):
            _, row = make()
            self.assertGreater(row['metres'][0]/floor.FINER, 1.5, make.__name__)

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
