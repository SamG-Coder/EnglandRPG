"""Checks for the mail of the light forms, on links as links.py makes them."""

import unittest

import numpy as np
import rings
from wardrobe import links


def sheet(rows=20, columns=30):
    """A flat sheet that hangs before him, in metres of the village."""
    k, row = np.meshgrid(np.arange(columns), np.arange(rows))
    k, row = k.reshape(-1), row.reshape(-1)
    centre = np.stack((links.ALONG * (k + 0.5 * (row % 2)), links.ROW * row, 0.0 * k), 1)
    along, up = np.tile([1.0, 0, 0], (len(k), 1)), np.tile([0, 1.0, 0], (len(k), 1))
    pitch = np.full(len(k), links.ALONG)
    p, n, t = links.rings(centre, along, up, pitch, row % 2 == 1, 7)
    turned = lambda a: a.reshape(-1, 3)[:, [0, 2, 1]] * [1.0, -1.0, 1.0]
    v = np.zeros((p.shape[0] * p.shape[1], 16), "<f4")
    v[:, :3], v[:, 4:7] = 0.001 * turned(p), turned(n)
    v[:, 7], v[:, 8:11], v[:, 14] = 0.4, 0.05, -1
    return v, t


def normals(v, t):
    a, b, c = v[t, :3].transpose(1, 0, 2)
    return np.cross(b - a, c - a) / 2


class Rings(unittest.TestCase):
    def test_a_link_is_a_ring_that_faces_outward(self):
        v, _ = sheet()
        w, t = rings.wires(v)
        self.assertEqual(len(w), len(v) // rings.LINK * 12)
        n = normals(w, t)
        self.assertTrue(((n * w[t[:, 0], 4:7]).sum(1) > 0).all())
        # It is as large as the round one.
        far = lambda p, k: np.linalg.norm(p[..., :3] - p[..., :3].mean(1, keepdims=True), axis=2).max(1)[k]
        size = far(w.reshape(-1, 12, 16), 5) / far(v.reshape(-1, rings.LINK, 16), 5)
        self.assertAlmostEqual(size, 1.0, delta=0.08)

    def test_plates_close_the_sheet_and_lean_as_the_links_do(self):
        v, _ = sheet()
        w, t = rings.plates(*rings.wires(v))
        self.assertEqual(len(t), 2 * (len(v) // rings.LINK))
        n = normals(w, t)
        self.assertTrue(((n * w[t[:, 0], 4:7]).sum(1) > 0).all())
        area = 1e-6 * links.ALONG * links.ROW * len(t) / 2
        self.assertTrue(1.0 < -n[:, 1].sum() / area < 1.25)
        side = n[::2, 0] / np.linalg.norm(n[::2], axis=1)
        self.assertGreater(side.std(), 0.3)

    def test_a_link_shows_as_a_whole(self):
        shows = np.zeros(36, bool)
        shows[14] = True
        np.testing.assert_array_equal(rings.whole(shows), np.arange(36) // 12 == 1)


if __name__ == "__main__":
    unittest.main()
