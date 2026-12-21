"""Tanned hide. Author pebbled grain, wear and flex independently of light."""

import struct

import numpy as np
from mesh import unit

from . import finish
from .panels import triangles

REPEAT = 162.0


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


def grain(rng, x, y, n):
    # Non-repeating cell occupancy within the swatch. Wrap the sites at
    # all four boundaries so the grain survives oblique sampling.
    sites = rng.uniform(0.14, 0.86, (n, n, 2)).astype("f")
    x, y = x * n, y * n
    i = x.astype(int)
    j = y.astype(int)
    near = np.full_like(x, 8.0)
    second = near.copy()
    for u in (-1, 0, 1):
        for v in (-1, 0, 1):
            a, b = np.moveaxis(sites[(j + v) % n, (i + u) % n], -1, 0)
            d = (i + u + a - x) ** 2 + (j + v + b - y) ** 2
            second = np.minimum(second, np.maximum(d, near))
            near = np.minimum(near, d)
    return np.sqrt(second) - np.sqrt(near)


def freckles(rng, u, v, size):
    # Correlated mottling from pore-scale freckles up to handling marks.
    f = np.zeros_like(u)
    for _ in range(8):
        a, b = rng.integers(-size, size + 1, 2)
        f += np.sin(np.pi * 2 * (a * u + b * v) + rng.uniform(0.0, 6.28))
    return f * 0.5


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
    if path.exists():
        return
    size = 1024
    rng = np.random.default_rng(483)
    v, u = (np.mgrid[:size, :size].astype("f") + 0.5) / size
    x = (u + 0.0038 * freckles(rng, u, v, 6) + 0.0007 * freckles(rng, u, v, 30)) % 1.0
    y = (v + 0.0025 * freckles(rng, u, v, 7) + 0.0009 * freckles(rng, u, v, 33)) % 1.0
    cells = grain(rng, x, y, 99)
    furrow = np.exp(-cells * 9.0)
    pores = np.clip(1.0 - grain(rng, x, y, 205) * 3.0, 0.0, 1.0)
    wear = freckles(rng, x, y, 4)
    pigment = freckles(rng, x, y, 26)
    h = -0.046 * furrow - 0.015 * pores + 0.025 * pigment + 0.041 * wear
    slope = [
        (np.roll(h, 1, k) - np.roll(h, -1, k)) * size / (2.0 * REPEAT) for k in (1, 0)
    ]
    normal = unit(np.stack([*slope, np.ones_like(h)], axis=-1))
    dye = 0.755 - 0.167 * furrow - 0.055 * pores + 0.019 * pigment + 0.031 * wear
    rough = 0.526 + 0.188 * furrow + 0.049 * pores - 0.026 * wear + 0.024 * pigment
    maps = np.full((3, size, size, 4), 255, np.uint8)
    paint = np.clip(dye, 0.04, 1.0)
    maps[0, :, :, :3] = np.rint(255 * (1.055 * paint ** (1 / 2.4) - 0.055))[..., None]
    maps[1, :, :, :3] = np.rint(127.5 * (1.0 + normal))
    maps[2, :, :, 1] = np.rint(np.clip(rough, 0.38, 0.92) * 255)
    maps[2, :, :, 2] = 0
    with path.open("xb") as f:
        f.write(struct.pack("<2I", size, size))
        maps.tofile(f)
