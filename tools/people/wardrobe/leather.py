"""Tanned hide. Author pebbled grain, wear and flex independently of light."""

import numpy as np
from mesh import unit

from . import finish
from .panels import ramp, triangles
from .swatch import Tile, level, reflect, smooth, write
from .wear import field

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


def emboss(points, normal, height):
    """Tilt each normal of a grid by the slope of a shallow relief in mm."""
    u, v = np.gradient(points, axis=1), np.gradient(points, axis=0)
    hu, hv = np.gradient(height, axis=1), np.gradient(height, axis=0)
    e, f, g = (np.sum(a * b, axis=-1) for a, b in ((u, u), (u, v), (v, v)))
    area = np.maximum(e * g - f * f, 1.0e-6)
    slope = ((g * hu - f * hv) / area)[..., None] * u + ((e * hv - f * hu) / area)[..., None] * v
    return unit(normal - slope)


def flexed(points, normal, colour, roughness):
    """Fine wrinkles where a shoe bends, round the ankle and behind the toes.

    They run across the bend for a few centimetres, meet, and stop. Wax and
    dirt stay in the furrows. The hide between them is stretched and rubbed.
    """
    x, h, front = np.moveaxis(points, -1, 0)

    def furrows(across, length, width, seed):
        q = np.stack((x / length, across[1] / length, across[0] / width), axis=-1)
        value = field(q.reshape(-1, 3), 1.0, seed).reshape(x.shape)
        return np.exp(-((value / 0.30) ** 2))

    ankle = ramp(h, 40.0, 66.0) * ramp(h, 168.0, 118.0)
    toes = ramp(front, 82.0, 104.0) * ramp(front, 160.0, 134.0) * ramp(h, 6.0, 22.0)
    toes *= 1.0 - ankle
    depth = ankle * (
        0.62 * furrows((h + 0.10 * front, front), 15.0, 5.6, 21)
        + 0.38 * furrows((h + 0.10 * front, front), 9.0, 3.1, 22)
    )
    depth += toes * (
        0.62 * furrows((front + 0.16 * x, h), 13.0, 5.2, 23)
        + 0.38 * furrows((front + 0.16 * x, h), 8.0, 3.0, 24)
    )
    patch = field(points.reshape(-1, 3), 21.0, 25).reshape(x.shape)
    depth *= ramp(patch, -1.1, 0.5)
    tint = 1.0 + 0.05 * (ankle + toes) - 0.26 * depth
    normal = emboss(points, normal, -0.46 * depth)
    return normal, colour * tint[..., None], np.clip(roughness * (0.97 + 0.16 * depth), 0.0, 1.0)


def swatch(path):
    """Bark-tanned calf with its hair pores, worked grain and scuffs.

    The surviving Bruges turnshoe BR87-WU-4 (about 1350 to 1450) shows pores
    near 0.3 mm apart between soft, broken wrinkles. It shines only where the
    raised grain has been rubbed. Straight or closed furrows would read as
    cracked paint, so every one bends, fades along its length and stops.
    Oil and dirt darken the furrows. Stubble and stones leave pale scratches,
    a few long and torn, many short, crowded in some places and rare in others.
    """
    if path.exists():
        return
    tile = Tile(483, SIDE, REPEAT)
    wrinkle, plump = 0.0, 0.0
    for size, width, depth in ((2.4, 0.13, 0.42), (0.85, 0.20, 0.62), (0.42, 0.24, 0.55)):
        inside = tile.cells(size, 1.2)
        present = smooth(0.38 + 0.44 * tile.noise(1.6 * size))
        present = present * smooth(0.75 + 0.55 * tile.noise(0.8 * size))
        wrinkle = wrinkle + depth * present * np.exp(-((inside / width) ** 2))
        plump = plump + depth * size * (0.35 + 0.65 * present) * smooth(inside / 0.75)
    pores = tile.dots(95000, 0.055)
    torn = 0.45 + 0.75 * smooth(0.2 + 0.9 * tile.noise(0.35))
    scraped = 0.22 + 1.0 * smooth(0.35 + 0.8 * tile.noise(14.0))
    scuffs = 3.1 * torn * tile.blur(tile.strands(100, 13.0, 0.12)[0], 0.18)
    scuffs = scuffs + 2.2 * tile.blur(tile.strands(520, 3.6, 0.17)[0], 0.115)
    scuffs = np.clip(scraped * scuffs, 0.0, 1.0)
    matt = tile.noise(1.7) + 0.8 * tile.noise(5.5)
    stain = 0.055 * tile.noise(0.55) + 0.045 * tile.noise(1.6) + 0.03 * tile.noise(4.2)
    height = 0.075 * plump - 0.039 * wrinkle - 0.032 * pores + 0.027 * tile.noise(2.6)
    height = height - 0.017 * scuffs
    view = tile.openness(height, (0.12, 0.8), (0.35, 0.7))
    shade = 1.0 + stain - 0.38 * np.minimum(wrinkle, 1.5) - 0.20 * pores + 0.44 * scuffs
    colour = shade[..., None] * reflect(CALF, view[..., None])
    rub = smooth(0.5 + 5.3 * (height - tile.blur(height, 0.5)))
    rough = 0.60 - 0.12 * rub + 0.09 * np.minimum(wrinkle, 1.3) + 0.045 * matt
    rough = np.clip(rough + 0.16 * pores + 0.13 * scuffs, 0.36, 0.92)
    write(path, height, level(colour, MEAN, SIDE, SIDE / 14.0), rough, tile.texel, mode="xb")
