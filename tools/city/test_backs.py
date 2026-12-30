"""Checks of the plots behind the houses, on a small quarter made for them: two
streets, a river on one side and the wall of the city on the other."""

import json
import sys
import unittest
from pathlib import Path

import numpy as np
from scipy.spatial import cKDTree

sys.path[:0] = [str(Path(__file__).parent), str(Path(__file__).parent.parent/'way')]
import backs  # noqa: E402
import country  # noqa: E402
import garden  # noqa: E402
import masons  # noqa: E402
import town  # noqa: E402

SIDE = 160.                      # metres
KINDS = ((4.2, 3.3), (5.6, 3.5), (7.2, 3.8)), ((6.4, 5.2), )


def quarter():
    """Streets along x at 30 and at 105 m with houses on both sides."""
    n = int(SIDE/backs.STEP)
    c = (np.arange(n)+.5)*backs.STEP
    x, y = np.meshgrid(c, c, indexing='ij')
    streets = [30., 105.]
    away = np.min([np.maximum(abs(y-s)-3., 0.) for s in streets], 0)
    side = y-SIDE+20.
    over = np.minimum(1.7*(x-12.), 40.)
    rows = []
    for s in streets:
        for hand in (1., -1.):
            for k in range(16):
                middle = np.array([28.+6.2*k, s+hand*(3.3+2.9)])
                rows.append((*(town.LOWER+middle), hand, 0., 3.05, 2.9))
    return np.array(rows), away, side, over


