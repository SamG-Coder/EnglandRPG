"""Holes in the skin, rims that other skin covers, and faces the game takes."""

import unittest

import numpy as np
import seams


class Tube:
    """An arm on the left side, open at both ends, with its map."""

    def __init__(self, low=0.65, high=0.90, rows=50, sides=40, radius=0.03):
        z = np.linspace(low, high, rows)
        turn = np.linspace(0, 2 * np.pi, sides, endpoint=False)
        self.v = np.zeros((rows * sides, 16), "f4")
        self.v[:, 0] = 0.3 + radius * np.tile(np.cos(turn), rows)
        self.v[:, 1] = radius * np.tile(np.sin(turn), rows)
        self.v[:, 2] = np.repeat(z, sides)
        self.v[:, 4], self.v[:, 5] = np.tile(np.cos(turn), rows), np.tile(np.sin(turn), rows)
        self.v[:, 8:11], self.v[:, 14] = 1, -3
        self.v[:, 12], self.v[:, 13] = 0.3 + 0.2 * np.tile(np.arange(sides) / sides, rows), 0.2 + self.v[:, 2] / 4
        i, j = np.meshgrid(np.arange(rows - 1), np.arange(sides), indexing="ij")
        a, b = (i * sides + j).ravel(), (i * sides + (j + 1) % sides).ravel()
        self.t = np.concatenate((np.column_stack((a, b, b + sides)), np.column_stack((a, b + sides, a + sides)))).astype("<u4")
        self.told()

    def told(self):
        self.item = {"sections": [{"layer": "skin", "triangles": len(self.t)}]}

    def without(self, gone):
        self.t = self.t[~gone(self.v[self.t, :3].mean(1))]
        self.told()
        return self


def facing(body, faces):
    p = body.v[faces, :3].astype(float)
    n = np.cross(p[:, 1] - p[:, 0], p[:, 2] - p[:, 0])
    return (n * body.v[faces, 4:7].mean(1)).sum(1)


class Seams(unittest.TestCase):
    def hole(self, much=0.006):
        return Tube().without(lambda c: np.linalg.norm(c - (0.33, 0, 0.75), axis=1) < much)

    def test_a_whole_arm_has_two_ends_and_no_hole(self):
        body = Tube()
        self.assertEqual(sorted(len(r) for r in seams.rims(body)), [40, 40])
        self.assertAlmostEqual(float(body.v[seams.ends(body, 0.0, 1), 2].min()), 0.90, places=4)

    def test_a_hole_is_found_and_closed_the_right_way_round(self):
        body = self.hole()
        small = [r for r in seams.holes(body, 0.0, (0.88, None)) if len(r) < 20]
        self.assertEqual(len(small), 1)
        before = len(body.t)
        seams.filled(body, 0.0, (0.88, None))
        new = body.t[before:]
        self.assertGreater(len(new), 0)
        self.assertTrue((facing(body, new) > 0).all())
        self.assertFalse([r for r in seams.holes(body, 0.0, (0.88, None)) if len(r) < 20])

    def test_a_closing_face_has_one_material(self):
        body = self.hole()
        ring = next(r for r in seams.rims(body) if len(r) < 20)
        body.v[ring[::2], 14] = -1
        body.v[ring[::2], 12:14] = 4e6
        before = len(body.t)
        seams.filled(body, 0.0, (0.88, None))
        new = body.v[body.t[before:]]
        self.assertTrue((new[..., 14] == -3).all())
        self.assertLess(np.ptp(new[..., 12]), 0.03)

    def test_a_crack_is_zipped_and_a_wide_gap_is_not(self):
        def halves(gap):
            low, high = Tube(1.40, 1.45, 11, 60, 0.05), Tube(1.45 + gap, 1.50, 11, 60, 0.05)
            low.t = np.concatenate((low.t, high.t + len(low.v))).astype("<u4")
            low.v = np.concatenate((low.v, high.v))
            low.v[:, 0] -= 0.3
            low.told()
            return low

        body = halves(0.002)
        before = len(body.t)
        self.assertGreaterEqual(seams.zipped(body, 0.0), 120)
        self.assertTrue((facing(body, body.t[before:]) > 0).all())
        self.assertEqual(seams.zipped(halves(0.012), 0.0), 0)

    def test_skin_just_below_covers_a_rim_and_an_open_one_is_seen(self):
        body = self.hole(0.012)
        ring = next(r for r in seams.rims(body) if len(r) < 40)
        self.assertFalse(seams.covered(body, ring))
        under = Tube(0.71, 0.79, 16, 40, 0.0297)
        body.t = np.concatenate((body.t, under.t + len(body.v))).astype("<u4")
        body.v = np.concatenate((body.v, under.v))
        body.told()
        self.assertTrue(seams.covered(body, ring))

    def test_a_ring_is_closed_with_the_smallest_faces(self):
        square = np.array([(0, 0, 0), (1, 0, 0), (1, 1, 0), (0, 1, 0)], float)
        t = seams.closed(square)
        area = np.linalg.norm(np.cross(square[t[:, 1]] - square[t[:, 0]], square[t[:, 2]] - square[t[:, 0]]), axis=1).sum() / 2
        self.assertEqual((len(t), area), (2, 1.0))

    def test_points_come_to_lie_below_a_surface(self):
        body = Tube()
        q = np.array([(0.331, 0, 0.75), (0.3299, 0, 0.75), (0.32, 0, 0.75)])
        new = seams.below(q, body.v, body.t.astype(int), 0.0005)
        far = new[:, 0] - 0.3
        self.assertLess(far[0], 0.0297)
        self.assertLess(far[1], 0.0297)
        self.assertAlmostEqual(far[2], 0.02, places=6)


if __name__ == "__main__":
    unittest.main()
