"""The pitches of the streets, and what a foot can meet there."""
import sys
import unittest
from pathlib import Path
from types import SimpleNamespace

import numpy as np
from scipy.spatial import cKDTree

sys.path.insert(0, str(Path(__file__).parent.parent))
import build  # noqa: E402
import check_scene  # noqa: E402
import earth  # noqa: E402
import ground  # noqa: E402
import kit  # noqa: E402
import mire  # noqa: E402
import plan  # noqa: E402
import setts  # noqa: E402
import street  # noqa: E402
import town  # noqa: E402


def bare(g):
    """Only the parts of a City needed to lay the paving."""
    c = build.City.__new__(build.City)
    c.seed, c.ground = 1368, g
    c.stock, c.patches, c.looks, c.lent = {}, {}, {}, {}
    c.village = SimpleNamespace(part=lambda name: (np.zeros((1, 16)), None))
    c.trades, c.doors, c.entries, c.counters, c.decks, c.footprints = [], [], [], [], [], []
    return c


class Stones(unittest.TestCase):
    def test_stone_faces_and_maps(self):
        rng = np.random.default_rng(1368)
        for make, size, least in ((setts.stone, (.17, .10, .12), 150),
                                  (setts.kerb, (.38, .14, .16), 600),
                                  (setts.slab, (.92, .468, .14), 2500)):
            mesh = make(rng, size) if make == setts.stone else make(rng, *size)
            v, f = mesh.arrays()
            self.assertGreaterEqual(len(np.unique(v[:, :3], axis=0)), least)
            np.testing.assert_allclose(np.ptp(v[:, :3], axis=0), size, atol=1e-6)
            self.assertTrue((v[:, 6] >= v[:, 8]).all())
            self.assertFalse(check_scene.wrong(build.dressed(v, {}, {}, {}, {})).any())
            # The chart on a steep side must have area too.
            p, q, r = v[f, :3].transpose(1, 0, 2)
            a, b, c = v[f, 10:12].transpose(1, 0, 2)
            u, w = b-a, c-a
            area = np.linalg.norm(np.cross(q-p, r-p), axis=1)
            self.assertTrue((abs(u[:, 0]*w[:, 1]-u[:, 1]*w[:, 0]) > .6*area).all())

    def test_litter_finds_a_crown_and_bare_ground(self):
        tops = setts.Tops()
        tops.points.append(np.array([[0., 0., .041], [.12, 0., .019]]))
        z = tops.rest(np.array([0., .12, 1.]), np.zeros(3), np.zeros(3), np.full(3, .014), .02)
        self.assertGreater(z[0], .03)
        self.assertLess(z[1], .02)
        self.assertEqual(z[2], 0.)


