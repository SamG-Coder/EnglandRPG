import json
import tempfile
import unittest
from pathlib import Path

import fair
import numpy as np
import woman
from skin import HEAD, HEIGHT, SIDE

W, H = 256, 2048


def brown_woman(folder, seed=700_122):
    """A head and a neck of brown skin with a freckled map, as light.py writes
    them. The face is darker than the neck."""
    row, col = np.mgrid[0:1000:12, 100:924:12].astype(float)
    row, col = row.ravel(), col.ravel()
    a = (col - 512) / 412 * 1.4
    v = np.zeros((2 * len(row), 16), "<f4")
    head, neck = v[: len(row)], v[len(row) :]
    z = 1.531 + (row - 309) * 0.000345
    head[:, :3] = np.column_stack((0.075 * np.sin(a), -0.12 * np.cos(a), z))
    head[:, 8:11] = 1.00, 0.40, 0.27
    head[:, 12:15] = np.column_stack((col / SIDE, row / HEIGHT, 0 * row - 3))
    neck[:, :3] = np.column_stack((0.055 * np.sin(a), -0.06 * np.cos(a), 1.30 + 0.12 * row / 1000))
    neck[:, 8:11] = 0.56, 0.27, 0.20
    neck[:, 12:15] = 9e6, 9e6, -1
    v[:, :3] += [0, 0, -0.112]
    t = np.arange(len(v) - len(v) % 3, dtype="<u4").reshape(-1, 3)
    sheet = np.full((3, H, W, 4), 188, "u1")
    sheet[0, 40:230:9, 30:220:9, :3] = 150, 130, 110
    sheet[0, HEAD * H // HEIGHT : 1280 * H // HEIGHT, :, :3] = 7, 8, 9
    with (folder / f"english-{seed}.maps").open("wb") as f:
        np.array([W, H], "<u4").tofile(f)
        sheet.tofile(f)
    with (folder / "body-near.bin").open("wb") as f:
        v.tofile(f)
        t.tofile(f)
    body = dict(slot="body", asset="body-near", vertices=len(v), sections=[dict(layer="skin", triangles=len(t))])
    (folder / "resident.json").write_text(json.dumps(dict(items=[body], motion=dict(stature=-0.112))))


class Fair(unittest.TestCase):
    def painted(self, who):
        with tempfile.TemporaryDirectory() as name:
            folder = Path(name)
            brown_woman(folder)
            before = fair.paper(folder / "english-700122.maps")
            fair.paint(folder, who)
            after = fair.paper(folder / "english-700122.maps")
            _, _, v, own = fair.body(folder)[0]
            return before, after, fair.measured(folder), v[own]

    def test_brown_skin_becomes_fair_and_the_face_agrees_with_the_neck(self):
        for who in (woman.MAID, woman.MATRON):
            skin = self.painted(who)[2]
            for place in ("brow", "cheek", "chest"):
                self.assertGreaterEqual(round(fair.typology(skin[place])), 41, place)
            self.assertLess(abs(skin["brow"][0] - skin["chest"][0]), 6)
            self.assertLess(abs(skin["brow"][0] - skin["cheek"][0]), 5)

    def test_the_breast_has_a_chart_of_its_own_and_the_tone_of_the_neck(self):
        with tempfile.TemporaryDirectory() as name:
            folder = Path(name)
            brown_woman(folder)
            _, raw, v, _ = fair.body(folder)[0]
            low = np.flatnonzero(v[:, 14] == -1)
            # As the skin of the face with far more melanin and blood.
            v[low, 8:11] = v[0, 8:11] * fair.rgb(np.array([[0.6, 0.5, 0.0]]))
            v[low, 12] = 0.1 + 0.8 * (v[low, 0] + 0.055) / 0.11
            v[low, 13] = 0.66 + 0.25 * (v[low, 2] - v[low, 2].min())
            v[low, 14] = -3
            fair.replaced(folder / "body-near.bin", raw)
            fair.paint(folder, woman.MAID)
            skin = fair.measured(folder)
        self.assertLess(abs(skin["chest"][0] - skin["brow"][0]), 5)
        self.assertLess(abs(skin["chest"][1] - skin["brow"][1]), 5)

    def test_her_cheeks_are_redder_than_her_brow(self):
        skin = self.painted(woman.MAID)[2]
        self.assertGreater(skin["cheek"][1], skin["brow"][1] + 1)

    def test_only_the_marks_that_she_keeps_are_left(self):
        before, after, _, _ = self.painted(woman.MAID)
        spot, beside = (112, 129), (112, 125)
        depth = [abs(sheet[spot][0] - sheet[beside][0]) for _, _, sheet in (before, after)]
        self.assertLess(depth[1], 0.45 * depth[0])

    def test_lips_are_a_soft_red(self):
        _, after, _, v = self.painted(woman.MAID)
        d = fair.densities(v, after[2])
        lip = np.hypot((v[:, 13] * HEIGHT - 309) / 12, (v[:, 12] * SIDE - 512) / 60) < 1
        red, green, blue = np.median(fair.rgb(d[lip]), axis=0)
        self.assertGreater(red, 2.0 * green)
        self.assertGreater(green, blue)

    def test_an_iris_takes_its_colour_and_the_pupil_stays_dark(self):
        eyes = np.zeros((64, 256, 4), "u1")
        eyes[..., :3] = 60
        x, y = (np.arange(256) * 4 + 2) % 512 - 256, np.arange(64) * 4 + 2 - 128
        away = np.hypot(*np.meshgrid(x, y))
        eyes[away < 22, :3] = 1
        before = eyes.copy()
        fair.tinted(eyes, (0.03, 0.06, 0.09))
        iris = np.median(fair.linear(eyes[(away > 54) & (away < 70), :3]), axis=0)
        np.testing.assert_allclose(iris, (0.03, 0.06, 0.09), atol=0.004)
        for same in (away < 20, away > 88):
            np.testing.assert_array_equal(eyes[same], before[same])

    def test_the_eyes_in_the_same_map_stay(self):
        before, after, _, _ = self.painted(woman.WIFE)
        eyes = np.s_[0, HEAD * H // HEIGHT : 1280 * H // HEIGHT]
        self.assertTrue((after[1][eyes][..., :3] == [7, 8, 9]).all())


if __name__ == "__main__":
    unittest.main()
