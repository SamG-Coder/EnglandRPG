"""Links, helmet and collar on synthetic bodies, without the local bake."""

import unittest
from unittest.mock import Mock, patch

import numpy as np
from scipy.spatial import cKDTree
from test_hang import mannequin
from wardrobe import aketon, aventail, bascinet, cut, dress, hang, links, mail, motion, sewn, shirt


def cloth(rows=7, columns=9):
    """A flat piece of mail as it lies on a table."""
    j, i = np.mgrid[0:rows, 0:columns]
    x, y = (i + 0.5 * (j % 2)) * links.ALONG, j * links.ROW
    centre = np.stack((x, y, 0.0 * x), -1).reshape(-1, 3).astype(float)
    along, up = (np.tile(k, (len(centre), 1)) for k in ([links.ALONG, 0.0, 0.0], [0.0, links.ROW, 0.0]))
    pitch = np.full(len(centre), links.ALONG)
    return centre, links.rings(centre, along, up, pitch, (j % 2 > 0).ravel(), 5)


def head():
    """An egg of a head on a neck, with its chin and lower lip."""
    a, z = np.meshgrid(np.linspace(0.0, 2 * np.pi, 361)[:-1], np.linspace(1420.0, 1700.0, 281))
    t = np.clip((z - 1500.0) / 200.0, -0.4, 1.0)
    wide = np.sqrt(np.maximum(1.0 - np.maximum(t - 0.45, 0.0) ** 2 / 0.3026, 0.0))
    wide *= np.interp(z, [1420.0, 1470.0, 1500.0, 1600.0], [0.72, 0.74, 0.86, 1.0])
    front = 1.0 + 0.22 * np.exp(-(((z - 1484.0) / 7.0) ** 2)) + 0.19 * np.exp(-(((z - 1507.0) / 6.0) ** 2))
    y = -104.0 * np.cos(a) * wide * np.where(np.cos(a) > 0, front**np.maximum(np.cos(a), 0.0) ** 6, 1.0)
    p = np.stack((84.0 * np.sin(a) * wide, y, z), -1)
    du, dv = np.gradient(p, axis=1), np.gradient(p, axis=0)
    n = np.cross(du, dv)
    n /= np.linalg.norm(n, axis=-1, keepdims=True) + 1e-9
    return p.reshape(-1, 3), n.reshape(-1, 3)


def wrapped(man, shape, pit):
    """The pieces of a cut bent round the man, before they fall."""
    flat = cut.pieces(shape)
    layout = cut.Layout()
    start = hang.wrap(shape, flat, man, 0.0, pit)
    return sewn.Surface(flat, {name: start[layout.grid(name)] for name in cut.NAMES})


