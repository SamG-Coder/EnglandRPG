"""The tracks that go on beyond the prepared village lie on its ground.
python tools/way/test_trods.py VILLAGE"""
import json
import sys
import tempfile
import unittest
from pathlib import Path

import numpy as np

sys.path.insert(0, str(Path(__file__).parent))
import trods  # noqa: E402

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
            head = json.loads((Path(folder)/'trods.json').read_text())
            self.assertEqual((Path(folder)/'trods.bin').stat().st_size, 64*len(v)+12*len(f))
        self.assertEqual(sum(p['triangles'] for p in head['parts']), len(f))
        boxes = [(np.minimum(a, b)-75., np.maximum(a, b)+75.) for a, b in map(np.array, (trods.NORTH, trods.EAST, trods.POND, (trods.CHURCH[0], trods.CHURCH[-1])))]
        over = v[:, 2]-trods.Old(VILLAGE, boxes).at(v[:, :2])[:, 2]
        self.assertLess(over.max(), .035)
        # Only the outermost corners go down into it.
        self.assertGreater(np.mean(over > .004), .85)
        a, b, c = (v[f[:, k], :2].astype(float) for k in range(3))
        self.assertGreater(((b-a)[:, 0]*(c-a)[:, 1]-(b-a)[:, 1]*(c-a)[:, 0]).min(), -1e-6)


if __name__ == '__main__':
    unittest.main()
