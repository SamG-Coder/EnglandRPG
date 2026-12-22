"""Small scalar and mesh contracts, without a model pack or NVIDIA runtime."""

import json
import math
import struct
import tempfile
import unittest
from pathlib import Path

import numpy as np
from exterior import HAIR, LOCAL_MAP, SKIN, STRAND_SLACK, mapped_skin, needed, read, tubes
from prepare import prepare
from review import write
from rig.steps import bearing, heading, rotation, schedule, support
from wardrobe.panels import Pattern, refine_grid
from wardrobe.seams import running

from footing import heights, patches


class Weave(unittest.TestCase):
    def test_cuffs_share_the_same_interpolation_nodes_at_a_join(self):
        from wardrobe.weave import Grid, stations

        rows = stations(18, 4, (10,))
        ids = np.arange(3 * len(rows)).reshape(len(rows), 3)
        panel = Grid(ids, rows, np.array([0, 4, 8]), False)
        sample = panel.coordinates(np.array([9.0, 10.0, 11.0]), np.array([0.0, 0.0, 0.0]))
        self.assertEqual(sample.shape, (3, 6))
        self.assertEqual(sample[0, 2], sample[1, 0])
        self.assertEqual(sample[1, 5], 0)
        self.assertEqual(sample[1, 0], sample[2, 0])

    def test_stitches_carry_grain_coordinates_through_each_section(self):
        points = np.array([[0.0, 0.0, 0.0], [30.0, 0.0, 0.0], [60.0, 0.0, 0.0]])
        normals = np.tile([0.0, 1.0, 0.0], (3, 1))
        chart = np.column_stack((np.ones(3), np.arange(3)))
        (_, v, _), uv = running(points, normals, [0.4, 0.4, 0.4], chart=chart)
        self.assertEqual(len(uv), len(v))
        self.assertTrue((np.ptp(uv.reshape(-1, 7, 2), axis=1) == 0.0).all())
        np.testing.assert_allclose(uv[:, 0], 1.0)


class Walking(unittest.TestCase):
    def test_heel_and_ball_touch_the_slope_after_rotating_around_a_local_pivot(self):
        xy = np.array([[-1.0, -1.0], [1.0, -1.0], [1.0, 1.0], [-1.0, 1.0]])
        ground = np.column_stack((xy, 0.11 * xy[:, 1] - 0.039 * xy[:, 0]))
        faces = ground[[[0, 1, 2], [0, 2, 3]]]
        sole = np.array([[x, y, -0.011] for x in (0.059, 0.115) for y in (-0.135, 0.055)])
        shift, mat, spread = support(
            faces, np.zeros(3), np.eye(2), sole, np.array([0.087, 0.010, 0.0]), 0.55
        )
        p = sole @ mat.T + shift
        gap = p[:, 2] - heights(faces, p[:, :2])
        self.assertAlmostEqual(float(gap.min()), -0.0008, places=6)
        self.assertLess(spread, 0.0006)
        np.testing.assert_allclose(mat.T @ mat, rotation(0.0, 0.0), atol=1e-6)

    def test_feet_turn_out_and_meet_the_slope_from_the_first_moment(self):
        corners = np.array([[-4.0, -4.0], [4.0, -4.0], [4.0, 4.0], [-4.0, 4.0]])
        slope = np.array([0.05, -0.08])
        ground = np.zeros((4, 16), "<f4")
        ground[:, :3] = np.column_stack((corners, corners @ slope))
        faces = np.array([[0, 1, 2], [0, 2, 3]], "<u4")
        x, y = np.meshgrid(np.linspace(0.047, 0.127, 5), np.linspace(-0.19, 0.055, 12))
        sole = np.column_stack((x.ravel(), y.ravel(), np.full(x.size, -0.011)))
        with tempfile.TemporaryDirectory() as tmp:
            scene = Path(tmp) / "scene.json"
            part = dict(name="Ground | slope", triangles=2)
            scene.write_text(json.dumps(dict(vertices=4, triangles=2, parts=[part])))
            scene.with_suffix(".bin").write_bytes(ground.tobytes() + faces.tobytes())
            both = np.vstack((sole * [-1, 1, 1], sole))
            plan = schedule(scene, [0.0, 0.0, 0.0], 0.4, both, 0.0146)
        self.assertEqual([c["leg"] for c in plan["stance"]], [0, 1])
        rot = heading(0.4)[:2, :2].T
        for c in plan["stance"] + plan["steps"]:
            side = 2 * c["leg"] - 1
            self.assertTrue(0.07 < c["turn"] * side < 0.16)
            middle = np.array([0.087 * side, 0.010, 0.0])
            p = middle + (sole * [side, 1, 1] - middle) @ heading(c["turn"]).T
            p = p @ np.array(c["basis"]) + c["translation"]
            gap = p[:, 2] - p[:, :2] @ rot @ slope
            self.assertAlmostEqual(float(gap.min()), -0.0008, places=5)
            self.assertLess(float(gap.max()), 0.0005)
        self.assertNotEqual(bearing(0.0146), bearing(-0.0354))


