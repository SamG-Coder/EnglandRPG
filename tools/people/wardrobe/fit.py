"""Swept garment sections fitted to the visible wearer and earlier layers.

Work in Village millimetres, +Z up. Intersect rays from a section's centre
with the supporting half planes of a slice. This bridges small folds and
leaves the cross-section convex without scaling a body's surface normals.
"""

import numpy as np

from .panels import ramp


def vertices(folder, item):
    """Read the metric positions of a prepared, covered garment."""
    shape = (item["vertices"], 16)
    data = np.memmap(folder / (item["asset"] + ".bin"), "<f4", "r", shape=shape)
    return data[:, :3].astype(float) * 1000.0


def studio(points):
    return points[..., [0, 2, 1]] * [1.0, 1.0, -1.0]


def soften(grid, passes=1, *, axis=0, loop=False):
    """Smooth a sampled field while retaining the two end levels."""
    for _ in range(passes):
        g = np.moveaxis(grid, axis, 0)
        m = (np.roll(g, -1, 0) + 2 * g + np.roll(g, 1, 0)) * 0.25
        if not loop:
            m[[0, -1]] = g[[0, -1]]
        grid = np.moveaxis(m, 0, axis)
    return grid


def support(cloud, levels, centre, directions, margin, halfwidth=7.0):
    """Radius in each direction at each sampled level. Input axes X, Y, Z."""
    plane = np.linspace(0, 2 * np.pi, 96, endpoint=False)
    normals = np.column_stack((np.cos(plane), np.sin(plane)))
    dots = np.maximum(directions @ normals.T, 1.0e-5)
    points = cloud[cloud[:, 2].argsort()]
    radii = np.empty((len(levels), len(directions)))
    for i, z in enumerate(levels):
        start, end = np.searchsorted(points[:, 2], [z - halfwidth, z + halfwidth])
        section = points[start:end, :2] - centre[i]
        if len(section) < 3:
            raise ValueError(f"Missing fitting ring at {z:g} mm")
        limits = (section @ normals.T).max(0) + margin[i]
        if limits.min() <= 0.0:
            raise ValueError(f"Centre outside the fitting surface at {z:g} mm")
        radii[i] = (limits / dots).min(1)
    return radii


def ring_field(cloud, levels, centre, directions, gap):
    radius = support(cloud, levels, centre, directions, gap)
    # Blend the envelope, retaining small raised landmarks under the cloth.
    smoothed = soften(soften(radius, 4, axis=1, loop=True), 3)
    radius = soften(np.maximum(smoothed, radius - 1.1), 1, axis=1, loop=True)
    return centre[:, None, :] + radius[..., None] * directions


def interpolate(field, levels, heights):
    """Follow a sloped cut edge without stretching the texture chart."""
    i = np.searchsorted(levels, heights).clip(1, len(levels) - 1)
    j = np.arange(field.shape[1])
    t = ((heights - levels[i - 1]) / (levels[i] - levels[i - 1]))[..., None]
    return field[i - 1, j] * (1.0 - t) + field[i, j] * t


def arc_distance(a, axis):
    steps = np.linalg.norm(np.diff(a, axis=axis), axis=-1)
    return np.cumsum(np.insert(steps, 0, 0.0, axis=axis), axis=axis)


def grain(points, angle=0.0):
    """Measure cloth in mm along each course. Rotate onto the bias if needed."""
    u, v = arc_distance(points, 1), arc_distance(points, 0)
    # Measure across a shaped head before trimming its top edge.
    level = points[..., 2]
    centred = u - u[:, -1:] * 0.5
    length = np.maximum(1.0, np.ptp(level, axis=1, keepdims=True))
    blend = ramp(length, 8.0, 46.0)
    width = np.gradient(points[..., :2], axis=1)
    base = np.cumsum(np.linalg.norm(width, axis=-1), axis=1)
    flat = base - (base[:, 0:1] + base[:, -1:]) * 0.5
    q = np.stack([centred * (1.0 - blend) + flat * blend, v], -1)
    c, s = np.cos(angle), np.sin(angle)
    return q @ np.array([[c, s], [-s, c]])
