"""Native fabric maps and edge bindings, independent of a resident model."""

import tempfile
import unittest
from pathlib import Path

import numpy as np
from exterior import LOCAL_MAP
from wardrobe import cote, finish, leather, textile


class Textiles(unittest.TestCase):
    def test_swatch_material_channels(self):
        with tempfile.TemporaryDirectory() as folder:
            for make, mean, options in [
                (textile.linen, textile.MEAN_LINEN, {}),
                (textile.wool, textile.MEAN_HOSE, {}),
                (textile.wool, textile.MEAN_COTE, {"coarse": True}),
                (textile.wool, textile.MEAN_COTE, {"coarse": True, "dye": cote.CLOTHS["madder"]}),
                (leather.swatch, leather.MEAN, {}),
            ]:
                with self.subTest(fabric=make.__name__, options=sorted(options)):
                    path = Path(folder) / f"{make.__name__}-{len(options)}.maps"
                    make(path, **options)
                    width, height = np.fromfile(path, "<u4", count=2)
                    planes = np.fromfile(path, np.uint8, offset=8).reshape(3, height, width, 4)
                    dye, normal, material = planes
                    self.assertGreater(np.ptp(dye[..., 0]), 0)
                    # Hollows may be warmer than the raised yarn, but the piece
                    # as a whole keeps the dye it was given.
                    paint = dye[..., :3] / 255.0
                    paint = np.where(
                        paint > 0.04045, ((paint + 0.055) / 1.055) ** 2.4, paint / 12.92
                    )
                    np.testing.assert_allclose(paint.mean((0, 1)), mean, atol=0.004)
                    n = normal[..., :3] / 127.5 - 1.0
                    np.testing.assert_allclose(np.linalg.norm(n, axis=-1), 1.0, atol=0.007)
                    self.assertTrue(np.all(n[..., 2] > 0.0))
                    self.assertTrue(np.all(material[..., 2] == 0))
                    self.assertGreater(np.ptp(material[..., 1]), 0)
                    # The repeat has no seam. Opposite edges differ no more
                    # than two neighbours inside, where yarns also meet.
                    for plane in (dye.astype(float), n, material.astype(float)):
                        for axis in (0, 1):
                            step = np.abs(np.roll(plane, -1, axis) - plane).mean(1 - axis)
                            self.assertLess(step[-1].max(), 1.15 * step[:-1].max())

    def test_warp_stays_ordered_across_a_panel(self):
        v, u = np.mgrid[:740:4, -610:610:4]
        panel = np.stack((u, v), axis=-1)
        for scale in (1.0, 1.17):
            uv = textile.grain(panel, scale)
            du = np.diff(uv, axis=1)[:-1] / (4.0 * scale)
            dv = np.diff(uv, axis=0)[:, :-1] / (4.0 * scale)
            area = du[..., 0] * dv[..., 1] - du[..., 1] * dv[..., 0]
            self.assertGreater(area.min(), 0.8)
            self.assertLess(area.max(), 1.2)

    def test_both_cuff_turns_keep_the_face_grain_and_attachment(self):
        chart = np.moveaxis(np.indices((4, 25)), 0, -1)
        v, u = np.moveaxis(chart, -1, 0)
        angle = u * (np.pi / 12.0)
        n = np.stack((np.cos(angle), np.sin(angle), np.zeros_like(angle)), axis=-1)
        p = n * 43.0
        p[..., 2] = v * 7
        uv = np.stack((angle * 43.0, p[..., 2]), axis=-1)
        layers = finish.turn(p, n, chart, np.ones(3), False, grain=uv)
        for row, ((_, vertices, _), sewn) in zip((0, -1), layers, strict=True):
            self.assertTrue(np.all(vertices[:, 14] == LOCAL_MAP))
            self.assertTrue(np.all(sewn == chart[row]))
            out = vertices.reshape(*sewn.shape[:2], -1)
            st = out[:, :, 12:14] * textile.REPEAT
            np.testing.assert_allclose(st[0], uv[row], atol=0.00003)
            length = np.linalg.norm(np.diff(out[..., :3], axis=0), axis=-1) * 1000.0
            travel = np.linalg.norm(np.diff(st, axis=0), axis=-1)
            np.testing.assert_allclose(travel, length, atol=0.00003)
