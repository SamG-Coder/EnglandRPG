"""The open land beside the road: python tools/way/test_wide.py"""
import sys
import unittest
from pathlib import Path

import numpy as np

sys.path[:0] = [str(Path(__file__).parent), str(Path(__file__).parent.parent/'city')]
import country  # noqa: E402
import growth  # noqa: E402
import way  # noqa: E402
import wide  # noqa: E402

LOWER, SIZE = np.array([200., -160.]), (400, 400)


def sheet(step, lower, n, height):
    """A part as land.sheets makes it: one corner for each cell."""
    i, j = (v.ravel() for v in np.meshgrid(np.arange(n), np.arange(n), indexing='ij'))
    x, y = lower[0]+i*step, lower[1]+j*step
    v = np.zeros((len(x), 16))
    v[:, :3] = np.column_stack([x, y, height(x, y)])
    return f'Ground | way {step}', (v, np.zeros((1, 3), int))


class Land:
    """Flat turf with one field, a pond and a wood."""
    others = ()

    def form(self, x, y):
        far, s = way.ROAD.near(x, y)
        n = len(x)
        return dict(z=np.zeros(n), far=far, s=s, run=np.zeros(n), river=np.full(n, 99.), pond=np.hypot(x-300., y+60.)/8.,
                    free=np.maximum(abs(far)-3., 0.), plough=1.*(y > 0.), turf=np.ones(n))

    def cover(self, x, y, falls=None, look=None):
        n = len(x)
        return np.tile([.10, .11, .03], (n, 1)), np.where(abs(look['far']) < 3., .1, 1.), np.ones(n), np.zeros(n, int)

    def water(self, run):
        return np.full(len(run), -5.)

    def groves(self, x, y):
        return 1.*(x > 380.)

    def wooded(self, x, y):
        return np.zeros(len(x))

    def heath(self, x, y):
        return np.zeros(len(x))

    def reaped(self, x, y, s):
        return x < 300.


class Fields(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        solid = np.zeros(SIZE, bool)
        solid[100:120, 100:120] = True
        cls.solid = solid
        drawn = wide.Drawn([sheet(4., LOWER-8., 60, lambda x, y: 0.*x-.2)])
        it = wide.Wide(Land(), drawn, growth.Map(solid, LOWER), np.zeros((0, 2)))
        cls.found = it.grow()
        cls.every = np.concatenate(list(cls.found.values()))

    def rows(self, start):
        return np.concatenate([v for k, v in self.found.items() if k.startswith(start)] or [np.zeros((0, 7))])

    def test_the_drawn_ground_is_the_upper_sheet(self):
        slope = lambda x, y: .1*x-.05*y
        drawn = wide.Drawn([sheet(4., np.array([0., 0.]), 20, lambda x, y: slope(x, y)-.2), sheet(1., np.array([20., 20.]), 10, slope)])
        x, y = np.array([5.3, 25.4, 60.1]), np.array([7.7, 24.9, 2.2])
        np.testing.assert_allclose(drawn.at(x, y), slope(x, y)-[.2, 0., .2], atol=1e-9)
        self.assertEqual(drawn.at(np.array([-50.]), np.array([0.]))[0], -np.inf)

    def test_everything_lies_on_the_ground_that_one_sees(self):
        self.assertGreater(len(self.every), 1500)
        self.assertTrue(np.isfinite(self.every).all())
        self.assertLess(abs(self.every[:, 2]+.2).max(), .03)

    def test_nothing_stands_in_a_wall_a_wood_or_a_pond(self):
        c = np.floor((self.every[:, :2]-LOWER)/growth.STEP).astype(int)
        self.assertFalse(self.solid[c[:, 0], c[:, 1]].any())
        self.assertLessEqual(self.every[:, 0].max(), 380.)
        self.assertGreater(np.hypot(self.every[:, 0]-300., self.every[:, 1]+60.).min(), 8.*1.3)

    def test_no_tall_weed_stands_on_the_road(self):
        for kind in ('Nettle', 'Dock', 'Thistle', 'Fat hen', 'Mugwort', 'Burdock'):
            rows = self.rows(f'Weeds | {kind}')
            if len(rows):
                self.assertGreater(abs(way.ROAD.near(rows[:, 0], rows[:, 1])[0]).min(), 2.7, kind)

    def test_stubble_stands_only_where_corn_was_cut(self):
        rows = self.rows('Sward | Stubble')
        self.assertGreater(len(rows), 100)
        near = abs(way.ROAD.near(rows[:, 0], rows[:, 1])[0]) < wide.FAR
        self.assertTrue((rows[near, 1] > 0.).all())
        self.assertTrue((rows[near, 0] < 300.).all())

    def test_far_strips_know_which_way_they_run(self):
        rng = np.random.default_rng(5)
        x, y = rng.uniform(-300., 300., 400), rng.uniform(400., 900., 400)
        t = wide.lying(x, y)
        a, b = country.furlongs(x, y), country.furlongs(x+1.5*np.cos(t), y+1.5*np.sin(t))
        same = (a['name'] == b['name']) & (a['edge'] > 4.)
        moved = abs(a['strip']+a['across']-b['strip']-b['across'])*country.STRIP
        self.assertLess(np.median(moved[same]), .35)

    def test_it_is_the_same_each_time(self):
        drawn = wide.Drawn([sheet(4., LOWER-8., 60, lambda x, y: 0.*x-.2)])
        again = wide.Wide(Land(), drawn, growth.Map(self.solid, LOWER), np.zeros((0, 2))).grow()
        self.assertEqual(sorted(again), sorted(self.found))
        for name, rows in again.items():
            np.testing.assert_array_equal(rows, self.found[name])


if __name__ == '__main__':
    unittest.main()
