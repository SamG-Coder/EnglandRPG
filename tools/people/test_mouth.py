import json
import unittest

import lips
import mouth
import numpy as np


def sheet(wide=1.0, stature=0.0):
    """A plain face over the map of the head, bent like a cylinder."""
    r, c = (k.ravel() for k in np.meshgrid(np.arange(150, 470, 4.0), np.arange(-228, 229, 6.0), indexing="ij"))
    v = np.zeros((len(r), 16), "<f4")
    x = 0.00025 * c * wide
    v[:, :3] = np.column_stack((x, -0.125 + 6.0 * x * x, 1.40 + 0.00042 * r + stature))
    # A nose above and a chin below.
    v[:, 1] -= 0.020 * np.exp(-(((r - 400) / 18) ** 2) - (c / 40) ** 2)
    v[:, 1] -= 0.006 * np.exp(-(((r - 220) / 18) ** 2) - (c / 90) ** 2)
    v[:, 4:7] = 0.0, -1.0, 0.0
    v[:, 8:11] = 1.1, 0.6, 0.45
    v[:, 12], v[:, 13], v[:, 14] = (c + mouth.MIDDLE) / mouth.SIDE, r / mouth.HEIGHT, mouth.MAPPED
    k = np.arange(len(r)).reshape(80, -1)
    a, b, d, e = (q.ravel() for q in (k[:-1, :-1], k[:-1, 1:], k[1:, :-1], k[1:, 1:]))
    return v, np.concatenate((np.column_stack((a, b, d)), np.column_stack((b, e, d)))), r, c


def shape():
    raw = json.loads(mouth.SHAPE.read_text())["hundredths"]
    return np.array(raw, "f8").reshape(len(mouth.ROWS), len(mouth.COLUMNS), 3) / 100


def breadth(v):
    ends = np.array([-mouth.CORNER, mouth.CORNER])
    p = mouth.surface(v, mouth.line(ends), ends)
    return p[1, 0] - p[0, 0]


class Mouths(unittest.TestCase):
    def test_every_face_gets_the_breadth_that_belongs_to_the_name(self):
        for wide in (0.8, 1.3):
            for name in ("saddler", "mason"):
                v, t, *_ = sheet(wide)
                own = mouth.drawn(name, 30)
                new = mouth.moved(v, t, 0.0, shape(), own)
                self.assertAlmostEqual(breadth(new), own["wide"], delta=0.8)
                self.assertTrue(mouth.WIDE[0] <= own["wide"] <= mouth.WIDE[1])

    def test_nose_chin_and_cheeks_stay(self):
        v, t, r, c = sheet(stature=0.05)
        new = mouth.moved(v, t, 0.05, shape(), mouth.drawn("butcher", 45))
        far = (r > 366) | (r < 218) | (np.abs(c) > 180)
        np.testing.assert_allclose(new[far, :7], v[far, :7], atol=1e-6)
        np.testing.assert_array_equal(new[:, 7:], v[:, 7:])

    def test_the_line_lies_behind_both_lips(self):
        v, t, *_ = sheet()
        new = mouth.moved(v, t, 0.0, shape(), mouth.drawn("butcher", 45))
        rows = np.arange(280, 340, 2.0)
        deep = mouth.surface(new, rows, 0 * rows)[:, 1]
        line = deep[np.abs(rows - mouth.LINE) < 6].max()
        self.assertGreater(line - deep[rows < 304].min(), 2.0)
        self.assertGreater(line - deep[rows > 320].min(), 2.0)

    def test_lips_grow_thin_with_age(self):
        self.assertLess(mouth.drawn("a", 70)["red"], mouth.drawn("a", 30)["red"])

    def test_a_beard_goes_with_the_lip_under_it(self):
        v, t, r, c = sheet(1.3)
        at = np.flatnonzero((np.abs(r - 330) < 3) & (np.abs(c) < 90))
        hair = v[at].copy()
        hair[:, 1] -= 0.002
        hair[:, 14] = 0
        new = mouth.moved(np.concatenate((v, hair)), t, 0.0, shape(), mouth.drawn("butcher", 45))
        step = new[len(v) :, :3] - hair[:, :3]
        np.testing.assert_allclose(step, new[at, :3] - v[at, :3], atol=1.5e-3)


class Lips(unittest.TestCase):
    def test_the_red_reaches_the_corners_and_ends_there(self):
        c = np.array([0.0, 90.0, mouth.CORNER + 20.0])
        shade = lips.drawn(mouth.line(c) - 6, c)
        self.assertLess(shade[0, 1], 0.75)
        self.assertLess(shade[1, 1], 0.75)
        np.testing.assert_allclose(shade[2], 1.0, atol=0.02)

    def test_a_dark_line_parts_the_lips(self):
        c = np.zeros(3)
        dark, up, down = lips.drawn(mouth.line(c) + np.array([0.0, 9.0, -9.0]), c)
        self.assertTrue((dark < 0.7 * np.minimum(up, down)).all())

    def test_the_skin_loses_the_old_red_and_keeps_its_colour(self):
        v, _, r, c = sheet()
        v[(np.abs(r - 309) < 22) & (np.abs(c) < 75), 9] = 0.3
        new = lips.colours(v)
        np.testing.assert_allclose(new[:, 8:11], np.tile([1.1, 0.6, 0.45], (len(v), 1)), atol=1e-5)


if __name__ == "__main__":
    unittest.main()
