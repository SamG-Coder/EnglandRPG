"""Sewn panel faces, rounded returns and thread with live grid attachments."""

import numpy as np
from mesh import unit

from .chart import Sheet, relax
from .panels import refine_grid, triangles
from .seams import running
from .textile import cloth


def normal_at(points, reverse=False, loop=True):
    du, dv = np.gradient(points, axis=(1, 0))
    if loop:
        du[:, 0] = du[:, -1] = (points[:, 1] - points[:, -2]) * 0.5
    n = unit(np.cross(du, dv))
    return -n if reverse else n


def surface(points, normal, colour, reverse, st=None):
    grid = np.arange(np.prod(points.shape[:2])).reshape(points.shape[:2])
    return cloth(
        points.reshape(-1, 3),
        normal.reshape(-1, 3),
        np.broadcast_to(colour, points.shape).reshape(-1, 3),
        triangles(grid, reverse),
        None if st is None else st.reshape(-1, 2),
    )


def sheets(points, normal, colour, reverse, cut, chart):
    """One grid, panel by panel. A vertex repeats only where the grain breaks."""
    grid = np.arange(np.prod(points.shape[:2])).reshape(points.shape[:2])
    colour = np.broadcast_to(colour, points.shape)
    for cells, st in cut:
        faces = triangles(grid, reverse).reshape(*cells.shape, 2, 3)[cells]
        used, faces = np.unique(faces.reshape(-1, 3), return_inverse=True)
        parts = (points, normal, colour, st, chart)
        p, n, tint, grain, sewn = (v.reshape(-1, v.shape[-1])[used] for v in parts)
        yield cloth(p, n, tint, faces.reshape(-1, 3), grain), sewn


def turn(p, n, chart, dye, reverse, thickness=1.6, ends=(0, -1), *, grain=None):
    for row in ends:
        sign = 1 if row == 0 else -1
        along = unit(p[row + sign] - p[row])
        edge = p[row]
        layers = [(0.0, 0.0), (0.12, -0.25), (0.46, -0.36), (0.83, -0.26), (1.0, 0.04), (1.0, 1.28)]
        g = np.array([edge + thickness * (k * along - d * n[row]) for d, k in layers])
        flip = reverse != (row == 0)
        normals = normal_at(g, flip)
        tint = np.asarray(dye) * np.array([0.82, 0.78, 0.65, 0.51, 0.48, 0.38])[:, None, None]
        sewn = np.broadcast_to(chart[row], (*g.shape[:2], 2))
        if grain is None:
            yield surface(g, normals, tint, flip), sewn
            continue
        # Carry the grain around the return by its actual arc length.
        scale = np.linalg.norm(p[row + sign] - edge, axis=-1, keepdims=True)
        ds = np.linalg.norm(np.diff(g, axis=0), axis=-1, keepdims=True)
        travel = np.cumsum(np.insert(ds, 0, 0.0, axis=0), axis=0) / np.maximum(scale, 1.0e-5)

        def around(st, row=row, sign=sign, travel=travel):
            return st[row] - (st[row + sign] - st[row]) * travel

        if isinstance(grain, np.ndarray):
            yield surface(g, normals, tint, flip, around(grain)), sewn
            continue
        shape = (len(g) - 1, g.shape[1] - 1)
        strips = [Sheet(np.broadcast_to(s.cells[row], shape), around(s.uv)) for s in grain]
        yield from sheets(g, normals, tint, flip, [s for s in strips if s.cells.any()], sewn)


def closed_panel(piece, points, n, dye, *, seam=1, ends=(0, -1), thickness=1.6, seed=5):
    """One cylinder with stitch lines. The cut itself need not be cylindrical."""
    p = refine_grid(points[piece.nodes], n)
    uv = refine_grid(relax(points[piece.nodes], piece.st, piece.reverse), n)
    normal = normal_at(p, piece.reverse)
    chart = np.moveaxis(np.indices(p.shape[:2]), 0, -1)
    x, y = np.moveaxis(uv, -1, 0)
    variation = 1.0 + 0.027 * np.sin(0.049 * x + 0.062 * y) + 0.033 * np.sin(0.029 * y + 0.014 * x)
    dye = np.asarray(dye)
    yield surface(p, normal, variation[..., None] * dye, piece.reverse, uv), chart
    yield from turn(p, normal, chart, dye, piece.reverse, thickness, ends, grain=uv)
    stitch = dye * 0.80
    for row in ends:
        k = n if row == 0 else -n - 1
        yield running(p[k], normal[k], stitch, seed=seed + k, chart=chart[k])
    if seam is not None:
        j = seam * n
        yield running(p[:, j], normal[:, j], stitch, seed=seed + 17, chart=chart[:, j])
