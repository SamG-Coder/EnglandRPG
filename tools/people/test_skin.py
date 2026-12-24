"""Skin paint on small synthetic charts, without a model pack."""

import unittest
from unittest import mock

import grain
import numpy as np
import skin
from exterior import LOCAL_MAP, mapped_skin
from mesh import vertex


def sheet(n, size):
    """A flat, charted square of size millimetres."""
    y, x = np.mgrid[0 : n + 1, 0 : n + 1] / n
    a = np.arange(n * (n + 1)).reshape(n, n + 1)[:, :-1].ravel()
    faces = np.concatenate([np.column_stack((a, a + 1, a + n + 1)),
                            np.column_stack((a + 1, a + n + 2, a + n + 1))])  # fmt: skip
    p = np.column_stack((x.ravel() * size, y.ravel() * size, 0 * x.ravel()))
    return p, np.column_stack((x.ravel(), y.ravel())), faces


class Lips(unittest.TestCase):
    def test_the_red_of_a_womans_lips_reaches_both_corners_and_ends_there(self):
        r, c = (k.ravel().astype("f4") for k in np.mgrid[250:370, 380:645])
        p = np.column_stack((c * 0.52, r * 0.345, 0 * r))
        blood = np.full(len(r), 0.6, "f4")
        skin.even_lips(r, c, np.ones(len(r), bool), p, (blood * 1.6, blood, blood.copy()), 5)
        red = (blood > 0.7).reshape(120, 265)
        width = np.flatnonzero(red.any(0)) + 380 - 512
        self.assertTrue(-122 <= width[0] <= -108 and 108 <= width[-1] <= 122)
        # Full in the middle and thin at the corners.
        self.assertGreater(red[:, 132].sum(), 38)
        self.assertLess(red[:, 132 + 108].sum(), 24)


