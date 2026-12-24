"""Buttons, plaques and mounts of gilt silver, in millimetres.

They sit on cloth or leather and belong to the same item as that, because each
one follows the few nodes it is sewn to. The reflection of a point says that it
is metal, see shaders/fabric.glsl.
"""

import numpy as np
from mesh import unit, vertex

from .panels import triangles

GOLD = np.array([0.93, 0.66, 0.30])
SILVER = np.array([0.88, 0.86, 0.81])
#: The part of the light that a point of metal reflects. Cloth stays below .07.
SHINE = 0.92
ROUGH = 0.27


def frame(normal, up):
    """Unit directions to the side, upwards and out of the cloth."""
    out = unit(np.asarray(normal, float))
    side = unit(np.cross(up, out))
    return np.array([side, np.cross(out, side), out])


def metal(points, normals, faces, colour=GOLD, rough=ROUGH):
    """One draw of metal. Points and directions are on the Village axes."""
    v = vertex(points * 0.001, normals, np.broadcast_to(colour, points.shape), rough, SHINE)
    return "cloth", v, faces


def sheet(grid, colour=GOLD, rough=ROUGH, out=None):
    """A grid of points as metal. `out` tells which side is seen."""
    a, b = np.gradient(grid, axis=(1, 0))
    normal = unit(np.cross(a, b))
    flip = (normal * out).sum() < 0.0 if out is not None else False
    normal = -normal if flip else normal
    index = np.arange(grid.size // 3).reshape(grid.shape[:2])
    return metal(grid.reshape(-1, 3), normal.reshape(-1, 3), triangles(index, flip), colour, rough)


def turned(profile, axes, at, *, sides=28, lobes=0, depth=0.0, colour=GOLD, rough=ROUGH):
    """A body of revolution. The profile lists radius and height above the cloth."""
    r, z = np.asarray(profile, float).T
    a = np.linspace(0.0, 2.0 * np.pi, sides + 1)
    wave = 1.0 + depth * np.cos(lobes * a) if lobes else np.ones_like(a)
    share = np.clip(r / r.max(), 0.0, 1.0)[:, None]
    wide = r[:, None] * (1.0 + (wave - 1.0) * share)
    local = np.stack((wide * np.cos(a), wide * np.sin(a), np.broadcast_to(z[:, None], wide.shape)), -1)
    grid = at + local @ axes
    # The middle of each quad looks away from the axis or outwards.
    away = local * [1.0, 1.0, 0.6] - [0.0, 0.0, 0.3 * z.mean()]
    return sheet(grid, colour, rough, out=away @ axes)


def button(at, axes, radius, high=0.78):
    """A hollow dome with eight shallow lobes on a short shank."""
    t = np.linspace(0.0, 0.5 * np.pi, 9)
    dome = np.column_stack((radius * np.cos(t), radius * (0.16 + high * np.sin(t))))
    under = np.array([[0.22 * radius, -0.4], [0.24 * radius, 0.10 * radius], [0.86 * radius, 0.06 * radius]])
    profile = np.vstack((under, dome))
    profile[-1, 0] = 0.02
    return turned(profile, axes, at, sides=32, lobes=8, depth=0.05)


def block(corners, axes, at, high, *, bevel=0.8, colour=GOLD, rough=ROUGH):
    """A flat plate with sloping edges. The corners run round its outline."""
    p = np.asarray(corners, float)
    middle = p.mean(0)
    rings = []
    for inside, z in ((0.0, 0.0), (0.0, high - bevel), (bevel, high)):
        way = p - middle
        rings.append(np.column_stack((middle + way * (1.0 - inside / np.abs(way).max()), np.full(len(p), z))))
    ring = np.array(rings)
    ring = np.concatenate((ring, ring[:, :1]), 1)
    parts = []
    for k in range(2):
        a, b = ring[k], ring[k + 1]
        for i in range(len(p)):
            quad = np.array([[a[i], a[i + 1]], [b[i], b[i + 1]]])
            parts.append(sheet(at + quad @ axes, colour, rough, out=(quad.mean((0, 1)) - [*middle, 0.0]) @ axes))
    top = ring[2][:-1]
    fan = np.vstack((top, top.mean(0)))
    n = len(top)
    faces = np.column_stack((np.arange(n), np.roll(np.arange(n), -1), np.full(n, n)))
    face = np.cross(fan[faces[0, 1]] - fan[faces[0, 0]], fan[faces[0, 2]] - fan[faces[0, 0]])
    faces = faces if face[2] > 0 else faces[:, ::-1]
    parts.append(metal(at + fan @ axes, np.broadcast_to(axes[2], fan.shape), faces, colour, rough))
    return joined(parts)


def joined(parts):
    """Several draws of one layer as one."""
    parts = list(parts)
    first = np.cumsum([0, *(len(v) for _, v, _ in parts[:-1])])
    faces = [t + k for (_, _, t), k in zip(parts, first, strict=True)]
    return parts[0][0], np.concatenate([v for _, v, _ in parts]), np.concatenate(faces)
