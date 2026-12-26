"""Checks of the Minster, of what stands in it and of the churchyard round it."""

import sys
import unittest
from pathlib import Path

import numpy as np
from scipy import ndimage

sys.path[:0] = [str(Path(__file__).parent), str(Path(__file__).parent.parent/'way')]
import close  # noqa: E402
import earth  # noqa: E402
import glazing  # noqa: E402
import ground as land  # noqa: E402
import kit  # noqa: E402
import minster  # noqa: E402
import minster_goods as goods  # noqa: E402
import plan  # noqa: E402
import plots  # noqa: E402
import stone  # noqa: E402
import town  # noqa: E402

STEP = .1
C = np.array(plan.MINSTER)


class Tray:
    """As much of a city as the church needs to be set up."""

    def __init__(self):
        self.stock, self.patches, self.roles, self.lamps, self.interiors, self.smokes, self.fires, self.seats = {}, {}, {}, [], [], [], [], []

    def own(self, *words):
        return np.random.default_rng([1368, *(sum(map(ord, str(w))) for w in words)])

    def prototype(self, name, make):
        self.stock.setdefault(name, None)
        return self.patches.setdefault(name, [])

    def hang(self, at, along):
        self.lamps.append(at)


def drawn(polygons, lower, upper, value=1, image=None):
    return land.drawn(polygons, value, image, np.array(lower, float), np.array(upper, float), STEP)


class Corners(unittest.TestCase):
    def test_a_corner_is_written_once_and_no_face_changes(self):
        rng = np.random.default_rng(2)
        m = kit.Mesh()
        kit.flat(m, [[0., 0., 0.], [1., 0., 0.], [1., 1., 0.], [0., 1., 0.]], [.5, .4, .3], 'plain')
        kit.flat(m, [[0., 0., 0.], [1., 0., 0.], [1., 1., 0.], [0., 1., 0.]], [.5, .4, .3], 'plain')
        kit.boxes(m, rng.normal(0., 1., (9, 3)), [.2, .1, .3], [.3, .3, .3], rng, kind='plain')
        v, f = m.arrays()
        w, g = kit.once(v, f)
        self.assertLess(len(w), len(v))
        np.testing.assert_array_equal(np.asarray(v, 'f4')[f], np.asarray(w, 'f4')[g])

    def test_an_empty_mesh_stays_empty(self):
        v, f = kit.once(np.zeros((0, 14)), np.zeros((0, 3), int))
        self.assertEqual((len(v), len(f)), (0, 0))


