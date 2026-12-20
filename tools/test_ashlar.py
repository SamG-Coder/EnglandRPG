"""CPU checks for the native dressed-stone tile. Run with python -B tools/test_ashlar.py."""
from pathlib import Path
import sys
import unittest

import numpy as np

sys.path.insert(0, str(Path(__file__).resolve().parent / "blender"))
import holding_church_maps as stone
from holding_build_maps import Field
from holding_stone_chart import course_chart, place_courses


class MetricStone(unittest.TestCase):
    @staticmethod
    def chart(rings, thin):
        # Reorient the local piece and move it beyond the tile. Its
        # measured lengths should be independent of where it lands.
        rotation = np.array([[.8, .6, 0.], [0., 0., 1.], [.6, -.8, 0.]])
        centre = np.array([[3.7, -4., 9.]])
        world = rings[None] @ rotation + centre
        mapped = course_chart(world, centre, rotation[[0]], rotation[[2]], thin)
        # Exercise the sparse override, including mixed surfaces outside it.
        stride = rings.shape[0]*rings.shape[1] + 2
        uv = np.zeros((stride+4, 2))
        uv[2:2+stride] = [4.5, -2.2]
        place_courses(uv, [(2, mapped)], stone.ASHLAR_METRES)
        np.testing.assert_array_equal(uv[[0, 1, -2, -1]], 0.)
        unpacked = (uv[2:-2] - [4.5, -2.2])*stone.ASHLAR_METRES
        np.testing.assert_allclose(unpacked, mapped[0], atol=1.e-12)
        return unpacked[:-2].reshape(*rings.shape[:2], 2), unpacked[-2:]

    def test_paving_top_and_rim(self):
        corners = np.array([[-.22, -.18], [.22, -.18], [.23, -.17], [.23, .17],
                            [.22, .18], [-.22, .18], [-.23, .17], [-.23, -.17]])
        rings = np.empty((4, 8, 3))
        rings[..., :2] = corners * np.array([.969, 1., .994, .955])[:, None, None]
        rings[..., 2] = np.array([-.019, -.010, .014, .019])[:, None]
        uv, ends = self.chart(rings, True)
        np.testing.assert_allclose(uv[-1], rings[-1, :, :2], atol=1.e-12)
        np.testing.assert_allclose(ends, uv[[0, -1]].mean(axis=1), atol=1.e-12)
        # The lip should follow the bevel, with no flattened return.
        width = np.linalg.norm(np.diff(uv, axis=0), axis=-1)
        path = np.linalg.norm(np.diff(rings, axis=0), axis=-1)
        self.assertTrue(np.all((width > .85*path) & (width < 1.001*path)))

    def test_wall_perimeter_and_beds(self):
        # Opposite halves of this rounded section have equal lengths.
        angle = np.arange(16)*np.pi/8.
        rings = np.empty((6, 16, 3))
        rings[..., :2] = np.stack((.23*np.cos(angle), .12*np.sin(angle)), axis=1)
        rings[..., 2] = np.linspace(-.11, .11, 6)[:, None]
        uv, ends = self.chart(rings, False)
        adjacent = np.roll(uv, -1, axis=1)
        real = np.roll(rings, -1, axis=1)
        lengths = np.linalg.norm(real-rings, axis=-1)
        np.testing.assert_allclose(np.linalg.norm(adjacent-uv, axis=-1), lengths)
        np.testing.assert_allclose(uv[..., 1], rings[..., 2], atol=1.e-12)
        # Integrated fan area must survive the closing fold on both beds.
        area2 = np.linalg.norm(np.cross(rings[0], real[0]).sum(axis=0))
        a, b = uv[[0, -1]] - ends[:, None], adjacent[[0, -1]] - ends[:, None]
        mapped = np.abs(a[..., 0]*b[..., 1] - b[..., 0]*a[..., 1]).sum(axis=1)
        np.testing.assert_allclose(mapped, area2)


