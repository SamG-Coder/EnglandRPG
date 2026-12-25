"""Checks of the tucking on a made-up neck, hood and shirt."""

import json
import tempfile
import unittest
from pathlib import Path

import numpy as np
import tuck


def tube(radius, low, high, rows=7, around=24):
    """An upright tube around the neck, open at both ends, its outer side outward."""
    angle = np.arange(around) / around * 2 * np.pi
    z = np.linspace(low, high, rows)
    v = np.zeros((rows * around, 16), "<f4")
    v[:, 0], v[:, 1] = np.tile(radius * np.sin(angle), rows), np.tile(-radius * np.cos(angle) - 0.02, rows)
    v[:, 2] = np.repeat(z, around)
    v[:, 4], v[:, 5] = np.tile(np.sin(angle), rows), np.tile(-np.cos(angle), rows)
    k = np.arange(rows * around).reshape(rows, around)
    a, b = k[:-1].ravel(), np.roll(k, -1, 1)[:-1].ravel()
    c, d = k[1:].ravel(), np.roll(k, -1, 1)[1:].ravel()
    return v, np.vstack((np.column_stack((a, b, d)), np.column_stack((a, d, c)))).astype("<u4")


class Tuck(unittest.TestCase):
    def test_a_shirt_goes_under_the_gown_but_not_far(self):
        gown, t = tube(0.15, 1.2, 1.4, 21, 96)
        shirt, _ = tube(0.152, 1.25, 1.35, 11, 96)
        old = shirt[:, :3].astype("f8")
        new = tuck.under(old, *tuck.covers(gown, t))
        self.assertLess(np.hypot(new[:, 0], new[:, 1] + 0.02).max(), 0.1505)
        self.assertLessEqual(np.linalg.norm(new - old, axis=1).max(), tuck.MOST + 1e-9)
        # Above the edge of the gown the shirt stays where it is.
        old[:, 2] += 0.2
        np.testing.assert_array_equal(tuck.under(old, *tuck.covers(gown, t)), old)

    def test_a_hood_goes_below_the_chin(self):
        hood, _ = tube(0.11, 1.38, 1.50, 13, 48)
        old = hood[:, :3].astype("f8")
        chin = np.array([0.0, -0.12, 1.485])
        new = tuck.below(old, chin)
        front = (np.abs(old[:, 0]) < 0.03) & (old[:, 1] < -0.1)
        self.assertLessEqual(new[front, 2].max(), chin[2] - tuck.LOW + 1e-9)
        np.testing.assert_array_equal(new[old[:, 1] > 0], old[old[:, 1] > 0])

    def test_a_triangle_goes_under_as_a_whole(self):
        gown, t = tube(0.15, 1.2, 1.4, 41, 192)
        shirt, u = tube(0.1495, 1.25, 1.35, 3, 12)  # its corners lie under the gown, its chords far inside
        shirt[:, :3] *= [1.02, 1.02, 1.0]
        points, ways_out = tuck.covers(gown, t)
        new = tuck.under(shirt[:, :3].astype("f8"), points, ways_out, u)
        middle = new[u].mean(1)
        self.assertLess(np.hypot(middle[:, 0], middle[:, 1] + 0.02).max(), 0.15)
        self.assertLessEqual(np.linalg.norm(new - shirt[:, :3], axis=1).max(), tuck.FARTHEST + 1e-6)

    def test_a_gown_loses_its_facing_and_keeps_the_rest(self):
        gown, t = tube(0.30, 0.1, 1.2, 23, 60)
        strip, u = tube(0.297, 0.1, 0.14, 2, 24)
        collar, w = tube(0.08, 1.15, 1.19, 2, 40)
        gown[:, 1] += 0.02
        strip[:, 1] += 0.02
        turned = u[:, ::-1]
        both = np.vstack((gown, strip, collar))
        left = tuck.unfaced(both, np.vstack((t, turned + len(gown), w[:, ::-1] + len(gown) + len(strip))))
        self.assertEqual(len(left), len(t) + len(w))
        self.assertFalse(((left >= len(gown)) & (left < len(gown) + len(strip))).any())

    def test_a_cuff_is_drawn_in_only_where_the_sleeve_covers_it(self):
        def arm(radius, low, high):
            v, _ = tube(radius, low, high, 41, 40)
            v[:, 0] += 0.25
            return v[:, :3].astype("f8"), np.ones(len(v))

        linen, wool = arm(0.040, 0.80, 1.00), arm(0.043, 0.84, 1.05)
        new = tuck.cuffs(*linen, *wool)
        moved = np.linalg.norm(new - linen[0], axis=1)
        self.assertLess(moved[linen[0][:, 2] < 0.82].max(), 1e-9)
        inside = (linen[0][:, 2] > 0.845) & (linen[0][:, 2] < 0.88)
        self.assertGreater(moved[inside].min(), 0.002)
        self.assertLessEqual(moved.max(), tuck.CUFF + 1e-9)

    def test_her_legs_end_above_the_hem_and_her_feet_and_hands_stay(self):
        z = np.linspace(0.0, 0.9, 91)
        shin = np.column_stack((np.full(91, 0.10), np.full(91, -0.03), z))
        hand = shin[60:80] + (0.18, 0.0, 0.0)
        p = np.concatenate((shin, hand))
        t = np.array([(k, k + 1, k + 2) for k in (*range(0, 89, 3), *range(91, 109, 3))])
        q, kept = tuck.legs(p, t, 0.09)
        np.testing.assert_array_equal(q[:14], p[:14])
        np.testing.assert_array_equal(q[91:], p[91:])
        self.assertLess(np.hypot(q[20, 0] - 0.07, q[20, 1] - 0.005), 0.03)
        self.assertFalse(((p[kept, 0] < 0.2) & (p[kept, 2] > 0.22) & (p[kept, 2] < 0.60)).any())
        self.assertTrue((kept >= 91).any(1).sum() == 6)

    def test_a_hooded_man_gets_the_neck_that_he_lacks(self):
        def skin(low):
            v, t = tube(0.06, 1.41, 1.55, 29, 72)
            turn = np.arctan2(v[:, 0], -(v[:, 1] + 0.02))
            v[:, 12] = (512 + 150 * turn) / 1024
            v[:, 13] = (v[:, 2] - 1.40) * 3000 / 8192
            v[:, 14] = -3
            t = t[(np.ptp(v[t, 12], axis=1) < 0.1) & (v[t, 2].min(1) >= low)]
            used, new = np.unique(t, return_inverse=True)
            return v[used], new.reshape(-1, 3).astype("<u4")

        eyes, e = tube(0.01, 1.6, 1.61, 3, 8)
        hood, h = tube(0.07, 1.39, 1.47, 9, 48)
        with tempfile.TemporaryDirectory() as folder:
            for name, low in (("he", 1.48), ("other", 1.40)):
                own = Path(folder) / name
                own.mkdir()
                v, t = skin(low)
                v[:, :2] *= 1.05 if name == "he" else 1.0
                both, all_t = np.vstack((v, eyes)), np.vstack((t, e + len(v))).astype("<u4")
                parts = [{"layer": "skin", "triangles": len(t)}, {"layer": "eyes", "triangles": len(e)}]
                item = {"slot": "body", "asset": "body-near", "vertices": len(both), "triangles": len(all_t), "sections": parts}
                tuck.stored(own, item, both, all_t)
                (own / "resident.json").write_text(json.dumps({"motion": {}, "items": [item]}))
                if name == "he":
                    his, count, old, before = item, len(t), both, len(v)
            points = tuck.covers(hood, h)
            more = tuck.necked(Path(folder) / "he", his, 0.0, tuck.bare(Path(folder) / "other", "near"), points)
            higher = tuck.bare(Path(folder) / "other", "near", 1.545)[0][:, 2].max()
            _, w, u = tuck.corners(Path(folder) / "he", his)
            w, u = w.copy(), u.copy()
        self.assertGreater(more, 0)
        self.assertGreater(higher, tuck.NECK[1])  # as far as a wimple lets one look in
        self.assertEqual((his["vertices"], his["triangles"]), (len(w), len(u)))
        solid = his["sections"][0]["triangles"]
        self.assertGreater(solid, count)
        self.assertLess(u[:solid].max(), u[solid:].min())  # each section in one piece
        np.testing.assert_array_equal(w[u[solid:]], old[before:][e])
        added = w[before : before + more]
        self.assertLess(added[:, 2].min(), 1.42)
        # Not where he has skin of his own. At the back the map has its seam, where skin ends too.
        front = np.abs(np.arctan2(added[:, 0], -(added[:, 1] + 0.02))) < 2.0
        self.assertTrue(front.any())
        self.assertLess(added[front, 2].max(), 1.52)
        self.assertLess(np.hypot(added[:, 0], added[:, 1] + 0.02).max(), 0.07)


if __name__ == "__main__":
    unittest.main()
