"""Fine rows of a weave taken together before a gown is thinned.

Hems and cuffs are turned with rows less than a millimetre apart. Left as they
are they take a quarter of all faces of a light gown, and long thin ones above
them cut through the folds.
"""

import numpy as np

SEAM = 0.002  # of the map, more than rounding


def joined(v, t, short):
    """The same cloth without sides shorter than `short` metres. Corners at an
    open edge or a seam stay where they are and draw the others to them."""
    places, weld = np.unique(np.round(v[:, :3], 6), axis=0, return_inverse=True)
    w = weld.reshape(-1)[t]
    t = t.copy()
    while True:
        whole = (w[:, 0] != w[:, 1]) & (w[:, 1] != w[:, 2]) & (w[:, 0] != w[:, 2])
        t, w = t[whole], w[whole]
        ends = np.concatenate((w[:, :2], w[:, 1:], w[:, [2, 0]]))
        corners = np.concatenate((t[:, :2], t[:, 1:], t[:, [2, 0]]))
        turned = ends[:, 0] > ends[:, 1]
        ends[turned], corners[turned] = ends[turned, ::-1], corners[turned, ::-1]
        ends, which, count = np.unique(ends, axis=0, return_inverse=True, return_counts=True)
        which = which.reshape(-1)
        low = apart(v[corners[:, 0], 12:14], which, len(ends))
        rim = (count == 1) | low & apart(v[corners[:, 1], 12:14], which, len(ends))
        lines = np.bincount(ends[rim].reshape(-1), minlength=len(places))
        edge = lines > 0
        # Where a seam meets a hem nothing can move without leaving one of them.
        fixed = edge & (lines != 2)
        long = np.linalg.norm(places[ends[:, 0]] - places[ends[:, 1]], axis=1)
        # A side from one edge to another would close the cloth between them.
        some = np.flatnonzero((long < short) & (rim | ~edge[ends].all(1)) & ~fixed[ends].all(1))
        some = some[np.argsort(long[some], kind="stable")]
        if not len(some):
            return v, t
        # Each corner takes part in one side at a time, the shortest it has.
        best = np.full(len(places), len(some))
        np.minimum.at(best, ends[some], np.arange(len(some))[:, None])
        taken = some[(best[ends[some]] == np.arange(len(some))[:, None]).all(1)]
        a, b = ends[taken].T
        gone = np.where(fixed[a] | edge[a] & ~edge[b], b, a)
        stays = np.where(gone == a, b, a)
        to = np.arange(len(places))
        to[gone] = stays
        t = moved(v, t, w, to, corners)
        w = to[w]


def apart(uv, place, count):
    """Where the pieces of the map that meet do not hang together."""
    low, high = np.full((count, 2), np.inf), np.full((count, 2), -np.inf)
    np.minimum.at(low, place, uv)
    np.maximum.at(high, place, uv)
    return (high - low).max(1) > SEAM


def moved(v, t, w, to, corners):
    """Each corner that goes takes the place and the map of the corner it goes
    to, on its own side of a seam."""
    go = np.flatnonzero(to[w].reshape(-1) != w.reshape(-1))
    flat = t.reshape(-1).copy()
    old = np.unique(flat[go])
    place = np.zeros(len(v), "i8")
    place[t.reshape(-1)] = w.reshape(-1)
    pairs = np.concatenate((corners, corners[:, ::-1]))
    right = to[place[pairs[:, 0]]] == place[pairs[:, 1]]
    pairs = pairs[right & (place[pairs[:, 0]] != place[pairs[:, 1]])]
    new = np.arange(len(v))
    # A corner without such a side has its twin across a seam. It goes to
    # whatever corner lies there with the nearest map.
    lone = np.setdiff1d(old, pairs[:, 0])
    new[pairs[:, 0]] = pairs[:, 1]
    used = np.unique(t)
    order = used[np.argsort(place[used], kind="stable")]
    low = np.searchsorted(place[order], to[place[lone]], "left")
    high = np.searchsorted(place[order], to[place[lone]], "right")
    for c, a, b in zip(lone, low, high):
        there = order[a:b]
        new[c] = there[np.abs(v[there, 12:14] - v[c, 12:14]).sum(1).argmin()]
    flat[go] = new[flat[go]]
    return flat.reshape(-1, 3)
