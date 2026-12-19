"""Exercise the switch checker without a GPU or modifying any retained captures."""
from pathlib import Path
import unittest

import numpy as np

from check_switch import assess, components, paths, RESTORE, DARK, SCENE


class ContinuityGuards(unittest.TestCase):
    @unittest.skipUnless(SCENE.is_file(), "run tools/prepare.ps1 for the seated room")
    def test_switches(self):
        sequences, updates = paths()
        self.assertEqual({i for i, a in enumerate(sequences["switch"]) if not a["gain"]}, DARK)
        self.assertEqual({i for i, a in enumerate(sequences["cut"]) if a["cut"]}, RESTORE)
        self.assertEqual(updates[8:], [[0, 1]]*4+[[2, 1]]*2+[[0, 0]]*2+[[2, 1]]*2)
        for i, part in enumerate(["rigid", "light", "wind", None]):
            for j in [8+2*i, 9+2*i]:
                a, b = [seq["time"] for seq in sequences["switch"][j-1:j+1]]
                active = [k for k in a if a[k] != b[k]]
                self.assertEqual(active, [part] if part else [])

    def test_controls(self):
        for tag in [8, 12, 20, 21]:
            live = np.ones((4, 2, 3, 4), dtype="<f4")
            live[1, ..., 3] = 3.
            live[2, ..., 2].view("<u4")[:] = tag
            src = (live, np.full((2, 3, 4), 255, dtype=np.uint8))
            self.assertGreater(assess(src, src, 7)["max_age"], 1)
            self.assertGreater(assess(src, src, 17)["max_age"], 1)
            cut = tuple(np.array(t) for t in src)
            cut[0][1, ..., 3] = np.minimum(cut[0][1, ..., 3], 1.)
            assess(cut, cut, 9)
            with self.assertRaisesRegex(ValueError, "stale history"):
                assess(src, cut, 9)
            invalid = tuple(x.copy() for x in cut)
            invalid[0][1, 0, 0, 0] += 1.
            with self.assertRaisesRegex(ValueError, "cut mismatch"):
                assess(invalid, cut, 9)
            invalid = tuple(x.copy() for x in cut)
            invalid[1][0, 0, 0] ^= 1
            with self.assertRaisesRegex(ValueError, "display mismatch"):
                assess(invalid, cut, 9)
            dark = tuple(x.copy() for x in cut)
            dark[0][0] = 0.
            dark[0][1, ..., :3] = 0.
            dark[1][..., :3] = 0
            self.assertEqual(assess(dark, cut, 8)["lit"], 0)
            for plane in [0,1,2]:
                invalid = tuple(x.copy() for x in dark)
                if plane < 2:
                    invalid[0][plane, 0, 0, 0] = 1.
                else:
                    invalid[1][0, 0, 0] = 1
                with self.assertRaisesRegex(ValueError, "leaks radiance"):
                    assess(invalid, cut, 8)
            invalid = tuple(x.copy() for x in dark)
            invalid[0][3, 0, 0, 3] += .01
            with self.assertRaisesRegex(ValueError, "changed hit"):
                assess(invalid, cut, 8)

    def test_components(self):
        frame = np.full((4, 2, 3, 4), 1., dtype="<f4")
        data = [frame.copy() for _ in range(4)]
        for x, scale in zip(data[1:], [.125, .25, .625]):
            x[1, ..., :3] *= scale
        self.assertEqual(components(data, 1., 42)["peak_code"], 0.)
        for plane in (0, 1, 2, 3):
            probe = data[-1].copy()
            probe[plane, 0, 0, 1] += .25
            with self.subTest(plane=plane), self.assertRaises(ValueError):
                components([*data[:-1], probe], 1., 42)


if __name__ == "__main__":
    unittest.main()
