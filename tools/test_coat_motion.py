"""Synthetic CPU checks. No renderer, model files or tracing DLL are needed."""
from copy import deepcopy
import unittest

import numpy as np

from check_coat_motion import check_support, footprint, groups, profile, stats, surface, verify_pose


def plane(n=(.6, 0., .8), rough=.4):
    tri = np.zeros((1, 3, 16), '<f4')
    tri[0, :, :3] = [[0., 0., 0.], [1., 0., 0.], [0., 1., 0.]]
    tri[:, :, 3] = rough
    tri[:, :, 4:7] = n
    tri[:, :, 7] = .1
    tri[:, :, 14] = -1.
    return tri


def recorded_profile():
    return dict(mode="Analysis", display=7, temporal=True, samples=1, validation=True,
                filter=False, warmup=0, coverage=0, primary_nee=16, bounce_nee=8, seed=1,
                depth=12, portal=True, power=1, reinhard=True, exposure=float(np.float32(1.65)),
                width=1920, height=1080, elder="fixtures/elder/V01.treegen",
                opaque_response="projected_v1", leaf_normals="surface",
                leaf_response="groove_v1", bark_response="groove_v1")


class CoatMotion(unittest.TestCase):
    def setUp(self):
        self.bary = np.array([[.3, .45, .25]])
        self.shallow = np.array([[.9, 0., -np.sqrt(.19)]])
        self.rim = np.array([[.6, 0., -.8]])

    def test_do_not_flip_normal_towards_viewer(self):
        normal, _, spec, co, zo, reflected = surface(plane(), self.bary, self.shallow)
        np.testing.assert_allclose(normal, [[.6, 0., .8]])
        self.assertTrue(groups(spec, co, zo, reflected)["absent"][0])
        _, _, _, back, _, _ = surface(plane(), self.bary, -self.shallow)
        np.testing.assert_allclose(co, back)

    def test_tail_can_be_lit(self):
        _, _, spec, co, zo, reflected = surface(plane(), self.bary, self.rim)
        np.testing.assert_allclose(co, [.28])
        np.testing.assert_allclose(reflected, [-.352])
        masks = groups(spec, co, zo, reflected)
        self.assertTrue(masks["allowed"][0] and masks["tail"][0])
        self.assertFalse(masks["absent"][0])

    def test_rough_coat_and_steep_normal(self):
        tri = plane(rough=.75)
        normal, _, _, co, zo, _ = surface(tri, self.bary, self.shallow)
        np.testing.assert_allclose(co, zo)
        self.assertGreater(normal[0, 0], .5)
        steep = plane((np.sqrt(.99), 0., .1))
        n, _, _, co, zo, _ = surface(steep, self.bary, self.shallow)
        np.testing.assert_allclose(n, [[0., 0., 1.]])
        np.testing.assert_allclose(co, zo)

    def test_unsupported_materials(self):
        for field, value in ((14, 0.), (11, 1.), (15, .3), (7, np.nan)):
            bad = plane()
            bad[0, 2, field] = value
            with self.assertRaisesRegex(ValueError, "untextured"):
                surface(bad, self.bary, self.shallow)

    def test_skip_ambiguous_cosines(self):
        masks = groups(np.array([.015, .05, .05, .05, .05]),
                       np.array([-.2, -.2, -.0003, .0003, .0004]),
                       np.array([1., .0001, .5, .5, .5]), -np.ones(5))
        self.assertEqual(masks["eligible"].sum(), 3)
        self.assertEqual(masks["absent"].sum(), 0)
        self.assertEqual(masks["allowed"].sum(), 1)

    def test_primary_and_integrated_pixel(self):
        masks = groups(np.array([.1, .1]), np.array([.1, -.1]), np.ones(2), -np.ones(2))
        rgb = np.array([[.1, .2, .1], [0., 0., 0.]])
        check_support(stats(rgb, masks), 0)
        rgb[1, 2] = 1.e-13
        self.assertEqual(stats(rgb, masks)["absent"]["positive"], 1)
        with self.assertRaisesRegex(ValueError, "nonzero gloss"):
            check_support(stats(rgb, masks), 0)
        check_support(stats(rgb, masks), 4)
        for coverage in (0, 4):
            with self.assertRaisesRegex(ValueError, "insufficient"):
                check_support(stats(rgb*0., masks), coverage)

    def test_full_geometry_footprint(self):
        axes = np.array([[0., 0., 1.], [0., 0., -1.], [1., 0., 0.], [0., 1., 0.]])
        mask = footprint(plane()[0], [np.arange(3)], axes, 100, 100)
        self.assertTrue(mask[:51, 49:].all())
        self.assertFalse(mask[60:].any())
        self.assertFalse(mask[:, :40].any())
        axes[0, 2] = -1
        with self.assertRaisesRegex(ValueError, "camera plane"):
            footprint(plane()[0], [np.arange(3)], axes, 100, 100)

    def test_reject_other_profiles(self):
        p = recorded_profile()
        profile(p)
        profile(dict(p, coverage=4))
        for k, v in [("mode", "Reference"), ("display", 0), ("temporal", False),
                     ("validation", False), ("warmup", 1), ("power", 0.), ("seed", 2),
                     ("width", 960), ("coverage", 2), ("coverage", False),
                     ("leaf_normals", "authored"), ("opaque_response", "legacy"),
                     ("leaf_response", "legacy"), ("bark_response", "hard_cutoff")]:
            with self.subTest(k=k, v=v), self.assertRaises(ValueError):
                profile(dict(p, **{k: v}))

    def test_derive_pose_instead_of_trusting_recorded_axes(self):
        t = dict(light=0., wind=.1, rigid=.5)
        step = dict(eye=[0., 0., 0.], aim=[0., 1., 0.], fov=90., time=t)
        frame = dict(step=dict(step, cut=False, gain=None, time=dict(t, camera=0.)),
                     axes=[[0., 0., 0., 1.], [0., 1., 0., 0.], [1., 0., 0., 0.],
                           [0., 0., 1080/1920, 0.]],
                     light=[[-1.15, 5.85, 5., 0.], [7., 0., 0., 0.],
                            [0., 0., 6.1, 0.], [32., 36., 42., 0.]])
        verify_pose(frame, step, 58)
        for key in ("axes", "light"):
            broken = deepcopy(frame)
            broken[key][0][0] += .0002
            with self.assertRaisesRegex(ValueError, key):
                verify_pose(broken, step, 58)
        frame["step"]["time"]["wind"] += .02
        with self.assertRaisesRegex(ValueError, "wind"):
            verify_pose(frame, step, 58)


if __name__ == "__main__":
    unittest.main()
