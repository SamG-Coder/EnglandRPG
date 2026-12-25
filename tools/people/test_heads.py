"""Checks for the heads of the women: the table, how a head is taken over, its
eyes, skin and hair. None of them needs an export."""

import itertools
import unittest

import apart
import casts
import features
import hairdo
import heads
import makehuman
import numpy as np
import townswomen
from weld import Skin


class Bare:
    """As much of heads.Body as a single patch of skin or hair needs."""

    def __init__(self, p, t=None, hair=None):
        self.p, self.v = np.asarray(p, float), np.zeros((len(p), 16), "f4")
        self.skin, self.hair, self.mapped = t, [hair], np.zeros(len(p), bool)

    def turning(self):
        return np.zeros(len(self.p), bool)

    def at(self):
        return np.zeros(0), np.zeros(0)


def sheet(count=41, wide=60.0):
    """A flat patch of skin before a face."""
    x, z = np.meshgrid(np.linspace(-wide, wide, count), np.linspace(1500, 1600, count))
    p = np.column_stack((x.ravel(), np.full(x.size, -100.0), z.ravel()))
    k = np.arange(count * count).reshape(count, count)
    a, b, c, d = k[:-1, :-1].ravel(), k[:-1, 1:].ravel(), k[1:, 1:].ravel(), k[1:, :-1].ravel()
    return p, np.concatenate((np.column_stack((a, b, c)), np.column_stack((a, c, d))))


