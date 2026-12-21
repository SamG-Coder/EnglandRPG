"""Settle a newly cut garment on its fitting shell under gravity."""

import numpy as np

from .panels import accumulate


def constraints(q):
    """Unique warp/weft links, shear diagonals, and two-edge bending stencils."""
    groups = []
    for edges in (q[:, [0, 3, 1, 2]], q):
        a, b = np.sort(edges.reshape(-1, 2), axis=1).T
        ab = np.unique(np.column_stack((a, b)), axis=0)
        groups.append(ab)
    diagonal = q[:, [0, 2, 1, 3]].reshape(-1, 2)
    # Two neighbouring quads form one hinge. Its opposite corners limit
    # collapse independently of cloth stretch. Keep signed panel curvature
    # in the initial fit through the corresponding shell distances.
    side = np.vstack([q[:, [i, (i + 1) % 4]] for i in range(4)])
    far = np.vstack([q[:, [(i + 3) % 4, (i + 2) % 4]] for i in range(4)])
    edges = np.sort(side, axis=1)
    _, key, counts = np.unique(edges, axis=0, return_inverse=True, return_counts=True)
    if (counts > 2).any():
        raise ValueError("Non-manifold garment seam")
    order = np.argsort(key)
    pairs = order[counts[key[order]] == 2].reshape(-1, 2)
    if not np.array_equal(side[pairs[:, 0]], side[pairs[:, 1], ::-1]):
        raise ValueError("Inconsistent facing along garment seam")
    ends = far[pairs]
    bend = np.stack([ends[:, 0], ends[:, 1, ::-1]], axis=-1).reshape(-1, 2)
    bend = np.unique(np.sort(bend, axis=1), axis=0)
    return *groups, diagonal, bend


def settle(pattern, shape, slack, mass, thickness, steps=18):
    """XPBD relaxation in millimetres, 120 Hz.

    The warped, eased cut gives seam lengths. The pre-pleated shape supplies
    bend memory (weaker than stretch). A one-sided plane per registered node
    keeps this *fitting* solve local to its own side of the body.
    """
    links = constraints(pattern.cells)
    edges = np.concatenate(links)
    i, j = edges.T
    stretch = np.linalg.norm(pattern.base[i] - pattern.base[j], axis=1)
    fullness = (slack[i] + slack[j]) * 0.5
    ratio = np.repeat([0.24, 1.0, 0.61, 0.50], list(map(len, links)))
    cut = stretch * (1 + fullness * ratio)
    eased = np.linalg.norm(shape[i] - shape[j], axis=1)
    length = np.clip(cut, 0.94 * eased, 1.022 * eased)
    alpha = np.repeat([0.03, 0.025, 0.24, 1.95], list(map(len, links)))
    weight = mass[i] + mass[j]
    incidence = np.bincount(np.r_[i, j], minlength=len(mass))
    relaxation = (2.35 * mass / np.maximum(incidence, 1))[:, None]
    response = weight + alpha
    x = shape.copy()
    velocity = np.zeros_like(x)
    for _ in range(steps):
        last = x.copy()
        velocity[:, 1] -= 9810 / 120**2
        x += velocity * mass[:, None]
        multipliers = np.zeros_like(length)
        for _ in range(5):
            d = x[i] - x[j]
            r = np.maximum(1e-7, np.sqrt(np.einsum("ij,ij->i", d, d)))
            force = (length - r - alpha * multipliers) / response
            multipliers += force
            change = d * (force / r)[:, None]
            x += (accumulate(i, change, len(x)) - accumulate(j, change, len(x))) * relaxation
            x += 0.019 * mass[:, None] * (shape - x)
            gap = np.sum((x - pattern.base) * pattern.normal, axis=1)
            x += pattern.normal * np.maximum(0.0, thickness - gap)[:, None]
        velocity = 0.66 * (x - last)
    return x
