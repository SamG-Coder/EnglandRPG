"""Checks of the change from a man to a woman on made-up bodies, without an
export."""

import tempfile
import unittest
from pathlib import Path

import cover
import numpy as np
import plaits
import woman
from rig import stance
from scipy.spatial import cKDTree
from wardrobe import cut, hang, kirtle


def tube(half, low, high, middle=(0.0, 0.0), step=6.0):
    """An upright tube with an oval section, as points and directions."""
    a = np.linspace(0, 2 * np.pi, 96, endpoint=False)
    z = np.arange(low, high, step)
    way = np.stack((np.cos(a), np.sin(a)), -1)
    p = np.zeros((len(z), len(a), 3))
    p[..., :2] = way * half + middle
    p[..., 2] = z[:, None]
    n = np.zeros_like(p)
    n[..., :2] = way / half
    n /= np.linalg.norm(n, axis=-1, keepdims=True)
    return p.reshape(-1, 3), n.reshape(-1, 3)


def man():
    """Trunk, legs, arms and head in the places that the warp asks for."""
    parts = [tube((150.0, 110.0), 760, 1440), tube((60.0, 60.0), 1430, 1520)]
    parts.append(tube((75.0, 95.0), 1500, 1750))
    for s in (-1, 1):
        parts.append(tube((60.0, 70.0), 60, 770, (87.0 * s, 0.0)))
        parts.append(tube((40.0, 40.0), 700, 1400, (225.0 * s, 0.0)))
    return [np.concatenate(k) for k in zip(*parts, strict=True)]