class Table(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.heads = {}
        for name in (*casts.CASTS, *casts.BETWEEN):
            grid = heads.shape(name)
            there = np.isfinite(grid[..., 0])
            seen = Bare(grid[there])
            grid[there] = heads.eyed(seen, casts.named(name))
            cls.heads[name] = grid

    def test_no_two_women_are_sisters(self):
        for a, b in itertools.combinations(casts.CASTS, 2):
            with self.subTest(a=a, b=b):
                self.assertGreater(apart.distance(self.heads[a], self.heads[b]), 2.2)

    def test_left_and_right_are_alike_and_nobody_has_a_crooked_smile(self):
        for name, grid in self.heads.items():
            with self.subTest(name):
                self.assertLess(apart.halves(grid)[0], 1.0)
                self.assertLess(abs(apart.mouth(grid)[1]), 0.3)

    def test_a_mouth_is_as_broad_as_those_of_measured_women(self):
        for name, grid in self.heads.items():
            with self.subTest(name):
                self.assertTrue(36 < apart.mouth(grid)[0] < 55)

    def test_every_woman_of_york_has_a_head_that_goes_with_her_age(self):
        for p in townswomen.PEOPLE:
            with self.subTest(p.name):
                look = casts.named(p.head)
                self.assertLess(abs(look.years - np.interp(p.age, (24, 65), (0, 1))), 0.36)
                self.assertIn(p.head, self.heads)

    def test_only_shapes_of_grown_women_are_read(self):
        shapes = makehuman.Shapes.__new__(makehuman.Shapes)
        for name in ("macrodetails/caucasian-female-child", "macrodetails/caucasian-male-young", "macrodetails/caucasian-female-baby"):
            with self.subTest(name), self.assertRaises(ValueError):
                shapes.target(name)


class Eyes(unittest.TestCase):
    def test_lids_slide_round_the_ball_when_the_eyes_are_set(self):
        a = np.linspace(0, 2 * np.pi, 40, endpoint=False)
        ring = np.column_stack((heads.EYE[0] + 13 * np.cos(a), np.full(40, -97.0), heads.EYE[1] + 5 * np.sin(a)))
        cast = casts.Cast(apart=1.2, tilt=3.0)
        out = heads.eyed(Bare(np.concatenate((ring, ring * [-1, 1, 1]))), cast)
        left, right = out[:40], out[40:] * [-1, 1, 1]
        np.testing.assert_allclose(left, right, atol=1e-9)
        middle = np.array((heads.EYE[0] + 1.2, -97.0, heads.EYE[1]))
        np.testing.assert_allclose(np.linalg.norm(left - middle, axis=1), np.linalg.norm(ring - middle + [1.2, 0, 0], axis=1), atol=1e-6)
        self.assertGreater(left[0, 2], ring[0, 2] + 0.5)

    def test_ears_and_the_line_between_the_eyes_stay(self):
        p = np.array(((0.0, -110.0, 1600.0), (72.0, -10.0, 1580.0), (31.7, -40.0, 1600.0)))
        np.testing.assert_allclose(heads.eyed(Bare(p), casts.Cast(apart=1.5, tilt=3.0)), p, atol=1e-9)


class Skins(unittest.TestCase):
    def test_a_steep_face_on_the_cheek_goes_and_the_rest_stays(self):
        p, t = sheet()
        spot = np.argmin(np.hypot(p[:, 0] - 40, p[:, 2] - 1540))
        p[spot, 1] -= 2.0
        soft = type("Soft", (), dict(mouth=(0.0, 0.0), nose=0.0))
        q = features.even(p, t, soft, 20.0)
        self.assertLess(-100.0 - q[spot, 1], 1.0)
        far = np.hypot(p[:, 0] - 40, p[:, 2] - 1540) > 20
        np.testing.assert_allclose(q[far], p[far], atol=1e-9)

    def test_skin_that_the_map_splits_moves_as_one(self):
        p, t = sheet(9)
        q = np.concatenate((p, p[:9]))
        mesh = Skin(q, np.concatenate((t, np.arange(8)[:, None] + [81, 82, 10])))
        moved = mesh.moved(q, mesh.p + [0, -1, 0])
        np.testing.assert_allclose(moved[:9], moved[81:])

    def test_the_brows_follow_the_arch_of_each_woman(self):
        flat, high = features.arch(casts.Cast(arch=0.0)), features.arch(casts.Cast(arch=1.2))
        self.assertEqual(np.ptp(flat), 0.0)
        self.assertGreater(np.ptp(high), np.ptp(features.arch(casts.Cast())))


class Hair(unittest.TestCase):
    @staticmethod
    def strands(count, long, colour=0.1):
        ring = 0.05 * np.array(((1.0, 0, 0), (-0.5, 0.8, 0), (-0.5, -0.8, 0)))
        path = np.arange(4)[:, None] * [0, long / 3, 0]
        roots = np.column_stack((np.linspace(-40, 40, count), np.zeros(count), np.full(count, 1700.0)))
        p = (roots[:, None, None] + path[None, :, None] + ring).reshape(-1, 3)
        tube = (3 * np.arange(3)[:, None, None] + hairdo.TUBE).reshape(-1, 3)
        body = Bare(p, hair=(12 * np.arange(count)[:, None, None] + tube).reshape(-1, 3))
        body.v[:, 8:11] = colour
        return body

    def test_each_hair_is_found_as_one_run_of_corners(self):
        body = self.strands(5, 90.0)
        lo, hi, size = hairdo.strands(body)
        np.testing.assert_array_equal(lo, 12 * np.arange(5))
        np.testing.assert_array_equal(hi, 12 * np.arange(5) + 11)
        self.assertTrue((abs(size - 90) < 0.2).all())

    def test_the_scalp_takes_the_colour_of_long_hair_and_the_brow_does_not(self):
        body = self.strands(200, 120.0)
        skin = np.array(((0.0, 0.0, 1700.0), (0.3, 0.0, 1700.0), (0.0, 0.3, 1700.0), (0.0, -90.0, 1620.0), (1.0, -90.0, 1620.0), (0.0, -90.0, 1621.0)))
        first = len(body.p)
        body.p = np.concatenate((body.p, skin))
        body.v = np.concatenate((body.v, np.ones((6, 16), "f4")))
        body.skin, body.mapped = first + np.arange(6).reshape(2, 3), np.zeros(len(body.p), bool)
        hairdo.scalp(body)
        self.assertLess(body.v[first, 8], 0.35)
        self.assertEqual(body.v[first + 3, 8], 1.0)

    def test_other_hair_keeps_its_light_and_dark(self):
        body = self.strands(3, 90.0)
        body.v[12:24, 8:11] *= 2
        hairdo.dyed(body, (0.3, 0.1, 0.05))
        np.testing.assert_allclose(body.v[0, 8:11], (0.3, 0.1, 0.05), rtol=1e-5)
        np.testing.assert_allclose(body.v[12, 8:11], (0.6, 0.2, 0.1), rtol=1e-5)


if __name__ == "__main__":
    unittest.main()
