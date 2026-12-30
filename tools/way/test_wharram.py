"""The holdings of Wharram Percy and the hedge round its land, without the village."""
import collections
import sys
import unittest
from pathlib import Path

import numpy as np

HERE = Path(__file__).resolve().parent
sys.path[:0] = [str(HERE), str(HERE.parent/'city')]
import build  # noqa: E402, F401
import cot  # noqa: E402
import hem  # noqa: E402
import household  # noqa: E402
import ruins  # noqa: E402
import tofts  # noqa: E402


class City:
    """As much of a place as a household asks for."""

    def __init__(self):
        self.patches, self.made, self.taken = collections.defaultdict(list), {}, []

    def lone(self, *words):
        return np.random.default_rng([1]+[sum(map(ord, str(w))) for w in words])

    def prototype(self, name, make):
        self.made.setdefault(name, make)
        return self.patches[name]


def slope(x, y):
    """A field that falls towards the east, with a knoll in it."""
    x, y = np.asarray(x, float), np.asarray(y, float)
    return -.04*x+.01*y+.5*np.exp(-((x-6.)**2+(y-20.)**2)/60.)


class Tofts(unittest.TestCase):
    def held(self):
        for k, t in enumerate(tofts.TOFTS):
            yield tofts.Holding(t, slope, np.array([[1e3, 1e3]]), np.random.default_rng(k))

    def test_no_two_holdings_share_ground(self):
        for i, a in enumerate(tofts.TOFTS):
            g = np.stack(np.meshgrid(np.linspace(.6, a.wide-.6, 25), np.linspace(.6, a.deep-.6, 40)), -1).reshape(-1, 2)
            q = a.there(g)
            for b in tofts.TOFTS[:i]:
                u, v = b.own(*q.T)
                self.assertFalse(((u > .4) & (u < b.wide-.4) & (v > .4) & (v < b.deep-.4)).any(), (a.name, b.name))

    def test_houses_stand_in_their_tofts_and_one_comes_to_every_door(self):
        for h in self.held():
            t = h.toft
            with self.subTest(toft=t.name):
                for f in h.frames:
                    u, v = t.own(*np.array(f.corners()).T)
                    self.assertTrue(((u > .8) & (u < t.wide-.8) & (v > .8) & (v < t.deep-.8)).all())
                for q, _ in h.house.doors():
                    self.assertGreater(min(f.outside(*q[:, None])[0] for f in h.frames), .5)
                if h.bed is not None:
                    self.assertTrue(h.free(*h.bed, more=.8))
                # A way leads through the gap in the fence.
                self.assertTrue(1.5 < h.gate[0] < t.wide-1.5)

    def test_the_ground_is_level_where_the_house_stands_and_old_beyond_the_fence(self):
        for h in self.held():
            f = h.house
            g = np.stack(np.meshgrid(np.linspace(0., f.long, 9), np.linspace(0., f.deep, 5)), -1).reshape(-1, 2)
            q = f.there(g)
            z, worn, _ = h.ground(*q.T, slope(*q.T))
            self.assertLess(abs(z-(f.z-tofts.SILL)).max(), .30, h.toft.name)
            far = h.toft.there(np.array([[-2.7, 3.], [h.toft.wide+2.7, 9.], [4., h.toft.deep+2.7]]))
            z, worn, _ = h.ground(*far.T, slope(*far.T))
            self.assertLess(abs(z-slope(*far.T)).max(), .02)
            self.assertLess(worn.max(), .5)


class Houses(unittest.TestCase):
    def test_every_household_leaves_a_way_to_its_doors_and_its_fire(self):
        for n, name in enumerate(cot.KINDS):
            for kind in ('rich', 'plain', 'spinner', 'poor', 'ale'):
                with self.subTest(house=name, kind=kind):
                    hall, city = cot.Hall(cot.KINDS[name]), City()
                    it = cot.Home(city, cot.Kept(hall), (40.*n, 0., 0.), (.8, .6))
                    self.assertTrue(it.joined(it.free), 'the bare house')
                    it.furnish_as(kind)
                    self.assertTrue(it.joined(it.free))
                    self.assertGreater(sum(len(v) for v in city.patches.values()), 8)
                    self.assertGreaterEqual(len(it.interior()['openings']), 3)

    def test_the_walls_leave_the_doorways_open(self):
        for name, spec in cot.KINDS.items():
            _, walls = cot.shell(name)
            hall = cot.Hall(spec)
            for q, y in (*((q, 0.) for q in hall.doors), *([(hall.yard, hall.deep)] if hall.through else [])):
                x = .5*(q['a']+q['b'])
                for a, b, c, d in walls:
                    self.assertFalse(a-.3 < x < c+.3 and b < y+.4 and d > y-.4, name)
            # and what the lens meets does so as well, up to the lintel
            for a, b, lo, c, d, hi in cot.solid(name, walls):
                x = .5*(hall.doors[0]['a']+hall.doors[0]['b'])
                self.assertFalse(a < x < c and b < 0. < d and lo < 1.2 < hi, name)

    def test_a_fallen_house_has_no_roof(self):
        for name in ('Low', 'Small'):
            mesh = ruins.fallen(name, np.random.default_rng(4))
            v, f = mesh.arrays()
            self.assertLess(v[:, 2].max(), 2.3)
            self.assertLess(f.max(), len(v))
            self.assertTrue(np.isfinite(v).all())


class Hem(unittest.TestCase):
    def test_nobody_gets_through_the_hedge(self):
        import wharram
        at, d, long = hem.drawn(wharram.RING, closed=False)
        self.assertLess(abs(np.hypot(*np.diff(at, axis=0).T)-long).max(), .5)
        # One piece shuts what the next one leaves.
        for p, q, a, b in zip(at[:-1], at[1:], d[:-1], d[1:]):
            middle = .5*(p+q)
            for r, way in ((p, a), (q, b)):
                u, v = (middle-r)@way, (middle-r)@np.array([-way[1], way[0]])
                self.assertTrue(abs(u) < .5*long+.2 and abs(v) < hem.THICK-.25)
        # It keeps within what the village's own field of heights covers.
        self.assertTrue((at[:, 0] > -200.9).all() and (at[:, 0] < 195.).all() and (at[:, 1] > -325.).all() and (at[:, 1] < 163.).all())
        for t in tofts.TOFTS:
            corners = t.there(np.array([(0., 0.), (t.wide, 0.), (t.wide, t.deep), (0., t.deep)]))
            self.assertTrue(hem.inside(np.array(wharram.RING), *corners.T).all(), t.name)

    def test_a_ewe_stands_on_her_feet(self):
        for how, high in (('grazes', .8), ('looks', .95), ('lies', .7)):
            v, f = hem.ewe(np.random.default_rng(5), how).arrays()
            self.assertLess(abs(v[:, 2].min()), .08)
            self.assertLess(v[:, 2].max(), high+.05)
            a, b, c = (v[f[:, k], :3] for k in range(3))
            self.assertGreater((np.cross(b-a, c-a)*v[f].mean(1)[:, 3:6]).sum(1).mean(), 0.)


if __name__ == '__main__':
    unittest.main()
