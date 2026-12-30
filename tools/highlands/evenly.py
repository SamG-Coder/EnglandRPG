"""Meshes put right: maps laid anew where they were drawn out, on the edge of a
step or in the reveal of a door, maps in pieces so that none comes again beside
itself, and ground cut along the line where one kind of it ends."""
import sys
from pathlib import Path

import numpy as np
from scipy.sparse import coo_matrix
from scipy.sparse.csgraph import connected_components

HERE = Path(__file__).parent
sys.path[:0] = [str(HERE.parent/'city'), str(HERE.parent/'way')]
import kit  # noqa: E402
from path import dice  # noqa: E402

# Kinds with a grain that runs no particular way, and how much longer than wide a
# spot on their maps may be drawn, and over how many metres nobody minds. Those with
# a grain along them keep it as long as they can.
ALONG = 'timber', 'bark', 'endgrain'
GRAIN, MOST, RUN = ('crag', 'limestone', 'lime_mortar', 'iron', 'earth', 'plaster', 'limewash', 'chalk'), 1.8, .06


def drawn(p, uv, f):
    """How much longer than wide each triangle draws its map, over how many metres
    it does so, and how many times too large the map lies on it."""
    a, b = p[f[:, 1]]-p[f[:, 0]], p[f[:, 2]]-p[f[:, 0]]
    c, d = uv[f[:, 1]]-uv[f[:, 0]], uv[f[:, 2]]-uv[f[:, 0]]
    u, v = a*d[:, 1:]-b*c[:, 1:], b*c[:, :1]-a*d[:, :1]
    x, y, z = (u*u).sum(1), (v*v).sum(1), (u*v).sum(1)
    large = .5*(x+y+np.hypot(x-y, 2.*z))
    area = np.linalg.norm(np.cross(a, b), axis=1)
    turn = .5*np.arctan2(2.*z, x-y)
    axis = kit.unit(u*np.cos(turn)[:, None]+v*np.sin(turn)[:, None])
    e, h = (a*axis).sum(1), (b*axis).sum(1)
    run = np.maximum(np.maximum(e, h), 0.)-np.minimum(np.minimum(e, h), 0.)
    lies = abs(c[:, 0]*d[:, 1]-c[:, 1]*d[:, 0])
    return large/np.maximum(area*lies, 1e-25), run, np.sqrt(area/np.maximum(lies, 1e-12))


def evenly(v, f):
    """Corners and triangles of a mesh whose drawn out faces have a map that is
    laid from where they look, and so have those whose map is much too small or
    too large. Each stone has its own piece of it."""
    kinds = [kit.KIND[k] for k in GRAIN+ALONG if k in kit.KIND]
    along = [kit.KIND[k] for k in ALONG if k in kit.KIND]
    on = np.where(np.isin(v[f[:, 0], 12], kinds))[0]
    if not len(on):
        return v, f
    ratio, run, size = drawn(v[f[on], :3].reshape(-1, 3).astype(float), v[f[on], 10:12].reshape(-1, 2).astype(float), np.arange(3*len(on)).reshape(-1, 3))
    grain = np.isin(v[f[on, 0], 12], along)
    long = run > RUN
    on = on[np.where(grain, long & (ratio > 2.9), long & ((ratio > MOST) | (size > 1.9)) | (size < .55))]
    if not len(on):
        return v, f
    p = v[:, :3].astype(float)
    a, b = f[:, [0, 1]].ravel(), f[:, [1, 2]].ravel()
    own = connected_components(coo_matrix((np.ones(len(a), 'i1'), (a, b)), (len(v), len(v))), False)[1]
    side = np.cross(p[f[on, 1]]-p[f[on, 0]], p[f[on, 2]]-p[f[on, 0]])
    axis = abs(side).argmax(1)
    key, back = np.unique((f[on].astype('i8')*3+axis[:, None]).ravel(), return_inverse=True)
    corner, axis = key//3, key % 3
    new = v[corner].copy()
    lot = np.stack([dice(own[corner], axis, 641+k) for k in (0, 1)], 1)*7.
    sides = np.array([[1, 2], [0, 2], [0, 1]])[axis]
    if along:
        # wood runs the longer way of its piece
        low, high = np.full((own.max()+1, 3), 9e9), np.full((own.max()+1, 3), -9e9)
        np.minimum.at(low, own, p)
        np.maximum.at(high, own, p)
        size = np.take_along_axis((high-low)[own[corner]], sides, 1)
        turn = np.isin(v[corner, 12], along) & (size[:, 0] > size[:, 1])
        sides[turn] = sides[turn][:, ::-1]
    new[:, 10:12] = np.take_along_axis(p[corner], sides, 1)+lot
    f = f.copy()
    f[on] = (back.reshape(-1, 3)+len(v)).astype(f.dtype)
    return np.concatenate([v, new]), f


def islands(f, group, uv, seed, turned=True):
    """The same triangles with a piece of the map for each group of them, so that no
    map comes again beside itself. Returns the corners they use, their places on
    the map, and the triangles."""
    group = np.unique(group, return_inverse=True)[1].astype('i8')
    key, back = np.unique((f.astype('i8')*(group.max()+1)+group[:, None]).ravel(), return_inverse=True)
    corner, own = key//(group.max()+1), key % (group.max()+1)
    a = 6.2831*dice(own, 0*own, seed)*turned
    c, s, q = np.cos(a), np.sin(a), uv[corner]
    place = np.stack([dice(own, 0*own, seed+k) for k in (1, 2)], 1)*40.
    return corner, np.stack([q[:, 0]*c-q[:, 1]*s, q[:, 0]*s+q[:, 1]*c], 1)+place, back.reshape(-1, 3)


def parted(v, f, pick, column, name):
    """Triangles cut along the line on which a column of their corners is nought.
    pick says what kind each triangle is; those above the line get this name."""
    high = v[:, column] > 0.
    many = high[f].sum(1)
    mixed = np.where((many == 1) | (many == 2))[0]
    pick = pick.copy()
    pick[many == 3] = name
    if not len(mixed):
        return v, f, pick
    # the corner that is alone on its side comes first
    g = f[mixed]
    alone = (high[g] == (many[mixed] == 1)[:, None]).argmax(1)
    g = np.stack([g[np.arange(len(g)), (alone+k) % 3] for k in range(3)], 1).astype('i8')
    ends = np.concatenate([g[:, [0, 1]], g[:, [0, 2]]])
    own, back = np.unique(np.sort(ends, 1), axis=0, return_inverse=True)
    a, b = v[own[:, 0]], v[own[:, 1]]
    # not quite at a corner, for that would leave a sliver
    t = np.clip(a[:, column]/(a[:, column]-b[:, column]), .04, .96)[:, None]
    new = a+(b-a)*t
    one, two = back.ravel().reshape(2, -1)+len(v)
    first = np.stack([g[:, 0], one, two], 1)
    rest = np.concatenate([np.stack([one, g[:, 1], g[:, 2]], 1), np.stack([one, g[:, 2], two], 1)])
    up = many[mixed] == 1
    was = pick[mixed]
    whole = np.ones(len(f), bool)
    whole[mixed] = False
    return (np.concatenate([v, new]), np.concatenate([f[whole], first, rest]),
            np.concatenate([pick[whole], np.where(up, name, was), np.tile(np.where(up, was, name), 2)]))
