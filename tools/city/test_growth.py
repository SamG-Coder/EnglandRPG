"""Checks of the grass and the weeds, of the verge that York, the road and the
village share, and of the scan that finds bare ground."""

import json
import sys
import tempfile
import unittest
from pathlib import Path
from types import SimpleNamespace

import numpy as np

sys.path[:0] = [str(Path(__file__).parent), str(Path(__file__).parent.parent/'way')]
import backs  # noqa: E402
import bare  # noqa: E402
import earth  # noqa: E402
import growth  # noqa: E402
import kit  # noqa: E402
import town  # noqa: E402
import verge  # noqa: E402
import way  # noqa: E402
import weeds  # noqa: E402


class Weeds(unittest.TestCase):
    """The models themselves."""

    @classmethod
    def setUpClass(cls):
        cls.made = {}
        for group, table in (('Weeds', weeds.KINDS), ('Sward', weeds.MATS)):
            for kind, (_, count, *_) in table.items():
                for n in range(count):
                    name = f'{group} | {kind} {n+1:02}'
                    cls.made[name] = kit.once(*weeds.make(name).arrays())

    def test_corners_are_sound(self):
        for name, (v, f) in self.made.items():
            with self.subTest(name=name):
                self.assertTrue(np.isfinite(v).all())
                self.assertLess(f.max(), len(v))
                self.assertLess(abs(np.linalg.norm(v[:, 3:6], axis=1)-1.).max(), 1e-3)
                self.assertGreater(v[:, 6:9].min(), 0.)

    def test_they_stand_on_the_ground(self):
        for name, (v, _) in self.made.items():
            with self.subTest(name=name):
                self.assertLess(v[:, 2].min(), .03)
                self.assertGreater(v[:, 2].min(), -.12)

    def test_heights_are_those_of_the_plants(self):
        tall = {'Nettle': (.5, 1.5), 'Dock': (.4, 1.3), 'Thistle': (.5, 1.5), 'Mugwort': (.6, 1.7), 'Henbane': (.3, .95),
                'Waybread': (.05, .45), 'Ragwort': (.4, 1.), 'Clover': (.02, .3), 'Fat hen': (.3, 1.2)}
        for kind, (low, high) in tall.items():
            top = self.made[f'Weeds | {kind} 01'][0][:, 2].max()
            with self.subTest(kind=kind):
                self.assertTrue(low < top < high, top)

    def test_all_together_fit_into_the_city(self):
        # The close sward and ragwort grow only in the village.
        self.assertLess(sum(len(v) for name, (v, _) in self.made.items() if ' | Close' not in name and 'Ragwort' not in name), 110_000)
        self.assertLess(sum(len(v) for v, _ in self.made.values()), 170_000)

    def test_the_same_name_gives_the_same_plant(self):
        name = 'Weeds | Nettle 02'
        self.assertTrue(np.array_equal(kit.once(*weeds.make(name).arrays())[0], self.made[name][0]))


