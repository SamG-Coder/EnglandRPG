"""The strip of road that the village takes over covers all that it replaces.
python tools/way/test_lane.py"""

import sys
import unittest
from pathlib import Path

import numpy as np

sys.path[:0] = [str(Path(__file__).parent), str(Path(__file__).parent.parent/'city')]
import way  # noqa: E402
from lane import Lane  # noqa: E402


def inside(line, x, y):
    out = np.zeros(len(x), bool)
    for a, b in zip(line, np.roll(line, -1, 0)):
        cross = (a[1] > y) != (b[1] > y)
        out[cross] ^= x[cross] < a[0]+(b[0]-a[0])*(y[cross]-a[1])/(b[1]-a[1])
    return out


class Strip(unittest.TestCase):
    def setUp(self):
        self.lane = Lane(None, 'A', (0., way.A[2]+46.), way.A[1:], way.VILLAGE)

    def test_the_old_ground_goes_only_where_the_strip_lies(self):
        line = self.lane.outline(self.lane.INNER, 1.5, 6.)
        lo, hi = line.min(0), line.max(0)
        x, y = (v.ravel() for v in np.meshgrid(np.arange(lo[0], hi[0], .5), np.arange(lo[1], hi[1], .5)))
        on = inside(line, x, y)
        x, y = x[on], y[on]
        self.assertGreater(len(x), 10000)
        # A corner that goes down takes the cells round it along.
        for angle in np.arange(8)*np.pi/4.:
            u, v = x+1.4*np.cos(angle), y+1.4*np.sin(angle)
            far, s = way.ROAD.near(u, v)
            self.assertLess(abs(far).max(), self.lane.HALF)
            self.assertLess(s.max(), self.lane.stretch[1])
            self.assertTrue(((s > .01) | (self.lane.ahead(u, v) > -.4)).all())

    def test_the_old_ground_goes_wherever_the_strip_lies(self):
        """Half of a bend once stayed in the middle of the road as a brown wall."""
        for half, less, end in ((self.lane.INNER, 1.5, 6.), (self.lane.HALF-.5, .5, 0.)):
            line = self.lane.outline(half, less, end)
            s, across = np.meshgrid(np.arange(4., self.lane.stretch[1], 1.), np.arange(-half, half+.1, 1.))
            p, d = way.ROAD.at(s.ravel())
            x, y = (p+np.stack([-d[:, 1], d[:, 0]], 1)*across.reshape(-1, 1)).T
            far, run = way.ROAD.near(x, y)
            on = (abs(far) < half-.8) & (run > less+3.) & (run < self.lane.stretch[1]-less-end-.8)
            on &= self.lane.ahead(x, y) > 3.
            self.assertGreater(on.sum(), 2000)
            self.assertTrue(inside(line, x[on], y[on]).all())
            # The road has turned by then, and nothing is before its start.
            on = (abs(far) < half-.8) & (run > 70.) & (run < self.lane.stretch[1]-less-end-.8)
            self.assertGreater(on.sum(), 2000)
            self.assertTrue(inside(line, x[on], y[on]).all())
            self.assertLess(len(line), 90)

    def test_its_line_does_not_cross_itself(self):
        line = self.lane.outline(self.lane.INNER, 1.5, 6.)
        a, b = line, np.roll(line, -1, 0)
        side = lambda p, q, r: (q[..., 0]-p[..., 0])*(r[..., 1]-p[..., 1])-(q[..., 1]-p[..., 1])*(r[..., 0]-p[..., 0])
        A, B, C, D = a[:, None], b[:, None], a[None], b[None]
        cross = (side(A, B, C)*side(A, B, D) < -1e-9) & (side(C, D, A)*side(C, D, B) < -1e-9)
        self.assertFalse(cross.any())

    def test_its_edges_lie_on_the_old_ground(self):
        class Old:
            """A level field 7 cm lower than the strip, which ends somewhere."""
            def at(self, q, some):
                out = np.full((len(q), 16), 5.)
                out[q[:, 0] < -270.] = np.nan
                return out
        s, across = np.meshgrid(np.arange(0., self.lane.stretch[1], .5), np.arange(-25.5, 25.6, .5))
        p, d = way.ROAD.at(s.ravel())
        x, y = (p+np.stack([-d[:, 1], d[:, 0]], 1)*across.reshape(-1, 1)).T
        z = np.full(len(x), 5.07+way.VILLAGE[2])
        new = self.lane.settled(x, y, z, Old(), .025)-way.VILLAGE[2]
        far, run = way.ROAD.near(x, y)
        there = x-way.VILLAGE[0] >= -270.
        start = (run < 8.) & (self.lane.ahead(x, y) < 1.3)
        side = (abs(far) > 23.2) & (run < self.lane.lock[0]-11.)
        self.assertGreater((start & there).sum(), 100)
        self.assertGreater((side & there).sum(), 100)
        self.assertLess(new[(start | side) & there].max(), 4.976)
        # the road itself stays as it is, and so does what has no older ground
        np.testing.assert_allclose(new[(run > 8.) & (abs(far) < 19.)], 5.07)
        np.testing.assert_allclose(new[~there], 5.07)


if __name__ == '__main__':
    unittest.main()
