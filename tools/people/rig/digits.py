"""Pose the four fingers in a common positive-X palm frame."""

import numpy as np

# Lateral centre, MCP, PIP and DIP levels in the donor rest draw.
CHAINS = np.array(
    [
        [202.0, 736.0, 717.0, 700.0],
        [224.0, 741.0, 704.0, 678.0],
        [248.0, 746.0, 702.0, 672.0],
        [276.0, 744.0, 707.0, 679.0],
    ]
)
# The little finger rests further into flexion than the index.
FLEXION = np.array([[10.0, 22.0, 9.0], [8.0, 15.0, 5.0], [7.0, 14.0, 6.0], [5.0, 11.0, 4.0]])
PIVOTS = np.array([[19.0, 24.0, 29.0], [13.0, 15.0, 22.0], [9.0, 11.0, 16.0], [13.0, 15.0, 20.0]])


def ease(t, a, b):
    t = np.clip((t - a) / (b - a), 0.0, 1.0)
    return t * t * (3 - 2 * t)


def relax(arm, delta, amount, membership):
    """Distal-first rotations keep each pivot fixed in its parent's frame."""
    sites = (arm[:, 1] < 813.0 + delta) & (membership > 0.5)
    p = arm[sites]
    x, h, z = p.T
    y = h - delta
    weights = [ease(x, a, b) for a, b in [(207.0, 217.0), (231.0, 240.0), (256.0, 268.0)]]
    u, v, w = weights
    fingers = np.stack((1 - u, u - v, v - w, w), axis=1)
    thumb = ease(x, 286.0, 304.0) * ease(y, 812.0, 765.0)
    angles = fingers @ np.radians(FLEXION) * (amount * (1 - thumb))[:, None]
    level = fingers @ CHAINS[:, 1:]
    depth = fingers @ PIVOTS
    q = p.copy()
    for i in (2, 1, 0):
        a = angles[:, i] * ease(y - level[:, i], 10.0, -10.0)
        c, s = np.cos(a), np.sin(a)
        dy = q[:, 1] - delta - level[:, i]
        dz = q[:, 2] - depth[:, i]
        q[:, 1] += dy * (c - 1) + s * dz
        q[:, 2] += dz * (c - 1) - s * dy
    # A small amount of adduction and thumb opposition closes the web
    # without pulling the radial side of the palm along with the thumb.
    q[:, 0] += (244.0 - x) * 0.13 * ease(y, 742.0, 662.0) * amount * (1.0 - thumb)
    a = np.radians(9.0) * amount * thumb
    c, s = np.cos(a), np.sin(a)
    dx, dy = x - 282.0, y - 790.0
    q[:, 0] += dx * (c - 1) + s * dy
    q[:, 1] += dy * (c - 1) - s * dx
    result = arm.copy()
    result[sites] = q
    return result
