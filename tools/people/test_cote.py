"""Pattern and attachment checks using synthetic panels, without the local bake."""

import unittest

import numpy as np
from wardrobe import cote, dress, girdle, tailor
from wardrobe.weave import Weave


class Cote(unittest.TestCase):
    def test_layers_change_the_fit_and_conflicting_slots_are_rejected(self):
        self.assertGreater(dress.spread(["cote", "girdle"]), dress.spread(["shirt"]))
        self.assertEqual(dress.spread(["cote"]), dress.spread(["shirt", "cote"]))
        for choices in [
            ["girdle"],
            ["grey-hose", "hose-left"],
            ["boots", "waxed-boots"],
        ]:
            with self.subTest(choices=choices), self.assertRaises(ValueError):
                dress.spread(choices)

    def test_slit_ends_at_a_shared_simulation_row_and_leaves_linen_intact(self):
        upper = np.zeros((89, tailor.CHEST + 1, 3))
        cut = cote.neckline(upper)
        np.testing.assert_array_equal(upper, 0.0)
        self.assertEqual(len(cut), len(upper) - cote.NECK)
        seam = len(cut) - 1 - cote.SLIT
        self.assertEqual(seam % 4, 0)
        np.testing.assert_array_equal(cut[: seam + 1, 0], cut[: seam + 1, -1])
        self.assertTrue(np.all(cut[seam + 1 :, 0, 0] > cut[seam + 1 :, -1, 0]))

    def test_wool_keeps_a_repeatable_nap_when_the_wearer_moves(self):
        u, v = np.meshgrid(np.arange(60.0), np.arange(100.0))
        uv = np.stack((u, v), -1)
        p = np.stack((u, v + 1050.0, np.zeros_like(u)), -1)
        normal = np.broadcast_to([0.0, 0.0, 1.0], p.shape)
        dye = np.broadcast_to(cote.DYE, p.shape)
        swatch = cote.dye(p, normal, uv, dye)
        np.testing.assert_array_equal(
            swatch, cote.dye(p + [1.0, 0.0, 0.0], normal, uv, dye)
        )
        ratio = swatch / dye
        self.assertGreater(ratio.std(), 0.01)
        self.assertGreater(ratio.min(), 0.55)
        self.assertLess(ratio.max(), 1.55)

    def test_sleeve_support_is_local_and_mirrored(self):
        y = np.linspace(-140.0, 140.0, 301)
        x = np.full_like(y, 184.0)
        h = np.full_like(y, 1190.0)
        p = np.column_stack((x, h, y))
        for side in [np.zeros_like(y), np.ones_like(y)]:
            support = cote.arm_support(p, side, 0.0)
            np.testing.assert_equal(
                support, cote.arm_support(p * [-1, 1, 1], side, 0.0)
            )
            np.testing.assert_equal(cote.arm_support(p * [1, 0.5, 1], side, 0.0), 0.0)
            self.assertLess(abs(np.diff(support)).max(), 0.04)
            self.assertLess(abs(support).max(), 1.0)

    def test_lower_courses_flare_without_a_second_ring_at_the_join(self):
        a, z = np.meshgrid(
            np.linspace(0.0, 2 * np.pi, 129), np.linspace(610.0, 975.0, 73)
        )
        tube = np.stack((195.0 * np.cos(a), 178.0 * np.sin(a), z), axis=-1)
        flare = cote.skirt(tube)
        np.testing.assert_array_equal(flare[cote.EXTRA :], tube)
        np.testing.assert_allclose(flare[:, 0], flare[:, -1], atol=1e-10)
        self.assertTrue((np.diff(flare[:, :, 2], axis=0) > 0).all())
        radius = np.linalg.norm(flare[:, :, :2], axis=2)
        self.assertTrue((np.diff(radius[: cote.EXTRA + 1], axis=0) < 0.0).all())


class Girdle(unittest.TestCase):
    def test_belt_over_a_sloping_waist_has_one_weld_and_transports_its_keeper(self):
        a, z = np.meshgrid(
            np.linspace(0.0, 2 * np.pi, 145), np.arange(962.0, 1036.0, 2.0)
        )
        r = 183.0 - 0.24 * (z - 1001.0)
        waist = np.stack((r * np.cos(a), r * np.sin(a), z), axis=-1)
        pattern = girdle.cut(waist, 0.0)
        nodes = pattern.cloth[0].nodes
        np.testing.assert_array_equal(nodes[:, 0], nodes[:, -1])
        points = pattern.base[nodes]
        radius = np.linalg.norm(points[:, :, [0, 2]], axis=2)
        garment = 183.0 - 0.24 * (points[:, :, 1] - 1001.0)
        self.assertGreater((radius - garment).min(), girdle.THICKNESS)
        np.testing.assert_allclose(points[-1, :, 1] - points[0, :, 1], girdle.WIDTH)

        front = girdle.Front(pattern)
        zeros = np.zeros(len(pattern.base))
        weave = Weave(pattern, pattern.base, zeros, zeros)
        for _, v, t in weave.panel(0, girdle.end(front), 1):
            self.assertTrue(np.isfinite(v).all())
            self.assertLess(t.max(), len(v))
            binding = weave.attachments[-1]
            self.assertEqual(len(v), len(binding))
            self.assertTrue((binding[:, :4] < len(weave.data)).all())
        for layer, v, t in girdle.buckle(front):
            self.assertEqual(layer, ("metal", "lower"))
            self.assertTrue(np.isfinite(v).all())
            self.assertLess(t.max(), len(v))
