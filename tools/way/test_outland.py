"""The land outside the hedge, without the village or its maps."""
import sys
import unittest
from pathlib import Path

import numpy as np

sys.path[:0] = [str(Path(__file__).parent), str(Path(__file__).parent.parent/'city'), str(Path(__file__).parent.parent)]
import hem  # noqa: E402
import outland  # noqa: E402
import together  # noqa: E402
import wharram  # noqa: E402

LINES = {name: hem.drawn(line, closed=False, step=.5)[0] for name, *_, line in outland.WAYS}
HEDGES = [hem.drawn(line, closed=False, step=.5)[0] for line in outland.BOUND]
WITHIN = np.array([*outland.BOUND[0], outland.POND, *outland.BOUND[1], outland.ROAD])


class Outer(unittest.TestCase):
    def test_each_way_that_meets_the_outer_hedge_has_a_gate_there(self):
        for name, way in LINES.items():
            far = np.min([hem.beside(line, *way.T) for line in HEDGES], 0)
            for p in way[far < .4]:
                near = min(np.hypot(*(p-np.array(g))) for g in outland.SHUT)
                self.assertLess(near, 3.2, f'{name} at {p.round(1)}')

    def test_each_gate_stands_in_the_hedge_and_on_a_way(self):
        for g in outland.SHUT:
            self.assertLess(min(hem.beside(line, *np.array(g)) for line in HEDGES), 1.8, g)
            self.assertLess(min(hem.beside(way, *np.array(g)) for way in LINES.values()), 1.8, g)
        for g in wharram.GATES:
            self.assertLess(min(hem.beside(way, *np.array(g)) for way in LINES.values()), 1.6, g)

    def test_the_outer_hedge_goes_all_round_the_village(self):
        ring = hem.drawn(wharram.RING, closed=False, step=2.)[0]
        north = ring[ring[:, 1] > -270.]
        self.assertTrue(hem.inside(WITHIN, *north.T).all())
        for line in outland.BOUND:
            low, high = np.min(line, 0), np.max(line, 0)
            self.assertTrue((low > outland.FIELD[0]).all() and (high < outland.FIELD[1]).all())
        # His ground has points where the village has them.
        self.assertTrue(((np.array(outland.FIELD)-outland.LOWER) % outland.STEP == 0.).all())

    def test_furlongs_lie_outside_the_hedge_and_beside_each_other(self):
        ring = np.array(wharram.RING)
        q = np.random.default_rng(1).uniform(outland.LOWER, outland.UPPER, (4000, 2))
        held = np.array([outland.inwards(line, *q.T) > 0. for _, line, *_ in outland.FURLONGS])
        self.assertLessEqual(held.sum(0).max(), 1)
        inside = hem.inside(ring, *q.T) & (hem.beside(hem.drawn(ring, closed=False, step=1.)[0], *q.T) > 24.)
        self.assertFalse((held.any(0) & inside).any())

    def test_large_cells_are_as_high_as_their_two_faces(self):
        rng = np.random.default_rng(2)
        i, j = np.array([4, 8, 12, 13]), np.array([0, 4, 6])
        z = rng.uniform(0., 1., (4, 3))
        fine = outland.Outland.between(z, i, j)
        self.assertEqual(fine.shape, (10, 7))
        np.testing.assert_allclose(fine[np.ix_(i-4, j)], z)
        # half way along the common edge of the faces, and along a side
        self.assertAlmostEqual(fine[2, 2], .5*(z[0, 0]+z[1, 1]))
        self.assertAlmostEqual(fine[6, 0], .5*(z[1, 0]+z[2, 0]))

    def test_heights_that_are_not_known_come_from_beside_them(self):
        z = np.arange(20.).reshape(4, 5)
        z[2, 2] = np.nan
        out = outland.Outland.known(z)
        self.assertTrue(np.isfinite(out).all())
        self.assertIn(out[2, 2], (7., 11., 13., 17.))

    def test_the_new_ground_leaves_out_the_village(self):
        it = object.__new__(outland.Outland)
        x, y = np.meshgrid(*(np.arange(k)*outland.STEP for k in (400, 360)), indexing='ij')
        it.out = np.hypot(x-100., y-90.)-40.
        line, = it.outline(5.)
        held = together.Outlines([line])
        q = np.array([[100., 90.], [100., 128.], [100., 144.], [45., 90.], [160., 60.], [5., 5.]])+outland.LOWER
        self.assertEqual(held.hold(q).tolist(), [False, False, True, True, True, False])

    def test_ploughed_earth_lies_low_at_its_edges(self):
        v, f = outland.ploughed(np.random.default_rng(3)).arrays()
        self.assertTrue(np.isfinite(v).all() and f.max() < len(v))
        edge = (abs(v[:, 0]) > 1.52) & (v[:, 12] == v[0, 12])
        self.assertLess(v[edge, 2].max(), -.05)
        self.assertLess(v[:, 2].max(), .35)
        self.assertLess(len(f), 9000)


if __name__ == '__main__':
    unittest.main()
