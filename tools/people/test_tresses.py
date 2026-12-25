"""Checks of the long hair of a light woman."""

import unittest

import numpy as np
import tresses


def strands(count, long, pieces=80):
    """Hairs over a round head and down in waves, three corners to a ring, as
    the generator writes them, and what light.py finds out about them."""
    s = np.linspace(0, long, pieces + 1)
    v, t = [], []
    for k in range(count):
        turn = 2 * np.pi * k / count
        over = np.minimum(s / 0.1, 0.5 * np.pi)
        down = np.maximum(s - 0.05 * np.pi, 0)
        out = 0.1 * np.sin(over) + 0.008 * np.sin(down * 180) * (down > 0)
        p = np.column_stack((out * np.sin(turn), out * np.cos(turn), 1.6 + 0.1 * np.cos(over) - down))
        ring = 0.0001 * np.array([[1, 0, 0], [-0.5, 0.8, 0], [-0.5, -0.8, 0]])
        own = np.zeros((3 * len(p), 16), "<f4")
        own[:, :3] = (p[:, None] + ring).reshape(-1, 3)
        v.append(own)
        t.append(3 * k * len(p) + 3 * np.arange(pieces))
    first = np.concatenate(t)
    begins = np.arange(count) * pieces
    return np.concatenate(v), (first, begins, begins + pieces, np.arange(count))


class Tresses(unittest.TestCase):
    def test_a_line_keeps_the_points_where_it_bends(self):
        p = np.column_stack((np.linspace(0, 1, 101), np.zeros(101), np.zeros(101)))
        self.assertEqual(list(tresses.bends(p, 0.001)), [0, 100])
        p[50, 1] = 0.02
        self.assertIn(50, tresses.bends(p, 0.001))

    def test_only_long_hair_counts_as_a_plait(self):
        self.assertTrue(tresses.long(*strands(300, 0.6)))
        self.assertFalse(tresses.long(*strands(300, 0.12)))

    def test_no_strand_cuts_through_the_head(self):
        v, grown = strands(500, 0.6)
        new, t = tresses.plaited(v, grown, np.random.default_rng(1), True)
        middle = new[:, :3].reshape(-1, 3, 3).mean(1)
        self.assertLess(t.max(), len(new))
        half = 0.5 * (middle[t[::6, 0] // 3] + middle[t[::6, 2] // 3])
        on = half[:, 2] > 1.61
        self.assertGreater(np.linalg.norm(half[on] - [0, 0, 1.6], axis=1).min(), 0.0985)

    def test_some_strands_go_on_to_the_end_of_the_plait(self):
        v, grown = strands(4200, 0.6, 40)
        new, _ = tresses.plaited(v, grown, np.random.default_rng(1), True)
        ends = new[:, 2] < v[:, 2].min() + 0.01
        self.assertTrue(200 < ends.sum() / 3 < 420)


if __name__ == "__main__":
    unittest.main()
