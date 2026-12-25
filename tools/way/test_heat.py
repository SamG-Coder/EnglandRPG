"""Whether the two searches find what they are meant to find.
python tools/way/test_heat.py"""

import sys
import unittest
from pathlib import Path

import numpy as np

sys.path[:0] = [str(Path(__file__).parent), str(Path(__file__).parent.parent/'city')]
import heat  # noqa: E402
import repeats  # noqa: E402


def sheet(high):
    """A square of 4 x 4 m in cells of 25 cm, as high as high says for each x."""
    x, y = np.meshgrid(np.arange(0., 4.01, .25), np.arange(0., 4.01, .25), indexing='ij')
    n = x.shape[1]
    a = (np.arange(x.shape[0]-1)[:, None]*n+np.arange(n-1)).ravel()
    at = np.stack([x, y, high(x)], -1).reshape(-1, 3)
    return at, np.concatenate([np.stack([a, a+n, a+n+1], 1), np.stack([a, a+n+1, a+1], 1)]).astype(np.int32)


class Heat(unittest.TestCase):
    def test_a_flat_field_is_cold(self):
        _, steep, _, _, fold = heat.measure(*sheet(lambda x: .1*x))
        self.assertLess(steep.max(), 6.)
        self.assertLess(fold.max(), 1.)

    def test_a_step_is_found_where_it_is(self):
        middle, steep, _, edge, fold = heat.measure(*sheet(lambda x: np.where(x > 2., 1., 0.)))
        self.assertAlmostEqual(steep.max(), np.degrees(np.arctan(4.)), delta=.1)
        self.assertTrue(((middle[steep > heat.STEEP][:, 0] > 2.) & (middle[steep > heat.STEEP][:, 0] < 2.25)).all())
        self.assertTrue(np.isin(edge[fold > heat.FOLD][:, 0].round(3), (2., 2.25)).all())


class Repeats(unittest.TestCase):
    def test_a_map_of_half_a_metre_lies_eight_times_in_four(self):
        at, f = sheet(lambda x: 0.*x)
        area, again, span = repeats.surfaces(at, at[:, :2]/.5, f)
        self.assertEqual(len(area), 1)
        self.assertAlmostEqual(area[0], 16.)
        self.assertAlmostEqual(again[0], .5)
        self.assertAlmostEqual(span[0], 8.)

    def test_two_boards_are_two_surfaces(self):
        at, f = sheet(lambda x: 0.*x)
        both = np.concatenate([at, at+[5., 0., 0.]])
        area, _, span = repeats.surfaces(both, both[:, :2]/4., np.concatenate([f, f+len(at)]))
        self.assertEqual(len(area), 2)
        self.assertLess(span.max(), repeats.TWICE)


if __name__ == '__main__':
    unittest.main()
