"""Unroll a measured, singly cut panel for the material chart.

The geometry is untouched. Minimise angular distortion on the neutral
panel, then fit a locally rigid map to keep the grain scale in millimetres.
"""

import numpy as np

from .panels import triangles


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
