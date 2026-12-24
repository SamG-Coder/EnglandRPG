import unittest

import numpy as np
from cape import shares
from scipy.spatial import cKDTree


def distance(points, others):
    return cKDTree(others).query(points)[0]


class Cape(unittest.TestCase):
    def setUp(self):
        x = np.linspace(-0.3, 0.3, 121)
        self.coat = np.column_stack((x, np.zeros((121, 2))))
        self.sleeve = (abs(x) > 0.18).astype("f4")

    def test_a_cape_goes_with_the_sleeve_below_it(self):
        cape = np.array([[0.0, 0.01, 0.0], [0.27, 0.01, 0.0], [-0.27, 0.01, 0.0]])
        own = shares(cape, self.coat, self.sleeve, distance)
        np.testing.assert_allclose(own, [0, 1, 1])

    def test_the_share_does_not_jump_at_the_seam(self):
        x = np.linspace(0, 0.3, 301)
        cape = np.column_stack((x, np.full(301, 0.01), np.zeros(301)))
        own = shares(cape, self.coat, self.sleeve, distance)
        self.assertLess(np.diff(own).max(), 0.05)
        self.assertGreaterEqual(np.diff(own).min(), -1e-6)

    def test_a_coat_without_sleeves_leaves_the_cape_on_the_chest(self):
        own = shares(self.coat, self.coat, np.zeros(121), distance)
        self.assertEqual(own.max(), 0)


if __name__ == "__main__":
    unittest.main()
