"""Checks of the open shops and their goods, without the city."""
import collections
import unittest
import zlib
from types import SimpleNamespace

import numpy as np

import ground
import kit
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


def shop(trade, seed=1, wide=2.6, doors=()):
    city = Street()
    h = SimpleNamespace(doors=doors, wide=wide+.9, deep=6., high=[2.5], tilt=(0., 0.), waves=lambda p: 0.*p[:, 0],
                        oak=lambda k: np.full((k, 3), .15), sink=lambda v: None)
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
    def test_every_trade_has_a_way_out(self):
        for trade in shops.TRADES:
            for side, doors in ((-1, (.1, 5.)), (1, (3.4,)), (0, ())):
                with self.subTest(trade=trade, side=side):
                    city, s = shop(trade, doors=doors)
                    self.assertEqual(side, s.side)
                    v, f = s.mesh.arrays()
                    # Look through the free end of the opening at eye height.
                    # Intersect the actual triangles, including posts and rails.
                    wall = s.left if side < 0 else s.right if side else s.deep+shops.PLASTER
                    axis = 0 if side else 1
                    q = v[f, :3].astype(float)
                    a, b, c = (q[:, i, [1-axis, 2]] for i in range(3))
                    p = np.array([s.stop-.115, 1.65])-a
                    cross = lambda u, v: u[:, 0]*v[:, 1]-u[:, 1]*v[:, 0]
                    det = cross(b-a, c-a)
                    ok = abs(det) > 1e-9
                    r = cross(p, c-a)[ok]/det[ok]
                    t = cross(b-a, p)[ok]/det[ok]
                    z = q[ok, :, axis]
                    hit = (1.-r-t)*z[:, 0]+r*z[:, 1]+t*z[:, 2]
                    d = (hit[(r >= 0.) & (t >= 0.) & (r+t <= 1.)]-wall)*(side or 1)
                    self.assertFalse((abs(d) < .06).any())
                    self.assertTrue((d > .2).any())
                    oak = v[v[:, 12] == kit.KIND['timber']]
                    self.assertTrue(((abs(oak[:, axis]-wall) < .11) &
                                     (abs(oak[:, 2]-shops.FLOOR) < .08)).any())
                    # The back-wall copies and side hangings leave the opening free.
                    for name, rows in city.patches.items():
                        for x, y, z, yaw, size, *_ in rows:
                            if name.startswith('Shop wall'):
                                self.assertTrue(side or x-size >= s.stop-.001)
                            elif z > 1.25 and side:
                                self.assertFalse(abs(x-wall) < .07 and s.start < y < s.stop)

    def test_a_partition_clears_the_next_board(self):
        _, s = shop('potter', doors=(3.4,))
        s.h.shops = [s.p, dict(s.p, a=s.p['b']+.18, b=s.p['b']+1.8)]
        near = shops.Shop(s.city, s.h, s.p, s.origin, (1., 0.), s.trade, np.random.default_rng(3))
        near.shell()
        self.assertLess(near.partition+near.space, s.h.shops[1]['a']-.10)
        self.assertGreater(near.partition, s.p['b']-.07)

    def test_door_side_does_not_move_the_potter(self):
        for seed in range(12):
            a, b = [shop('potter', seed, 2.1, (door,))[1] for door in (0., 2.9)]
            np.testing.assert_array_equal(a.seller(), b.seller())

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