class Paving(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.g = earth.Earth(np.random.default_rng(1368))
        c = cls.city = bare(cls.g)
        # Several doors and boards on both sides of Girdlergate.
        for start, end in ((plan.GIRDLER_N[-1], plan.GIRDLER_N[0]), (plan.GIRDLER_S[0], plan.GIRDLER_S[-1])):
            d = kit.unit(np.subtract(end, start))
            out = np.array([d[1], -d[0]])
            for i, p in enumerate(plan.resample([start, end], 6.)[1:-1]):
                c.footprints.append((*(p-4*out), *d, 3., 4.))
                c.doors.append((p-2*d, out))
                c.counters.append((p+.55*out, out))
                c.trades.append((p, ('turner', 'butcher', 'lorimer')[i % 3]))
        c.entries.append(np.array(plan.OGLE_N[1]))
        c.pave(cls.g.fine, lambda x, y: cls.g.first.away(x, y) < .1)

    def test_stones_and_copies(self):
        self.city.level()
        for name, mesh in self.city.stock.items():
            v, f = mesh.arrays()
            self.assertLess(f.max(), len(v), name)
            self.assertFalse(check_scene.wrong(build.dressed(v, {}, {}, {}, {})).any(), name)
            stone = np.isin(v[:, 12], kit.STONES)
            self.assertTrue((v[stone, 6] >= v[stone, 8]).all(), name)
            if 'cobbles' in name.lower():
                self.assertEqual(self.city.looks[name], [0]*len(self.city.patches[name]))
        self.assertTrue(self.city.decks)
        loose = [m for name, m in self.city.stock.items() if name.startswith('Loose cobbles ')]
        self.assertTrue(loose)
        # What lies in the earth has been taken away.
        self.assertGreaterEqual(min(m.count for m in loose), 110)
        self.assertTrue(any(' join ' in name for name in self.city.patches))

    def test_no_waste_shuts_a_door_or_a_way(self):
        c = self.city
        doors = street.doorways(c)
        self.assertFalse(hasattr(c, 'taken'))  # no new barriers
        for kind in ('Kitchen', 'Pig', 'Cow', 'Hoof', 'Dung', 'Swept heap', 'Chips', 'Offal', 'Parings', 'Drift'):
            rows = np.array([r for name, group in c.patches.items() if name.startswith(kind+' ') for r in group])
            self.assertTrue(len(rows), kind)
            self.assertGreater(doors.query(rows[:, :2])[0].min(), .86, kind)
            if kind in ('Swept heap', 'Drift'):
                self.assertLess(self.g.look('rim', *rows[:, :2].T).max(), .47, kind)
            for name, group in c.patches.items():
                if name.startswith(kind+' '):
                    high = c.stock[name].arrays()[0][:, 2].max()
                    self.assertLess(max(row[4]*high for row in group), .12, name)

    def test_fall_to_the_runnel_all_along_every_main_street(self):
        g = self.g
        lines = list(zip(('Goodramgate', 'Goodramgate', 'Goodramgate', 'Girdlergate'), ground.runnels(False)))
        for name, kind, width, line in town.STREETS:
            if kind == 'main':
                sides = town.sides(line, width-3.6) if width >= 8. else [np.array(line, float)]
                lines.extend((name, side) for side in sides)
        # Drain towards each hollow on a street that crosses a ridge.
        # Test the actual copies, their joins and the surface underfoot.
        for name, line in lines:
            with self.subTest(street=name, start=line[0]):
                c = bare(g)
                self.assertTrue(any(np.array_equal(line, q) for q in g.wide.runnels))
                mire.runnels(c, [line], lambda p: g.at('street', *p.T))
                (v, f), = [m.arrays() for name, m in c.stock.items() if name.startswith('Runnels ')]
                p = plan.resample(line, .25)[2:-2]
                self.assertLess(cKDTree(v[:, :2]).query(p)[0].max(), .16)
                across = plan.across(p)
                z = g.height(*p.T)
                self.assertLess(abs(np.diff(z)).max(), .12)
                for bank in (p-.42*across, p+.42*across):
                    away = g.look('gap', *bank.T) >= 38  # skip the mouth of a joining gutter
                    self.assertGreater((g.height(*bank.T)-z)[away].min(), .02)
                # It is one piece that looks up everywhere, and a channel all along.
                a, b, d = (v[f[:, k], :3] for k in range(3))
                self.assertGreater(np.cross(b-a, d-a)[:, 2].min(), 0.)
                floor = cKDTree(v[:, :2])
                bed = v[floor.query(p)[1], 2]
                self.assertLess((bed-g.fields(*p.T)).max(), -.14)
                # Its water never comes over the lip, and stands in every hollow.
                water = np.concatenate([q for k, (q, _) in c.lent.items()])
                self.assertLess((water[:, 2]-g.fields(*water[:, :2].T)).max(), -.12)
                fine = plan.resample(line, 1.)
                level = g.fields(*fine.T)
                low = np.flatnonzero((level[3:-3] < level[2:-4]-.002) & (level[3:-3] < level[4:-2]-.002))+3
                near = cKDTree(water[:, :2])
                for q in fine[low]:
                    ids = near.query_ball_point(q, 1.3)
                    under = v[floor.query(water[ids, :2])[1], 2]
                    self.assertGreater((water[ids, 2]-under).max(), .008)

    def test_runnels_go_under_the_earth_at_their_ends(self):
        g, open_ = self.g, 0
        for line in ground.runnels(False):
            c = bare(g)
            mire.runnels(c, [line], lambda p: g.at('street', *p.T))
            (v, _), = [m.arrays() for name, m in c.stock.items() if name.startswith('Runnels ')]
            for end, d in ((line[0], line[0]-line[1]), (line[-1], line[-1]-line[-2])):
                past = (v[:, :2]-end)@kit.unit(d)
                last = v[(past > .62) & (past < .9) & (np.hypot(*(v[:, :2]-end).T) < 1.3)]
                # There the earth has made no more room for it.
                last = last[g.look('gap', *last[:, :2].T) > 66]
                if len(last):
                    open_ += 1
                    self.assertLess((last[:, 2]-g.height(*last[:, :2].T)).max(), .002)
        self.assertGreater(open_, 5)

    def test_mud_lies_on_the_street_and_keeps_its_water(self):
        for kind in ('wheel', 'broad', 'small'):
            wet = 0
            for k in range(6):
                mesh, pool = mire.mire(np.random.default_rng(k), kind, np.array([.09, .065, .04]))
                v, f = mesh.arrays()
                own = v[v[:, 12] == kit.KIND['ground']]
                self.assertLess(own[:, 2].max(), .10)
                # No corner stands far from the next, and its rim is under the paving.
                edge = np.linalg.norm(v[f[:, 0], :2]-v[f[:, 1], :2], axis=1)
                self.assertLess(np.quantile(edge, .99), .04)
                count = np.unique(np.sort(np.concatenate([f[:, [0, 1]], f[:, [1, 2]], f[:, [2, 0]]]), 1), axis=0, return_counts=True)
                rim = np.unique(count[0][count[1] == 1])
                rim = rim[v[rim, 12] == kit.KIND['ground']]
                self.assertLess(v[rim, 2].max(), -.015)
                if pool:
                    wet += 1
                    at, z, faces, tint, *_, deep = pool
                    self.assertGreater(deep.max(), .006)
                    # The mud comes through the water before its sheet ends.
                    count = np.unique(np.sort(np.concatenate([faces[:, [0, 1]], faces[:, [1, 2]], faces[:, [2, 0]]]), 1), axis=0, return_counts=True)
                    rim = np.unique(count[0][count[1] == 1])
                    self.assertEqual(deep[rim].max(), 0.)
            self.assertGreater(wet, 2, kind)


if __name__ == '__main__':
    unittest.main()