class Import(unittest.TestCase):
    def test_invalid_input_never_publishes_a_fitting(self):
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            source = root / "bad.hge"
            source.write_bytes(b"HGE2")
            dest = root / "fitting"
            with self.assertRaises(ValueError):
                prepare(source, root / "scene.json", dest, (0.0, 0.0), 0.0)
            self.assertFalse(dest.exists())
            dest.mkdir()
            with self.assertRaises(FileExistsError):
                prepare(source, root / "scene.json", dest, (0.0, 0.0), 0.0)

    def test_missing_layer_and_redacted_index(self):
        with tempfile.TemporaryDirectory() as tmp:
            p = Path(tmp) / "bad.hge"
            for tag, layer, expected in [
                (0, SKIN, "protected"),
                (10, 0, "shell"),
                (7, HAIR, "Truncated"),
            ]:
                v = np.zeros((3, 12), dtype="<f4")
                v[:, 3] = tag
                p.write_bytes(
                    struct.pack("<4sIIf4I", b"HGE2", 42, 1, 0.0, layer, 3, 3, 0)
                    + v.tobytes()
                    + struct.pack("<3I", 0, 1, 2)
                )
                with self.assertRaisesRegex(ValueError, expected):
                    list(read(p))

    def test_map_seam_does_not_leak_into_plain_triangles(self):
        uv = np.array([[0.1, 0.1], [0.2, 0.1], [0.1, 0.2], [-1.0, -1.0]])
        points = np.zeros((4, 16))
        points[:, 0] = np.arange(4)
        points[:, 14] = -1
        faces = np.array([[0, 1, 2], [1, 3, 2]])
        v, t = mapped_skin(points, faces, uv)
        np.testing.assert_equal(v[t, 0], faces)
        np.testing.assert_equal(v[t, 14], [[LOCAL_MAP] * 3, [-1] * 3])

    def test_separate_strand_does_not_reuse_previous_frame(self):
        v = np.zeros((8, 12))
        v[:, 1] = [0, 0, 0.02, 0.02, 0, 0, 0.02, 0.02]
        v[4:, 0] = 0.1
        v[:, 5] = 1
        v[:, 7] = np.tile([0.00005, -0.00005], 4)
        faces = np.array([[0, 1, 2], [2, 1, 3], [4, 5, 6], [6, 5, 7]])
        a, t = tubes(v, faces)
        self.assertEqual(t.shape, (12, 3))
        np.testing.assert_allclose(a[:6, 4:7], a[6:, 4:7], atol=1.0e-6)
        self.assertLess(t[:6].max(), 6)
        self.assertGreaterEqual(t[6:].min(), 6)

    def test_strands_only_lose_points_on_straight_stretches(self):
        turn = np.linspace(0, 6, 12)
        curl = np.column_stack((np.sin(turn), turn * 3, np.cos(turn))) * 0.003
        down = np.column_stack((np.full(6, 0.1), np.linspace(0, 0.003, 6), np.zeros(6)))
        down[2, 0] += 0.5 * STRAND_SLACK
        centres = np.vstack((curl, down, curl + [0.2, 0, 0]))
        more = np.ones(30, bool)
        more[[11, 17, 29]] = False
        keep = needed(centres, more)
        self.assertEqual([keep[a:b].sum() for a, b in ((0, 12), (12, 18), (18, 30))], [12, 2, 12])
        v = np.zeros((60, 12))
        v[:, :3] = centres.repeat(2, axis=0)
        v[:, 5], v[:, 7] = 1, np.tile([0.00005, -0.00005], 30)
        faces = (np.flatnonzero(more)[:, None] * 2 + [0, 1, 2, 2, 1, 3]).reshape(-1, 3)
        a, t = tubes(v, faces)
        self.assertEqual((len(a), len(t)), (3 * 26, 6 * 23))
        # Every piece still joins two rings of the same strand.
        rings = a[:, :3].reshape(-1, 3, 3).mean(1)
        ends = t.reshape(-1, 18) // 3
        length = np.linalg.norm(rings[ends.max(1)] - rings[ends.min(1)], axis=1)
        self.assertLess(length.max(), 0.006)