class Woman(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.skin, cls.way = man()
        cls.shape = woman.Shape(woman.ELLEN, cls.skin, 0.0)

    def test_every_woman_is_known_by_her_seed_and_no_man_is(self):
        for name, it in woman.WOMEN.items():
            self.assertIs(woman.known(it.seed), it, name)
        self.assertIsNone(woman.known(163_795))

    def test_no_hip_reaches_the_place_where_the_pose_lets_an_arm_begin(self):
        linen = 5.0
        for name, her in woman.WOMEN.items():
            for level, half, _, _ in her.trunk:
                if half is None or not 800 <= level <= 1140:
                    continue
                limit = np.interp(level, [800, 940, 996, 1090, 1148], [191.7, 187.0, 176.0, 169.0, 173.0])
                with self.subTest(name, level=level):
                    self.assertLess(stance.aside(half + linen, level, her.inset), limit)

    def test_both_sides_of_her_are_alike(self):
        flip = np.array([-1.0, 1.0, 1.0])
        one, two = self.shape(self.skin), self.shape(self.skin * flip) * flip
        self.assertLess(np.abs(one - two).max(), 1e-4)

    def test_her_soles_stay_on_the_ground_and_her_head_goes_down_with_her(self):
        low = self.shape(np.array([[87.0, 0.0, 0.0], [87.0, 0.0, 30.0]]))
        self.assertLess(np.abs(low[:, 2] - [0.0, 30.0]).max(), 1.0)
        top = self.shape(np.array([[0.0, -20.0, 1532.0]]))
        self.assertAlmostEqual(top[0, 2], 1532.0 + woman.ELLEN.stature, delta=6.0)

    def test_the_wrist_stays_and_shoulder_and_elbow_come_in(self):
        joints = np.array([[246.0, -14.0, 854.0], [220.0, 16.0, 1111.0]])
        now = self.shape(joints)[:, 0]
        self.assertLess(np.abs(now - [246.0, 220.0 - woman.ELLEN.inset[1]]).max(), 1.5)

    def test_her_shoulders_fall_away_from_a_slender_neck(self):
        fall, wide, _ = woman.ELLEN.neck
        some = np.array([[50.0, 10.0, 1490.0], [150.0, 10.0, 1452.0], [30.0, -95.0, 1500.0]])
        now = self.shape._neck(some, some[:, 2])
        self.assertAlmostEqual(now[0, 0], 50.0 * (1 - wide), delta=0.5)
        self.assertAlmostEqual(now[1, 2], 1452.0 - fall, delta=0.5)
        # The chin belongs to the face.
        self.assertLess(np.abs(now[2] - some[2]).max(), 0.01)

    def test_the_sides_of_her_head_do_not_sink_with_the_shoulders(self):
        # The ear and the cheekbone lie as high as the bridge of the nose.
        level = np.arange(1530.0, 1700.0, 10.0)
        rows = np.zeros((len(level), 3))
        rows[:, 2] = level
        beside = self.shape._neck(rows + [70.0, 0.0, 0.0], level)
        np.testing.assert_allclose(beside[:, 2], level, atol=1e-6)
        way = self.shape._neck(np.column_stack((np.full(60, 55.0), np.zeros(60), np.linspace(1400, 1540, 60))), np.linspace(1400, 1540, 60))
        self.assertGreater(np.diff(way[:, 2]).min(), 0.0)

    def test_a_face_is_widest_at_the_cheekbones_and_runs_in_from_there(self):
        for name, her in woman.WOMEN.items():
            half = {z: row[1] for z, row in her.outline if row[1] is not None and z <= 1590}
            levels = sorted(half, reverse=True)
            with self.subTest(name):
                self.assertTrue((np.diff([half[z] for z in levels]) < 0).all())
                self.assertLess(half[1530], 0.90 * half[1590])

    def test_a_womans_brow_is_slender_and_keeps_its_line(self):
        rng = np.random.default_rng(4)
        x, off = rng.uniform(12, 50, 900), rng.normal(0, 3.5, 900)
        q = np.repeat(np.stack((x, np.full(900, -100.0), 1617 + 0.05 * x + off), 1), 6, axis=0)
        q[:, 2] += np.tile([0.0, 0.0, 0.0, 0.2, 0.2, 0.2], 900)
        t = (np.array([[0, 1, 3], [1, 4, 3]]) + 6 * np.arange(900)[:, None, None]).reshape(-1, 3)
        left = np.unique(woman.slender(q, t, 0.0)[::2, 0] // 6)
        self.assertLess(len(left), 690)
        self.assertGreater(len(left), 380)
        self.assertLess(np.abs(off[left]).max(), 5.0)

    def test_a_line_on_the_forehead_goes_and_the_mouth_stays(self):
        x, z = np.meshgrid(np.arange(-60.0, 60.0, 0.6), np.arange(1530.0, 1700.0, 0.6))
        flat = np.column_stack((x.ravel(), np.full(x.size, -100.0), z.ravel()))
        lined = flat.copy()
        lined[:, 1] += np.exp(-(((flat[:, 2] - 1655.0) / 2.2) ** 2))
        now, share = woman.rested(lined, 0.0)
        there = (np.abs(flat[:, 2] - 1655.0) < 8) & (np.abs(flat[:, 0]) < 45)
        self.assertLess(np.ptp(now[there, 1]), 0.40 * np.ptp(lined[there, 1]))
        mouth = (np.abs(flat[:, 0]) < 15) & (flat[:, 2] < 1580)
        self.assertEqual(share[mouth].sum(), 0.0)

    def test_a_brow_loses_its_last_hairs_and_no_others(self):
        # Two hairs of three points each, one of them beyond the end.
        x = np.array([30.0, 31.0, 32.0, 53.0, 54.0, 55.0]).repeat(2)
        q = np.column_stack((x, 0 * x, 0 * x))
        k = np.array([0, 2, 6, 8])[:, None] + np.array([0, 1, 2, 2, 1, 3])
        left = woman.short_tail(q, k.reshape(-1, 3))
        np.testing.assert_array_equal(left, k[:2].reshape(-1, 3))

    def test_directions_stay_at_right_angles_to_the_skin(self):
        some = self.skin[(self.skin[:, 2] > 900) & (self.skin[:, 2] < 1300)][::97]
        n = self.way[(self.skin[:, 2] > 900) & (self.skin[:, 2] < 1300)][::97]
        out = self.shape.turn(some, n)
        along = np.cross(n, [0.0, 0.0, 1.0])
        way = self.shape(some + 0.5 * along) - self.shape(some - 0.5 * along)
        way /= np.linalg.norm(way, axis=1, keepdims=True)
        self.assertLess(np.abs((out * way).sum(1)).max(), 0.02)


class Cover(unittest.TestCase):
    def setUp(self):
        self.skin, self.way = tube((140.0, 105.0), 300, 1460)
        arm = np.zeros(len(self.skin))
        self.v, self.n, self.t, self.hidden = cover.make(self.skin, self.way, arm, 0.0)

    def test_no_skin_is_left_between_neck_and_knee(self):
        x, z = self.skin[:, 0], self.skin[:, 2]
        inner = (z > cover.KNEE + 25) & (z < cover.neckline(x, 0.0) - 25)
        self.assertTrue(self.hidden[inner].all())
        self.assertFalse(self.hidden[z < cover.KNEE].any())

    def test_the_cloth_reaches_the_knee_of_a_short_woman(self):
        v, n, _, hidden = cover.make(self.skin, self.way, np.zeros(len(self.skin)), -190.0)
        self.assertLess(v[:, 2].min(), cover.KNEE - 70)
        z = self.skin[:, 2]
        self.assertTrue(hidden[(z > cover.knee(-190.0) + 25) & (z < 1100)].all())
        cover.check(cover.page(v, n), -0.190)

    def test_a_page_with_a_gap_is_refused(self):
        page = cover.page(self.v, self.n)
        cover.check(page, 0.0)
        with self.assertRaises(ValueError):
            cover.check(page[page[:, 1] > 0.75], 0.0)
        gap = (page[:, 1] < 0.90) | (page[:, 1] > 1.00)
        with self.assertRaises(ValueError):
            cover.check(page[gap], 0.0)

    def test_a_hip_that_the_pose_took_for_an_arm_is_refused(self):
        class Lifted:
            def apply(self, page):
                page = page.copy()
                page[(page[:, 0] > 0.12) & (page[:, 1] < 0.9), 0] += 0.15
                return page

        with tempfile.TemporaryDirectory() as folder, self.assertRaisesRegex(ValueError, "hip for an arm"):
            cover.item(Path(folder), cover.page(self.v, self.n), self.t, Lifted())


class Cloth(unittest.TestCase):
    def test_wool_goes_straight_over_a_hollow_and_never_into_the_body(self):
        a = np.arange(120) / 120 * 2 * np.pi
        body = (150.0 - 30.0 * np.exp(-(((a - 1.5 * np.pi) / 0.2) ** 2)))[None].repeat(3, 0)
        now = hang.filled(body)
        self.assertGreaterEqual((now - body).min(), -1e-6)
        self.assertGreater(now[0, 90], 140.0)
        self.assertLess(np.abs(now[0, :60] - 150.0).max(), 1.0)


    def test_the_cells_beside_her_slit_stand_no_flatter_than_a_mans(self):
        def angle(own):
            g = cut.yoke(own, own.front, own.scoop, own.slit, 9.0, own.rise)
            k = int(cut.SLIT[1] * cut.YOKE)
            a, b = g[k + 1, 0] - g[k, 0], g[k, 1] - g[k, 0]
            return (b[0] * a[1] - b[1] * a[0]) / np.linalg.norm(a) / np.linalg.norm(b)

        man = cut.Cut(258.0, 222.0, 560.0, 150.0, 1000.0, 560.0, 326.0, 184.0)
        self.assertGreater(angle(kirtle.shape(woman.ELLEN.stature)), angle(man))


class Rig(unittest.TestCase):
    def test_a_man_keeps_his_arms_to_the_bit(self):
        x, z = np.linspace(0, 300, 61), np.linspace(700, 1500, 61)
        self.assertTrue(np.array_equal(stance.aside(x, z, (0.0, 0.0)), x))


class Plaits(unittest.TestCase):
    def test_new_hairs_before_the_first_ones_are_thinner_and_stay_off_the_face(self):
        x, z = np.meshgrid(np.arange(-64.0, 64.0, 0.6), np.arange(1500.0, 1600.0, 0.6))
        skin = np.column_stack((x.ravel(), np.full(x.size, -90.0), z.ravel()))
        roots = skin[skin[:, 2] > 1585.0]
        rng = np.random.default_rng(1)
        p, thin = plaits.hairline(roots, skin, 1532.0, rng)
        self.assertGreater(len(p), 50)
        self.assertGreater(p[:, 2].min(), 1532.0 + 14.0)
        self.assertTrue(((thin >= 0.4) & (thin <= 0.95)).all())

    def test_a_plait_begins_behind_the_ear_and_ends_on_the_breast(self):
        parts = [tube((60.0, 60.0), 1430, 1560), tube((180.0, 105.0), 1100, 1470)]
        skin, way = (np.concatenate(k) for k in zip(*parts, strict=True))
        for side in (-1, 1):
            rope = plaits.plait(side, (58.0, 27.0, 1567.0), skin, way, cKDTree(skin), 1150.0, np.random.default_rng(1))
            _, y, z = rope.line.T
            self.assertGreater(y[0], 20.0)
            self.assertLess(z.min(), 1160.0)
            self.assertLess(y[-1], -100.0)

    def hanging(self):
        line = np.column_stack((np.zeros(161), np.full(161, -120.0), 1500.0 - 2.0 * np.arange(161)))
        rng = np.random.default_rng(2)
        return plaits.Plait(line, np.tile([0.0, -1.0, 0.0], (161, 1)), rng), rng

    def test_no_two_hairs_of_a_plait_bend_at_the_same_places(self):
        rope, rng = self.hanging()
        p, _, _ = plaits.tresses(rope, rng, count=60)
        self.assertGreater(len(np.unique(p[:, 5, 2].round(2))), 50)

    def test_a_plait_ends_thin_in_hairs_of_different_length(self):
        rope, rng = self.hanging()
        p, r, _ = plaits.tresses(rope, rng, count=600)
        ends = p[:, -1, 2]
        self.assertGreater(np.ptp(ends), 25.0)
        self.assertTrue((r[:, -1] < 0.6 * r[:, 0]).all())
        thread, thick, _ = plaits.band(rope, rng)
        self.assertTrue((thread[..., 2] < 1500.0 - rope.long + plaits.TUFT + 12.0).all())
        self.assertGreater(thick.min(), 0.3)

    def test_loose_ends_are_one_to_five_centimetres_long(self):
        at = np.linspace(0.0, 1.0, 26)[:, None]
        p = np.stack([np.array([k, -100.0, 1700.0]) + at * [0.0, 260.0, 0.0] for k in range(-20, 20)])
        loose, r, _ = plaits.flying(p, np.array([0.0, 0.0, 1600.0]), 200, np.random.default_rng(3))
        long = np.linalg.norm(np.diff(loose, axis=1), axis=2).sum(1)
        self.assertGreater(long.min(), 5.0)
        self.assertLess(long.max(), 60.0)
        self.assertLess(r.max(), 0.05)


if __name__ == "__main__":
    unittest.main()
