"""The tracks that go on beyond the prepared village lie on its ground.
python tools/way/test_trods.py VILLAGE"""
import json
import os
import sys
import tempfile
import unittest
from pathlib import Path

import numpy as np
from scipy.spatial import cKDTree

sys.path.insert(0, str(Path(__file__).parent))
import trods  # noqa: E402

WAY = Path(os.environ.get('ENGLANDRPG_WAY', 'out/way'))
VILLAGE = Path(sys.argv.pop()) if sys.argv[-1].endswith('village') else Path('out/holding/village')


class Lines(unittest.TestCase):
    def test_wheel_marks_grow_over(self):
        s = np.linspace(0., 180., 400)
        p = np.column_stack([s, 0.*s, 0.*s])
        wear = trods.wheels(([0., 12., 90., 180.], [1., .85, .5, 0.]), 901)
        mark = wear(s, 0.*s+.71, p)
        self.assertGreater(mark[:40].mean(), .5)
        self.assertGreater(mark[:40].mean(), mark[-40:].mean()+.4)
        self.assertLess(wear(s, 0.*s+1.7, p).max(), .05)


@unittest.skipUnless(VILLAGE.with_suffix('.bin').is_file(), 'requires the prepared village')
class Trods(unittest.TestCase):
    def test_every_piece_lies_a_finger_above_the_old_ground(self):
        with tempfile.TemporaryDirectory() as folder:
            v, f = trods.main(folder, VILLAGE)
            head = json.loads((Path(folder)/'trods.json').read_text(encoding="utf8"))
            self.assertEqual((Path(folder)/'trods.bin').stat().st_size, 64*len(v)+12*len(f))
        self.assertEqual(sum(p['triangles'] for p in head['parts']), len(f))
        boxes = [(np.minimum(a, b)-75., np.maximum(a, b)+75.) for a, b in map(np.array, (trods.NORTH, trods.EAST, trods.POND, (trods.CHURCH[0], trods.CHURCH[-1])))]
        over = v[:, 2]-trods.Old(VILLAGE, boxes).at(v[:, :2])[:, 2]
        self.assertLess(over.max(), .035)
        # Only the outermost corners go down into it.
        self.assertGreater(np.mean(over > .004), .85)
        a, b, c = (v[f[:, k], :2].astype(float) for k in range(3))
        self.assertGreater(((b-a)[:, 0]*(c-a)[:, 1]-(b-a)[:, 1]*(c-a)[:, 0]).min(), -1e-6)

    def test_the_lane_and_the_strip_of_the_way_run_into_each_other(self):
        lane = WAY/'lane-a.json'
        if not lane.is_file():
            self.skipTest('requires the prepared way')
        start, ahead = trods.way.ROAD.points[0]-trods.way.VILLAGE[:2], trods.way.ROAD.way[0]
        box = [(start-65., start+65.)]
        old, new = trods.Old(VILLAGE, box), trods.Old(lane, box)
        v, f = trods.joined(old, new, start, ahead)[:2]
        self.assertTrue(np.isfinite(v).all())
        a, b, c = (v[f[:, k], :2].astype(float) for k in range(3))
        self.assertGreater(((b-a)[:, 0]*(c-a)[:, 1]-(b-a)[:, 1]*(c-a)[:, 0]).min(), -1e-6)
        # It covers the whole width of the lane from one ground into the other.
        side = np.array([-ahead[1], ahead[0]])
        s, w = (q.ravel() for q in np.meshgrid(np.arange(-15., 3., .5), np.arange(-3., 3.1, .5)))
        p = start+s[:, None]*ahead+w[:, None]*side
        self.assertLess(cKDTree(v[:, :2]).query(p)[0].max(), .2)
        # It goes from the height of the one to that of the other.
        both = np.stack([q.at(v[:, :2], some=True)[:, 2] for q in (old, new)])
        self.assertTrue(np.isfinite(both).any(0).all())
        self.assertLess((v[:, 2]-np.nanmax(both, 0)).max(), .05)
        self.assertGreater((v[:, 2]-np.nanmin(both, 0)).min(), -.10)

    def test_herbs_of_the_meadow_stand_in_grass(self):
        site = json.loads(VILLAGE.with_suffix('.json').read_text(encoding='utf8'))['site']
        grass = trods.colonies(VILLAGE, site)
        self.assertLessEqual(set(grass), set(site['patches']))
        rows = np.concatenate([np.array(q) for q in grass.values()])
        herbs = trods.herbs(site['patches'])[0]
        self.assertLess(cKDTree(herbs).query(rows[:, :2])[0].max(), 3.6)
        walls = np.array(site['barriers'], float)
        for x, y in rows[::7, :2]:
            self.assertFalse(((walls[:, :2] < [x, y]) & (walls[:, 2:] > [x, y])).all(1).any())
        # More of it stands in the middle than at the rim.
        far = cKDTree(herbs).query(rows[:, :2])[0]
        self.assertGreater((far < 1.2).sum(), 1.5*(far > 2.4).sum())


if __name__ == '__main__':
    unittest.main()