class Fitting(unittest.TestCase):
    def test_terrain_must_support_all_points(self):
        ground = np.array([[[0.0, 0.0, 1.0], [1.0, 0.0, 3.0], [0.0, 1.0, 4.0]]])
        np.testing.assert_allclose(heights(ground, np.array([[0.5, 0.4], [0.0, 0.0]])), [3.2, 1.0])
        with self.assertRaises(ValueError):
            heights(ground, np.array([[0.7, 0.7]]))
        sole = np.array([[x, y, 0.0] for x in (-0.1, 0.1) for y in (-0.11, 0.05)])
        self.assertEqual([len(p) for p in patches(sole, math.pi / 2)], [1] * 4)

    def test_paired_panel_boundaries_survive_subdivision(self):
        a = np.array([[[0.0, 0.0, 0.0], [1.0, 0.0, 0.0]], [[0.0, 1.0, 0.0], [1.0, 1.0, 0.0]]])
        pattern = Pattern()
        pattern.add(a, 1, 1)
        pattern.add(a + np.array([1.0, 0.0, 0.0]), 1, 1)
        pattern.sew()
        self.assertEqual(len(pattern.base), 6)
        left, right = [refine_grid(pattern.base[p.nodes], 3) for p in pattern.cloth]
        np.testing.assert_equal(left[:, -1], right[:, 0])

    def test_stitches_have_outward_normals(self):
        p = np.array([[0.0, 0.0, 0.0], [10.0, 0.0, 0.0], [21.0, 0.0, 0.0]])
        _, v, t = running(p, np.tile([0.0, 1.0, 0.0], (len(p), 1)), [0.6, 0.5, 0.4])
        a, b, c = v[t, :3].transpose(1, 0, 2)
        n = v[t, 4:7].mean(1)
        self.assertTrue(((np.cross(b - a, c - a) * n).sum(1) > 0).all())

    def test_review_has_two_distinct_true_profiles(self):
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            write(root, dict(origin=[1.0, 2.0, 3.0], yaw=0.0), 0.0, duration=3)
            route = json.loads((root / "standing-route.json").read_text())
            self.assertEqual([i for i, p in enumerate(route) if p["cut"]], [0, 3, 6, 9])
            left, right = (np.subtract(route[i]["eye"], route[i]["aim"]) for i in (3, 9))
            self.assertGreater(left[0], 0)
            np.testing.assert_allclose(left, -right, atol=1.0e-6)
            self.assertAlmostEqual(left[1], 0.0)
            self.assertEqual((root / "standing-keys.txt").read_text(), "2,5,8,11")


if __name__ == "__main__":
    unittest.main()
