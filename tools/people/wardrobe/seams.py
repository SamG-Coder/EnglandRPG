"""Hand-sewn cloth details attached to the deformed grain of each panel."""

import numpy as np
from mesh import unit

from .textile import cloth


def running(points, normals, tint, pitch=4.8, radius=0.26, seed=1, *, chart=None):
    """Intermittent stitches in millimetres, with both ends buried in the fold."""
    rng = np.random.default_rng(seed)
    dist = np.r_[0.0, np.cumsum(np.linalg.norm(np.diff(points, axis=0), axis=1))]
    count = max(1, round(dist[-1] / pitch))
    spacing = np.cumsum(rng.uniform(0.80, 1.20, count + 1))
    spacing -= spacing[0]
    spacing *= dist[-1] / spacing[-1]
    centre = 0.5 * (spacing[:-1] + spacing[1:])
    width = np.diff(spacing) * rng.uniform(0.43, 0.72, count)
    phase = np.array([-0.5, -0.32, 0.0, 0.32, 0.5])
    coords = centre[:, None] + width[:, None] * phase

    def sample(attr):
        return np.stack([np.interp(coords, dist, a) for a in attr.T], -1)

    curve = sample(points)
    up = unit(sample(normals))
    side = unit(np.cross(up, np.gradient(curve, axis=1)))
    jitter = rng.uniform(-0.34, 0.34, (count, 1)) + rng.uniform(-0.61, 0.61, (count, 1)) * phase
    curve += (
        side * jitter[..., None] + up * np.array([-0.44, 0.03, 0.19, 0.03, -0.44])[None, :, None]
    )
    tangent = unit(np.gradient(curve, axis=1))
    across = unit(np.cross(tangent, up))
    top = np.cross(across, tangent)
    ring = np.arange(7) * (2 * np.pi / 7)
    norm = top[:, :, None] * np.cos(ring)[:, None] + across[:, :, None] * np.sin(ring)[:, None]
    yarn = curve[:, :, None] + norm * radius
    index = np.arange(count * 5 * 7).reshape(count, 5, 7)
    a, b = index[:, :-1], index[:, 1:]
    quad = np.stack((a, np.roll(a, -1, axis=2), np.roll(b, -1, axis=2), b), -1)
    faces = quad.reshape(-1, 4)[:, [[0, 1, 2], [0, 2, 3]]].reshape(-1, 3)
    draw = cloth(yarn.reshape(-1, 3), norm.reshape(-1, 3), tint, faces, roughness=0.8)
    if chart is None:
        return draw
    # Every vertex around a thread section shares its puncture location.
    return draw, np.repeat(sample(chart).reshape(-1, 2), 7, axis=0)
