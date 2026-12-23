"""Checks of the hood and the purse on made-up shoulders, without the local bake."""

import unittest
from dataclasses import replace

import numpy as np
from wardrobe import cote, dress, hood, motion, purse
from wardrobe.hang import length
from wardrobe.tangle import Tangle


def round_body():
    """Shoulders that slope away from a neck with a head on it, as points and
    directions: first the cloth, then the skin."""
    a = np.linspace(0.0, 2.0 * np.pi, 240, endpoint=False)
    way = np.stack((np.sin(a), -np.cos(a)), -1)
    # Half the width, half the depth and the height, from the waist to the neck.
    chest = [(292, 150, 1000), (292, 150, 1160), (290, 146, 1300), (268, 136, 1390)]
    chest += [(215, 122, 1450), (150, 104, 1478), (92, 82, 1492)]
    head = [(64, 64, 1430), (62, 62, 1530), (66, 78, 1570), (76, 98, 1630), (72, 92, 1700), (30, 40, 1755)]
    parts = []
    for rings in (chest, head):
        rings = np.array(rings, float)
        t = np.linspace(0.0, len(rings) - 1.0, 40 * len(rings))
        x, y, z = (np.interp(t, np.arange(len(rings)), k) for k in rings.T)
        p = np.stack((x[:, None] * way[:, 0], y[:, None] * way[:, 1] + 14.0, np.broadcast_to(z[:, None], (len(t), len(a)))), -1)
        n = np.cross(np.gradient(p, axis=1), np.gradient(p, axis=0))
        n /= length(n)[..., None]
        parts.append((p.reshape(-1, 3), n.reshape(-1, 3)))
    return parts


class Hood(unittest.TestCase):
    def setUp(self):
        self.cut = hood.Cut()
        self.whole = hood.Layout()

    def test_every_seam_joins_two_edges_of_one_length(self):
        for layout in (self.whole, self.whole.coarse()):
            flat = hood.pieces(self.cut, layout)
            place = np.concatenate([flat[name].reshape(-1, 2) for name in layout.names])
            for seam, pair in layout.edges().items():
                one, two = (length(np.diff(place[edge], axis=0)).sum() for edge in pair)
                self.assertAlmostEqual(one, two, delta=0.004 * one, msg=seam)

    def test_the_hood_starts_clear_of_itself_and_of_the_wearer(self):
        under = hood.Under(*round_body())
        self.assertAlmostEqual(under.neck, 14.0, delta=4.0)
        for layout in (self.whole, self.whole.coarse()):
            start = hood.raised(self.cut, layout, under)
            self.assertEqual(len(Tangle(layout).find(start)), 0)
            # Few threads are much longer than the cloth allows.
            flat = hood.pieces(self.cut, layout)
            for name in layout.names:
                x = start[layout.grid(name)]
                for axis in (0, 1):
                    k = length(np.diff(x, axis=axis)) / length(np.diff(flat[name], axis=axis))
                    self.assertLess(np.percentile(k, 90.0), 1.2, name)
        # The start is as high as the shoulders of the wearer need it.
        low, high = (under.room(hood.raised(self.cut, layout, under, lift)) for lift in (40.0, 80.0))
        self.assertGreater(high, low + 5.0)
        self.assertGreater(high, hood.GAP)

    def test_the_two_front_edges_do_not_count_as_neighbours_above_the_throat(self):
        layout = self.whole.coarse()
        start = hood.raised(self.cut, layout, hood.Under(*round_body()))
        kept = hood.layers(self.cut, layout, start, 8.0, 16.0)
        left, right = (kept.start[layout.grid(name)] for name in ("left", "right"))
        apart = length(left[:, 0] - right[:, -1])
        self.assertLess(apart[layout.throat], 0.1)
        self.assertGreater(apart[layout.throat + 1 :].min(), 16.0)

    def test_every_open_edge_has_a_hem_and_every_other_edge_a_seam(self):
        layout = replace(self.whole, long=0)
        sewn = np.zeros(layout.count(), bool)
        for pair in layout.edges().values():
            for edge in pair:
                sewn[edge] = True
        seams, hems = hood.borders(layout)
        for name in layout.names:
            grid = layout.grid(name)
            sides = {"left": grid[:, 0], "right": grid[:, -1], "bottom": grid[0], "top": grid[-1]}
            for side, edge in sides.items():
                shut, open_ = np.zeros(len(edge), bool), np.zeros(len(edge), bool)
                for parts, mark in ((seams, shut), (hems, open_)):
                    if (name, side) in parts:
                        first, last = (round(k * (len(edge) - 1)) for k in parts[name, side])
                        mark[first : last + 1] = True
                self.assertTrue((shut | open_).all(), (name, side))
                np.testing.assert_array_equal(shut[1:-1], sewn[edge][1:-1], str((name, side)))

    def test_neighbours_on_the_hood_follow_neighbours_on_the_cote(self):
        worn = motion.Motion.__new__(motion.Motion)
        worn.points, worn.maps = round_body()[0][0][::7], []
        # Round the neck, over the seam behind too, and down over a shoulder.
        a = np.linspace(-1.0, 7.0, 600)
        sizes = ((88, 1540), (130, 1500), (290, 1330))
        rings = [np.stack((r * np.sin(a), 20.0 - r * np.cos(a), 0.0 * a + z), -1) for r, z in sizes]
        t = np.linspace(0.0, 1.0, 300)
        rings.append(np.stack((80.0 + 230.0 * t, 20.0 + 0.0 * t, 1560.0 - 300.0 * t), -1))
        for ring in rings:
            draw = np.zeros((len(ring), 16), np.float32)
            draw[:, :3] = ring / 1000.0
            list(hood.riding([("cloth", draw, None)], worn))
            bound = worn.maps[-1]
            place = worn.place(bound[:, :4], bound[:, 4:])
            step = length(np.diff(ring, axis=0))
            self.assertLess((length(np.diff(place, axis=0)) - 1.6 * step).max(), 2.0)

    def test_the_tail_is_a_closed_tube_without_a_gap_at_its_edges(self):
        flat = hood.pieces(self.cut, self.whole)["tail"]
        bent = np.stack((flat[..., 0], 40.0 * np.sin(flat[..., 0] / 90.0), flat[..., 1]), -1)
        front, back = (v[:, :3].reshape(*flat.shape[:2], 3) * 1000.0 for _, v, _ in hood.tube(bent, flat, np.ones(3), 1))
        for edge in ((0, slice(None)), (-1, slice(None)), (slice(None), -1)):
            np.testing.assert_allclose(front[edge], back[edge], atol=1e-3)
        thick = length(front - back)
        self.assertLess(thick.max(), 2.0 * hood.TUBE + 3.5)
        self.assertGreater(np.median(thick[6:-6, 20:-8]), 1.6 * hood.TUBE)
        for (_, v, t), way in zip(hood.tube(bent, flat, np.ones(3), 1), (1.0, -1.0), strict=True):
            # Both faces look away from each other, also in their triangles.
            p = v[:, :3][t]
            face = np.cross(p[:, 1] - p[:, 0], p[:, 2] - p[:, 0])
            self.assertGreater((np.einsum("ij,ij->i", face, v[t[:, 0], 4:7]) > 0.0).mean(), 0.98)
            middle = v[:, 4:7].reshape(*flat.shape[:2], 3)[8, 40]
            away = (front - back)[8, 40]
            self.assertGreater(way * middle @ away, 0.0)


