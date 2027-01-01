"""The measured average, its landmarks and the maps of compare.py, on made-up heads."""

import unittest

import anthropometry as sizes
import average
import heads
import numpy as np


def places():
    """Landmarks of a plain face with a flat nose and a chin that lies back."""
    y_z = {
        "g": (-112, 1624), "n": (-112, 1608), "prn": (-129, 1566), "sn": (-118, 1556), "ls": (-121, 1544), "sto": (-114, 1535),
        "li": (-117, 1527), "sl": (-109, 1520), "pg": (-109, 1502), "me": (-96, 1490),
    }
    m = {name: np.array((0.0, *k), float) for name, k in y_z.items()}
    for name, k in {"ch": (22, -106, 1535), "al": (16, -108, 1562), "zy": (71, -40, 1580), "go": (60, -25, 1530), "pupil": (31, -95, 1600)}.items():
        m[name] = np.array(k, float)
    return m


class Average(unittest.TestCase):
    def test_published_values(self):
        for table in (sizes.WOMEN, sizes.MEN):
            for name, known in table.items():
                self.assertIn(name, sizes.WHAT)
                self.assertGreater(known.sd, 0)
                self.assertTrue(known.source)
        for name in ("jaw", "cheeks", "nose", "third", "face"):
            self.assertLess(sizes.WOMEN[name].mean, sizes.MEN[name].mean)

    def test_landmarks_go_to_the_means(self):
        for table in (sizes.WOMEN, sizes.MEN):
            now = sizes.measured(average.wanted(places(), table))
            for name in ("nose", "lip", "third", "bridge", "pad", "mouth", "wings", "cheeks", "jaw"):
                self.assertAlmostEqual(now[name], table[name].mean, delta=0.1)
            for name in average.FACES:
                self.assertLess(abs(sizes.off(now[name], table[name])), 0.7, name)

    def test_what_is_right_stays(self):
        m = average.wanted(places(), sizes.WOMEN)
        now = sizes.measured(m)
        own = {k: sizes.Known(now[k], known.sd, "") for k, known in sizes.WOMEN.items()}
        again = average.wanted(m, own)
        for name in average.USED:
            self.assertLess(np.linalg.norm(again[name] - m[name]), 0.6, name)

    def test_eyes_and_neck_stay(self):
        m = places()
        move = average.warp(m, average.wanted(m, sizes.WOMEN))
        for q in ((14, -92, 1600), (48, -86, 1600), (0, -40, 1440)):
            self.assertLess(np.linalg.norm(move(np.array([q], float))), 0.8)

    def test_only_the_face(self):
        p = np.array([(0, -110, 1550), (0, -60, 1450), (0, 60, 1600), (0, -60, 1700), (50, -40, 1560)], float)
        self.assertEqual(average.of_face(p).round(2).tolist(), [1, 0, 0, 0, 1])

    def test_mean_is_even(self):
        r = np.random.default_rng(1)
        shape = len(heads.ROWS), len(heads.COLUMNS), 3
        many = [r.normal(size=shape) for _ in range(8)]
        for k in many[:4]:
            k[:3] = np.nan
        out = average.mean(many)
        self.assertTrue(np.isnan(out[:3]).all())
        self.assertTrue(np.allclose(out[5:], (out[:, ::-1] * [-1, 1, 1])[5:]))


if __name__ == "__main__":
    unittest.main()
