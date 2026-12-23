"""Pattern and attachment checks using synthetic panels, without the local bake."""

import unittest

import numpy as np
from wardrobe import cote, cut, dress, girdle, motion, shirt
from wardrobe.cut import Layout
from wardrobe.weave import Weave


class Cote(unittest.TestCase):
    def test_layers_change_the_fit_and_conflicting_slots_are_rejected(self):
        self.assertGreater(dress.spread(["cote", "girdle"]), dress.spread(["shirt"]))
        self.assertEqual(dress.spread(["cote"]), dress.spread(["shirt", "cote"]))
        self.assertEqual(dress.spread(["cote", "girdle"]), dress.spread(["russet-cote", "girdle"]))
        self.assertEqual({dress.woollen([name]) for name in dress.CHOICES}, {None, *cote.CLOTHS})
        for choices in [
            ["girdle"],
            ["grey-hose", "hose-left"],
            ["boots", "waxed-boots"],
            ["cote", "russet-cote"],
        ]:
            with self.subTest(choices=choices), self.assertRaises(ValueError):
                dress.spread(choices)

    def test_a_sleeve_beside_the_body_gets_room_and_the_rest_keeps_its_distance(self):
        worn = motion.Motion.__new__(motion.Motion)
        # The side of the body, then a sleeve that comes near it at the elbow.
        heights = np.arange(900.0, 1400.0, 100.0)
        flank = np.stack((np.full(5, 180.0), np.zeros(5), heights), -1)
        sleeve = flank + np.array([90.0, 90.0, 20.0, 90.0, 20.0])[:, None] * [1.0, 0.0, 0.0]
        worn.points = np.concatenate((flank, sleeve))
        worn.sleeve = np.arange(10) >= 5
        worn.clear, worn.sag = np.full(10, 8.5), np.full(10, 20.0)
        worn.clear[2] = 3.0
        worn.make_room()
        np.testing.assert_allclose(worn.clear, [8.5, 8.5, 3.0, 8.5, 4.5, 8.5, 8.5, 4.5, 8.5, 4.5])
        np.testing.assert_allclose(worn.sag, [20.0] * 5 + [9.0] * 5)

    def test_slit_starts_and_ends_on_nodes_of_every_grid(self):
        drape = Layout()
        for layout in (motion.LIVE, Layout(24, 12, 12, 32), Layout(48, 24, 24, 48)):
            step = drape.yoke // layout.yoke
            self.assertEqual(tuple(step * k for k in layout.slit()), drape.slit())
            low, top = layout.slit()
            left = layout.grid("front-left")[:, 0]
            right = layout.grid("front-right")[:, -1]
            group = dict(zip(*layout.sewn()[::-1], strict=True))
            shut = [group.get(a, -1) == group.get(b, -2) for a, b in zip(left, right, strict=True)]
            self.assertTrue(all(shut[: low + 1]))
            self.assertFalse(any(shut[low + 1 :]))
            self.assertLess(low, top)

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

    def test_both_halves_of_the_cut_mirror_each_other(self):
        for shape in (shirt.shape(12.0), cote.shape(-35.0, True)):
            piece = cut.pieces(shape)
            for one, two in (("front-left", "front-right"), ("back-right", "back-left"), ("left", "right")):
                other = piece[two][:, ::-1] * [-1.0, 1.0]
                np.testing.assert_allclose(piece[one], other, atol=0.02)

    def test_the_skirt_opens_from_its_gores_with_a_level_hem(self):
        shape = cote.shape(0.0, True)
        depth, _, grow = cut.courses(shape)
        for gores in cut.GORES.values():
            skirt = cut.trunk(shape, gores)
            run = np.linalg.norm(np.diff(skirt, axis=0), axis=2)
            below = depth[:-1] < -shape.flare
            # Threads down the skirt have one length, so its hem hangs level.
            # The flat piece never folds over itself where the skirt begins.
            np.testing.assert_allclose(run[below].sum(0), run[below].sum(0)[0], rtol=1e-3)
            self.assertLess(run.max(), 1.04 * run.min())
            width = np.linalg.norm(np.diff(skirt, axis=1), axis=2).sum(1) / 2
            np.testing.assert_allclose(width[0], shape.hem, rtol=0.006)
            np.testing.assert_allclose(width[-1], shape.chest, rtol=0.001)
            waist = np.searchsorted(depth, -shape.flare)
            self.assertTrue((np.diff(width[: waist + 1]) < 0.0).all())
            self.assertLess(np.abs(np.diff(width, 2)).max(), 0.05 * shape.hem)
            # Most of the spare width comes in at the gores, and nowhere is
            # any taken away.
            u = np.linspace(-1.0, 1.0, 401)
            opened = np.gradient(cut.spread(u, gores), u)
            self.assertGreater(opened.min(), 0.0)
            near = np.abs(u[:, None] - np.array(gores)).min(1) < 0.1
            self.assertGreater(opened[near].mean(), 3.0 * opened[~near].mean())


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
