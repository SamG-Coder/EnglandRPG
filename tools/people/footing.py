"""Ground the covered rest draw on the same triangles the Village traces."""

import json
from pathlib import Path

import numpy as np


def terrain(path: Path, centre, radius):
    """Read just the terrain faces near the review position. Metres, Z up."""
    scene = json.loads(path.read_text(encoding="utf-8"))
    binary = path.with_suffix(".bin")
    n = scene["vertices"]
    xyz = np.memmap(binary, "<f4", "r", shape=(n, 16))[:, :3]
    faces = np.memmap(binary, "<u4", "r", offset=n * 64, shape=(scene["triangles"], 3))
    selected = []
    first = 0
    for part in scene["parts"]:
        end = first + part["triangles"]
        if part["name"].startswith("Ground |"):
            for offset in range(first, end, 65536):
                p = xyz[faces[offset : min(offset + 65536, end)]]
                intersects = (
                    (p[:, :, :2].min(1) < centre + radius) & (p[:, :, :2].max(1) > centre - radius)
                ).all(1)
                if intersects.any():
                    selected.append(p[intersects])
        first = end
    if not selected:
        raise ValueError("No terrain at this position")
    return np.concatenate(selected).astype(float)


def heights(triangles, points):
    """Vertical ray hits. Test triangle bounds before the barycentric solve."""
    z = np.full(len(points), -np.inf)
    lo, hi = triangles[:, :, :2].min(1), triangles[:, :, :2].max(1)
    x, y = points.T
    for (a, b, c), (xm, ym), (xx, yx) in zip(triangles, lo, hi, strict=True):
        i = np.flatnonzero((x >= xm) & (x <= xx) & (y >= ym) & (y <= yx))
        if not len(i):
            continue
        b, c = b - a, c - a
        det = b[0] * c[1] - b[1] * c[0]
        if abs(det) < 1e-12:
            continue
        dx, dy = x[i] - a[0], y[i] - a[1]
        u = (dx * c[1] - dy * c[0]) / det
        v = (dy * b[0] - dx * b[1]) / det
        hit = (u >= -1e-8) & (v >= -1e-8) & (u + v <= 1.00000001)
        h = a[2] + u[hit] * b[2] + v[hit] * c[2]
        z[i[hit]] = np.maximum(z[i[hit]], h)
    if not np.isfinite(z).all():
        raise ValueError("Incomplete terrain under feet")
    return z


def patches(sole, yaw):
    """Separate the heel and forefoot of each foot before solving contact."""
    c, s = np.cos(yaw), np.sin(yaw)
    p = sole.astype(float)
    local = p[:, :2].copy()
    p[:, :2] = local @ np.array([[c, s], [-s, c]])
    return [
        p[((local[:, 0] < 0) == left) & ((local[:, 1] < -0.069) == front)]
        for left in [True, False]
        for front in [False, True]
    ]


def contact(scene, sole, centre, yaw, search=0.30):
    """Prefer a nearby level patch. Never shear the body to fit a rut."""
    centre = np.asarray(centre, float)
    parts = patches(sole, yaw)
    if any(not len(p) for p in parts):
        raise ValueError("Missing heel or forefoot")
    ground = terrain(scene, centre, search + 0.35)
    # Find candidate translations with a sparse set of sole samples.
    step = max(1, int(np.ceil(search / 0.035)))
    grid = np.linspace(-search, search, 2 * step + 1)
    shifts = np.array(np.meshgrid(grid, grid)).reshape(2, -1).T
    shifts = shifts[np.linalg.norm(shifts, axis=1) <= search]

    def contacts(part, origins):
        xy = origins[:, None, :] + part[None, :, :2]
        h = heights(ground, xy.reshape(-1, 2)).reshape(xy.shape[:2])
        return (h - part[None, :, 2]).max(1)

    coarse = []
    for p in parts:
        # Keep the lowest point of each 16 mm cell.
        order = p[:, 2].argsort()
        _, i = np.unique(np.floor(p[order, :2] / 0.016), axis=0, return_index=True)
        coarse.append(contacts(p[order[i]], centre + shifts))

    def score(supports, offsets):
        return np.ptp(supports, axis=0) + 0.004 * np.linalg.norm(offsets, axis=1)

    shifts = shifts[score(coarse, shifts).argsort()[:8]]
    exact = np.array([contacts(p, centre + shifts) for p in parts])
    best = score(exact, shifts).argmin()
    supports = exact[:, best]
    # Allow 1 mm for compression onto the lane. Raise on steep terrain
    # instead of leaving one foot conspicuously suspended.
    if np.ptp(supports) > 0.009:
        raise ValueError("Terrain too uneven for the rest pose. Choose a flatter position")
    z = supports.max() - 0.001
    return [*(centre + shifts[best]), z], z - supports
