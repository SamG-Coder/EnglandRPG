"""What has to be true of the numbers behind Urquhart, whatever they are.

    python -m unittest discover -s tools/highlands -p "test_*.py"
"""
import json
import sys
import unittest
from pathlib import Path

import numpy as np
from scipy import ndimage

HERE = Path(__file__).parent
sys.path[:0] = [str(HERE), str(HERE.parent/'city'), str(HERE.parent/'way')]
import crags  # noqa: E402
import evenly  # noqa: E402
import croft  # noqa: E402
import farmland  # noqa: E402
import glen  # noqa: E402
import kit  # noqa: E402
import nets  # noqa: E402
import quick  # noqa: E402
import seams  # noqa: E402
import standing  # noqa: E402
import stretch  # noqa: E402
import strone  # noqa: E402
import tread  # noqa: E402
import underwood  # noqa: E402
import weather  # noqa: E402

LIFE = HERE.parents[1]/'assets/life'


class Numbers(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.land = glen.Glen()
        for line in [*cls.land.burns, *cls.land.ways]:
            line.settle(cls.land.height)

    def test_the_quick_noise_is_the_same_noise(self):
        p = np.random.default_rng(1).uniform(-900., 900., (4000, 3))
        for size, seed in ((3.1, 5), (.4, 77)):
            self.assertLess(abs(quick.noise(p, size, seed)-weather.noise(p, size, seed)).max(), 1e-9)

    def test_the_rock_is_whole_and_stands_in_the_earth(self):
        lo, hi = np.array([11., -72.]), np.array([15., -68.])
        v, f = crags.sheet(self.land, (lo, hi), 1).arrays()
        p = v[:, :3].astype(float)
        # corners that lie on one another are one, for the map ends between them
        _, own = np.unique(v[:, :3], axis=0, return_inverse=True)
        f = own.ravel()[f]
        at = np.zeros((own.max()+1, 3))
        at[own.ravel()] = p
        over = at[:, 2]-self.land.rock.at('z', at[:, 0], at[:, 1])
        # open edges are where it was cut off deep in the earth, and nowhere else
        rim = np.unique(nets.rims(f)[0])
        rim = rim[((at[rim, :2] > lo+.8) & (at[rim, :2] < hi-.8)).all(1)]
        self.assertLess(over[rim].max(), -.8)
        # and each piece of it goes down there, so that nothing hangs in the air
        count, piece = nets.pieces(len(at), f)
        low = np.full(count, 9.)
        np.minimum.at(low, piece, over)
        self.assertLess(low.max(), -.45)
        # Few of its triangles are folded on each other, for those look like teeth.
        share = len(nets.folds(at, f))/(1.5*len(f))
        self.assertLess(share, .008)
        # Where one comes near no edge of it is long enough to be seen as one.
        e = f[:, [0, 1]]
        long = np.linalg.norm(at[e[:, 0]]-at[e[:, 1]], axis=1)
        near = crags.reach(self.land.rock, at[e[:, 0]]) < .9
        self.assertLess(np.percentile(long[near], 98), .045)

    def test_the_last_ribs_go_down_into_the_earth(self):
        """At the rim of the bare rock, and by the landing, one looks into no hole."""
        for at in ((38.4, -35.3), (9.9, -75.4)):
            lo, hi = np.array(at)-3., np.array(at)+3.
            v, f = crags.sheet(self.land, (lo, hi), 1).arrays()
            _, one, own = np.unique(np.round(v[:, :3].astype(float)*2e4).astype('i8'), axis=0, return_index=True, return_inverse=True)
            rim = v[one, :3].astype(float)[nets.rims(own.ravel()[f])[0]].mean(1)
            rim = rim[(abs(rim[:, :2]-at) < 1.7).all(1)]
            over = crags.Cliff(self.land.rock, (lo, hi)).smooth_land(rim)[0]
            self.assertFalse((over > -.6).any())

    def test_a_skin_of_several_sizes_has_no_seam(self):
        ball = lambda p: np.linalg.norm(p-[.1, .2, .3], axis=1)-1.3
        at = np.array([(i, j, k) for i in range(-3, 4) for j in range(-3, 4) for k in range(-3, 4)])
        cell = 1./(nets.WIDE*4)
        with nets.Hands(ball, 1) as hands:
            v, size, f = nets.skin(hands, at, np.clip(at[:, 0]+1, 0, 2), cell)
            q, n = nets.pulled(hands, v, size)
        self.assertEqual(len(np.unique(size)), 3)
        self.assertEqual([len(q) for q in nets.rims(f)], [0, 0])
        self.assertLess(abs(ball(q)).max(), .1*cell)
        self.assertGreater((n*(q-[.1, .2, .3])).sum(1).min(), 1.29)

    def test_no_earth_comes_through_a_floor(self):
        for ring, level in strone.ROOMS:
            q = np.asarray(ring, float)
            x, y = (v.ravel() for v in np.meshgrid(np.arange(q[:, 0].min(), q[:, 0].max(), .4), np.arange(q[:, 1].min(), q[:, 1].max(), .4)))
            on = strone.signed(ring, x, y) > .6
            self.assertLess(self.land.height(x[on], y[on]).max(), level-.05)

    def test_the_road_comes_to_the_bridge_without_a_step(self):
        at, way = farmland.line(strone.WAYS[0][0], .5)
        z = self.land.height(*at[-60:].T)
        self.assertLess(abs(np.diff(z)).max(), .45)

    def test_a_boat_can_be_left_on_foot(self):
        """From the edge of the water to the grass nothing is too steep to walk."""
        run = np.arange(-1., 30., .25)
        for x, y in ((-21., 100.), (-40., 114.), (-55., 128.)):
            z = self.land.height(x-.62*run, y-.78*run)
            self.assertLess(abs(np.diff(z)).max(), .25)

    def test_earth_that_is_parted_has_no_gap(self):
        x, y = np.meshgrid(np.arange(9.), np.arange(9.), indexing='ij')
        v = np.stack([x.ravel(), y.ravel(), 0.*x.ravel()], 1)
        a = (np.arange(8)[:, None]*9+np.arange(8)).ravel()
        f = np.concatenate([np.stack([a, a+9, a+10], 1), np.stack([a, a+10, a+1], 1)])
        times = np.random.default_rng(5).choice([1, 2, 4], len(f))
        w, g = seams.parted(v, f, times, lambda q: q+[0., 0., .3])
        self.assertTrue((w[:, 2] > 0.).any())
        p = w[g]
        up = np.cross(p[:, 1]-p[:, 0], p[:, 2]-p[:, 0])[:, 2]
        self.assertAlmostEqual(.5*up.sum(), 64., places=6)
        self.assertGreater(up.min(), 0.)
        # Each corner that has risen has a whole round of triangles about it.
        side = np.concatenate([g[:, [0, 1]], g[:, [1, 2]], g[:, [2, 0]]])
        _, back, count = np.unique(np.sort(side, 1), axis=0, return_inverse=True, return_counts=True)
        self.assertTrue((count[back.ravel()][(w[side, 2] > 0.).any(1)] == 2).all())

    def test_nothing_of_the_drawn_earth_is_a_wall_on_the_road(self):
        """More than ten centimetres over the map of the heights stops a pony."""
        for kind in stretch.KINDS.values():
            land, lower, pitch = kind(), np.array([-12., -96.]), .25
            for way in land.ways:
                way.settle(land.base)
            x, y = np.meshgrid(lower[0]+np.arange(97)*pitch, lower[1]+np.arange(777)*pitch)
            z = tread.lifted(land, land.height(x, y), lower, pitch)
            rng = np.random.default_rng(7)
            way = land.road()
            at = way.points[rng.integers(0, len(way.points), 60000)]+rng.uniform(-1.4, 1.4, (60000, 2))
            at = at[(abs(at[:, 0]) < 11.5) & (at[:, 1] > -95.) & (at[:, 1] < 97.)]
            q = (at-lower)/pitch
            between = ndimage.map_coordinates(z, [q[:, 1], q[:, 0]], order=1)
            self.assertLess((land.height(*at.T)-between).max(), .10)

    def test_water_stands_level_and_in_hollows_only(self):
        x, y = np.meshgrid(np.linspace(-3., 3., 97), np.linspace(-3., 3., 97), indexing='ij')
        # a trough that runs downhill, with one pit in it
        z = .05*x+.1*y**2-.20*np.exp(-((x-.5)**2+y**2)/.3)
        level = standing.hollows(z)
        under = np.isfinite(level)
        self.assertGreater(under.sum(), 20)
        self.assertLess(np.hypot(x-.5, y)[under].max(), 1.)
        self.assertEqual(len(np.unique(level[under])), 1)
        self.assertTrue((z[under] < level[under]).all())
        self.assertFalse(np.isfinite(standing.hollows(.05*x+.1*y**2)).any())

    def test_water_runs_down(self):
        for burn in self.land.burns:
            self.assertLessEqual(np.diff(burn.level).max(), 1e-9)
            self.assertAlmostEqual(float(burn.level[-1]), 0., places=2)

    def test_the_dyke_goes_from_shore_to_shore(self):
        at, _ = farmland.line(strone.MARCH, 2.)
        z = self.land.height(*at.T)
        self.assertLess(z[0], 2.)
        self.assertLess(z[-1], 2.5)
        # and leaves no gap but the gate, where two hurdles stand
        self.assertGreater(z[5:-8].min(), .5)

    def test_one_can_stand_in_the_door_of_a_house(self):
        h = croft.House(np.random.default_rng(3), 11., 5.5, 1.45, 4.5, -1., 3)
        h.build(lambda x, y: 0.)
        # the pieces of the wall leave the door open to a man of 44 cm
        for ring in h.solid()[:-1]:
            q = np.asarray(ring)
            x, y = np.full(20, h.door), np.linspace(-3., -1.2, 20)
            for off in (-.22, .22):
                self.assertLess(strone.signed(q, x+off, y).max(), 0.)


class Charts(unittest.TestCase):
    def test_a_map_that_was_drawn_out_is_laid_anew(self):
        mesh = kit.Mesh()
        # a step whose map was measured from in front, so that its top has none
        p = np.array([[0., 0., 0.], [1., 0., 0.], [1., 0., .2], [0., 0., .2], [1., .3, .2], [0., .3, .2]])
        mesh.add(p, np.tile([0., -.7, .7], (6, 1)), p[:, [0, 2]], [.2, .2, .2], 'limestone', [[0, 1, 2], [0, 2, 3], [3, 2, 4], [3, 4, 5]])
        v, f = evenly.evenly(*mesh.arrays())
        ratio, _, size = evenly.drawn(v[:, :3].astype(float), v[:, 10:12].astype(float), f.astype(int))
        self.assertLess(ratio.max(), 1.01)
        self.assertLess(abs(size-1.).max(), .01)
        self.assertEqual(len(f), 4)


class Underwood(unittest.TestCase):
    def test_what_lies_there_lies_on_the_ground(self):
        for kind, make in underwood.MAKES.items():
            for k in range(underwood.MANY[kind]):
                v, f = make(np.random.default_rng([7, k])).arrays()
                self.assertGreater(v[:, 2].min(), -.35, kind)
                self.assertLess(v[:, 2].min(), .03, kind)
                p = v[:, :3].astype(float)
                side = np.cross(p[f[:, 1]]-p[f[:, 0]], p[f[:, 2]]-p[f[:, 0]])
                # its faces look the way their corners say
                self.assertLess(((side*v[f][:, :, 3:6].mean(1)).sum(1) < 0.).mean(), .02, kind)


class People(unittest.TestCase):
    def setUp(self):
        self.people, self.places, self.rounds, self.stock = (json.loads((LIFE/f'highlands-{name}.json').read_text(encoding='utf-8')) for name in ('people', 'places', 'rounds', 'stock'))

    def test_every_day_leads_to_places_that_there_are(self):
        houses = {h['id'] for h in self.places['houses']}
        places = {p['id'] for p in self.places['places']} | {'bed', 'table', 'yard', 'hearth', 'hall', 'stay'}
        for day in self.rounds['days']:
            hours = [leg['from'] for leg in day['legs']]
            self.assertEqual(hours, sorted(hours), day['id'])
            for leg in day['legs']:
                for to in leg['to'] if isinstance(leg['to'], list) else [leg['to']]:
                    self.assertIn(to, places, day['id'])
        for who in self.people['outsiders']:
            self.assertIn(who['house'], houses)
            self.assertTrue(who['called'].startswith('the '), who['id'])

    def test_only_people_of_the_place_trade_there(self):
        known = {p['id'] for p in self.people['outsiders']}
        for house in self.stock['houses']:
            self.assertIn(house['who'], known)


if __name__ == '__main__':
    unittest.main()