class Verge(unittest.TestCase):
    """The amount of grass beside trodden ground."""

    def test_as_much_as_was_counted_in_the_village(self):
        # tufts on a square metre round the cartway of Wharram Percy
        for far, much in ((.75, 2.7), (1.5, 2.8), (2.5, 2.4), (4., 1.75), (6.5, 1.0)):
            self.assertAlmostEqual(float(verge.much(far)), much, delta=.15)
        self.assertEqual(float(verge.much(30.)), 0.)

    def test_kinds_change_with_the_distance(self):
        rng = np.random.default_rng(3)
        share = lambda far, word: np.mean([word in n for n in verge.pick(np.full(4000, far), rng.random(4000), rng.random(4000))])
        self.assertGreater(share(.4, 'Cropped blades'), .4)
        self.assertLess(share(6., 'Cropped blades'), .02)
        self.assertGreater(share(6., 'Close bite'), .2)

    def test_every_name_has_its_number(self):
        rng = np.random.default_rng(4)
        names = set(verge.pick(rng.uniform(0., 9., 60000), rng.random(60000), rng.random(60000)))
        known = {f'{name} {n+1:02}' for name, count, *_ in verge.SORTS for n in range(count)}
        self.assertLessEqual(names, known)
        self.assertGreater(len(names), .95*len(known))

    def test_distance_from_a_way(self):
        line = lambda x, y: abs(x) < 1.
        it = verge.Trodden((-12., -12.), (12., 12.), lambda x, y: np.ones(len(x), bool), line)
        x = np.array([0., 1.6, 3.1, 7.1])
        far = it.at(x, 0.*x)
        self.assertEqual(far[0], 0.)
        self.assertTrue(np.allclose(far[1:], x[1:]-1., atol=.3), far)

    def test_one_worn_spot_is_no_way(self):
        it = verge.Trodden((-5., -5.), (5., 5.), lambda x, y: np.ones(len(x), bool), lambda x, y: (abs(x) < .2) & (abs(y) < .2))
        self.assertFalse(it.full.any())


class Colours(unittest.TestCase):
    """Ground and plants ask the same functions."""

    def setUp(self):
        rng = np.random.default_rng(5)
        self.x, self.y = rng.uniform(town.LOWER[0], town.UPPER[0], 40000), rng.uniform(town.LOWER[1], town.UPPER[1], 40000)

    def test_patches_are_only_a_part_of_the_turf(self):
        straw = growth.faded(self.x, self.y)
        self.assertTrue(.10 < (straw > .5).mean() < .42, (straw > .5).mean())
        for share in growth.rank(self.x, self.y):
            self.assertTrue(.005 < (share > .5).mean() < .14, (share > .5).mean())

    def test_without_turf_the_colour_stays(self):
        tone = np.full((len(self.x), 3), .1)
        self.assertTrue(np.array_equal(growth.tinted(tone, self.x, self.y, 0.*self.x), tone))

    def test_colours_stay_those_of_plants(self):
        tone = growth.tinted(np.tile([.10, .12, .04], (len(self.x), 1)), self.x, self.y, 0.*self.x+1.)
        self.assertTrue((tone > .02).all() and (tone < .22).all())


class Meadow:
    """A square of grass with a trodden way through its middle."""

    BEFORE = earth.Earth.BEFORE

    class plan:
        solid = None

        @staticmethod
        def at(x, y):
            return np.full(len(x), backs.GRASS)

        @staticmethod
        def stones(x, y):
            return np.zeros(len(x), bool)

        @staticmethod
        def parcels(p):
            return np.zeros(len(p), int)

    away = staticmethod(lambda x, y: np.maximum(abs(np.asarray(x)+200.)-1.5, 0.))
    road = lap = staticmethod(lambda x, y: np.full(np.shape(x), 1e3))
    over = staticmethod(lambda x, y: np.full(np.shape(x), 40.))
    wall_side = staticmethod(lambda x, y: (0.*np.asarray(x), np.full(np.shape(x), -200.)))
    meadow = staticmethod(lambda x, y: np.zeros(np.shape(x)))
    height = drawn = staticmethod(lambda x, y: np.zeros(np.shape(x)))
    slope = staticmethod(lambda x, y, r: (np.zeros(np.shape(x)), np.zeros(np.shape(x))))

    def colour(self, x, y):
        on = self.away(x, y) <= 0.
        return np.where(on[:, None], .2, .1)*np.ones((1, 3)), np.where(on, .05, .95)