class Purse(unittest.TestCase):
    def test_the_bag_is_round_in_front_and_closes_at_the_bottom(self):
        p, st = purse.bag()
        self.assertEqual(p.shape[:2], st.shape[:2])
        self.assertLess(abs(np.ptp(p[..., 0]) - 2.0 * purse.WIDE), 4.0)
        self.assertGreater(p[..., 2].max(), 0.9 * purse.DEEP)
        self.assertLess(np.ptp(p[-1, :, 0]), 6.0)
        # The back lies flat on the skirt.
        self.assertGreater(p[..., 2].min(), -4.0)
        np.testing.assert_array_equal(p[:, 0], p[:, -1])

    def test_the_thong_is_the_narrowest_place(self):
        wide, _ = purse.outline(np.linspace(-purse.FRILL, 0.6 * purse.HEIGHT, 60))
        self.assertAlmostEqual(wide.min(), purse.NECK, delta=3.0)


class Riding(unittest.TestCase):
    def test_a_place_in_a_cell_is_found_again(self):
        rng = np.random.default_rng(4)
        square = np.array([[0.0, 0.0, 0.0], [110.0, 4.0, 6.0], [3.0, 5.0, -140.0], [108.0, -9.0, -133.0]])
        cells = np.broadcast_to(square, (50, 4, 3))
        u, v = rng.uniform(0.05, 0.95, (2, 50, 1))
        a, b, c, d = cells.transpose(1, 0, 2)
        points = (a * (1 - u) + b * u) * (1 - v) + (c * (1 - u) + d * u) * v
        share, away = motion.within(cells, points)
        np.testing.assert_allclose(share / 65535.0, np.hstack((u, v)), atol=2e-3)
        self.assertLess(away.max(), 0.2)

    def test_conflicting_or_loose_things_are_rejected(self):
        self.assertEqual({dress.hooded([name]) for name in dress.CHOICES}, {None, *cote.CLOTHS})
        worn = ["cote", "girdle", "purse", "grey-hood"]
        self.assertEqual(dress.spread(worn), dress.spread(["cote"]))
        for choices in (["grey-hood"], ["cote", "purse"], ["cote", "grey-hood", "blue-hood"]):
            with self.subTest(choices=choices), self.assertRaises(ValueError):
                dress.spread(choices)


if __name__ == "__main__":
    unittest.main()
