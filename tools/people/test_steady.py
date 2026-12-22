import unittest

import numpy as np
import steady
from scipy import ndimage


def skin(rng, shape=(256, 256)):
    grain = ndimage.gaussian_filter(rng.normal(0, 1, shape), 1.1) * 30
    return np.clip(np.stack([grain + level for level in (190, 140, 115)], 2), 0, 255)


class SteadyTests(unittest.TestCase):
    def test_a_known_shift_and_blur_are_found(self):
        still = skin(np.random.default_rng(3))
        moved = ndimage.shift(still, (0.6, -1.3, 0), order=3, mode="nearest")
        found = steady.lag(moved, still)
        self.assertAlmostEqual(found["shift"], np.hypot(0.6, 1.3), delta=0.08)
        self.assertGreater(found["likeness"], 0.85)
        soft = steady.lag(ndimage.gaussian_filter(still, (1, 1, 0)), still)
        self.assertLess(soft["shift"], 0.05)
        self.assertLess(soft["strength"], 0.8)

    def test_only_single_frames_count_as_flashes(self):
        still = skin(np.random.default_rng(4))
        step = [ndimage.shift(still, (0, 1.5 * k, 0), order=3, mode="nearest") for k in range(3)]
        self.assertLess(steady.flashes(*step), 0.001)
        step[1][100:156:4, 100:156:4] += 60
        self.assertGreater(steady.flashes(*step), 0.002)

    def test_the_turn_ends_where_the_settled_picture_is(self):
        person = dict(yaw=0.3, origin=(0, 0, 0), motion=dict(stature=0.02))
        route = steady.orbit(person, "three-quarter", 0.35, 80, 40, "fair")
        self.assertEqual(len(route), steady.look.HOLD + 120)
        self.assertEqual(route[-41]["eye"], route[-1]["eye"])
        self.assertNotEqual(route[-42]["eye"], route[-1]["eye"])
        self.assertEqual([r["cut"] for r in route].count(True), 1)


if __name__ == "__main__":
    unittest.main()
