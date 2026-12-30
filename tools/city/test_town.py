"""Checks of the plan of the whole city, its ground and its bridges."""

import sys
import unittest
from pathlib import Path

import numpy as np
from scipy import ndimage

sys.path[:0] = [str(Path(__file__).parent), str(Path(__file__).parent.parent/'way')]
import earth  # noqa: E402
import ground as land  # noqa: E402
import landmarks  # noqa: E402
import plan  # noqa: E402
import plots  # noqa: E402
import spans  # noqa: E402
import swims  # noqa: E402
import town  # noqa: E402

STEP = .5


def drawn(polygons):
    return land.drawn(polygons, 1, None, town.LOWER, town.UPPER, STEP)


def cells(p):
    return tuple(((np.asarray(p, float)-town.LOWER)/STEP).astype(int).T)


class Streets(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.open = np.asarray(drawn(town.walk())).T > 0
        cls.rows, cls.fences, _ = plots.rows()

    def test_every_street_can_be_walked_from_the_bar(self):
        ways, _ = ndimage.label(self.open, np.ones((3, 3)))
        main = ways[cells([plan.START])][0]
        self.assertGreater(main, 0)
        for name, _, _, line in town.STREETS:
            with self.subTest(street=name, start=line[0]):
                self.assertTrue((ways[cells(plan.resample(np.array(line, float), 1.))] == main).all())

    def test_the_castle_and_the_staiths_can_be_reached(self):
        ways, _ = ndimage.label(self.open, np.ones((3, 3)))
        main = ways[cells([plan.START])][0]
        for name, corners in town.PLACES.items():
            self.assertEqual(ways[cells([np.mean(corners, 0)])][0], main, name)

    def test_the_named_streets_of_the_time_are_there(self):
        names = {row[0] for row in town.STREETS} | {row['name'] for row in plan.named()}
        for name in ('Micklegate', 'Coney Street', 'Stonegate', 'Petergate', 'Pavement', 'Shambles', 'Fossgate', 'Walmgate',
                     'Skeldergate', 'North Street', 'Castlegate', 'Aldwark', 'Bootham'):
            self.assertIn(name, names)

    def test_no_house_stands_in_a_street_in_water_or_in_a_close(self):
        self.assertGreater(len(self.rows), 2300)
        shut = plots.Sheet(list(town.CLOSES.values()))
        for it in self.rows:
            d = it['along']
            back = np.array([-d[1], d[0]])
            wide = it['wide']*it['scale']
            u, v = np.meshgrid(np.linspace(.4, wide-.4, 5), np.linspace(1.4, 5., 4))
            p = it['at']+u.reshape(-1, 1)*d+v.reshape(-1, 1)*back
            if any(earth.inside(town.passage(name), *(it['at']+.5*wide*d+2.*back)) for name in town.GATEWAYS):
                continue                 # the gate of a close is built in its stead
            # The map has cells of half a metre, so the corner of a house may touch one.
            self.assertLess(self.open[cells(p)].mean(), .16, it)
            self.assertFalse(any(shut.at(q) for q in p), it)

    def test_the_houses_are_near_their_true_size(self):
        size = np.array([it['scale'] for it in self.rows])
        self.assertGreater((abs(size-1.) < .051).mean(), .97)
        self.assertTrue(((size > .85) & (size < 1.15)).all())


class Land(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.old = land.Ground(np.random.default_rng(1368))
        cls.new = earth.Earth(np.random.default_rng(1368))

    def test_the_first_quarter_lies_as_it_lay(self):
        i, j = np.where(self.old.open)
        some = np.random.default_rng(1).permutation(len(i))[:20000]
        x, y = (lo+(k[some]+.5)*land.STEP for lo, k in zip(land.LOWER, (i, j)))
        self.assertLess(np.quantile(abs(self.old.height(x, y)-self.new.height(x, y)), .99), .06)

    def test_streets_are_not_too_steep_and_stay_above_the_water(self):
        for name, _, _, line in town.STREETS:
            p = plan.resample(np.array(line, float), 2.)
            on = np.any([earth.inside(town.band(q, half+1.), *p.T) for q, half, _, _ in town.BRIDGES.values()], 0)
            z = self.new.height(*p.T)
            with self.subTest(street=name, start=line[0]):
                rise = abs(np.diff(z))/np.linalg.norm(np.diff(p, axis=0), axis=1)
                self.assertLess(rise[~(on[1:] | on[:-1])].max(initial=0.), .24)
                self.assertGreater(self.new.over(*p[~on].T).min(initial=9.), .4)

    def test_one_goes_under_each_bar_on_a_level_way(self):
        for at, way in [((0., 0.), tuple(plan.OUT))]+list(town.BARS.values()):
            way = np.array(way)/np.hypot(*way)
            p = np.array(at)+way*np.linspace(-8., 16., 40)[:, None]
            self.assertLess(np.ptp(self.new.height(*p.T)), 1.3)
            side = np.array(at)+np.array([way[1], -way[0]])*14.
            self.assertGreater(float(self.new.height(*side[:, None])[0]), float(self.new.height(*np.array(at)[:, None])[0])+1.2)

    def test_a_bridge_begins_and_ends_on_the_street(self):
        for name, (line, half, rise, arches) in town.BRIDGES.items():
            it = spans.Span(name, line, half, rise, arches, self.new)
            for s, out in ((0., -1.), (it.long, 1.)):
                p = it.a+it.d*(s+out*.6)
                self.assertLess(abs(float(self.new.height(*p[:, None])[0])-float(it.rises(s))), .3, name)
            # A boat goes below the middle one.
            self.assertGreater(float(it.rises(.5*it.long))-it.water, 2.4)

    def test_a_slip_leads_down_into_every_water_where_he_can_swim(self):
        rows = swims.squares(self.new, [])
        ways, _ = ndimage.label(np.asarray(drawn(town.walk())).T > 0, np.ones((3, 3)))
        for name, (river, head, way, bank) in swims.SLIPS.items():
            with self.subTest(slip=name):
                self.assertEqual(ways[cells([head])][0], ways[cells([plan.START])][0])
                s = np.arange(-1., bank+5., .25)
                z = self.new.height(*(head+s[:, None]*way).T)
                self.assertLess(abs(np.diff(z)).max()/.25, .5)
                stands = float(swims.level(river, 0.))
                self.assertGreater(z[0], stands+1.)
                self.assertLess(z[-1], stands-.6)
                mine = rows[np.hypot(*(rows[:, :2]-head-way*(bank+3.)).T) < 3.]
                self.assertGreater(len(mine), 10)
        # The boxes that keep the others out lie on open water and nowhere else.
        boxes = swims.deep(rows)
        self.assertTrue((boxes[:, 2:] > boxes[:, :2]).all())
        self.assertAlmostEqual(np.prod(boxes[:, 2:]-boxes[:, :2], axis=1).sum(), (rows[:, 2] > swims.DEEP).sum())

    def test_the_ground_goes_on_round_the_ends_of_the_staiths(self):
        for name in town.QUAYS:
            q = np.array(town.PLACES[name], float)
            for a, b in zip(q[1:], np.roll(q, -1, 0)[1:]):
                d = (b-a)/np.hypot(*(b-a))
                p = a+d*np.arange(.05, np.hypot(*(b-a)), .2)[:, None]
                off = .04*np.array([-d[1], d[0]])
                with self.subTest(staith=name, at=tuple(a)):
                    self.assertLess(abs(self.new.height(*(p+off).T)-self.new.height(*(p-off).T)).max(), .12)

    def test_the_great_houses_stand_on_dry_and_closed_ground(self):
        for name, p, d in landmarks.STAND:
            half = {'friars': 22., 'lodging': 13., 'infirmary': 23., 'parish': 10.}[name]
            d = np.array(d)/np.hypot(*d)
            q = np.array(p)+d*np.linspace(-half, half, 9)[:, None]
            with self.subTest(house=name, at=p):
                if not earth.inside(town.PLACES['Castle'], *p):
                    self.assertTrue((self.new.away(*q.T) > 3.).all())
                self.assertGreater(self.new.over(*q.T).min(), .5)


class Walls(unittest.TestCase):
    def test_the_stones_reach_the_gates(self):
        ends = np.array([q[k] for q in town.masonry().values() for k in (0, -1)], float)
        for name, (at, way) in town.BARS.items():
            far = np.sort(np.hypot(*(ends-at).T))[:2]
            self.assertLess(far.max(), 4.6, name)
        for name, (at, way) in town.POSTERNS.items():
            far = np.sort(np.hypot(*(ends-at).T))[:2]
            # On one side of it may stand a tower, 5.6 m from its middle.
            tower = np.hypot(*(np.array(town.RIVER_TOWERS)-at).T).min()
            self.assertLess(far[0], 5.3, name)
            self.assertTrue(far[1] < 5.3 or tower < 5.6+4.4, name)

    def test_pieces_of_unlike_size_meet_at_a_bend(self):
        for name, line in town.masonry().items():
            pieces = town.pieces(line)
            for (a, d, n, size), (b, e, _, other) in zip(pieces[:-1], pieces[1:]):
                turn = d[0]*e[1]-d[1]*e[0]
                if np.hypot(turn, d@e-1.) < .16:
                    self.assertLess(abs(size-other)*.605, .16, name)
                    continue
                out = -np.sign(turn)*.605
                p = a+d*n*size*8.+np.array([-d[1], d[0]])*out*size
                q = b+np.array([-e[1], e[0]])*out*other
                self.assertLess(np.hypot(*(p-q)), .03, name)

    def test_towers_on_the_ouse_stand_at_its_banks(self):
        for p in town.RIVER_TOWERS:
            far = min(np.hypot(*(np.clip(((np.array(p)-a)@(b-a))/((b-a)@(b-a)), 0., 1.)*(b-a)+a-p)) for a, b in zip(town.OUSE[:-1], town.OUSE[1:]))
            self.assertLess(abs(far-town.OUSE_HALF.mean()), 5.)


class Doorways(unittest.TestCase):
    def test_a_doorway_that_lies_askew_lets_a_man_through(self):
        # A wall over a square of twenty metres, with an opening of 74 cm, turned step by step.
        from types import SimpleNamespace
        wide = SimpleNamespace(lower=np.array([-10., -10.]), step=.25, open=np.ones((80, 80), bool))
        x = -10.+(np.arange(80)+.5)*.25
        for k in range(24):
            d = np.array([np.cos(k*np.pi/24.), np.sin(k*np.pi/24.)])
            mid = np.array([.07*k, -.05*k])
            wall = [land.rectangle(mid+s*(.37+3.)*d, d, (3., .15)) for s in (-1., 1.)]
            it = SimpleNamespace(wide=wide, TILE=32, PARTS=2, NEAR=earth.Earth.NEAR, homes=(),
                                 hung=[dict(at=(mid-.37*d).tolist(), yaw=float(np.arctan2(d[1], d[0])), wide=.74, barred=False)])
            on = earth.Earth.entered(it, x, x)
            boxes = earth.Earth.indoors(it, wall, [], on)
            self.assertGreater(len(boxes), 1)
            # as household.out_of_reach asks
            a = np.linspace(-1.2, 1.2, 97)
            out = np.array([-d[1], d[0]])
            q = mid+a[:, None, None]*out+np.linspace(-.15, .15, 61)[:, None]*d
            far = np.hypot(np.maximum(np.maximum(boxes[:, 0]-q[..., :1], q[..., :1]-boxes[:, 2]), 0.),
                           np.maximum(np.maximum(boxes[:, 1]-q[..., 1:], q[..., 1:]-boxes[:, 3]), 0.)).min(-1)
            self.assertGreater(far.max(1).min(), .2205, k)


if __name__ == '__main__':
    unittest.main()
