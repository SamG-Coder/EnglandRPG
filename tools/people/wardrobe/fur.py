"""Miniver, the winter skins of the squirrel, as a lining and an edge.

White bellies lie in rows and keep a rim of the grey back. No two skins are of
one size, and the hair of each lies over the head of the next. The hairs are
single slim blades, each on its own root, and lie down towards the edge. Some
long guard hairs stand out of the soft ones.
"""

import numpy as np
from mesh import unit, vertex

from .sewn import take

PELT = np.array([36.0, 62.0])  # width and height of one skin as it is sewn in
WHITE = np.array([0.74, 0.69, 0.60])
GREY = np.array([0.105, 0.100, 0.105])
LONG = 9.5  # millimetres
WIDE = 0.78
STAND = 0.42  # share of a hair that points away from the skin
GUARD = 0.10  # of all hairs, and so much longer and thinner are they
LONGER, SLIMMER = 1.75, 0.55


def lot(*numbers):
    """The same made-up share between nothing and one for the same whole
    numbers."""
    return np.mod(sum(k * n for k, n in zip((0.7548777, 0.5698403, 0.3819660), numbers, strict=False)) + 0.37, 1.0)


def tint(flat):
    """The colour of the fur at places on the uncut lining."""
    bend = 5.0 * np.sin(0.017 * flat[..., 0] + 1.3) + 3.0 * np.sin(0.041 * flat[..., 0])
    along = (flat[..., 1] + bend) / PELT[1]
    row = np.floor(along)
    across = flat[..., 0] / PELT[0] + 0.5 * np.mod(row, 2.0) + 0.22 * np.sin(2.1 * row)
    column = np.floor(across)
    one, two = lot(row, column), lot(column, row)
    x = np.mod(across, 1.0) - 0.5 + 0.07 * (one - 0.5)
    y = np.mod(along, 1.0) - 0.42 + 0.12 * (two - 0.5)
    # A belly is round below and narrows to the neck.
    wide = 0.36 + 0.09 * two - 0.20 * np.clip(y / 0.58, 0.0, 1.0) ** 1.6
    rim = np.hypot(x / wide, np.minimum(y, 0.0) / 0.40 + np.maximum(y - 0.38, 0.0) / 0.20)
    # The hairs of white and grey mix where they meet.
    share = np.clip((1.16 - rim) / 0.42, 0.0, 1.0)
    share = (share * share * (3.0 - 2.0 * share))[..., None]
    grey = GREY * (0.8 + 0.5 * one)[..., None]
    return grey + (WHITE * (0.90 + 0.12 * two)[..., None] - grey) * share


def skin(point, normal, flat):
    """Colour of the skin under the hairs, as those shade it."""
    return 0.62 * tint(flat)


def hairs(panel, inside, density, rng, *, near=None, tint=tint, room=None):
    """Blades on one piece of cloth, as a draw and their places on the grid.

    `density` counts hairs on a square millimetre. `near` tells how likely one
    grows at each node, from nothing to one, and `tint` the colour of the fur at
    places on the uncut cloth. `room` is the height that is free over each node,
    where something lies on the fur and presses it down."""
    flat, point, normal = panel.flat, panel.inner if inside else panel.outer, panel.normal
    normal = -normal if inside else normal
    across = np.linalg.norm(np.diff(flat, axis=1), axis=-1)[:-1]
    along = np.linalg.norm(np.diff(flat, axis=0), axis=-1)[:, :-1]
    many = across * along * density
    if near is not None:
        many = many * near[:-1, :-1]
    count = rng.poisson(many)
    i, j = np.indices(count.shape)
    i, j = (np.repeat(k.ravel(), count.ravel()) for k in (i, j))
    chart = np.column_stack((i, j)) + rng.random((len(i), 2))
    root, out = take(point, chart), unit(take(normal, chart))
    at = take(flat, chart)
    # Down the cloth, towards its lower edge, and a little to both sides.
    down = unit(-take(np.gradient(point, axis=0), chart))
    side = np.cross(out, down)
    lean = rng.normal(0.0, 0.34, len(root))[:, None]
    stand = STAND * rng.uniform(0.6, 1.5, len(root))[:, None]
    long = LONG * rng.uniform(0.62, 1.15, len(root))[:, None]
    wide = 0.5 * WIDE * rng.uniform(0.7, 1.25, len(root))[:, None]
    guard = rng.random(len(root))[:, None] < GUARD
    long, wide = np.where(guard, LONGER * long, long), np.where(guard, SLIMMER * wide, wide)
    if room is not None:
        stand = np.minimum(stand, np.maximum(take(room, chart)[:, None], 0.4) / (0.55 * long))
    way = unit(down + lean * side + stand * out)
    flank = unit(np.cross(way, out))
    # It bows back to the skin at its tip.
    middle = root + 0.55 * long * way
    tip = root + long * unit(way - 0.22 * stand * out)
    p = np.stack((root - wide * flank, root + wide * flank, middle - 0.8 * wide * flank, middle + 0.8 * wide * flank, tip), 1)
    soft = unit(out + 0.30 * rng.normal(size=root.shape) + 0.25 * way)
    n = np.repeat(soft[:, None], 5, 1)
    colour = tint(at) * rng.uniform(0.82, 1.14, (len(root), 1))
    colour = np.where(guard, 0.72 * colour, colour)
    shade = np.array([0.55, 0.55, 0.92, 0.92, 1.12])[:, None]
    colour = np.clip(colour[:, None] * shade, 0.0, 0.95)
    first = 5 * np.arange(len(root))[:, None, None]
    faces = first + np.array([[0, 1, 3], [0, 3, 2], [2, 3, 4]])
    v = vertex(p.reshape(-1, 3) * 0.001, n.reshape(-1, 3), colour.reshape(-1, 3), 0.62, 0.03)
    return ("cloth", v, faces.reshape(-1, 3)), np.repeat(chart, 5, 0)
