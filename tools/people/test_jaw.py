"""Checks of the line of the jaw on made-up faces."""

import json
import unittest

import jaw
import numpy as np


class Jaw(unittest.TestCase):
    def test_a_face_that_swells_beside_the_mouth_runs_in(self):
        half = 0.070 * jaw.LINES["m"]
        half[5:8] = 0.072
        want = jaw.wanted(half, "m", "mason")
        self.assertTrue((np.diff(want) >= 0.0).all())
        self.assertLess(want[5], 0.063)

    def test_a_lean_face_stays_lean_and_its_line_is_kept_once_it_is_there(self):
        half = 0.070 * jaw.LINES["m"] * np.linspace(0.85, 1.0, len(jaw.HEIGHTS))
        want = jaw.wanted(half, "m", "poor-man")
        self.assertLess(want[5], 0.955 * jaw.wanted(0.070 * np.ones(len(half)), "m", "poor-man")[5])
        np.testing.assert_allclose(jaw.wanted(want, "m", "poor-man"), want, atol=1e-9)

    def test_nose_lips_neck_and_brow_keep_their_places_and_nothing_folds(self):
        half = 0.070 * np.ones(len(jaw.HEIGHTS))
        want = jaw.wanted(half, "m", "mason")
        still = np.array([[0.0, -0.12, 1.56], [0.018, -0.11, 1.53], [0.05, 0.04, 1.53], [0.05, -0.05, 1.47], [0.06, -0.06, 1.61]])
        np.testing.assert_allclose(jaw.moved(still, half, want), still, atol=1e-6)
        x = np.linspace(-0.075, 0.075, 301)
        for z in np.linspace(1.48, 1.59, 23):
            row = np.column_stack((x, 0.0 * x - 0.06, 0.0 * x + z))
            self.assertGreater(np.diff(jaw.moved(row, half, want)[:, 0]).min(), 0.0)

    def test_the_corners_of_the_jaw_come_to_their_line(self):
        half = 0.070 * np.ones(len(jaw.HEIGHTS))
        want = jaw.wanted(half, "f", "maid")
        at = np.array([[0.070, -0.05, 1.535], [-0.070, -0.05, 1.535]])
        np.testing.assert_allclose(np.abs(jaw.moved(at, half, want)[:, 0]), want[5], atol=1e-6)

    def test_nothing_folds_when_a_face_needs_much_in_every_place(self):
        rng = np.random.default_rng(1)
        n = rng.normal(size=(6000, 3))
        n /= np.linalg.norm(n, axis=1, keepdims=True)
        p = n * [0.072, 0.115, 0.120] + [0.0, -0.01, 1.59]
        for sign in (-1.0, 1.0):
            mm = dict.fromkeys(jaw.KEYS, sign * jaw.MOST)
            step = 5e-4
            across = [(jaw.own(p + step * e, mm) - jaw.own(p - step * e, mm)) / (2 * step) for e in np.eye(3)]
            self.assertGreater(np.linalg.det(np.stack(across, 1)).min(), 0.15)
        still = np.array([[0.0, -0.12, 1.56], [0.032, -0.10, 1.601], [0.06, 0.05, 1.50]])
        np.testing.assert_allclose(jaw.own(still, mm), still, atol=2e-4)

    def test_the_table_has_only_places_that_there_are_and_no_leaps(self):
        table = json.loads(jaw.TABLE.read_text(encoding="utf8")) if jaw.TABLE.exists() else {}
        for name, mm in table.items():
            self.assertLessEqual(set(mm), set(jaw.KEYS), name)
            self.assertLessEqual(max(map(abs, mm.values()), default=0.0), jaw.MOST, name)


if __name__ == "__main__":
    unittest.main()
