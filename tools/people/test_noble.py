"""Checks of a nobleman's clothes on made-up cloth and shoulders, without the
local bake."""

import unittest
from types import SimpleNamespace

import numpy as np
from mesh import unit
from test_hood import round_body
from wardrobe import dress, fur, gilt, hood, last, mantle, textile
from wardrobe.hang import length


class Patch:
    """A flat piece of lining, 200 mm wide and 300 mm high."""

    def __init__(self):
        x, y = np.meshgrid(np.linspace(0.0, 200.0, 41), np.linspace(0.0, 300.0, 61))
        self.flat = np.stack((x, y), -1)
        self.outer = np.stack((x, np.zeros_like(x), y), -1)
        self.inner = self.outer + [0.0, 6.0, 0.0]
        self.normal = np.broadcast_to([0.0, -1.0, 0.0], self.outer.shape)


class Rank(unittest.TestCase):
    def test_what_lies_on_the_coat_of_rank_needs_that_coat(self):
        whole = ["parted-hose", "pointed-shoes", "cotehardie", "hip-belt", "dagged-hood", "mantle"]
        self.assertGreater(dress.spread(whole), dress.spread(["cote", "girdle"]))
        for choices in [
            ["hip-belt"],
            ["mantle"],
            ["dagged-hood"],
            ["cotehardie", "cote"],
            ["cotehardie", "shirt"],
            ["parted-hose", "hose"],
            ["pointed-shoes", "boots"],
        ]:
            with self.subTest(choices=choices), self.assertRaises(ValueError):
                dress.spread(choices)

    def test_a_button_is_metal_and_looks_outwards_on_every_side(self):
        out = unit(np.array([0.3, -0.9, 0.2]))
        at = np.array([10.0, -150.0, 1200.0])
        _, v, faces = gilt.button(at, gilt.frame(out, [0.0, 0.0, 1.0]), 7.0)
        p, n = v[:, :3] * 1000.0, v[:, 4:7]
        self.assertGreater(v[:, 7].min(), 0.3)
        dome = (p - at) @ out > 2.0
        away = unit(p[dome] - at - 1.0 * out)
        self.assertGreater((away * n[dome]).sum(1).min(), 0.0)
        a, b, c = (p[faces[:, k]] for k in range(3))
        facing = np.einsum("ij,ij->i", np.cross(b - a, c - a), n[faces[:, 0]])
        self.assertGreater((facing > -1e-6).mean(), 0.98)

    def test_the_drawing_on_the_silk_goes_on_from_one_repeat_to_the_next(self):
        ink = textile.figure()
        self.assertGreater(ink.mean(), 0.1)
        self.assertLess(ink.mean(), 0.45)
        inside = np.abs(np.diff(ink, axis=0)).max()
        self.assertLessEqual(np.abs(ink[0] - ink[-1]).max(), inside + 1e-6)
        self.assertLessEqual(np.abs(ink[:, 0] - ink[:, -1]).max(), inside + 1e-6)

    def test_the_edge_of_the_hood_is_cut_into_whole_leaves(self):
        x, y = np.meshgrid(np.linspace(0.0, 1040.0, 257), np.linspace(0.0, 236.0, 97))
        chart = hood.leaves(y, np.stack((x, y), -1))
        depth = np.interp(chart[0, :, 0], np.arange(97), y[:, 0])
        self.assertAlmostEqual(depth.min(), 0.0, delta=0.1)
        self.assertLess(depth.max(), hood.DAG + 0.1)
        self.assertGreater(depth.max(), 0.8 * hood.DAG)
        # One leaf for each 52 mm, and all rows above them keep their order.
        low = depth < 0.5 * hood.DAG
        self.assertEqual(np.count_nonzero(low[1:] & ~low[:-1]), 20)
        self.assertTrue((np.diff(chart[..., 0], axis=0) > 0.0).all())
        np.testing.assert_allclose(chart[-1, :, 0], 96.0, atol=1e-6)

    def test_a_hood_lies_on_the_buttons_of_the_coat(self):
        x, z = (k.ravel() for k in np.meshgrid(np.linspace(-60.0, 60.0, 61), np.linspace(1200.0, 1400.0, 101)))
        p = np.column_stack((x, np.full(len(x), -120.0), z))
        n = np.broadcast_to([0.0, -1.0, 0.0], p.shape)
        studs = np.array([[0.0, -126.0, 1300.0]])
        q, _ = hood.buttoned((p, n), studs)
        rise = -(q - p)[:, 1]
        middle = rise[np.hypot(p[:, 0], p[:, 2] - 1300.0) < 3.0]
        self.assertGreater(middle.min(), 6.5)
        self.assertLess(rise[np.abs(p[:, 0]) > 45.0].max(), 0.2)

    def test_a_hood_over_a_mantle_leaves_the_left_sleeve_alone(self):
        turn, z = (k.ravel() for k in np.meshgrid(np.linspace(-np.pi, np.pi, 128), np.linspace(900.0, 1500.0, 61)))
        point = lambda r: np.column_stack((r * np.sin(turn), hood.NECK - r * np.cos(turn), z))
        both = np.concatenate((point(120.0), point(200.0)))
        coat = SimpleNamespace(points=both, sleeve=np.arange(len(both)) >= len(turn))
        _, nodes = hood.net(coat, True)
        left = coat.points[nodes][..., 0] > 1.0
        self.assertFalse(coat.sleeve[nodes][left].any())
        self.assertTrue(coat.sleeve[nodes][~left].any())
        self.assertTrue(coat.sleeve[hood.net(coat)[1]].all())

    def test_every_hair_of_the_fur_stands_on_its_own_root(self):
        patch = Patch()
        rng = np.random.default_rng(3)
        near = np.broadcast_to(np.linspace(1.0, 0.0, 61)[:, None], (61, 41))
        (_, v, faces), chart = fur.hairs(patch, True, 0.05, rng, near=near)
        self.assertEqual(len(v), len(chart))
        self.assertEqual(len(v) // 5 * 3, len(faces))
        root = np.stack((5.0 * chart[:, 1], np.full(len(chart), 6.0), 5.0 * chart[:, 0]), -1)
        self.assertLess(length(v[:, :3] * 1000.0 - root).max(), 1.3 * fur.LONGER * fur.LONG)
        # They grow away from the wool, and thin out as they were told to.
        self.assertGreater((v[4::5, 1] * 1000.0).min(), 5.9)
        self.assertGreater((chart[:, 0] < 30.0).sum(), 2.0 * (chart[:, 0] >= 30.0).sum())

    def test_the_mantle_starts_clear_of_the_wearer_and_as_long_as_its_cloth(self):
        layout = mantle.Layout(16, 12)
        line = mantle.neck(round_body()[0], 0.0)
        self.assertGreater(line[:, 2].min(), 1400.0)
        flat = mantle.pieces(length(np.diff(line, axis=0)).sum(), layout)
        _, start = mantle.spread(line, layout, 120.0)
        for name in layout.names:
            x = start[layout.grid(name)]
            for axis in (0, 1):
                k = length(np.diff(x, axis=axis)) / length(np.diff(flat[name], axis=axis))
                self.assertLess(np.percentile(k, 90.0), 1.15, name)
        near, far = layout.edges()["behind"]
        np.testing.assert_allclose(start[near], start[far], atol=1e-6)

    def test_a_pointed_shoe_is_longer_only_at_the_toes(self):
        plain, point = (last.toe(-10.0, k)[:, 1].min() for k in (0.0, last.POINT))
        self.assertAlmostEqual(plain - point, last.POINT, delta=0.5)
        np.testing.assert_allclose(last.toe(60.0, last.POINT), last.toe(60.0))


if __name__ == "__main__":
    unittest.main()
