"""Houses of the country, made by the kit that made those of Wharram.

The kit lies in tools/blender. From a plan of a few lines it makes crucks, daub,
a footing of rubble and a coat of straw, no two alike. Here its pieces become a
Mesh without Blender, with larger steps than in the village, and without what
nobody can see from where he can go."""
import sys
from pathlib import Path

import numpy as np

import kit

sys.path.append(str(Path(__file__).parent.parent/'blender'))
import holding_build_parts as parts  # noqa: E402
from holding_build_frame import opening, structure  # noqa: E402
from holding_build_maps import SPEC  # noqa: E402
from holding_build_roof import covering  # noqa: E402
from holding_buildings import Building  # noqa: E402, F401

METRES = {k: np.array(v[2:4]) for k, v in SPEC.items()} | {'stubble': np.array([.292, .292])}


def smooth(p, faces):
    """Normals that go round every edge, as the village has them."""
    n = np.zeros_like(p)
    for f in faces:
        a, b, c = (p[f[:, k]] for k in (0, 1, f.shape[1]-1))
        face = np.cross(b-a, c-a)
        for k in range(f.shape[1]):
            np.add.at(n, f[:, k], face)
    return kit.unit(n)


def poured(mesh, g):
    """One group of the kit as a part of a Mesh. Cut ends get corners of their
    own, so that the light does not run round them."""
    g.remember()
    kind, chart, p = parts.SKINS.pop(g.name)
    colour = np.concatenate(g.colours)
    chart = chart*METRES[kind]
    sides = [f for f in g.faces if f.shape[1] == 4]
    ends = np.concatenate([f for f in g.faces if f.shape[1] == 3] or [np.empty((0, 3), int)])
    square = kind == 'timber' and bool(sides)
    n = smooth(p, sides if square else g.faces)
    quads = np.concatenate(sides) if sides else np.empty((0, 4), int)
    f = np.concatenate([quads[:, [0, 1, 2]], quads[:, [0, 2, 3]]])
    if square:
        own, new = np.unique(ends, return_inverse=True)
        face = np.zeros((len(own), 3))
        flat = np.cross(p[ends[:, 1]]-p[ends[:, 0]], p[ends[:, 2]]-p[ends[:, 0]])
        for k in range(3):
            np.add.at(face, new.reshape(-1, 3)[:, k], flat)
        f = np.concatenate([f, new.reshape(-1, 3)+len(p)])
        p, n = np.concatenate([p, p[own]]), np.concatenate([n, kit.unit(face)])
        colour, chart = np.concatenate([colour, colour[own]]), np.concatenate([chart, chart[own]])
    else:
        f = np.concatenate([f, ends])
    f = f[(f[:, 0] != f[:, 1]) & (f[:, 1] != f[:, 2]) & (f[:, 2] != f[:, 0])]
    used, f = np.unique(f, return_inverse=True)
    mesh.add(p[used], n[used], chart[used], colour[used, :3], kind, f.reshape(-1, 3), colour[used, 4])


def without(mesh, hidden):
    """Leave out every face whose corners are all hidden."""
    v, f = mesh.arrays()
    f = f[~hidden(v[:, :3])[f].all(1)]
    used, f = np.unique(f, return_inverse=True)
    mesh.parts, mesh.faces, mesh.count = [v[used]], [f.reshape(-1, 3).astype('u4')], len(used)
    return mesh


def cottage(spec, coarse=2.2, within=False, walls=True):
    """A house as a Mesh, and what of it one walks against as boxes. within is
    whether he can go into it. If not, it has no inside. Without walls there
    are only the crucks and the roof on them."""
    parts.COARSE = coarse
    try:
        h = parts.Parts(None, spec)
        structure(h)
        for side in 'SENW' if walls else '':
            wall = parts.Wall(h, side)
            wall.build()
            for hole in wall.holes:
                opening(wall, *hole)
        covering(h)
    finally:
        parts.COARSE = 1.
    mesh = kit.Mesh()
    for g in h.groups.values():
        if g.first:
            poured(mesh, g)
    if not within:
        x0, y0, x1, y1 = spec.bounds
        inner = lambda p: ((p[:, 0] > x0+.16) & (p[:, 0] < x1-.16) & (p[:, 1] > y0+.16) & (p[:, 1] < y1-.16) &
                           (p[:, 2] < h.under(abs(p[:, 1]-h.cy))+.20))
        without(mesh, inner)
    return mesh, np.array(h.collisions)
