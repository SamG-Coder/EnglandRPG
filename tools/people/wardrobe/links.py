"""Riveted links of iron and how they lie in a sheet of mail, in millimetres.

The size follows the shirt III.1279 and the aventail III.1280 of the Royal
Armouries, see docs/history/armour.md. Every link goes through two of the row
above and two of the row below. A row leans one way and the next one the other
way. The lean at each spacing is the one that keeps the wires furthest apart.
"""

import numpy as np
from mesh import unit, vertex

from . import wear as marks

OUTSIDE = 12.4
WIRE = (1.9, 1.3)  # across the ring and through it
ROW = 6.8
ALONG = 9.2
RADIUS = 0.5 * (OUTSIDE - WIRE[0])
#: How far apart the middles of two joined links can be, and how near.
OPEN, SHUT = 8.4, 5.4
#: Half the thickness of the sheet.
HALF = 3.6
STEPS, SIDES = 12, 4
IRON = np.array([0.052, 0.047, 0.041])
RUST = np.array([0.150, 0.062, 0.026])


def lean(pitch):
    """Turn of a link out of the sheet about the upright, in radians."""
    return np.radians(np.interp(pitch, [5.5, 7.0, 8.5, 10.5], [33.0, 30.5, 28.0, 25.0]))


def pattern(rng):
    """One hand-made ring in its own plane: a flattened lap with a rivet in it."""
    a = (np.arange(STEPS) + rng.uniform(-0.12, 0.12, STEPS)) * 2 * np.pi / STEPS
    lap = STEPS // 4  # the lap lies at the top of the ring
    near = np.minimum(np.abs(np.arange(STEPS) - lap), 2)
    wide = np.array([1.42, 1.04, 1.0])[near] * 0.5 * WIRE[0]
    deep = np.array([1.20, 1.08, 1.0])[near] * 0.5 * WIRE[1]
    size = RADIUS * (1.0 + 0.014 * np.cos(2 * a + rng.uniform(0, 6)) + rng.uniform(-0.008, 0.008, STEPS))
    out = np.column_stack((np.cos(a), np.sin(a), np.zeros(STEPS)))
    side = (np.arange(SIDES) + 0.5) * 2 * np.pi / SIDES
    cs, sn = 1.22 * np.cos(side), 1.22 * np.sin(side)
    axis = np.array([0.0, 0.0, 1.0])
    p = (out * size[:, None])[:, None] + wide[:, None, None] * cs[:, None] * out[:, None]
    p = p + deep[:, None, None] * sn[:, None] * axis
    n = unit(cs[:, None] / wide[:, None, None] * out[:, None] + sn[:, None] / deep[:, None, None] * axis)
    grid = np.arange(STEPS * SIDES).reshape(STEPS, SIDES)
    b, c = np.roll(grid, -1, 0), np.roll(grid, -1, 1)
    d = np.roll(b, -1, 1)
    faces = np.concatenate((np.stack((grid, b, d), -1).reshape(-1, 3), np.stack((grid, d, c), -1).reshape(-1, 3)))
    # The head of the rivet is hammered to a low cone on the outer side.
    centre = out[lap] * size[lap] + axis * deep[lap] * 1.22 * np.sin(np.pi / 4)
    turn = np.arange(5) * 2 * np.pi / 5
    along = np.cross(axis, out[lap])
    foot = np.cos(turn)[:, None] * out[lap] + np.sin(turn)[:, None] * along
    head = np.vstack((centre + 0.80 * foot - 0.1 * axis, centre + 0.62 * axis))
    lift = np.vstack((unit(foot + 0.55 * axis), axis))
    first = STEPS * SIDES
    cone = np.column_stack((np.arange(5), (np.arange(5) + 1) % 5, np.full(5, 5))) + first
    p = np.concatenate((p.reshape(-1, 3), head))
    n = np.concatenate((n.reshape(-1, 3), lift))
    # Outward faces for a ring whose steps run against the clock.
    flat = np.cross(p[faces[:, 1]] - p[faces[:, 0]], p[faces[:, 2]] - p[faces[:, 0]])
    if (flat * n[faces[:, 0]]).sum() < 0:
        faces = faces[:, ::-1]
    return p, n, np.concatenate((faces, cone))


def frames(along, up):
    """Unit directions along the row, up the sheet and out of it."""
    x = unit(along)
    y = unit(up - x * (up * x).sum(1, keepdims=True))
    return x, y, np.cross(x, y)


def rings(centre, along, up, pitch, odd, seed, patterns=24):
    """Points, directions and faces of every link, one after the other."""
    rng = np.random.default_rng(seed)
    n = len(centre)
    kinds = [pattern(rng) for _ in range(patterns)]
    kind = rng.integers(0, patterns, n)
    shape = np.stack([k[0] for k in kinds])[kind]
    way = np.stack([k[1] for k in kinds])[kind]
    x, y, z = frames(along, up)
    angle = np.where(odd, -1.0, 1.0) * lean(pitch) + rng.normal(0.0, 0.035, n)
    nod, spin = rng.normal(0.0, 0.05, n), rng.normal(0.0, 0.16, n)
    c, s = np.cos(angle)[:, None], np.sin(angle)[:, None]
    a, m = c * x - s * z, s * x + c * z
    c, s = np.cos(nod)[:, None], np.sin(nod)[:, None]
    b, m = c * y + s * m, c * m - s * y
    c, s = np.cos(spin)[:, None], np.sin(spin)[:, None]
    a, b = c * a + s * b, c * b - s * a
    basis = np.stack((a, b, m), 1)
    size = 1.0 + rng.normal(0.0, 0.012, n)[:, None, None]
    points = np.einsum("nvk,nkd->nvd", shape * size, basis) + centre[:, None]
    normals = np.einsum("nvk,nkd->nvd", way, basis)
    count = shape.shape[1]
    faces = kinds[0][2] + (np.arange(n) * count)[:, None, None]
    return points, normals, faces.reshape(-1, 3)


def iron(points, normals, seed, *, wet, rubbed):
    """Vertices of used iron: oiled and grey, bright where it rubs, brown where
    sweat and cloth keep it damp. `wet` and `rubbed` are shares of each link."""
    rng = np.random.default_rng(seed)
    n, count = points.shape[:2]
    p = points.reshape(-1, 3)
    middle = points.mean(1)
    cloud = marks.field(middle, 34.0, 51)
    fine = marks.field(p, 2.6, 52)
    own = rng.normal(0.0, 1.0, n)
    # Rust starts in single links and joins into patches.
    brown = np.clip(0.9 * wet + 0.24 * cloud + 0.20 * own - 0.42, 0.0, 1.0)
    brown = np.repeat(brown, count) * np.clip(0.75 + 0.45 * fine, 0.0, 1.0)
    grey = np.repeat(1.0 + 0.10 * own + 0.10 * cloud, count)
    bright = np.repeat(np.clip(rubbed + 0.12 * own, 0.0, 1.0), count)
    colour = IRON * np.clip(grey, 0.5, 1.6)[:, None]
    colour = colour + brown[:, None] * (RUST - colour)
    rough = 0.44 - 0.10 * bright + 0.05 * fine + 0.36 * brown
    shine = (0.40 + 0.13 * bright) * (1.0 - 0.86 * brown) * np.repeat(np.clip(1.0 + 0.07 * own, 0.8, 1.2), count)
    v = vertex(p * 0.001, normals.reshape(-1, 3), colour, np.clip(rough, 0.24, 0.92), np.clip(shine, 0.03, 0.56))
    return v
