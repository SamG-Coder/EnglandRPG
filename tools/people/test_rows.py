"""Checks of the rows that are taken together before a gown is thinned."""

import unittest

import numpy as np
import rows


def cloth(across, down):
    """Two pieces of cloth sewn together in the middle, each on its own map."""
    v, t = [], []
    for side in range(2):
        x, z = np.meshgrid(across + side * across[-1], down, indexing="ij")
        own = np.zeros((x.size, 16), "<f4")
        own[:, 0], own[:, 2], own[:, 5] = x.reshape(-1), z.reshape(-1), 1
        own[:, 12], own[:, 13] = own[:, 0] + 3 * side, own[:, 2]
        at = side * x.size + np.arange(x.size).reshape(x.shape)
        a, b, c, d = (g.reshape(-1) for g in (at[:-1, :-1], at[1:, :-1], at[1:, 1:], at[:-1, 1:]))
        v.append(own)
        t.append(np.stack((np.stack((a, b, c), 1), np.stack((a, c, d), 1)), 1).reshape(-1, 3))
    return np.concatenate(v), np.concatenate(t)


def area(v, t, columns):
    p = v[t][:, :, columns].astype("f8")
    a, b = p[:, 1] - p[:, 0], p[:, 2] - p[:, 0]
    return 0.5 * np.abs(a[:, 0] * b[:, 1] - a[:, 1] * b[:, 0]).sum()


class Rows(unittest.TestCase):
    def setUp(self):
        down = np.r_[np.arange(0, 0.02, 0.0007), np.arange(0.021, 0.12, 0.006)]
        self.v, self.t = cloth(np.linspace(0, 0.09, 31), down)
        self.new, self.faces = rows.joined(self.v, self.t, 0.005)

    def test_the_fine_rows_of_a_hem_are_taken_together(self):
        self.assertLess(len(self.faces), 0.4 * len(self.t))

    def test_the_cloth_keeps_its_size_and_its_map(self):
        for columns in ([0, 2], [12, 13]):
            before = area(self.v, self.t, columns)
            self.assertAlmostEqual(area(self.new, self.faces, columns), before, delta=0.02 * before)

    def test_no_face_reaches_across_the_seam(self):
        x, u = self.new[self.faces, 0], self.new[self.faces, 12]
        self.assertTrue((np.ptp(u - x, axis=1) < 0.01).all())


if __name__ == "__main__":
    unittest.main()
