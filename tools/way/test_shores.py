"""What the game is told of the waters along the way fits the ground there."""
import sys
import unittest
from pathlib import Path

import cv2
import numpy as np

HERE = Path(__file__).parent
sys.path[:0] = [str(HERE), str(HERE.parent), str(HERE.parent/'city')]
import yards  # noqa: E402
import shores  # noqa: E402
import way  # noqa: E402

SWIMS = 1.27    # metres from which he no longer stands
CLIMBS = 1.05   # metres that he gets up out of the water, over one metre of ground


def inside(ring, p):
    ring = np.asarray(ring, 'f4')
    return np.array([cv2.pointPolygonTest(ring, (float(x), float(y)), True) for x, y in p])


class Shores(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.land = yards.Land(None, [], [], [])
        at, _ = way.ROAD.at(way.BRIDGE)
        cls.basins = shores.basins(cls.land, at-90., at+90.)

    def test_every_shore_is_one_ring_round_its_water(self):
        self.assertEqual(len(self.basins), len(self.land.pools)+2)
        for basin in self.basins:
            ring = np.array(basin['outline'])
            self.assertGreater(len(ring), 7)
            self.assertGreater(abs(cv2.contourArea(ring.astype('f4'))), 20.)
            self.assertTrue(np.isfinite(basin['levels']).all())

    def test_the_ground_rises_out_of_the_water_at_the_shore_of_a_pool(self):
        for basin, pool in zip(self.basins, self.land.pools):
            ring, level = np.array(basin['outline']), pool[4]
            out = pool[:2]+(ring-pool[:2])*1.12
            self.assertGreater((self.land.height(*out.T) > level).mean(), .75)
            # Not where the spring runs out, or where the bank has broken off.
            self.assertLess(np.percentile(abs(self.land.height(*ring.T)-level), 80), .12)

    def test_he_can_swim_in_two_pools_and_in_the_river(self):
        deep = [p[4]-self.land.height(np.array([p[0]]), np.array([p[1]]))[0] for p in self.land.pools]
        self.assertGreaterEqual(sum(d > SWIMS+.2 for d in deep), 2)
        at, along = way.ROAD.at(way.BRIDGE-25.)
        _, run = self.land.river.near(*at[None].T)
        middle, _ = self.land.river.at(run)
        depth = self.land.stands_at(0.*run, run)-self.land.form(*middle.T)['z']
        self.assertGreater(depth[0], SWIMS)
        self.assertGreater(inside(self.basins[-1]['outline'], middle)[0], 0.)

    def test_nobody_else_walks_into_what_is_deep(self):
        boxes = shores.drowned(self.land)
        for px, py, reach, _, level in self.land.pools:
            t = np.linspace(0., 2.*np.pi, 24, endpoint=False)
            p = np.stack([px+.35*reach*np.cos(t), py+.35*reach*np.sin(t)], 1)
            p = p[level-self.land.height(*p.T) > shores.DEEP+.1]
            # A point on the line between two boxes is held by both.
            held = (p[:, None] >= boxes[None, :, :2]) & (p[:, None] <= boxes[None, :, 2:])
            self.assertTrue(held.all(2).any(1).all())


if __name__ == '__main__':
    unittest.main()
