"""Checks of the clothes without their stitches."""

import unittest

import numpy as np
import unsewn


def grid(rows, columns, step):
    x, z = np.meshgrid(np.arange(columns) * step, np.arange(rows) * step)
    v = np.zeros((rows * columns, 16), "<f4")
    v[:, 0], v[:, 2] = x.reshape(-1), z.reshape(-1)
    at = np.arange(rows * columns).reshape(rows, columns)
    a, b, c, d = (g.reshape(-1) for g in (at[:-1, :-1], at[:-1, 1:], at[1:, 1:], at[1:, :-1]))
    return v, np.concatenate((np.stack((a, b, c), 1), np.stack((a, c, d), 1)))


class Unsewn(unittest.TestCase):
    def test_the_stitches_go_and_the_cloth_stays_whole(self):
        cloth, t = grid(80, 60, 0.005)
        stitch, u = grid(5, 7, 0.0005)
        v, faces = [cloth], [t]
        for k in range(40):
            own = stitch.copy()
            own[:, 0] += 0.0046 * k
            faces.append(u + sum(map(len, v)))
            v.append(own)
        left = unsewn.unsewn(np.concatenate(v), np.concatenate(faces))
        self.assertTrue((left == t).all())

    def test_a_narrow_strip_of_cloth_is_no_stitch(self):
        v, t = grid(3, 40, 0.004)
        self.assertEqual(len(unsewn.unsewn(v, t)), len(t))


if __name__ == "__main__":
    unittest.main()