class Paint(unittest.TestCase):
    def test_chart_is_filled_once_and_only_where_faces_lie(self):
        p, uv, faces = sheet(6, 10.0)
        uv = 0.25 + 0.5 * uv
        field = grain.lay(uv, p.astype("f4"), faces, (64, 96))
        inside = np.isfinite(field[..., 0])
        self.assertEqual(int(inside.sum()), 32 * 48)
        row, col = np.mgrid[0:64, 0:96] + 0.5
        want = (np.stack((col / 96, row / 64), -1) - 0.25) / 0.5 * 10
        np.testing.assert_allclose(field[inside][:, :2], want[inside], atol=2e-5)

    def test_noise_is_smooth_repeatable_and_independent_of_batches(self):
        p = np.random.default_rng(3).uniform(-300, 300, (900_000, 3)).astype("f4")
        a = grain.noise(p, 4.0, 11)
        np.testing.assert_array_equal(a[-50_000:], grain.noise(p[-50_000:], 4.0, 11))
        self.assertLess(abs(a.mean()), 0.02)
        self.assertAlmostEqual(float(a.std()), 1.0, delta=0.02)
        step = grain.noise(p + np.float32(0.02), 4.0, 11) - a
        self.assertLess(float(np.abs(step).max()), 0.08)
        self.assertLess(abs(np.corrcoef(a, grain.noise(p, 4.0, 12))[0, 1]), 0.02)

    def test_blotches_do_not_line_up_with_the_body(self):
        y, x = np.mgrid[0:320, 0:320].astype("f4") * 0.5
        p = np.stack((x, y, 0 * x + 20), -1).reshape(-1, 3)
        for part in skin.mottling(p, 146931)[:2]:
            dy, dx = np.gradient(part.reshape(320, 320))
            edge = dx * dx + dy * dy
            upright = (edge * np.cos(4 * np.arctan2(dy, dx))).sum() / edge.sum()
            # Noise on an upright grid gives 0.4, noise without a grid 0.
            self.assertLess(abs(upright), 0.12)

    def test_relief_gradient_follows_the_surface_not_the_texels(self):
        # The same ramp on a chart stretched three times along one axis.
        row, col = np.mgrid[0:40, 0:40].astype("f4")
        field = np.dstack((0.9 * col, 0.3 * row, 0 * row))
        height = 0.12 * field[..., 0] - 0.2 * field[..., 1]
        slope = skin.gradient(field, height, np.ones((40, 40), bool)).reshape(40, 40, 2)
        want = np.broadcast_to((0.12, -0.2), (32, 32, 2))
        np.testing.assert_allclose(slope[4:-4, 4:-4], want, atol=1e-4)

    def test_years_press_folds_into_a_face_and_leave_the_back_of_the_head(self):
        row, col = np.mgrid[0 : grain.HEAD, 0:1024].astype("f4")
        young = skin.head_relief(row, col, 7)
        half, old = (skin.aged_relief(row, col, 7, years) for years in (0.5, 1.0))
        self.assertFalse(old[:, :150].any() or old[:, 874:].any())
        self.assertLess(old.min(), 2 * young.min())
        self.assertGreater(old.min(), -1.6)
        np.testing.assert_allclose(half, 0.5 * old, atol=1e-6)
        # The two sides of a face are not mirror images.
        self.assertGreater(float(np.abs(old[:, 1:512] - old[:, :512:-1]).max()), 0.05)

    def test_rest_position_survives_in_two_whole_floats(self):
        r = np.random.default_rng(5)
        mm = r.uniform((-900, 0, -400), (900, 1900, 400), (5000, 3))
        part = r.integers(0, 3, 5000)
        code = skin.packed(mm, part).astype("<f4")
        self.assertLess(code.max(), 2**24)
        self.assertGreater(code[:, 0].min(), 0)
        a, b = code.astype(np.uint32).T
        back = np.column_stack((a & 65535, a >> 16 | (b >> 16) << 8, (b & 16383) << 1)) / 32
        np.testing.assert_allclose(back - (1024, 64, 512), mm, atol=0.032)
        np.testing.assert_array_equal(b >> 14 & 3, part)

    def test_only_skin_outside_the_chart_takes_the_new_tint(self):
        p, uv, faces = sheet(2, 0.01)
        uv[:, 0][uv[:, 0] > 0.6] = -1
        up = np.tile((0.0, 0.0, 1.0), (9, 1))
        plain = vertex(p, up, np.full((9, 3), 0.3), np.full(9, 0.5), 0.03)
        paint = skin.Paint(None, np.full((9, 3), 0.2, "f4"), np.full(9, 2), None, [], None)
        v, t = mapped_skin(plain, faces, uv, paint.bare(plain, p, np.ones(9, bool)))
        charted = v[:, 14] == LOCAL_MAP
        np.testing.assert_allclose(v[charted, 8:11], 0.6)
        np.testing.assert_allclose(v[~charted, 8:11], 0.2)
        self.assertTrue((v[~charted, 12] > 0).all() and (v[:, 15] == 0).all())
        np.testing.assert_allclose(v[t, :3], p[faces], atol=1e-7)

    def test_colour_has_no_step_where_the_chart_ends(self):
        # Half of a sheet is charted. Its paint differs from the vertex tint.
        p, uv, faces = sheet(12, 0.03)
        v = np.zeros((len(p), 14), "f4")
        v[:, :3], v[:, 8:11], v[:, 12:14] = p, (0.5, 0.4, 0.3), 0.05 + 0.9 * uv
        charted = (uv[faces][:, :, 0] <= 0.5).all(1)
        inside = np.zeros((64, 64), bool)
        inside[:, :40] = True
        new = np.tile(np.array((0.42, 0.20, 0.14), "f4"), (inside.sum(), 1))
        with mock.patch.multiple(skin, HEIGHT=64, SIDE=64):
            tint = skin.continued(v, faces, charted, inside, new, 5)
        border = np.intersect1d(faces[charted], faces[~charted])
        self.assertGreater(len(border), 5)
        np.testing.assert_allclose(tint[border], np.tile(new[0], (len(border), 1)), rtol=1e-3)
        np.testing.assert_allclose(tint, np.tile(new[0], (len(tint), 1)), rtol=0.12)

    def test_brow_loses_its_ruled_line_and_keeps_its_grain(self):
        row, col = np.mgrid[560:780, 0:1024].astype("f4")
        grain = np.random.default_rng(2).normal(0, 0.04, row.shape).astype("f4")
        field = grain + 0.3 * np.exp(-np.square((row - 664) / 1.5))
        clean = skin.unruled(field, skin.brow_lines(row, col))
        band = (np.abs(row - 669) < 36) & (np.abs(col - 512) < 185)
        self.assertLess(abs(float(clean[band & (np.abs(row - 664) < 1)].mean())), 0.01)
        self.assertGreater(float(clean[band].std()), 0.036)
        far = (row < 614) | (row > 724) | (np.abs(col - 512) > 250)
        np.testing.assert_array_equal(clean[far], field[far])

    def test_folds_and_nostrils_are_no_freckles(self):
        row, col = np.mgrid[0:1024, 0:1024].astype("f4")
        dark = skin.dark_folds(row, col)
        np.testing.assert_allclose(dark[:, 1:], dark[:, :0:-1], atol=1e-6)
        for r, c in ((534, 649), (309, 512), (370, 562)):  # lid, mouth, nostril
            self.assertEqual(float(dark[r, c]), 1)
        for r, c in ((410, 662), (440, 512), (650, 512), (340, 512), (270, 512)):
            self.assertEqual(float(dark[r, c]), 0)

    def test_veins_mirror_and_keep_to_the_back_of_the_hands(self):
        row, col = (a.ravel().astype("f4") for a in np.mgrid[1280:3328:4, 0:1024:4])
        p = np.column_stack((0.2 * col, 0.2 * row, 0 * row))
        rise = skin.veins(row, col, p, 5)
        np.testing.assert_array_equal(rise, skin.veins(row, col, p, 5))
        self.assertLess(float(rise.max()), 1.2)
        self.assertEqual(float(rise[col <= 512].max()), 0)
        first = row < 2304
        middle = [np.average(col[k], weights=rise[k]) for k in (first, ~first)]
        self.assertAlmostEqual(sum(middle), 1535, delta=30)
        self.assertGreater(middle[1] - middle[0], 50)
        for hand in (first, ~first):
            down = rise[hand].reshape(256, 256).max(axis=1)
            self.assertEqual(float(down[:100].max()), 0)  # fingers
            self.assertGreater(float(down[135:225].min()), 0.2)


if __name__ == "__main__":
    unittest.main()
