"""Checks of the open shops and their goods, without the city."""
import collections
import unittest
import zlib
from types import SimpleNamespace

import numpy as np

import ground
import shops
import wares
from test_rooms import turned_away


class Street:
    """As much of the city as a shop asks for."""

    def __init__(self):
        self.trades, self.roles = [], {}
        self.patches, self.made = collections.defaultdict(list), {}

    def lone(self, *name):
        return np.random.default_rng(zlib.crc32(repr(name).encode()))

    def prototype(self, name, make):
        self.made.setdefault(name, make)
        return self.patches[name]


def shop(trade, seed=1, wide=2.6):
    city = Street()
    h = SimpleNamespace(wide=wide+.9, deep=6., high=[2.5], tilt=(0., 0.), waves=lambda p: 0.*p[:, 0],
                        oak=lambda k: np.full((k, 3), .15))
    p = dict(a=.45, b=.45+wide, lo=.86, hi=1.95, drop=.5)
    s = shops.Shop(city, h, p, (0., 0., 0.), (1., 0.), trade, np.random.default_rng(seed))
    s.shell()
    shops.TRADES[trade](s)
    return city, s


class Goods(unittest.TestCase):
    def test_every_piece_is_whole_and_not_larger_than_its_place(self):
        for name, (many, half, deep, make) in shops.STOCK.items():
            for k in {0, many-1}:
                with self.subTest(name=name, k=k):
                    mesh = wares.righted(make(np.random.default_rng(k), k))
                    v, f = mesh.arrays()
                    self.assertTrue(np.isfinite(v).all())
                    self.assertLess(f.max(), len(v))
                    self.assertLess(len(v), 45_000)
                    self.assertLess(turned_away(mesh), .01)
                    # flour and scale on the floor may lie under a wall
                    self.assertLess(abs(v[v[:, 2] > .03, 0]).max(initial=0.), half*1.15+.03)

    def test_no_two_shapes_of_a_piece_are_the_same(self):
        for name, (many, _, _, make) in shops.STOCK.items():
            if many < 2:
                continue
            with self.subTest(name=name):
                a, b = (make(np.random.default_rng(k), k).arrays()[0] for k in (0, 1))
                n = min(len(a), len(b))
                self.assertGreater(np.abs(a[:n, :9]-b[:n, :9]).max(), .002)


class Rooms(unittest.TestCase):
    def test_who_sells_has_a_free_place_behind_the_board(self):
        near = 0
        for trade in shops.TRADES:
            for seed in range(8):
                for wide in (1.5, 2.1, 2.6, 3.1):
                    with self.subTest(trade=trade, seed=seed, wide=wide):
                        _, s = shop(trade, seed, wide)
                        x, y = s.seller()
                        for a in (q for q in s.taken if q is not s.kept):
                            self.assertFalse((np.array([x, y])-.23 < a[2:]).all() and (a[:2] < np.array([x, y])+.23).all())
                        near += y < shops.BEHIND+.01
        self.assertGreater(near, .75*8*4*len(shops.TRADES))

    def test_every_trade_has_goods_work_and_a_wall(self):
        for trade in shops.TRADES:
            for seed in range(8):
                with self.subTest(trade=trade, seed=seed):
                    city, s = shop(trade, seed, (1.5, 2.1, 2.6, 3.1)[seed % 4])
                    at = np.array([p for rows in city.patches.values() for p in rows])
                    self.assertGreater(len(at), 9)
                    # on the counter, on the back wall, and nothing outside
                    self.assertTrue((at[:, 1] < -.05).any())
                    self.assertTrue((at[:, 1] > s.deep-.3).any())
                    self.assertGreater(at[:, 0].min(), s.left-.01)
                    self.assertLess(at[:, 0].max(), s.right+.01)
                    self.assertLess(at[:, 1].max(), s.deep+shops.PLASTER+.001)

    def test_what_stands_on_the_floor_leaves_room_for_the_rest(self):
        for trade in shops.TRADES:
            for seed in range(8):
                _, s = shop(trade, seed)
                for i, a in enumerate(s.taken):
                    for b in s.taken[:i]:
                        self.assertFalse((a[:2] < b[2:]-.021).all() and (b[:2] < a[2:]-.021).all())

    def test_two_shops_of_a_trade_are_not_furnished_alike(self):
        for trade in shops.TRADES:
            a, b = (shop(trade, seed)[0].patches for seed in (3, 4))
            where = lambda p: sorted((k, *np.round(q[:3], 1)) for k, rows in p.items() for q in rows)
            self.assertNotEqual(where(a), where(b))


class Feet(unittest.TestCase):
    def test_a_solid_house_opens_only_round_the_one_who_sells(self):
        boxes, spots = np.array([[0., 0., 9., 1.], [0., 1., 9., 3.], [20., 0., 21., 1.]]), [[4., 1.1], [8.9, 2.]]
        new = ground.opened(boxes, spots)
        q = np.random.default_rng(1).uniform([-1., -1.], [22., 4.], (20000, 2))

        def solid(boxes):
            return ((q[:, None] > boxes[:, :2]) & (q[:, None] < boxes[:, 2:])).all(2).sum(1)
        free = (np.abs(q[:, None]-np.array(spots)).max(2) < .25).any(1)
        self.assertTrue((solid(new) == np.where(free, 0, solid(boxes))).all())
        self.assertEqual(ground.opened(boxes, []).tolist(), boxes.tolist())


class Trades(unittest.TestCase):
    def test_no_trade_comes_twice_in_sight_of_a_counter(self):
        rng = np.random.default_rng(2)
        for k in range(200):
            near = [(rng.uniform(4., 40.), str(rng.choice(list(shops.TRADES)))) for _ in range(6)]
            trade = shops.choose(rng, 'Goodramgate', near)
            self.assertFalse(any(t == trade and far < shops.APART for far, t in near))

    def test_a_shop_among_all_the_trades_takes_the_farthest(self):
        near = [(3.+k, t) for k, t in enumerate(shops.TRADES)]
        self.assertEqual(shops.choose(np.random.default_rng(1), '', near), near[-1][1])

    def test_girdlers_sit_in_girdlergate(self):
        rng = np.random.default_rng(5)
        here, there = (sum(shops.choose(rng, row, []) == 'girdler' for _ in range(400)) for row in ('Girdlergate west', 'Stonegate'))
        self.assertGreater(here, 3*there)


if __name__ == '__main__':
    unittest.main()
