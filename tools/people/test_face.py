"""Checks of the faces by name on a made-up head."""

import json
import tempfile
import unittest
from pathlib import Path

import face
import numpy as np


def head(stature):
    """A front of a head as a sheet over the map, with a cut below the chin, and some hair on it."""
    rows, columns = np.meshgrid(np.arange(30.0, 900.0, 15.0), np.arange(-480.0, 481.0, 15.0), indexing="ij")
    angle = columns / 480.0 * 1.6
    x, y = 0.07 * np.sin(angle), -0.12 * np.cos(angle)
    z = 1.44 + 0.27 * rows / 900.0
    n, m = rows.shape
    v = np.zeros((2 * rows.size + 4, 16), "<f4")
    skin = v[: rows.size]
    skin[:, 0], skin[:, 1], skin[:, 2] = x.ravel(), y.ravel(), z.ravel() + stature
    skin[:, 4:7] = np.column_stack((x.ravel() / 0.07, y.ravel() / 0.12, 0 * x.ravel()))
    skin[:, 12], skin[:, 13] = (columns.ravel() + 512) / 1024, rows.ravel() / 8192
    skin[:, 14] = face.MAPPED
    # The same places once more without a map: another piece of skin meets the first.
    v[rows.size : 2 * rows.size] = skin
    v[rows.size : 2 * rows.size, 14] = -1
    v[-4:, :3] = [[0.0, -0.125, 1.5 + stature], [0.001, -0.125, 1.5 + stature], [0.0, -0.126, 1.49 + stature], [0.5, 0.0, 1.2]]
    cell = np.arange(rows.size).reshape(n, m)
    a, b, c, d = cell[:-1, :-1].ravel(), cell[:-1, 1:].ravel(), cell[1:, :-1].ravel(), cell[1:, 1:].ravel()
    t = np.vstack((np.column_stack((a, b, d)), np.column_stack((a, d, c)))).astype("<u4")
    hair = np.array([[len(v) - 4, len(v) - 3, len(v) - 2]], "<u4")
    return v, np.vstack((t, t + rows.size, hair)), rows.size


def saved(folder, stature):
    v, t, n = head(stature)
    for form in ("body-near", "body-far"):
        with (folder / f"{form}.bin").open("wb") as f:
            v.tofile(f)
            t.tofile(f)
    parts = [{"layer": "skin", "triangles": len(t) - 1}, {"layer": "hair", "triangles": 1}]
    items = [
        {"slot": "body", "asset": form, "vertices": len(v), "triangles": len(t), "sections": parts}
        for form in ("body-near", "body-far")
    ]
    (folder / "resident.json").write_text(json.dumps({"motion": {"stature": stature}, "items": items}))
    return v, n


class Face(unittest.TestCase):
    def changed(self, table, stature=0.03):
        with tempfile.TemporaryDirectory() as folder:
            folder = Path(folder)
            before, n = saved(folder, stature)
            face.change(folder, table)
            raw = np.fromfile(folder / "body-near.bin", "<u1")
            return before, raw[: before.nbytes].view("<f4").reshape(-1, 16).copy(), n

    def test_the_chin_moves_and_eyes_and_throat_stay(self):
        table = np.zeros((len(face.ROWS), len(face.COLUMNS), 3))
        table[..., 1] = -4.0
        before, after, n = self.changed(table)
        move = 1000 * (after[:n, :3] - before[:n, :3])
        z = before[:n, 2] - 0.03
        front = np.abs(before[:n, 0]) < 0.01
        np.testing.assert_allclose(move[front & (z > 1.49) & (z < 1.56), 1], -4.0, atol=0.02)
        np.testing.assert_allclose(move[z < face.THROAT[0]], 0.0, atol=1e-3)
        eye = (np.hypot(np.abs(before[:n, 0]) - face.EYE[0], z - face.EYE[1]) < 0.012) & (z > face.EYE[1] - 0.001)
        self.assertTrue(eye.any())
        np.testing.assert_allclose(move[eye & (before[:n, 1] < -0.09)], 0.0, atol=1e-3)

    def test_no_seam_opens_and_hair_goes_along(self):
        rng = np.random.default_rng(2)
        table = np.repeat(np.repeat(rng.normal(0, 3, (7, 7, 3)), 6, 0), 6, 1)[: len(face.ROWS), : len(face.COLUMNS)]
        before, after, n = self.changed(table)
        np.testing.assert_allclose(after[:n, :3], after[n : 2 * n, :3], atol=1e-6)
        table = np.zeros_like(table)
        table[..., 2] = 5.0
        before, after, n = self.changed(table)
        np.testing.assert_allclose(1000 * (after[-4:-1, 2] - before[-4:-1, 2]), 5.0, atol=0.1)
        np.testing.assert_array_equal(after[-1], before[-1])

    def test_only_the_lower_lids_change_without_a_shift(self):
        before, after, _ = self.changed(np.zeros((len(face.ROWS), len(face.COLUMNS), 3)))
        low = face.EYE[1] - (before[:, 2] - 0.03)
        lid = (np.abs(np.abs(before[:, 0]) - face.EYE[0]) < 0.0195) & (low > 0.0015) & (low < 0.020)
        np.testing.assert_array_equal(before[~lid, :3], after[~lid, :3])
        self.assertTrue((after[lid, 2] >= before[lid, 2]).all())
        self.assertGreater((after[lid, 2] - before[lid, 2]).max(), 0.0005)
        # A normal turns only where a triangle beside it has moved.
        _, t, _ = head(0.03)
        beside = np.zeros(len(before), bool)
        beside[t[(before[:, :3] != after[:, :3]).any(1)[t].any(1)]] = True
        np.testing.assert_array_equal(before[~beside], after[~beside])

    def test_a_lower_lid_slides_up_around_the_eye(self):
        angle = np.radians(np.linspace(-80, 60, 141))
        for side in (-1.0, 1.0):
            r = 0.0155
            p = np.column_stack(
                (np.full(141, side * face.EYE[0]), face.BEHIND - r * np.cos(angle), face.EYE[1] + r * np.sin(angle))
            )
            new = p + face.lids(p)
            np.testing.assert_allclose(np.hypot(new[:, 1] - face.BEHIND, new[:, 2] - face.EYE[1]), r, atol=1e-6)
            self.assertGreater(np.diff(new[:, 2]).min(), 0.0)  # nothing folds
            self.assertAlmostEqual((new - p)[:, 2].max(), face.LID, delta=1e-4)
            np.testing.assert_array_equal(new[angle > 0], p[angle > 0])

    def test_the_faces_by_name_stay_within_nature(self):
        if not face.TABLE.exists():
            self.skipTest("no table")
        with np.load(face.TABLE) as every:
            for name in every:
                by = every[name].astype("f8")
                self.assertEqual(by.shape, (len(face.ROWS), len(face.COLUMNS), 3), name)
                self.assertLess(np.linalg.norm(by, axis=-1).max(), 11.0, name)
                # No place moves much faster than the next one, so nothing folds.
                self.assertLess(max(np.abs(np.diff(by, axis=i)).max() for i in (0, 1)), 3.5, name)


if __name__ == "__main__":
    unittest.main()