class Links(unittest.TestCase):
    def test_every_link_goes_through_two_above_and_two_below(self):
        centre, (points, _, _) = cloth()
        wire = points[:, : links.STEPS * links.SIDES].reshape(len(points), links.STEPS, links.SIDES, 3).mean(2)

        def through(ring, other):
            """Whether the other wire goes once through this ring."""
            middle = ring.mean(0)
            n = np.linalg.svd(ring - middle)[2][2]
            d = (other - middle) @ n
            e = np.roll(d, -1)
            t = (d / np.where(d == e, 1.0, d - e))[:, None]
            at = other + t * (np.roll(other, -1, 0) - other) - middle
            return ((d * e < 0) & (np.linalg.norm(at, axis=1) < links.RADIUS)).sum() == 1

        t = np.linspace(0.0, 1.0, 9)[:-1, None, None]
        fine = (wire[:, None] * (1 - t) + np.roll(wire, -1, 1)[:, None] * t).reshape(len(wire), -1, 3)
        for k in range(29, 34):
            near = np.flatnonzero(np.linalg.norm(centre - centre[k], axis=1) < 16.0)
            joined = [m for m in near if m != k and through(wire[k], wire[m])]
            rows = np.rint((centre[joined, 1] - centre[k, 1]) / links.ROW).astype(int)
            self.assertEqual(sorted(rows), [-1, -1, 1, 1])
            # The wires lie on each other. None lies in the other.
            tree = cKDTree(fine[k])
            self.assertGreater(min(tree.query(fine[m])[0].min() for m in near if m != k), 0.85 * links.WIRE[1])

    def test_every_link_is_a_closed_ring_with_a_rivet(self):
        _, (points, normals, faces) = cloth(2, 2)
        count = points.shape[1]
        ring = faces[: len(faces) // 4]
        self.assertLess(ring.max(), count)
        body = ring[(ring < links.STEPS * links.SIDES).all(1)]
        edges = np.concatenate((body[:, :2], body[:, 1:], body[:, [2, 0]]))
        there = {tuple(e) for e in edges.tolist()}
        self.assertTrue(all((b, a) in there for a, b in there))
        self.assertEqual(len(ring) - len(body), 5)
        np.testing.assert_allclose(np.linalg.norm(normals, axis=-1), 1.0, atol=1e-6)

    def test_no_link_of_the_shirt_is_missing_or_lies_in_another(self):
        man = mannequin()
        shape = shirt.shape(0.0)
        flat = cut.pieces(shape)
        layout = cut.Layout()
        start = hang.wrap(shape, flat, man, 0.45, shirt.pit(0.0))
        surface = sewn.Surface(flat, {name: start[layout.grid(name)] for name in cut.NAMES})
        place = mail.lattice(surface, shape)
        p = place["point"]
        away = cKDTree(p).query(p, k=5)[0]
        self.assertGreater(away[:, 1].min(), 4.6)
        # Nowhere is there room for one more link, away from the open edges.
        body = (place["arm"] < 0.5) & (p[:, 2] > 760.0) & (p[:, 2] < 1100.0)
        self.assertGreater(body.sum(), 5000)
        self.assertLess(np.percentile(away[body, 4], 99.9), 1.5 * links.ALONG)


class Bascinet(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.skin, cls.normals = head()
        cls.skull, cls.rim, cls.held, cls.places, cls.holes = bascinet.sit(cls.skin)

    def test_the_plate_stands_clear_of_the_head_and_leaves_the_face_open(self):
        skull = self.skull
        metal = skull.metal().ravel() > 0
        plate, out = skull.point.reshape(-1, 3)[metal], skull.normal.reshape(-1, 3)[metal]
        away, k = cKDTree(plate).query(self.skin)
        inside = ((plate[k] - self.skin) * out[k]).sum(1)
        under = self.skin[:, 2] > skull.head.rim + 30.0
        self.assertGreater(inside[under & (away < 60.0)].min(), 6.0)
        eyes = (plate[:, 1] < -40.0) & (np.abs(plate[:, 0]) < 60.0)
        self.assertGreater(plate[eyes, 2].min(), 1600.0)
        self.assertGreater(plate[:, 2].max(), 1735.0)

    def test_the_edge_is_one_outline_with_its_band_and_studs(self):
        point, _, _, _, _, faces = bascinet.skullcap(self.skull, np.zeros((0, 3)))
        self.assertEqual(len(bascinet.loops(faces)), 1)
        self.assertEqual(len(self.places), bascinet.STUDS)
        first, last = self.held
        self.assertTrue((self.places > first).all() and (self.places < last).all())
        seat, _ = self.rim.inside(self.places, np.full(len(self.places), bascinet.STUD))
        self.assertLess(cKDTree(point).query(seat)[0].max(), 2.5)
        # From temple to temple round the neck, alike on both sides.
        np.testing.assert_allclose(seat[:, 0], -seat[::-1, 0], atol=6.0)

    def test_every_place_on_the_helmet_and_its_lining_has_a_direction(self):
        parts = list(bascinet.metal(self.skull, self.rim, self.places, self.holes))
        parts += bascinet.rest(self.skull, self.rim, self.held, self.places, self.holes)
        for _, v, faces in parts:
            used = v[np.unique(faces)]
            self.assertTrue(np.isfinite(used).all())
            np.testing.assert_allclose(np.linalg.norm(used[:, 4:7], axis=1), 1.0, atol=1e-3)

    def test_the_lip_is_found_above_the_chin(self):
        face = aventail.Face(self.skin)
        self.assertAlmostEqual(face.chin, 1484.0, delta=3.0)
        self.assertAlmostEqual(face.lip, 1494.0, delta=6.0)


class Aventail(unittest.TestCase):
    def test_links_let_in_leave_a_whole_net(self):
        net = aventail.Net()
        sizes = np.diff(net.first)
        self.assertEqual(sizes[0], aventail.ROUND)
        self.assertEqual(sizes[-1], aventail.ROUND + 8 * len(aventail.WIDER))
        joined = 0
        for a, b in net.pairs():
            self.assertEqual(len(np.unique(np.r_[a, b])), 2 * len(a))
            np.testing.assert_array_equal(net.row[a], net.row[b] + 1)
            joined += len(a)
        single = (net.left == net.right).sum()
        self.assertEqual(single, 8 * len(aventail.WIDER))
        self.assertEqual(joined, 2 * (net.first[-1] - aventail.ROUND) - single)
        for j in range(aventail.ROWS):
            own = np.arange(*net.first[j : j + 2])
            np.testing.assert_array_equal(np.sort(net.next[own]), own)
            self.assertTrue((np.diff(net.place[j]) > 0.0).all())

    def test_the_sheet_hangs_from_the_helmet_without_tearing(self):
        net = aventail.Net()
        a = np.arange(aventail.ROUND) / aventail.ROUND * 2 * np.pi
        top = np.column_stack((98.0 * np.sin(a), -110.0 * np.cos(a), np.full(len(a), 1490.0)))

        class Floor:
            """Shoulders like a low hill."""

            def under(self, x):
                r = np.hypot(x[:, 0], 1.9 * x[:, 1]) + 1e-6
                z = 1440.0 - 0.0011 * r**2
                n = np.column_stack((0.0022 * x[:, 0], 0.0022 * 1.9**2 * x[:, 1], np.ones(len(x))))
                n /= np.linalg.norm(n, axis=1, keepdims=True)
                return np.column_stack((x[:, :2], z)), n, np.abs(x[:, 2] - z)

        x = aventail.settle(net, top, Floor(), rounds=700)
        np.testing.assert_allclose(x[: aventail.ROUND], top, atol=1e-9)
        apart = np.concatenate([np.linalg.norm(x[one] - x[two], axis=1) for one, two in net.pairs()])
        self.assertLess(np.percentile(apart, 98), 1.03 * links.OPEN)
        self.assertLess(apart.max(), 1.2 * links.OPEN)
        place, n, _ = Floor().under(x)
        self.assertGreater(((x - place) * n).sum(1).min(), 0.6 * aventail.MAIL)
        # It widens over the shoulders and is lowest in front or behind.
        self.assertGreater(np.ptp(x[net.first[-2] :, 0]), 340.0)
        weave = aventail.Weave(aventail.Sheet(net, x))
        maps = weave.attach(net.row, np.concatenate(net.place))
        corners, uv = maps[:, :4].astype(int), maps[:, 4:] / 65535.0
        a, b, c, d = (weave.point[k] for k in corners.T)
        u, v = uv[:, :1], uv[:, 1:]
        there = (a * (1 - u) + b * u) * (1 - v) + (c * (1 - u) + d * u) * v
        self.assertLess(np.percentile(np.linalg.norm(there - x, axis=1), 99), 5.0)


class Coat(unittest.TestCase):
    def test_the_collar_stands_against_the_neck_and_ends_below_the_jaw(self):
        skin, normals = head()
        a = np.linspace(-0.5 * np.pi, 1.5 * np.pi, 97)
        base = np.column_stack((82.0 * np.cos(a), 94.0 * np.sin(a), 1474.0 + 22.0 * np.sin(a)))
        with patch.object(aketon, "Neck") as neck:
            neck.return_value.line.return_value = base
            _, _, _, middle, _, outer, *_ = aketon.standing(Mock(), skin, 0.0)
        away, k = cKDTree(skin).query(middle.reshape(-1, 3))
        self.assertGreater(((middle.reshape(-1, 3) - skin[k]) * normals[k]).sum(1).min(), 4.0)
        # The chin stands out by a finger. The collar does not follow it.
        chin = skin[np.abs(skin[:, 2] - 1484.0) < 1.0, 1].min()
        self.assertGreater(middle[-1, :, 1].min(), chin + 4.0)
        self.assertLess(outer[-1, 0, 2], 1484.0 - 12.0)
        self.assertGreater(np.ptp(middle[:, 48, 2]), 1.5 * np.ptp(middle[:, 0, 2]))


class Shirt(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.man = mannequin()
        cls.shape = mail.shape(cls.man)
        cls.surface = wrapped(cls.man, cls.shape, mail.pit(0.0))
        cls.place = mail.lattice(cls.surface, cls.shape)

    def test_links_cover_body_shoulders_and_sleeves_without_a_hole(self):
        p, arm = self.place["point"], self.place["arm"] > 0.5
        high = p[:, 2] > mail.pit(0.0)
        for name, part in (("sleeves", arm), ("body", ~arm & ~high), ("shoulders", ~arm & high)):
            with self.subTest(part=name):
                self.assertGreater(part.sum(), 2500)
                left, right = (p[part, 0] > 0).sum(), (p[part, 0] < 0).sum()
                self.assertLess(abs(left - right), 0.03 * part.sum())
        tree = cKDTree(p)
        self.assertEqual(len(tree.query_pairs(mail.LEAST)), 0)
        # They may draw back from the open edges, as mail does.
        edge = np.concatenate([self.surface.neck.get(n, self.surface.edge[n]["bottom"]).ravel() for n in cut.NAMES])
        inside = self.surface.list(self.surface.point)[edge > mail.RIM]
        self.assertLessEqual(tree.query(inside)[0].max(), mail.HOLE)

    def test_links_reach_the_four_that_they_go_through(self):
        net = mail.Net(self.surface, self.place, links.ROW)
        p, (a, b) = net.place["point"], net.pairs.T
        self.assertGreater(((net.four >= 0).sum(1) == 4).mean(), 0.95)
        # Here the shoulders have not come down on the man yet.
        low = p[:, 2] < mail.pit(0.0) - 30.0
        a, b = a[low[a] & low[b]], b[low[a] & low[b]]
        self.assertLess(np.percentile(np.linalg.norm(p[a] - p[b], axis=1), 95), 1.03 * links.OPEN)
        self.assertLess((net.place["odd"][a] == net.place["odd"][b]).mean(), 0.06)

    def test_the_coat_has_links_of_its_own_where_it_carries_none_of_the_shirt(self):
        coat = self.surface
        moving = motion.Motion(coat, self.man, motion.looseness(coat, self.man), 4.0)
        middle = coat.point["back"][150, 90]
        gap = np.linalg.norm(self.place["point"] - middle, axis=1) < 45.0
        place = {k: v[~gap] for k, v in self.place.items()}
        seat = mail.held(place, moving)
        more, below = mail.lining(coat, moving, place, seat)
        self.assertEqual(more.keys(), place.keys())
        foot, out = moving.foot(below)
        np.testing.assert_allclose(more["point"], foot + mail.SEAT * out, atol=1e-6)
        own = np.linalg.norm(foot - middle, axis=1) < 60.0
        self.assertGreater(own.sum(), 0.7 * gap.sum())
        spots = coat.list(coat.point)
        spots = spots[np.linalg.norm(spots - middle, axis=1) < 60.0]
        carried = np.concatenate((foot, moving.foot(seat)[0]))
        self.assertLess(cKDTree(carried).query(spots)[0].max(), 1.2 * mail.HOLE)

    def test_a_cuff_beside_the_skirt_gets_no_links_of_its_own(self):
        moving = motion.Motion(self.surface, self.man, motion.looseness(self.surface, self.man), 4.0)
        # This sleeve ends a hand above the wrist, which touches the skirt.
        cuff = (self.place["arm"] == mail.ARMS[0]) & (self.place["edge"] < 120.0)
        short = {k: v[~cuff] for k, v in self.place.items()}
        short["edge"] = short["edge"] - 120.0 * (short["arm"] == mail.ARMS[0])
        skirt = {k: v[cuff] for k, v in self.place.items()}
        skirt.update(point=skirt["point"] + 9.0, arm=0.0 * skirt["arm"], edge=500.0 + skirt["edge"])
        seat = mail.held(short, moving)
        whole = {k: np.concatenate((short[k], skirt[k])) for k in short}
        more, _ = mail.lining(self.surface, moving, whole, seat)
        self.assertGreater(cuff.sum(), 300)
        self.assertFalse((more["arm"] == mail.ARMS[0]).any())

    def test_rows_beside_a_seam_get_one_distance_again(self):
        # The cut lies flat on a table, back under front.
        flat = cut.pieces(self.shape)
        under = {n: 0.0 if n.startswith("front") else 60.0 for n in cut.NAMES}
        points = {n: np.stack((g[..., 0], 0.0 * g[..., 0] + under[n], g[..., 1]), -1) for n, g in flat.items()}
        surface = sewn.Surface(flat, points)
        front = surface.point["front"]
        push = 5.0 * np.sin(np.linspace(0.0, np.pi, 9))[1:-1]
        front[-8:-1, :, 2] -= push[:, None]

        def steps():
            return np.linalg.norm(np.diff(surface.point["front"][-9:, 12:-12], axis=0), axis=-1)

        self.assertGreater((steps().max(0) / steps().min(0)).min(), 1.8)
        mail.even(surface)
        self.assertLess((steps().max(0) / steps().min(0)).max(), 1.1)


class Wearing(unittest.TestCase):
    def test_mail_goes_over_the_padding_and_a_girdle_over_the_mail(self):
        whole = ["aketon", "mail", "girdle", "bascinet"]
        self.assertEqual(dress.spread(whole), dress.ARMOUR)
        self.assertEqual(dress.spread(["aketon"]), dress.ARMOUR)
        for choices in (["mail"], ["bascinet"], ["aketon", "girdle"], ["aketon", "shirt"], ["aketon", "cote"]):
            with self.subTest(choices=choices), self.assertRaises(ValueError):
                dress.spread(choices)

    def test_links_find_their_place_on_the_cloth_that_carries_them(self):
        man = mannequin()
        surface = wrapped(man, shirt.shape(0.0), shirt.pit(0.0))
        moving = motion.Motion(surface, man, motion.looseness(surface, man), 4.0)
        some = [surface.point[n][20:-20:17, 9:-9:13] + 5.0 * surface.normal[n][20:-20:17, 9:-9:13] for n in ("front", "left")]
        points = np.concatenate([s.reshape(-1, 3) for s in some])
        sleeve = np.repeat([False, True], [some[0][..., 0].size, some[1][..., 0].size])
        maps = moving.seat(points, sleeve)
        u, v = (maps[:, 4:] / 65535.0).T[..., None]
        a, b, c, d = (moving.points[k] for k in maps[:, :4].astype(int).T)
        there = (a * (1 - u) + b * u) * (1 - v) + (c * (1 - u) + d * u) * v
        self.assertLess(np.linalg.norm(there - points, axis=1).max(), 7.5)


if __name__ == "__main__":
    unittest.main()
