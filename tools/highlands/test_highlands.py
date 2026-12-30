"""What has to be true of the numbers behind Urquhart, whatever they are.

    python -m unittest discover -s tools/highlands -p "test_*.py"
"""
import json
import sys
import unittest
from pathlib import Path

import numpy as np

HERE = Path(__file__).parent
sys.path[:0] = [str(HERE), str(HERE.parent/'city'), str(HERE.parent/'way')]
import crags  # noqa: E402
import croft  # noqa: E402
import farmland  # noqa: E402
import glen  # noqa: E402
import quick  # noqa: E402
import strone  # noqa: E402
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

    def test_two_pieces_of_the_rock_agree(self):
        p = np.random.default_rng(2).uniform([20., -60., 0.], [26., -54., 5.], (900, 3))
        other = np.concatenate([p, p+[9., 4., 1.]])
        for size, _, soft, seed in crags.BLOCKS:
            for a, b in zip(crags.split(p, size, soft, seed), crags.split(other, size, soft, seed)):
                np.testing.assert_allclose(a, b[:len(p)], atol=1e-9)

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
