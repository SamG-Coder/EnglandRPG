"""Unroll a measured, singly cut panel for the material chart.

The geometry is untouched. Minimise angular distortion on the neutral
panel, then fit a locally rigid map to keep the grain scale in millimetres.
"""

from typing import NamedTuple

import numpy as np

from .panels import quads, refine_grid, triangles


def check_chart(uv):
    """Reject collapsed or inverted triangles including the subdivision."""
    faces = triangles(np.arange(uv.size // 2).reshape(uv.shape[:2]))
    a, b, c = uv.reshape(-1, 2)[faces].transpose(1, 0, 2)
    dx, dy = (b - a).T
    tx, ty = (c - a).T
    if not np.all(dx * ty - dy * tx > 1.0e-8) or not np.isfinite(uv).all():
        raise ValueError("Invalid material chart")


def unroll(panel, iterations=8):
    try:
        from scipy.sparse import csc_matrix
        from scipy.sparse.linalg import factorized, spsolve
    except ImportError as exc:
        raise ValueError("Boot pattern fitting needs SciPy") from exc

    h, w = panel.shape[:2]
    grid = np.arange(h * w).reshape(h, w)
    faces = triangles(grid)
    a, b, c = panel.reshape(-1, 3)[faces].transpose(1, 0, 2)
    b, c = b - a, c - a
    # Local orthonormal frame and area-weighted gradient of each triangle.
    length = np.linalg.norm(b, axis=1)
    if length.min() < 1.0e-6:
        raise ValueError("Degenerate panel for unrolling")
    along = np.sum(b * c, axis=1) / length
    up = np.linalg.norm(np.cross(b, c), axis=1) / length
    if up.min() < 1.0e-6:
        raise ValueError("Degenerate panel for unrolling")
    dx = np.array([-1.0, 1.0, 0.0]) / length[:, None]
    dy = (np.array([-1.0, 0.0, 1.0]) - dx * along[:, None]) / up[:, None]
    weight = np.sqrt(up * length)
    gradient = csc_matrix(
        (
            ((dx + 1j * dy) * weight[:, None]).ravel(),
            (np.repeat(np.arange(len(faces)), 3), faces.ravel()),
        ),
        shape=(len(faces), h * w),
    )
    # Pin the two sides of the open seam only for the initial flattening.
    normal = gradient.conjugate().T @ gradient
    boundary = grid[0, [0, -1]]
    columns = np.delete(grid.ravel(), boundary)
    uv = np.zeros(h * w, dtype=complex)
    uv[boundary[1]] = np.linalg.norm(np.diff(panel[0], axis=0), axis=1).sum()
    uv[columns] = spsolve(normal[columns][:, columns], -(normal @ uv)[columns])
    # Release the second pin for the metric solve. The best rotation of
    # each triangle is the unit phase of its conformal derivative.
    hessian = (normal.real + 0.65 * normal)[1:, 1:].tocsc()
    solve = factorized(hessian)
    grad = gradient.conjugate()
    adjoint = gradient.T

    for _ in range(iterations):
        r = grad @ uv
        rot = r / np.maximum(abs(r), 1.0e-12)
        rhs = (adjoint @ (weight * rot))[1:]
        uv[1:] = solve(rhs)
    return np.stack([uv.real, uv.imag], axis=1).reshape(h, w, 2)


class Sheet(NamedTuple):
    """The part of one grid that is cut from one flat panel of cloth."""

    cells: np.ndarray
    uv: np.ndarray

    def rows(self, count):
        """The last few rows of cells next to the finished edge."""
        return Sheet(self.cells[-count:], self.uv[-count - 1 :])

    def refine(self, n):
        """Subdivide without borrowing a tangent from beyond the cut edge."""
        cells = self.cells.repeat(n, 0).repeat(n, 1)
        return Sheet(cells, refine_grid(_extend(self.uv, self.corners()), n))

    def corners(self):
        used = np.zeros(self.uv.shape[:2], bool)
        for row in (slice(None, -1), slice(1, None)):
            for col in (slice(None, -1), slice(1, None)):
                used[row, col] |= self.cells
        return used


def joined(sheets):
    """One coordinate per vertex, for shading that may change at a seam."""
    uv = np.zeros_like(sheets[0].uv)
    for sheet in sheets:
        used = sheet.corners()
        uv[used] = sheet.uv[used]
    return uv


def _extend(uv, known):
    """Continue a chart in a straight line two courses past its own edge."""
    uv, known = np.where(known[..., None], uv, 0.0), known.copy()
    for _ in range(2):
        total, count = np.zeros_like(uv), np.zeros(known.shape)
        for axis in (0, 1):
            for way in (1, -1):
                value = np.moveaxis(uv, axis, 0)[::way]
                valid = np.moveaxis(known, axis, 0)[::way]
                use = ~valid[2:] & valid[1:-1] & valid[:-2]
                guess = 2.0 * value[1:-1] - value[:-2]
                np.moveaxis(total, axis, 0)[::way][2:][use] += guess[use]
                np.moveaxis(count, axis, 0)[::way][2:][use] += 1.0
        fresh = count > 0.0
        uv[fresh] = total[fresh] / count[fresh][:, None]
        known |= fresh
    return uv


def _corners(grid, reverse):
    """Corner values of the two outward triangles in every cell."""
    cell = quads(grid).reshape(grid.shape[0] - 1, grid.shape[1] - 1, 4)
    corner = cell[..., [[0, 1, 2], [0, 2, 3]]]
    return corner[..., ::-1] if reverse else corner


def flatten(points, faces, drafted, iterations=40):
    """Lay one cut panel flat, in millimetres, with its warp as drafted.

    `drafted` holds the intended chart at every triangle corner as warp + i
    weft. Only its direction is used, so its origin may change between two
    grids sewn into one panel. Yarn shears over a curve more easily than it
    stretches. The solve therefore spreads the error over the whole panel.
    """
    from scipy.sparse import csc_matrix
    from scipy.sparse.linalg import factorized

    a, b, c = points[faces].transpose(1, 0, 2)
    b, c = b - a, c - a
    length = np.linalg.norm(b, axis=1)
    area = np.linalg.norm(np.cross(b, c), axis=1)
    if length.min() < 1.0e-6 or area.min() < 1.0e-9:
        raise ValueError("Degenerate panel for unrolling")
    along, up = np.sum(b * c, axis=1) / length, area / length
    dx = np.array([-1.0, 1.0, 0.0]) / length[:, None]
    dy = (np.array([-1.0, 0.0, 1.0]) - dx * along[:, None]) / up[:, None]
    weight = np.sqrt(area)
    bend = csc_matrix(
        (
            ((dx + 1j * dy) * weight[:, None]).ravel(),
            (np.repeat(np.arange(len(faces)), 3), faces.ravel()),
        ),
        shape=(len(faces), len(points)),
    )
    normal = bend.conjugate().T @ bend
    solve = factorized((normal.real + 0.65 * normal)[1:, 1:].tocsc())
    turn, gather = bend.conjugate().tocsr(), bend.T.tocsr()

    def phase(z):
        return z / np.maximum(abs(z), 1.0e-12)

    intended = phase(np.sum((dx - 1j * dy) * drafted, axis=1))
    uv, local = np.zeros(len(points), complex), intended
    for _ in range(iterations):
        uv[1:] = solve((gather @ (weight * local))[1:])
        local = phase(turn @ uv)
    # One rotation of the finished panel restores the drafted grain line.
    uv *= phase(np.sum(local.conjugate() * intended * weight**2))
    return np.stack([uv.real, uv.imag], axis=1)


def relax(grid, drafted, reverse=False):
    """A single grid, already cut open along its first and last columns."""
    index = np.arange(np.prod(grid.shape[:2])).reshape(grid.shape[:2])
    faces = _corners(index, reverse).reshape(-1, 3)
    side = -1.0 if reverse else 1.0
    draft = (side * drafted[..., 0] + 1j * drafted[..., 1]).ravel()
    uv = flatten(grid.reshape(-1, 3), faces, draft[faces]) * [side, 1.0]
    return uv.reshape(drafted.shape)


def lay(pattern, cuts):
    """Flatten panels which run over more than one sewn grid.

    `cuts[i]` lists what is cut from grid i as (panel, cells, open column).
    Two parts of one panel meet wherever their grids share a node, except
    along the open column, which is a seam that closes the panel on itself.
    """
    count = len(pattern.base)
    faces, drafted, owner = {}, {}, []
    for i, (piece, parts) in enumerate(zip(pattern.cloth, cuts, strict=True)):
        side = -1.0 if piece.reverse else 1.0
        # Mirrored grids still carry the same hand of twill on their face.
        draft = side * piece.st[..., 0] + 1j * piece.st[..., 1]
        for panel, cells, seam in parts:
            nodes = piece.nodes.astype(np.int64)
            if seam is not None:
                nodes = nodes.copy()
                nodes[:, seam] += count
            f = _corners(nodes, piece.reverse)[cells].reshape(-1, 3)
            corner = _corners(np.arange(nodes.size).reshape(nodes.shape), piece.reverse)
            faces.setdefault(panel, []).append(f)
            drafted.setdefault(panel, []).append(draft.ravel()[corner[cells].reshape(-1, 3)])
            owner.append((i, panel, cells, nodes))
    flat = np.zeros((2 * count, 2))
    charts = {}
    for panel, f in faces.items():
        used, index = np.unique(np.concatenate(f), return_inverse=True)
        uv = flatten(
            pattern.base[used % count], index.reshape(-1, 3), np.concatenate(drafted[panel])
        )
        charts[panel] = flat.copy()
        charts[panel][used] = uv
    sheets = [[] for _ in cuts]
    for i, panel, cells, nodes in owner:
        sheets[i].append(Sheet(cells, charts[panel][nodes]))
    return sheets
