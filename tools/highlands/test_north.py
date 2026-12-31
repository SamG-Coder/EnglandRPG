"""What has to hold for the one road north, so that nobody sees where one scene of
it goes over into the next.

    python tools/highlands/test_north.py"""
import sys
import unittest
from pathlib import Path

import numpy as np

HERE = Path(__file__).parent
sys.path[:0] = [str(HERE), str(HERE.parent/'city'), str(HERE.parent/'way')]
import crossings  # noqa: E402
import glen  # noqa: E402
import kit  # noqa: E402
import north  # noqa: E402

LANDS = [north.North(k) for k in range(len(north.NAMES))]
ROAD = LANDS[0].road()


def round_(at, far, count=4000, seed=1):
    """Places round a point of the road, so many metres away at the most."""
    rng = np.random.default_rng(seed)
    p = ROAD.points[int(np.searchsorted(ROAD.metres, at))]
    r, a = far*np.sqrt(rng.random(count)), rng.uniform(0., 2.*np.pi, count)
    return p[0]+r*np.cos(a), p[1]+r*np.sin(a)


class Road(unittest.TestCase):
    def test_every_metre_has_its_countries(self):
        s = np.linspace(-20., ROAD.metres[-1], 5000)
        w = north.shares(s)
        self.assertLess(abs(w.sum(1)-1.).max(), 1e-9)
        self.assertGreaterEqual(w.min(), 0.)
        # at no place more than two of them
        self.assertLessEqual((w > 0.).sum(1).max(), 2)

    def test_two_neighbours_have_the_same_ground_at_their_lock(self):
        for k, s in enumerate(north.LOCKS[1:-1]):
            x, y = round_(s, 125.)
            one, two = (land.form(x, y) for land in LANDS[k:k+2])
            for name in one:
                self.assertLess(abs(one[name]-two[name]).max(), 1e-6, (north.NAMES[k], name))
            slope = np.zeros(len(x))
            for a, b in zip(LANDS[k].cover(x, y, one, slope), LANDS[k+1].cover(x, y, two, slope)):
                self.assertLess(abs(a-b).max(), 1e-6)
            for what in ('wooded', 'bracken', 'ling'):
                a, b = (getattr(land, what)(x, y, one['z']) for land in LANDS[k:k+2])
                self.assertLess(abs(a-b).max(), 1e-6, what)

    def test_the_last_piece_has_the_ground_of_the_castle(self):
        castle = glen.Glen()
        for line in [*castle.burns, *castle.ways]:
            line.settle(castle.height)
        # The road of the castle begins a little farther off than that.
        x, y = round_(north.LOCKS[-1], 100.)
        self.assertLess(abs(castle.height(x, y)-LANDS[-1].height(x, y)).max(), .02)

    def test_a_horse_can_go_all_of_it(self):
        z = north.North(None).height(*ROAD.points.T)
        on = ROAD.metres < north.LOCKS[-1]+60.
        steep = abs(np.convolve(np.gradient(z, .5), np.ones(16)/16., 'same'))[on]
        self.assertLess(steep.max(), .34)

    def test_a_river_is_no_deeper_on_its_ford_than_a_rider_can_wade(self):
        for q in LANDS[0].burns:
            k = int(np.searchsorted(ROAD.metres, q.s))
            # Far from the scene the land bends down with the earth.
            z = LANDS[int(np.searchsorted(north.LOCKS, q.s))-1].height(*ROAD.points[k-60:k+61].T)
            level = q.level[len(q.level)//2]
            self.assertLess(level-z.min(), .75, q.s)
            self.assertGreater(level-z.min(), .15, q.s)
            # and both its banks stand over it
            self.assertGreater(min(z[0], z[-1]), level+.2, q.s)

    def test_no_hill_stands_like_a_wall_before_him(self):
        step = 20.
        for k, land in enumerate(LANDS):
            # The shore of the loch is as steep as it is, and is looked at from the castle.
            mid = land.own[len(land.own)//2]
            g = np.arange(-900., 901., step)
            x, y = np.meshgrid(mid[0]+g, mid[1]+g)
            z = land.height(x.ravel(), y.ravel()).reshape(x.shape)
            steep = np.hypot(*np.gradient(z, step))
            self.assertLess((steep > 1.3).mean(), .001, north.NAMES[k])

    def test_a_river_says_how_deep_it_is(self):
        for q in LANDS[0].burns:
            land = LANDS[int(np.searchsorted(north.LOCKS, q.s))-1]
            mesh = kit.Mesh()
            crossings.water(mesh, q, land.height)
            v = mesh.arrays()[0]
            p = ROAD.points[int(np.searchsorted(ROAD.metres, q.s))]
            near = np.hypot(*(v[:, :2]-p).T) < .8*q.half
            self.assertGreater(np.median(.30-.40*v[near, 13]), .1, q.s)

    def test_nobody_goes_straight_on_for_long(self):
        d = np.gradient(ROAD.points, axis=0)
        a = np.unwrap(np.arctan2(d[:, 1], d[:, 0]))
        far = int(200/.5)
        turned = [np.ptp(a[i:i+far]) for i in range(0, len(a)-far, 40)]
        self.assertGreater(np.degrees(min(turned)), 10.)


if __name__ == '__main__':
    unittest.main()
