"""Tanned hide. Author pebbled grain, wear and flex independently of light."""

import numpy as np
from mesh import unit

from . import finish
from .panels import triangles
from .swatch import Tile, level, reflect, smooth, write

REPEAT = 102.4
SIDE = 1024
# Colour the light bounces between inside a crease, and the mean response of
# the approved swatch. New relief must not change the dye of either pair.
CALF = np.array([0.175, 0.067, 0.027])
MEAN = 0.6995


def punch(panel, centres, reverse=False, radius=1.99):
    """Cut actual holes through the facing and bridge each rim to the inside."""
    columns = panel.shape[1]
    ids = np.arange(np.prod(panel.shape[:2])).reshape(panel.shape[:2])
    keep = np.ones((len(panel) - 1, columns - 1), dtype=bool)
    loops = []
    for u, v in centres:
        # The sixteen points of the square cut become a round edge.
        r = 2
        dv = np.r_[
            np.arange(-r, r),
            np.full(2 * r, r),
            np.arange(r, -r, -1),
            np.full(2 * r, -r),
        ]
        du = np.roll(dv, -2 * r) * -1
        row, col = u + du, v + dv
        point = panel[u, v]
        along = unit(panel[u, v + 1] - panel[u, v - 1])
        up = unit(panel[u + 1, v] - panel[u - 1, v])
        up = unit(up - along * np.dot(along, up))
        ring = unit(dv[:, None] * along + du[:, None] * up)
        panel[row, col] = point + radius * ring
        keep[u - r : u + r, v - r : v + r] = False
        loops.append((np.r_[row, row[0]], np.r_[col, col[0]], point.copy()))
    faces = triangles(ids, reverse).reshape(*keep.shape, 2, 3)[keep].reshape(-1, 3)
    return faces, loops


def edge_wall(p, n, q, sign, tint):
    depth = np.array([0.0, 0.32, 1.65, 2.18])[:, None, None]
    rim = p[None] - depth * n[None]
    norm = finish.normal_at(rim, sign, False)
    yield finish.surface(rim, norm, tint, sign), np.broadcast_to(q, (*rim.shape[:2], 2))


def wear_field(points, scale):
    """Metric fields in rest space stay continuous across pattern seams."""
    try:
        from scipy.ndimage import map_coordinates
    except ImportError as exc:
        raise ValueError("Leather fitting needs SciPy") from exc

    values = np.random.default_rng(3419).standard_normal((51, 53, 57))
    return map_coordinates(
        values, np.moveaxis(points, -1, 0) / scale, order=1, mode="grid-wrap"
    )


def swatch(path):
    """Bark-tanned calf with its hair pores, worked grain and light scuffs.

    The surviving Bruges turnshoe BR87-WU-4 (about 1350 to 1450) shows pores
    near 0.3 mm apart between soft, broken wrinkles. It shines only where the
    raised grain has been rubbed.
    """
    if path.exists():
        return
    tile = Tile(483, SIDE, REPEAT)
    wrinkle, plump = 0.0, 0.0
    # Large plates break into a fine pebble. Both borders come and go along
    # their length, so neither draws a complete net.
    for size, width, depth in ((1.75, 0.10, 1.0), (0.66, 0.17, 0.55)):
        inside = tile.cells(size)
        present = smooth(0.52 + 0.40 * tile.noise(1.6 * size))
        wrinkle = wrinkle + depth * present * np.exp(-((inside / width) ** 2))
        plump = plump + depth * size * (0.35 + 0.65 * present) * smooth(inside / 0.75)
    pores = tile.dots(24000, 0.055)
    scuffs, _ = tile.strands(240, 7.5, 0.25)
    scuffs = np.clip(1.2 * tile.blur(scuffs, 0.06), 0.0, 1.0)
    matt = tile.noise(1.7) + 0.8 * tile.noise(5.5)
    stain = tile.noise(0.55) + 0.8 * tile.noise(1.6)
    height = 0.047 * plump - 0.026 * wrinkle - 0.022 * pores + 0.016 * tile.noise(2.6)
    view = tile.openness(height, (0.12, 0.8), (0.35, 0.7))
    shade = 1.0 + 0.035 * stain - 0.10 * np.minimum(wrinkle, 1.5) - 0.20 * pores + 0.17 * scuffs
    colour = shade[..., None] * reflect(CALF, view[..., None])
    rub = smooth(0.5 + 9.0 * (height - tile.blur(height, 0.5)))
    rough = 0.60 - 0.12 * rub + 0.13 * np.minimum(wrinkle, 1.3) + 0.045 * matt
    rough = np.clip(rough + 0.16 * pores + 0.13 * scuffs, 0.36, 0.92)
    write(path, height, level(colour, MEAN, SIDE, SIDE / 14.0), rough, tile.texel, mode="xb")
