"""Checks of the linen that women wear on their heads."""

import unittest

import numpy as np
from wardrobe import kerchief


class Hem(unittest.TestCase):
    def test_a_hem_on_a_shoulder_shows_no_steps(self):
        turn = np.linspace(-np.pi, np.pi, 385)[:-1]
        # A shoulder in steps, as the levels of a body give it.
        steps = 90.0 + 18.0 * np.round(3.0 * np.exp(-(((np.abs(turn) - 1.5) / 0.5) ** 2)))
        far = np.tile(steps, (9, 1))
        out = kerchief.even(far, 2, 5)
        bend = np.abs(np.diff(out[4], 2)).max()
        self.assertLess(bend, 0.2 * np.abs(np.diff(far[4], 2)).max())
        # The linen never goes into her but for a hair's breadth at a step.
        self.assertGreater((out - far).min(), -0.8)

    def test_a_hem_hangs_no_lower_than_the_shoulder_lets_it(self):
        points = np.array([[150.0 * np.sin(a), -150.0 * np.cos(a), 1400.0] for a in np.linspace(0, 2 * np.pi, 720)])
        cloud = kerchief.Round(points, np.array([0.0, 0.0, 1590.0]), 1360.0, 1630.0)
        turn = np.linspace(-np.pi, np.pi, 385)
        low = kerchief.under(cloud, np.array([0.0, 0.0, 1590.0]), turn, kerchief.BIB, np.full(385, 130.0), 0.0)
        self.assertTrue((low > 1384.0).all())
        self.assertLess(np.abs(np.diff(low, 2)).max(), 0.5)


if __name__ == "__main__":
    unittest.main()