class Inside(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.tray = Tray()
        room = minster.Inside(cls.tray, np.zeros(3))
        room.shell()
        room.rooms()
        cls.shut = goods.piers()+goods.furnish(room)
        lower, upper = (-86., -40.), (18., 40.)
        image = drawn(goods.floors(), lower, upper)
        cls.open = np.asarray(drawn(cls.shut, lower, upper, 0, image)).T > 0
        cls.lower = np.array(lower)

    def reached(self, *points):
        ways, _ = ndimage.label(ndimage.distance_transform_edt(self.open)*STEP > .24)
        door = ways[tuple(((np.array([0., -36.6])-self.lower)/STEP).astype(int))]
        self.assertGreater(door, 0)
        return [ways[tuple(((np.array(p)-self.lower)/STEP).astype(int))] == door for p in points]

    def test_one_can_walk_from_the_door_to_every_part_of_it(self):
        spots = {'crossing': (0., 0.), 'nave': (-45., 1.), 'font': (-69.4, 0.), 'north aisle': (-50., 12.), 'south aisle': (-50., -12.),
                 'north transept': (0., 30.), 'shrine': (-13.3, .9), 'screen': (5.2, 0.)}
        for name, on in zip(spots, self.reached(*spots.values())):
            with self.subTest(name):
                self.assertTrue(on)

    def test_piers_and_goods_stand_in_the_way(self):
        for corners in self.shut:
            i, j = ((np.mean(corners, 0)-self.lower)/STEP).astype(int)
            if 0 <= i < self.open.shape[0] and 0 <= j < self.open.shape[1]:
                self.assertFalse(self.open[i, j], np.round(np.mean(corners, 0), 1))

    def test_its_rooms_share_one_list_of_windows(self):
        rooms = self.tray.interiors
        self.assertEqual(len(rooms), 4)
        self.assertLessEqual(len(rooms[0]['openings']), 24)
        self.assertTrue(all(r['openings'] == rooms[0]['openings'] for r in rooms))
        self.assertTrue(all(0. < q <= 100. for r in rooms for q in r['half']))

    def test_nothing_in_it_reaches_through_its_walls(self):
        for name in ('Minster transept pier', 'Minster nave pier'):
            at = np.array(self.tray.patches[name])
            self.assertLess(abs(at[:, 1]).max(), minster.END+.2, name)


class Pieces(unittest.TestCase):
    def sound(self, mesh, name):
        v, f = mesh.arrays()
        self.assertTrue(np.isfinite(v).all(), name)
        self.assertGreater(len(f), 0, name)
        self.assertGreaterEqual(v[:, 6:9].min(), 0., name)
        self.assertLessEqual(v[:, 6:9].max(), 1., name)

    def test_what_stands_in_the_church_is_sound(self):
        rng = np.random.default_rng
        for name, make in dict(altar=lambda: goods.altar(rng(1), 1), grave=lambda: goods.slab(rng(1), 2), font=lambda: goods.font(rng(1)),
                               shield=lambda: goods.shield(rng(1), 3), statue=lambda: goods.statue(0), candle=lambda: goods.light(rng(1))).items():
            self.sound(make(), name)

    def test_what_stands_in_the_yard_is_sound(self):
        rng = np.random.default_rng
        for name, make in dict(cross=lambda: close.cross_on_steps(rng(1)), slab=lambda: close.slab(rng(1), 0), old=lambda: close.slab(rng(1), 4),
                               stone=lambda: close.headstone(rng(1), 1), wood=lambda: close.wooden_cross(rng(1), 0), new=lambda: close.fresh(rng(1)),
                               wall=lambda: close.masonry(rng(1), 0), door=lambda: close.masonry(rng(1), 'door'), gate=lambda: close.gatehouse(rng(1))).items():
            self.sound(make(), name)

    def test_glass_lets_light_through_and_lead_does_not(self):
        for mesh in (glazing.saint(1), glazing.leaves(0), glazing.crown(stone.Opening(0., 3.4, 2., 9.2, 2., lights=3), 1, .012, ('red', 'blue', 'green', 'gold'))):
            v, _ = mesh.arrays()
            pane = v[:, 12] == kit.KIND['pane']
            self.assertTrue(pane.any())
            self.assertTrue(((v[pane, 13] > 0.) & (v[pane, 13] <= 1.)).all())


class Yard(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        lower, upper = (-360., -175.), (-170., -20.)
        cls.lower = np.array(lower)
        shut = close.buttresses()
        cls.open = np.asarray(drawn(shut, lower, upper, 0, drawn(town.walk(), lower, upper))).T > 0
        cls.graves = close.graves()

    def test_one_comes_from_petergate_to_the_door(self):
        ways, _ = ndimage.label(ndimage.distance_transform_edt(self.open)*STEP > .24)
        at = lambda p: ways[tuple(((np.array(p)-self.lower)/STEP).astype(int))]
        street = at((-254., -144.))
        self.assertGreater(street, 0)
        for p in ((-243.4, -131.4), (-229., -88.9), (-316., -57.), (-322.6, -39.), (-200., -100.)):
            self.assertEqual(at(p), street, p)

    def test_its_ways_lie_in_it(self):
        for _, line in [close.MAIN]+close.WAYS:
            p = plan.resample(np.array(line[:-1], float), .5)
            self.assertTrue(close.inside(*p.T).all(), line[0])

    def test_graves_keep_clear_of_ways_walls_and_trees(self):
        x, y = self.graves[:, 0], self.graves[:, 1]
        self.assertGreater(len(x), 120)
        self.assertTrue(close.inside(x, y).all())
        side, wall = close.rim(x, y)
        self.assertGreater(min(side.min(), wall.min()), 1.5)
        for half, line in [close.MAIN]+close.WAYS:
            self.assertGreater((close.beside(line, x, y)-half).min(), 1.)
        for q, _, _ in close.TREES:
            self.assertGreater(np.hypot(x-q[0], y-q[1]).min(), 1.5)

    def test_the_yard_does_not_come_through_the_floor(self):
        at = np.array(close.plan.MINSTER)
        inside = at+[[0., -33.2], [0., 0.], [-70., 0.], [-70., 15.], [13., 32.]]
        np.testing.assert_allclose(close.hollow(*inside.T), .14, atol=1e-6)
        outside = at+[[0., -34.1], [-40., -17.5], [20., 0.], [-83., 0.]]
        np.testing.assert_array_equal(close.hollow(*outside.T), 0.)
        # The sill covers the ground from there to the yard.
        self.assertGreater(max(y for _, y in minster.sill()), -33.7)

    def test_mounds_are_low_and_end(self):
        x, y = (q.ravel() for q in np.meshgrid(np.arange(-336., -186., .25), np.arange(-146., -36., .25), indexing='ij'))
        high = close.mounds(x, y)
        self.assertLess(high.max(), .30)
        self.assertGreaterEqual(high.min(), 0.)
        self.assertLess(high[close.beside(close.MAIN[1], x, y) < close.MAIN[0]].max(), .03)

    def test_its_houses_stand_beside_it(self):
        for k, row in close.HOUSES.items():
            _, _, long, _ = close.frame(k)
            ends = 0.
            for s, wide, _ in row:
                self.assertGreaterEqual(s, ends)
                ends = s+wide
            self.assertLess(ends, long)

    def test_one_house_gives_way_to_the_gate_and_no_other_moves(self):
        rows, _, _ = plots.rows()
        gone = [it for it in rows if any(earth.inside(town.passage(name), *(it['at']+it['along']*.5*it['wide']*it['scale'])+2.*np.array([-it['along'][1], it['along'][0]]))
                                         for name in town.GATEWAYS)]
        self.assertEqual(len(gone), 1)
        at, along, wide, _ = town.GATEWAYS[close.GATE]
        np.testing.assert_allclose(gone[0]['at'], at, atol=.02)
        self.assertAlmostEqual(gone[0]['wide']*gone[0]['scale'], wide, places=2)


if __name__ == '__main__':
    unittest.main()