class Dressing(unittest.TestCase):
    def test_physical_cut_across_corner(self):
        # A nominal 24 by 7 mm impression should retain its size on charts
        # with different texel pitches, even when it crosses both seams.
        for pitch in (.001, .0005):
            f = Field("test", {"test": (128, 128, pitch*128, pitch*128, 1, 1.)})

            def cut(x, y, angle):
                args = ((x+.5)*pitch, (y+.5)*pitch, angle, .012, .0035, 1.)
                return stone._impressions(f, *(np.array([v]) for v in args))

            for angle in (0., .67, np.pi/2):
                centre = cut(64, 64, angle)
                wrapped = cut(0, 0, angle)
                interior = np.roll(wrapped, (64, 64), axis=(0, 1))
                np.testing.assert_allclose(centre, interior, atol=2.e-5)
                # The finite tapered profile has a smaller engaged area
                # than the rectangular blade. Integrate in square mm.
                effective = centre.sum() * (1000*pitch)**2
                self.assertTrue(56. < effective < 63., effective)
            horizontal = cut(64, 64, 0.)
            along = np.count_nonzero(horizontal[64] > .1)*pitch
            across = np.count_nonzero(horizontal[:, 64] > .1)*pitch
            self.assertTrue(.018 < along < .023 and .004 < across < .008)

    def test_interior_finishes(self):
        for key, make, roughness in (
            ('flagstone', stone.flagstone, (.29, .42)),
            ('limewash', stone.limewash, (.76, .87)),
            ('lime_mortar', stone.mortar, (.76, .87)),
        ):
            with self.subTest(material=key):
                w, h, dx, dy, *_ = stone.SPEC[key]
                self.assertAlmostEqual(dx/w, dy/h)
                pixels, colour, rough = make()
                self.assertEqual(pixels.shape, (3, h, w, 4))
                self.assertTrue(roughness[0] < rough < roughness[1], rough)
                self.assertTrue(np.all((colour > .42) & (colour < .61)))
                normal = pixels[1, :, :, :3].astype('f')/127.5-1.
                self.assertLess(np.max(np.abs(np.linalg.norm(normal, axis=2)-1.)), .008)
                for plane in pixels:
                    for axis in (0, 1):
                        p = plane.astype('f')
                        delta = np.abs(np.roll(p, 1, axis)-p)
                        self.assertLess(delta.take(0, axis).mean(), 1.85*delta.mean())

    def test_periodic_tile(self):
        tile, colour, rough = stone.ashlar()
        self.assertEqual(tile.shape, (3, 1536, 2048, 4))
        self.assertEqual(tile.dtype, np.uint8)
        np.testing.assert_array_equal(tile, stone.ashlar()[0])
        # The existing native vertex gains assume these linear averages.
        np.testing.assert_allclose([*colour, rough], [.526142, .522209, .513877, .776835],
                                   rtol=.01)
        for plane in tile:
            field = plane[:, :, :3].astype("f")
            for axis in (0, 1):
                rows = np.moveaxis(field, axis, 0)
                edge = np.mean((rows[0]-rows[-1])**2)
                inside = np.mean(np.diff(rows, axis=0)**2)
                self.assertLess(edge, 2.*inside)

        # Broken-out pockets are rougher than the exposed shell and cut
        # faces. Catch a shifted roughness or tangent layer after packing.
        gray = tile[0, :, :, :3] @ np.array([.2126, .7152, .0722], dtype="f")
        normal = tile[1, :, :, :3].astype("f")/127.5 - 1.
        length = np.linalg.norm(normal, axis=-1)
        self.assertLess(np.max(np.abs(length - 1.)), np.sqrt(3.)/255.)
        low, high = np.percentile(gray, (2., 98.))
        matte = tile[2, :, :, 1]
        self.assertGreater(matte[gray < low].mean(), matte[gray > high].mean())
        self.assertLess(normal[gray < low, 2].mean(), normal[:, :, 2].mean())

        # Check the visible, filtered surface. One repeated rake should
        # not account for the detail of every stone in the wall.
        h, w = gray.shape
        mm_x, mm_y = 1000*np.array(stone.ASHLAR_METRES)/[w, h]
        coarse = gray.reshape(h//8, 8, w//8, 8).mean(axis=(1, 3))
        dx = np.diff(coarse, axis=1).std()/(8*mm_x)
        dy = np.diff(coarse, axis=0).std()/(8*mm_y)
        self.assertTrue(.8 < dx/dy < 1.25)
        power = abs(np.fft.rfft2(gray))**2
        frequency = np.hypot(np.fft.fftfreq(h, mm_y)[:, None], np.fft.rfftfreq(w, mm_x))
        detail = power[(frequency > 1./20.) & (frequency < 1./6.)]
        self.assertLess(detail.max(), .01*detail.sum())


if __name__ == "__main__":
    unittest.main()
