"""The ground floors that one can enter, without the city."""
import collections
import sys
import unittest
import zlib
from copy import copy
from pathlib import Path

import numpy as np

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
import build  # noqa: F401
import doors
import front
import house
import household
import kit
import roof
import shops
import within


def made(seed, storeys=None, foot=False):
    """A house as the city makes them, with rooms."""
    rng = np.random.default_rng(seed)
    wide = float(rng.uniform(4.6, 7.6))
    storeys = storeys or int(rng.choice([1, 2, 2, 2, 3]))
    f = front.draw(rng, wide, storeys)
    return house.House(wide, rng, storeys, int(rng.choice(roof.COURSES)), f.coat, jetty=float(rng.uniform(.36, .58)), ground=f.heights[0],
                       upper=f.heights[1:], brace=f.brace, every=f.every, parts=f.rows, posts=f.posts, enter=True, stone_foot=foot)


class City:
    """As much of it as a household asks for."""

    def __init__(self):
        self.patches, self.made, self.hung = collections.defaultdict(list), {}, []

    def lone(self, *words):
        return np.random.default_rng(zlib.crc32(repr(words).encode()))

    def prototype(self, name, make):
        self.made.setdefault(name, make)
        return self.patches[name]


def reached(home):
    """How far one comes from the street door through the finished room."""
    return home.joined(home.free)


