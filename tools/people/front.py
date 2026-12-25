"""What can be seen of a face from the front: the depth of its skin on a grid,
and the opening of an eye. Lengths are millimetres on the Village axes, so a
face looks along -y."""

import numpy as np
from scipy.ndimage import label
from scipy.spatial import cKDTree

#: The middle of her left eye, and how far from the front skin still counts.
EYE = 31.7, 1600.0
FACE = -40.0


def depth(p, t, x0, x1, z0, z1, step):
    """The foremost y of the faces t in every cell of a grid, infinite where
    there is no skin. Rows go up, columns to the right along x."""
    wide, high = int(round((x1 - x0) / step)), int(round((z1 - z0) / step))
    out = np.full((high, wide), np.inf)
    lo, hi = p[t].min(1), p[t].max(1)
    seen = (hi[:, 0] > x0) & (lo[:, 0] < x1) & (hi[:, 2] > z0) & (lo[:, 2] < z1) & (lo[:, 1] < FACE)
    for a, b, c in p[t[seen]]:
        area = (b[2] - c[2]) * (a[0] - c[0]) + (c[0] - b[0]) * (a[2] - c[2])
        if abs(area) < 1e-9:
            continue
        left, right = min(a[0], b[0], c[0]), max(a[0], b[0], c[0])
        low, top = min(a[2], b[2], c[2]), max(a[2], b[2], c[2])
        i0, i1 = max(0, int((left - x0) / step - 0.5)), min(wide - 1, int((right - x0) / step + 0.5))
        j0, j1 = max(0, int((low - z0) / step - 0.5)), min(high - 1, int((top - z0) / step + 0.5))
        if i1 < i0 or j1 < j0:
            continue
        x, z = np.meshgrid(x0 + (np.arange(i0, i1 + 1) + 0.5) * step, z0 + (np.arange(j0, j1 + 1) + 0.5) * step)
        u = ((b[2] - c[2]) * (x - c[0]) + (c[0] - b[0]) * (z - c[2])) / area
        w = ((c[2] - a[2]) * (x - c[0]) + (a[0] - c[0]) * (z - c[2])) / area
        k = 1.0 - u - w
        inside = (u >= -1e-6) & (w >= -1e-6) & (k >= -1e-6)
        box = out[j0 : j1 + 1, i0 : i1 + 1]
        box[inside] = np.minimum(box[inside], (u * a[1] + w * b[1] + k * c[1])[inside])
    return out


def opening(p, t, side=1, step=0.2):
    """The hole round her left eye, or round the right one with side -1. Gives
    the places across, counted outward, with its lower and its upper edge."""
    x0, z0 = EYE[0] - 28.0, EYE[1] - 24.0
    hole = ~np.isfinite(depth(p * [side, 1, 1], t, x0, x0 + 56.0, z0, z0 + 48.0, step))
    parts, _ = label(hole)
    middle = parts[int(24.0 / step), int(28.0 / step)]
    if not middle:
        raise ValueError("skin covers the middle of the eye")
    hole = parts == middle
    columns = np.flatnonzero(hole.any(0))
    rows = [np.flatnonzero(hole[:, i]) for i in columns]
    low = np.array([z0 + r[0] * step for r in rows])
    high = np.array([z0 + (r[-1] + 1) * step for r in rows])
    return x0 + (columns + 0.5) * step, low, high


def rims(p, t):
    """The edges of both openings as points of the grid (x, z), for asking how
    far something is from them."""
    edges = []
    for side in (1, -1):
        x, low, high = opening(p, t, side)
        edges += [np.column_stack((side * x, low)), np.column_stack((side * x, high))]
    return cKDTree(np.concatenate(edges))
