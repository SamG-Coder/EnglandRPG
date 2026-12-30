"""The fences that close the open sides of the city, on a small square of ground."""
import sys
import unittest
from pathlib import Path

import numpy as np

sys.path.insert(0, str(Path(__file__).resolve().parent))
import build  # noqa: E402, F401
import bounds  # noqa: E402
import edges  # noqa: E402


class Yard(edges.Place):
    """Twenty metres by twelve, with a wall along the south and a low kerb in the north."""

    def __init__(self, more=()):
        self.lower, self.pitch, self.eye = np.array([-15., -12.]), .25, np.zeros(2)
        self.z = np.zeros((96, 120))
        self.boxes = [np.array([(-15., -12., -10., 12.), (10., -12., 15., 12.), (-15., -12., 15., -6.), (-15., 6., 15., 12.)])]
        self.wet, self.plants, self.scenes, self.more = [np.empty((0, 4))], [], [], more

    def seen(self):
        out, self.tall = np.zeros(self.z.shape, bool), np.zeros(self.z.shape, bool)
        x, z = np.meshgrid(np.arange(-10., 10.05, .1), np.arange(0., 4., .1))
        self.stands(out, np.stack([x.ravel(), np.full(x.size, -6.1), z.ravel()], 1))
        self.stands(out, np.stack([x.ravel(), np.full(x.size, 6.1), .05*z.ravel()], 1))
        for at, d, long in self.more:
            s = np.arange(-.5*long, .5*long+.05, .1)
            self.stands(out, np.concatenate([np.column_stack([at+d*s[:, None], np.full(len(s), h)]) for h in (.5, 1., 1.5)]))
        return out, out & self.tall


class Bounds(unittest.TestCase):
    def test_the_sides_without_a_wall_are_found_and_fenced(self):
        place = Yard()
        on, bare, all_ = edges.stretches(place)
        self.assertAlmostEqual(on.sum()*place.pitch**2, 20.*12., delta=22.)
        # The kerb is no reason to stop, so three sides are open: 20 m and twice 12 m, but
        # for the last metres before the wall.
        self.assertAlmostEqual(sum(long for _, long in all_), 37., delta=5.)
        pieces = bounds.pieces(place, bare, on)
        self.assertLess(len(pieces), 34)
        for at, _, _ in pieces:
            self.assertFalse(abs(at[0]) < 9.9 and abs(at[1]) < 5.9, 'none stands in the yard')
        # With them nothing is open any more.
        _, _, left = edges.stretches(Yard(pieces))
        self.assertLess(sum(long for _, long in left), 1.)

    def test_pieces_meet_where_the_border_turns(self):
        along, up = np.array([1., 0.]), np.array([0., 1.])
        rows = [(np.array([0., 0.]), along, 2.), (np.array([1.4, 1.2]), up, 2.), (np.array([9., 9.]), up, 1.)]
        out = bounds.joined(rows)
        ends = [q for at, d, long in out[:2] for q in (at-.5*(long-.05)*d, at+.5*(long-.05)*d)]
        self.assertLess(min(np.hypot(*(a-b)) for a in ends[:2] for b in ends[2:]), 1e-6)
        self.assertEqual(out[2][2], 1.05)


if __name__ == '__main__':
    unittest.main()