class Within(unittest.TestCase):
    houses = [made(seed) for seed in range(36)]

    def test_every_house_has_a_way_from_the_street_to_every_part(self):
        fires = 0
        for n, h in enumerate(self.houses):
            with self.subTest(house=n):
                p = h.plan
                self.assertIsNotNone(p)
                home = household.Home(City(), h, (0., 0., 0.), (1., 0.))
                self.assertTrue(reached(home), 'the bare house')
                self.assertEqual(p.stairs is not None, h.storeys > 1)
                self.assertGreaterEqual(len(p.windows), 1)
                fires += p.fire is not None
                # the doors, the stairs and the hearth do not lie in each other
                boxes = [q for q in (p.stairs, p.fire) if q]
                boxes.append((p.yard['a'], p.y1-.3, p.yard['b'], p.y1))
                for i, a in enumerate(boxes):
                    for b in boxes[:i]:
                        self.assertFalse(a[0] < b[2]-.01 and b[0] < a[2]-.01 and a[1] < b[3]-.01 and b[1] < a[3]-.01)
        self.assertGreater(fires, 30)

    def test_a_house_with_a_ground_floor_of_stone_opens_as_well(self):
        for seed in range(12):
            with self.subTest(house=seed):
                h = made(seed+100, 2, True)
                p = h.plan
                self.assertEqual(sorted(q['yard'] for q in h.leaves), [False, True])
                home = household.Home(City(), h, (0., 0., 0.), (1., 0.))
                self.assertTrue(reached(home))
                home.furnish(None)
                self.assertTrue(reached(home))
                # Nothing of its stones or its lime stands in the doorway.
                v, _ = h.mesh.arrays()
                for q, y in ((p.doors[0], 0.), (p.yard, p.deep)):
                    x = .5*(q['a']+q['b'])
                    on = (abs(v[:, 0]-x) < .28) & (abs(v[:, 1]-y) < .30) & (v[:, 2] > .55) & (v[:, 2] < 1.75)
                    self.assertEqual(int(on.sum()), 0)

    def test_no_household_shuts_itself_in(self):
        kinds = collections.Counter()
        for n, h in enumerate(self.houses):
            with self.subTest(house=n):
                city = City()
                home = household.Home(city, h, (0., 50.*n, 0.), (1., 0.))
                home.furnish(str(np.random.default_rng(n).choice(list(shops.TRADES))) if h.shops else None, not h.shops and n % 4 == 0)
                kinds[home.kind] += 1
                self.assertTrue(reached(home))
                pieces = sum(len(v) for k, v in city.patches.items() if not k.startswith('Home rushes'))
                self.assertGreater(pieces, 5, home.kind)
                for a, b, c, d in home.shut:
                    self.assertTrue(a >= h.plan.x0-.05 and c <= h.plan.x1+.05 and d <= h.plan.y1+.05)
        self.assertGreater(len(kinds), 4)

    def test_a_neighbour_in_the_hearth_costs_the_fire_and_not_the_house(self):
        whole = 0
        for n, h in enumerate(self.houses):
            p = h.plan
            if not p.fire:
                continue
            with self.subTest(house=n):
                a, b, c, e = p.fire
                a, c = (.5*(a+c), h.wide+.3) if p.fire_end > 0 else (-.3, .5*(a+c))
                city = City()
                home = household.Home(city, h, (0., 50.*n, 0.), (1., 0.), 1., [[(a, b-.1), (c, b-.1), (c, e+.1), (a, e+.1)]])
                self.assertFalse(home.whole())
                self.assertEqual(home.why, 'hearth')
                home.cold()
                self.assertIsNotNone(h.plan.fire, 'the other copies of the front keep theirs')
                if home.whole():
                    whole += 1
                    home.furnish(None, False)
                    self.assertTrue(reached(home))
                    self.assertFalse(any(k.startswith('Hearth of') for k in city.patches))
        self.assertGreater(whole, 25)

    def test_a_neighbour_beside_the_landing_or_the_first_step_shuts_the_stairs(self):
        shut = 0
        for n, h in enumerate(self.houses):
            p = h.plan
            if not p.stairs:
                continue
            a, b, c, e = p.stairs
            head = c-.5*within.LANDING if p.side > 0 else a+.5*within.LANDING
            corner = lambda x, y, r: [(x-r, y-r), (x+r, y-r), (x+r, y+r), (x-r, y+r)]
            foot = a-.45 if p.side > 0 else c+.45
            for x, y in ((head, b-.62), (foot, .5*(b+e))):
                with self.subTest(house=n, x=x):
                    home = household.Home(City(), h, (0., 50.*n, 0.), (1., 0.), 1., [corner(x, y, .12)])
                    if home.whole() or home.why != 'stairs':
                        self.assertNotEqual(home.why, None)
                        continue
                    home.box()
                    shut += home.boxed
        self.assertGreater(shut, 25)

    def test_steps_are_long_enough_for_a_boot_or_the_stairs_are_boarded_in(self):
        treads = [h.plan.tread for h in self.houses if h.plan.stairs]
        self.assertGreater(len(treads), 25)
        self.assertGreater(min(treads), within.LADDER)
        narrow = copy(next(h.plan for h in self.houses if h.plan.stairs))
        narrow.wide = 3.4
        narrow.x1 = narrow.wide-within.INNER
        narrow.settle(np.random.default_rng(1))
        self.assertLess(narrow.tread, within.LADDER)

    def test_one_comes_off_the_stairs_and_to_every_window_above(self):
        rooms = 0
        for n, h in enumerate(self.houses):
            if not h.plan.stairs:
                continue
            with self.subTest(house=n):
                p, city = h.plan, City()
                home = household.Home(city, h, (0., 50.*n, 0.), (1., 0.), .98)
                up = household.Chamber(home)
                self.assertTrue(reached(up), 'the bare room')
                before = {k: len(v) for k, v in city.patches.items()}
                up.furnish(('rich', 'poor', 'trade', 'ale', 'store')[n % 5])
                self.assertTrue(reached(up))
                self.assertGreater(sum(len(v)-before.get(k, 0) for k, v in city.patches.items()), 3)
                it = up.loft()
                a, b, c, d = it['stairs']
                self.assertGreater((c-a-it['landing'])/(it['steps']-1), .15, 'as deep as half a foot')
                self.assertLess((it['level']-it['foot'])/it['steps'], .23)
                self.assertGreaterEqual(len(up.interior()['openings']), 2)
                for q in it['solids']:
                    self.assertFalse(q[0] < c and a < q[2] and q[1] < d and b < q[3]-1e-6, 'nothing over the stairs')
                rooms += 1
        self.assertGreater(rooms, 20)

    def test_no_wall_ends_in_the_open_floor_of_a_chamber(self):
        plaster = [kit.KIND[k] for k in ('render', 'plaster', 'limewash') if k in kit.KIND]
        for n, h in enumerate(self.houses):
            p = h.plan
            if not p.stairs:
                continue
            with self.subTest(house=n):
                v, _ = h.mesh.arrays()
                a, b, c, d = p.chamber()
                # What is plastered between the knee and the head of who stands there.
                on = np.isin(v[:, 12].astype(int), plaster) & (v[:, 2] > p.level+.4) & (v[:, 2] < p.level+1.7)
                on &= (v[:, 0] > a+.10) & (v[:, 0] < c-.10) & (v[:, 1] > b+.10) & (v[:, 1] < d-.10)
                q = p.shaft()
                if q:
                    # Only the shaft of the hood stands there, and that against its wall.
                    on &= ~((v[:, 0] > q[0]-.08) & (v[:, 0] < q[2]+.08) & (v[:, 1] > q[1]-.08) & (v[:, 1] < q[3]+.08))
                    self.assertTrue(q[0] < a+.05 or q[2] > c-.05)
                self.assertEqual(int(on.sum()), 0)
                # nor does the card that shines behind a window lie in the room
                if h.shines:
                    self.assertGreater(h.shines[0][1], d-.05)

    def test_every_leaf_fits_its_opening(self):
        for n, h in enumerate(self.houses):
            city = City()
            doors.hang(city, h, (3., 4., 1.), (.6, .8), 1.02, n+1)
            self.assertEqual(len(city.hung), len(h.plan.doors)+1)
            self.assertEqual([it['barred'] for it in city.hung].count(True), 1, 'the one to the yard')
            for it, own in zip(city.hung, h.leaves):
                self.assertAlmostEqual(it['wide'], own['wide']*1.02, 3)
                self.assertGreater(it['high'], 1.02*own['high']-.30)
                self.assertLess(it['high'], 1.02*own['high'])
                row = city.patches[it['leaf']][it['copy']]
                self.assertTrue(np.allclose(row[:3], it['at'], atol=1e-3))

    def test_the_pieces_are_whole_and_as_large_as_they_say(self):
        for name, (many, half, deep, tall, make) in household.PIECES.items():
            for k in range(many):
                with self.subTest(piece=name, k=k):
                    v, f = make(np.random.default_rng(k), k).arrays()
                    self.assertTrue(np.isfinite(v).all())
                    self.assertLess(len(v), 32_000)
                    self.assertLess(f.max(), len(v))
                    if half and name not in ('fire', 'crockery'):
                        body = v[abs(v[:, 2]) > .06, :2]
                        self.assertLess(abs(body[:, 0]).max(initial=0.), half+.12)

    def test_the_walls_of_the_shops_leave_a_doorway(self):
        for h in self.houses:
            p = h.plan
            for (l, r), side in zip(p.rooms, p.ways):
                at = {0: (l+.53, within.SHOP+.05), 1: (r+.05, .81), -1: (l-.05, .81)}[side]
                self.assertFalse(any(a < at[0] < c and b < at[1] < d for a, b, c, d in p.walls))
                boxes = p.solid(h)
                self.assertFalse(any((q[:3] < [*at, 1.2]).all() and ([*at, 1.2] < q[3:]).all() for q in boxes))


if __name__ == '__main__':
    kit.METRES.update({k: 1. for k in kit.KINDS})
    unittest.main()
