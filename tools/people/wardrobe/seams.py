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
    jitter = rng.uniform(-0.34, 0.34, (count, 1)) + rng.uniform(-1.0, 1.0, (count, 1)) * phase
    curve += (
        side * jitter[..., None] + up * np.array([-0.44, 0.03, 0.19, 0.03, -0.44])[None, :, None]
    )
    tangent = unit(np.gradient(curve, axis=1))
    across = unit(np.cross(tangent, up))
    top = np.cross(across, tangent)
    ring = np.arange(7) * (2 * np.pi / 7)
    norm = top[:, :, None] * np.cos(ring)[:, None] + across[:, :, None] * np.sin(ring)[:, None]
    # Some stitches are pulled in further than others and nearly disappear.
    pull = rng.uniform(0.0, 0.17, count)[:, None, None]
    girth = radius * rng.uniform(0.80, 1.06, count)[:, None, None, None]
    yarn = (curve - up * pull)[:, :, None] + norm * girth
    # The cloth around a stitch is darkened by its own relief. Plain thread
    # has none, so give it the same loss, and let both ends sink into shade.
    shade = 0.64 * rng.normal(1.0, 0.12, count).clip(0.70, 1.25)
    shade = shade[:, None] * [0.52, 0.93, 1.0, 0.93, 0.52]
    tint = np.repeat((shade[..., None] * np.asarray(tint)).reshape(-1, 3), 7, axis=0)
    index = np.arange(count * 5 * 7).reshape(count, 5, 7)
    a, b = index[:, :-1], index[:, 1:]
    quad = np.stack((a, np.roll(a, -1, axis=2), np.roll(b, -1, axis=2), b), -1)
    faces = quad.reshape(-1, 4)[:, [[0, 1, 2], [0, 2, 3]]].reshape(-1, 3)
    draw = cloth(yarn.reshape(-1, 3), norm.reshape(-1, 3), tint, faces, roughness=0.8)
    if chart is None:
        return draw
    # Every vertex around a thread section shares its puncture location.
    return draw, np.repeat(sample(chart).reshape(-1, 2), 7, axis=0)
