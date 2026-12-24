"""Hair and beard that a hood presses back, so that none comes through it.

A strand that grows on the lining side of the cloth stays on that side. Where
it would go through, it bends and lies along the lining. Its length stays. The
places are those of the resting hood. When he turns his head, single hairs can
still go through. Lengths are millimetres.
"""

import os

import numpy as np
from mesh import unit
from scipy.spatial import cKDTree

from .coverage import strands

BACK = 2.6  # from the middle of the cloth to the hairs that lie on its lining
NEAR = 30.0  # strands that stay farther away are left alone
BESIDE = 9.0  # past an edge of the cloth a hair is free


def bent(points, first, end, cloth):
    """The rings of all strands, each with its middle on the lining side.

    `points` holds three corners for each ring, `first` and `end` say which
    belong to one strand, from its root to its tip."""
    place, normal = cloth
    tree = cKDTree(place)
    corner = points.reshape(-1, 3, 3)
    middle = corner.mean(1)
    now = middle.copy()
    first, end = np.asarray(first) // 3, np.asarray(end) // 3

    def side(x):
        away, k = tree.query(x, distance_upper_bound=NEAR)
        found = np.isfinite(away)
        k = np.where(found, k, 0)
        d = x - place[k]
        up = np.einsum("ij,ij->i", d, normal[k])
        beside = np.sqrt(np.maximum((d**2).sum(1) - up**2, 0.0))
        return k, up, found & (beside < BESIDE)

    _, up, there = side(middle[first])
    # A root outside of the hood belongs to hair that hangs over it.
    lives = ~(there & (up > 0.0))
    first, end = first[lives], end[lives]
    for step in range(1, int((end - first).max(initial=1))):
        own = first + step < end
        at = first[own] + step
        long = np.linalg.norm(middle[at] - middle[at - 1], axis=1, keepdims=True)
        x = now[at - 1] + middle[at] - middle[at - 1]
        for _ in range(3):
            k, up, there = side(x)
            through = there & (up > -BACK)
            if not through.any():
                break
            x[through] -= (up[through] + BACK)[:, None] * normal[k[through]]
            x = now[at - 1] + long * unit(x - now[at - 1])
        now[at] = x
    shift = now - middle
    shift[np.abs(shift).max(1) < 1e-6] = 0.0
    return points + np.repeat(shift, 3, axis=0), np.abs(shift).max(1) > 0.05


def under(folder, body, cloth, low):
    """Bend the hair of a fitted man under a cloth, above a height. His file is
    written anew, because another man may share the old one."""
    path = folder / (body["asset"] + ".bin")
    raw = np.fromfile(path, "<u1")
    v = raw[: 64 * body["vertices"]].view("<f4").reshape(-1, 16)
    count = 0
    for first, end, centre, points in strands(folder, body):
        own = centre[:, 2] > low
        base = first[0]
        moved, changed = bent(points.astype(float), first[own] - base, end[own] - base, cloth)
        v[base : base + len(points), :3] = moved * 0.001
        count += int(changed.sum())
    fresh = path.with_suffix(".fresh")
    raw.tofile(fresh)
    os.replace(fresh, path)
    return count
