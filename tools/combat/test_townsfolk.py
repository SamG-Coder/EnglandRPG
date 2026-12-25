"""Checks for the inside of light people, on small made-up grids."""
import sys
import unittest
from pathlib import Path

import numpy as np

sys.path.insert(0, str(Path(__file__).resolve().parent))
import anatomy as full  # noqa: E402
import townsfolk  # noqa: E402


class Townsfolk(unittest.TestCase):
    def test_one_point_stays_for_each_small_cell(self):
        rng = np.random.default_rng(3)
        p = rng.uniform(-.2, .2, (4000, 3))
        q = townsfolk.thinned(np.concatenate([p, p+1e-9]))
        cell = lambda v: {tuple(c) for c in np.floor(v/townsfolk.FINE).astype(int)}
        self.assertEqual(cell(p), cell(q))
        self.assertEqual(len(q), len(cell(q)))

    def test_the_skin_is_closed_round_all_that_lies_inside(self):
        grid = np.zeros((40, 40, 40), np.uint8)
        grid[12:28, 12:28, 12:28] = full.MUSCLE
        # Only his face shows; everywhere else he is dressed.
        grid[10, 12:28, 12:28] |= full.SKIN
        skin = townsfolk.wrapped(grid)
        outside = np.zeros_like(skin)
        outside[0, 0, 0] = True
        while True:
            more = townsfolk.ndimage.binary_dilation(outside, townsfolk.NEXT) & ~skin
            if (more == outside).all():
                break
            outside = more
        self.assertFalse((outside & (grid & full.MUSCLE != 0)).any())

    def test_both_forms_of_a_garment_count_as_one(self):
        items = [dict(slot="body"), dict(slot="cote"), dict(slot="cote", far=True), dict(slot="hood")]
        self.assertEqual([bits for _, bits in townsfolk.forms(items)], [1, 0b110, 0b1000])


if __name__ == "__main__":
    unittest.main()