class Plots(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.rows, cls.away, cls.side, cls.over = quarter()
        cls.plan = backs.Plan(cls.rows, cls.away, cls.side, cls.over, kinds=KINDS)

    def cells(self, p):
        return self.plan.cell(np.asarray(p, float))

    def corners(self, middle, along, wide, deep):
        d = np.asarray(along, float)
        s = np.array([[a, b] for a in np.linspace(-.5, .5, 7) for b in np.linspace(-.5, .5, 5)])*[wide, deep]
        return np.asarray(middle, float)+s@np.array([d, [-d[1], d[0]]])

    def test_every_house_has_ground_behind_it(self):
        deep = self.plan.deep
        self.assertGreater(np.mean(deep > 6.), .9)
        # No plot reaches through the houses of the next street.
        self.assertLess(deep.max(), backs.LONGEST[1]+1.)

    def test_nothing_stands_in_a_street_in_a_house_or_in_the_water(self):
        houses = self.plan.drawn([backs._box(q[:2], q[2:4], q[4:6]) for q in self.rows])
        bad = (self.away < .3) | houses | (self.over < .6) | (abs(self.side) < town.BANK)
        self.assertGreater(len(self.plan.beds), 40)
        self.assertGreater(len(self.plan.sheds), 8)
        for x, y, dx, dy, long, scale, _ in self.plan.beds:
            self.assertFalse(bad[self.cells(self.corners((x, y), (dx, dy), long*scale, 1.1))].any())
        for it in self.plan.sheds:
            wide, deep = self.plan.kinds[it['sort']][it['kind']]*it['scale']
            self.assertFalse(bad[self.cells(self.corners(it['at'], it['along'], wide, deep))].any())
        for p, _ in self.plan.trees:
            self.assertFalse(bad[self.cells(p)])
        for x, y, *_ in self.plan.fences:
            self.assertFalse(bad[self.cells((x, y))])

    def test_no_two_beds_lie_on_each_other(self):
        q = np.array([row[:6] for row in self.plan.beds], float)
        d = q[:, 2:4]
        e = np.stack([-d[:, 1], d[:, 0]], 1)
        long, wide = q[:, 4]*q[:, 5], garden.WIDE*q[:, 5]
        for i, j in cKDTree(q[:, :2]).query_pairs(3.):
            off = q[j, :2]-q[i, :2]
            self.assertTrue(abs(off@e[i]) > .46*(wide[i]+wide[j]) or abs(off@d[i]) > .46*(long[i]+long[j]))

    def test_a_room_behind_the_houses_stays_free(self):
        middle, half = town.LOWER+np.array([60., 66.]), np.array([4., 3.1])
        room = [tuple(middle+half*q) for q in ((-1, -1), (1, -1), (1, 1), (-1, 1))]
        inside = lambda plan: [q for q in [f[:2] for f in plan.fences]+[b[:2] for b in plan.beds]+[s['at'] for s in plan.sheds]
                               if (abs(np.asarray(q, float)-middle) < half).all()]
        self.assertTrue(inside(self.plan))
        plan = backs.Plan(self.rows, self.away, self.side, self.over, taken=[room], kinds=KINDS)
        self.assertFalse(inside(plan))

    def test_people_go_on_where_a_street_ends(self):
        free = np.argwhere((self.away > 6.) & (self.over > 3.) & (abs(self.side) > 25.) & ~self.plan.built)
        a = self.plan.lower+(free[len(free)//3]+.5)*backs.STEP
        line = [tuple(a), tuple(a+[14., 5.]), tuple(a+[22., 18.])]
        plan = backs.Plan(self.rows, self.away, self.side, self.over, kinds=KINDS, trodden=[(1.3, line)])
        way = plan.owner == 3000000
        self.assertGreater(way.sum()*backs.STEP**2, 30.)
        self.assertTrue((plan.use[way] == backs.PATH).all())
        for p in [q[:2] for q in plan.beds+plan.fences]+[it['at'] for it in plan.sheds]+[q for q, _ in plan.trees]:
            self.assertFalse(way[plan.cell(p)])

    def test_no_bed_lies_under_a_shed_and_no_two_sheds_meet(self):
        ground = np.zeros(self.plan.size, int)
        for it in self.plan.sheds:
            wide, deep = self.plan.kinds[it['sort']][it['kind']]*it['scale']-.7
            i, j = np.unique(np.stack(self.cells(self.corners(it['at'], it['along'], wide, deep))), axis=1)
            self.assertEqual(ground[i, j].max(), 0)
            ground[i, j] = 1
        for x, y, dx, dy, long, scale, _ in self.plan.beds:
            self.assertEqual(ground[self.cells(self.corners((x, y), (dx, dy), long*scale-.6, .6))].max(), 0)

    def test_fences_have_no_gap_after_each_piece(self):
        rows = np.array(self.plan.fences)
        ends = np.concatenate([rows[:, :2]+s*.5*rows[:, 5:6]*rows[:, 2:4] for s in (-1., 1.)])
        n = len(rows)
        far = np.hypot(*(ends[:, None]-ends[None]).transpose(2, 0, 1))
        far[np.arange(2*n), (np.arange(2*n)+n) % (2*n)] = far[np.arange(2*n), np.arange(2*n)] = 9.
        # Most ends meet another piece of a fence.
        self.assertGreater(np.mean(far.min(1) < .45), .6)

    def test_the_front_of_a_shed_looks_into_its_yard(self):
        for it in self.plan.sheds:
            wide, deep = self.plan.kinds[it['sort']][it['kind']]*it['scale']
            right = np.array([it['along'][1], -it['along'][0]])
            before = self.plan.use[self.cells(it['at']+right*(.5*deep+.8))]
            self.assertIn(before, (backs.YARD, backs.PATH, backs.GRASS, backs.BED, backs.ORCHARD, backs.COURT))

    def test_it_is_the_same_each_time(self):
        again = backs.Plan(self.rows, self.away, self.side, self.over, kinds=KINDS)
        self.assertTrue((again.use == self.plan.use).all())
        self.assertEqual(again.fences, self.plan.fences)
        self.assertEqual(again.beds, self.plan.beds)


class Pieces(unittest.TestCase):
    def test_nothing_without_a_picture_on_it_is_brighter_than_white(self):
        # The program refuses the whole city for one such corner.
        for seed in range(6):
            rng = np.random.default_rng(seed)
            for make in (garden.stook, garden.furrow, lambda r: garden.furrow(r, 1)):
                v, _ = make(rng).arrays()
                self.assertGreaterEqual(v[:, 6:9].min(), 0.)
                self.assertLessEqual(v[:, 6:9].max(), 1.)

    def test_beds_are_light_and_stand_on_the_ground(self):
        for k, what in enumerate(garden.CROPS):
            for long in backs.BEDS:
                mesh = garden.bed(np.random.default_rng([k, int(10*long)]), what, long)
                v, f = mesh.arrays()
                self.assertTrue(np.isfinite(v).all())
                self.assertLess(len(v), 7000)
                self.assertLess(np.ptp(v[:, 0]), long+.75)
                self.assertLess(v[:, 2].max(), 1.6)
                self.assertTrue((np.abs(np.linalg.norm(v[:, 3:6], axis=1)-1.) < 1e-3).all())

    def test_every_crop_has_its_share(self):
        self.assertAlmostEqual(garden.SHARES.sum(), 1.)
        self.assertEqual({garden.crop(r) for r in np.linspace(0., .999, 200)}, set(garden.CROPS))


class Fields(unittest.TestCase):
    def test_furlongs_have_many_sizes_and_strips_are_narrow(self):
        x, y = (q.ravel() for q in np.meshgrid(np.arange(0., 2400., 8.), np.arange(0., 2400., 8.), indexing='ij'))
        it = country.furlongs(x, y)
        _, size = np.unique(it['name'], return_counts=True)
        size = np.sort(size[size > 20])
        self.assertGreater(len(size), 60)
        self.assertGreater(np.quantile(size, .9)/np.quantile(size, .1), 2.)

    def test_colours_stay_those_of_earth_and_grass(self):
        x, y = np.random.default_rng(4).uniform(-3000., 3000., (2, 20000))
        for detail in (0., 1.):
            c = country.tone(x, y, detail)
            self.assertTrue(((c > .02) & (c < .34)).all())
            self.assertTrue((c[:, 2] < c[:, 1]).all())


class Masons(unittest.TestCase):
    PEN = [('pen', masons.PEN, masons.TURN, (.5*masons.LONG*masons.HURDLE, .5*masons.WIDE*masons.HURDLE))]
    THINGS = masons.YARD+[q for q in masons.STABLE if q[3]]+PEN

    def test_their_things_do_not_stand_in_each_other_or_outside_the_close(self):
        def ring(at, d, half):
            d = np.asarray(d, float)/np.hypot(*d)
            s = np.array([[s*half[0], t*half[1]] for s in np.linspace(-1., 1., 9) for t in np.linspace(-1., 1., 9)])
            return np.asarray(at)+s@np.array([d, [-d[1], d[0]]])
        things = [(kind, ring(*q)) for kind, *q in self.THINGS]
        for i, (kind, p) in enumerate(things):
            a = np.array(town.PLACES['Castle'] if p[0, 1] < -700. else town.CLOSES['Minster'], float)
            b = np.roll(a, -1, 0)
            cut = (a[:, 1] > p[:, None, 1]) != (b[:, 1] > p[:, None, 1])
            x = a[:, 0]+(p[:, None, 1]-a[:, 1])*(b[:, 0]-a[:, 0])/np.where(b[:, 1] == a[:, 1], 1., b[:, 1]-a[:, 1])
            self.assertTrue(((cut & (p[:, None, 0] < x)).sum(1) % 2 == 1).all(), kind)
            for other, q in things[:i]:
                # A bench may stand below a roof, the roofs are one row, and sacks lean on sacks.
                if kind == other and kind in ('Sack', 'Cask', 'Logs'):
                    continue
                if not {kind, other} <= {'lodge', 'banker'} or kind == other == 'banker':
                    self.assertGreater(np.hypot(*(p[:, None]-q).transpose(2, 0, 1)).min(), .25, (kind, other))

    def test_the_hay_lies_inside_its_pen(self):
        d = np.array(masons.TURN)/np.hypot(*masons.TURN)
        for kind, at, _, half in masons.STABLE:
            if half is None:
                q = abs(np.array([d, [-d[1], d[0]]])@(np.array(at)-masons.PEN))
                self.assertTrue((q+2.1 < self.PEN[0][3]).all(), kind)

    def test_nobody_of_the_castle_stands_in_them(self):
        book = json.loads((Path(__file__).parents[2]/'assets/life/york-places.json').read_text(encoding='utf8'))
        spots = [q for p in book['places'] for q in (p['at'], *(o[0] for o in p.get('others', ())))]+[q for w in book['lanes'] for q in w['points']]
        spots = np.array([q for q in spots if -150. < q[0] < 5. and -900. < q[1] < -750.])
        self.assertGreater(len(spots), 20)
        for kind, at, d, half in self.THINGS:
            d = np.asarray(d, float)/np.hypot(*d)
            q = np.abs((spots-at)@np.array([d, [-d[1], d[0]]]).T)-half
            self.assertGreater(q.max(1).min(), .3, kind)

    def test_every_piece_can_be_made_and_stands_on_the_ground(self):
        for k, make in masons.MAKES.items():
            p = np.concatenate([part[:, :3] for part in make(np.random.default_rng(3)).parts])
            self.assertLess(abs(np.quantile(p[:, 2], .02)), .35, k)
            self.assertLess(len(p), 6000, k)


if __name__ == '__main__':
    unittest.main()