class Planting(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.old = town.LOWER, town.UPPER
        town.LOWER, town.UPPER = (-240., -540.), (-160., -460.)
        n = np.ceil((np.array(town.UPPER)-town.LOWER)/growth.STEP).astype(int)
        shut = np.zeros(n, bool)
        shut[20:36, 20:36] = True                        # a house of eight metres
        cls.shut = shut
        try:
            things = growth.Map(shut, town.LOWER)
            cls.found = growth.Growth(Meadow(), things, np.zeros((0, 2)), np.zeros((0, 2)), np.zeros((0, 2))).grow()
        finally:
            town.LOWER, town.UPPER = cls.old
        cls.rows = np.concatenate(list(cls.found.values()))

    def test_nothing_stands_in_the_house(self):
        x, y = self.rows[:, 0]+240., self.rows[:, 1]+540.
        self.assertFalse(((x > 10.) & (x < 18.) & (y > 10.) & (y < 18.)).any())

    def test_beside_the_way_as_much_as_in_the_village(self):
        rows = np.concatenate([r for n, r in self.found.items() if growth.grassy(n) and not n.startswith('Weeds')])
        far = abs(rows[:, 0]+200.)-1.5
        for a, b in ((.5, 1.), (1., 2.), (2., 3.), (3., 5.)):
            here = ((far >= a) & (far < b)).sum()/(2.*(b-a)*80.)
            self.assertGreater(here, .8*float(verge.much(.5*(a+b))), (a, b))

    def test_every_row_is_one_the_game_takes(self):
        self.assertEqual(self.rows.shape[1], 7)
        self.assertTrue(np.isfinite(self.rows).all())
        self.assertTrue(((self.rows[:, 4] >= .1) & (self.rows[:, 4] <= 4.)).all())
        self.assertLessEqual(abs(self.rows[:, 5:]).max(), 2.)

    def test_weeds_line_a_fence_in_a_lane(self):
        # a fence of forty metres in the middle of the way, and a corner of the box that it is copied from
        box = np.array([[0., -.04, 0.], [40., .04, 1.8]])
        rows = np.array([[-200., -520., 0., np.pi/2, 1., 0., 0.]])
        it = growth.Growth(Meadow(), growth.Map(self.shut, (-240., -540.)), np.zeros((0, 2)), np.zeros((0, 2)), np.zeros((0, 2)), fences=growth.faces(box, rows))
        it.fence_feet()
        out = np.concatenate([r for rows in it.found.values() for r in rows])
        off = abs(out[:, 0]+200.)
        self.assertTrue(((off > .04) & (off < 1.6)).all())
        self.assertGreater((off < .3).mean(), .6)
        self.assertTrue(((out[:, 1] > -520.) & (out[:, 1] < -480.)).all())
        self.assertGreater(len(out), 40)

    def test_no_plain_ground_is_left(self):
        full = np.zeros((160, 160), bool)
        c = np.floor((self.rows[:, :2]-[-240., -540.])/.5).astype(int)
        c = c[((c >= 0) & (c < 160)).all(1)]
        full[c[:, 0], c[:, 1]] = True
        far = bare.ndimage.distance_transform_edt(~(full | self.shut))*.5
        self.assertLess(np.quantile(far[8:-8, 8:-8], .99), 2.6)


class Roads(unittest.TestCase):
    """Where the city's own map of the ground does not say what lies there."""

    class Road(Meadow):
        road = staticmethod(lambda x, y: abs(np.asarray(y)+880.))

        def colour(self, x, y):
            return np.full((len(x), 3), .1), np.full(len(x), .95)

    class Lane:
        shift = np.array([-700., 0., 0.])

        def holds(self, x, y):
            return abs(y-100.) < 23.

        class land:
            @staticmethod
            def cover(x, y):
                return None, np.where(abs(y-100.) < 4., .05, .95), None, None

    def growth(self, lane=None):
        nothing = np.zeros((0, 2))
        return growth.Growth(self.Road(), growth.Map(np.zeros((20, 20), bool), (0., 0.)), nothing, nothing, nothing, lane=lane)

    def test_the_verge_goes_on_beyond_the_map(self):
        it = self.growth()
        it.beyond()
        rows = np.concatenate(sum(it.found.values(), []))
        self.assertGreater(rows[:, 0].min(), town.UPPER[0]-2.)
        far = abs(rows[:, 1]+880.)
        self.assertGreater(far.min(), 1.6)
        near = (rows[:, 0] < 566.) & (far > 3.) & (far < 7.)
        self.assertGreater(near.sum()/(2.*4.*30.), 1.4)

    def test_nothing_tall_stands_on_the_cart_road_of_the_lane(self):
        # The road to the village runs through here; the lane says where it is worn.
        s = np.linspace(way.ROAD.metres[-1]-60., way.ROAD.metres[-1]-2., 400)
        x, y = way.ROAD.at(s)[0].T-np.array(way.YORK[:2])[:, None]
        q = dict(x=x, y=y)

        class Here(self.Lane):
            def holds(self, x, y):
                return np.ones(len(x), bool)

            class land:
                @staticmethod
                def cover(x, y):
                    return None, np.full(len(x), .05), None, None
        open_, worn = self.growth(), self.growth(Here())
        for it in (open_, worn):
            it.put('Weeds', 'Dock', q)
        self.assertEqual(sum(len(r) for rows in open_.found.values() for r in rows), 400)
        self.assertFalse(worn.found)

    def test_the_sheet_along_a_road_ends_on_the_coarse_one(self):
        # Its cells have four metres, so none of its rim lies nearer than eight.
        land = SimpleNamespace(OUTER=earth.Earth.OUTER, road=lambda x, y: x, deep=lambda x, y: 0.*x+40.)
        down = earth.Earth.sunk(land, np.array([0., 4.9, 8., 11., 1e3]), np.zeros(5))
        np.testing.assert_allclose(down, [.06, .06, .14, .14, .14])

    def test_the_lane_says_what_lies_there(self):
        it = self.growth(self.Lane())
        cover = it.cover(dict(x=np.array([0., 0., 0.]), y=np.array([100., 110., 200.])))
        np.testing.assert_allclose(cover, [.05, .95, .95])


class Scan(unittest.TestCase):
    def test_it_finds_the_empty_half(self):
        with tempfile.TemporaryDirectory() as folder:
            path = Path(folder)/'small.json'
            # a field of forty metres with a corner every four, and one tuft
            v = np.zeros((124, 16), '<f4')
            v[:121, :2] = np.stack(np.meshgrid(np.arange(11)*4., np.arange(11)*4., indexing='ij'), -1).reshape(-1, 2)
            v[:121, 8:11] = [.1, .14, .05]
            v[121:, :2] = [[0., 0.], [.2, 0.], [0., .2]]
            q = (np.arange(10)[:, None]*11+np.arange(10)).ravel()
            f = np.concatenate([np.stack([q, q+11, q+12], 1), np.stack([q, q+12, q+1], 1), [[121, 122, 123]]]).astype('<u4')
            path.with_suffix('.bin').write_bytes(v.tobytes()+f.tobytes())
            x, y = np.meshgrid(np.arange(.5, 20., 1.), np.arange(.5, 40., 1.))
            rows = [[a, b, 0., 0., 1., 0., 0.] for a, b in zip(x.ravel().tolist(), y.ravel().tolist())]
            path.write_text(json.dumps(dict(
                vertices=124, triangles=201, parts=[dict(name='Ground | field', role='surface', triangles=200), dict(name='Tuft', role='surface', triangles=1)],
                site=dict(lower=[0., 0.], shape=[81, 81], pitch=.5, patches=dict(Tuft=rows)))), encoding="utf8")
            scan = bare.Scan(path)
            far = scan.bare()
            del scan.corners, scan.parts
        self.assertEqual(tuple(scan.size), (80, 80))
        self.assertLess(far[:38].max(), 1.1)
        self.assertGreater(far[70:].min(), 14.)


if __name__ == '__main__':
    unittest.main()
