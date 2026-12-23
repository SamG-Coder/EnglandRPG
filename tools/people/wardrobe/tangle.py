"""Find and free cloth that has passed through itself.

No contact can undo a crossing, as deep in the fold of an armpit. The few nodes
around such a place are smoothed until the cloth lies clear."""

import numpy as np
from scipy import sparse
from scipy.sparse.linalg import spsolve
from scipy.spatial import cKDTree

from . import cut as pattern

BLOCK = 120_000  # sides of the mesh that are compared at once
PATIENCE = 20  # rounds before stubborn cloth is pressed thin or laid anew


def length(v):
    return np.sqrt(np.einsum("...k,...k->...", v, v))


def alike(size):
    """Groups of like size. A few faces are stretched far beyond the rest."""
    k = np.ceil(2.0 * np.log2(np.maximum(size / np.percentile(size, 90.0), 1.0)))
    return [np.flatnonzero(k == j) for j in np.unique(k)]


class Tangle:
    """The mesh of one cut, or of several layers with that cut. Then only the
    layers are compared with each other."""

    def __init__(self, layout, layers=1):
        self.count, self.layers = layout.count(), layers
        self.around = layout.around()
        self.group, self.node = layout.sewn()
        place = np.arange(self.count)
        first = np.full(self.group.max() + 1, self.count)
        np.minimum.at(first, self.group, self.node)
        place[self.node] = first[self.group]
        faces, sides = [], []
        for name in pattern.NAMES:
            g = layout.grid(name)
            a, b, c, d = g[:-1, :-1], g[:-1, 1:], g[1:, 1:], g[1:, :-1]
            faces += [np.stack(k, -1).reshape(-1, 3) for k in ((a, b, c), (a, c, d))]
            runs = ((g[:-1], g[1:]), (g[:, :-1], g[:, 1:]), (a, c))
            sides += [np.stack(k, -1).reshape(-1, 2) for k in runs]

        def repeat(parts):
            parts = np.concatenate(parts)
            return np.concatenate([parts + k * self.count for k in range(layers)]).astype(np.int32)

        self.faces, self.sides, self.place = repeat(faces), repeat(sides), repeat([place])

    def find(self, x, near=None, worn=None):
        """Nodes of every side that passes through a face, and of that face.

        Look only near the given nodes, and only at the nodes that are worn."""
        faces, sides = self.faces, self.sides
        if worn is not None:
            faces, sides = (k[worn[k].all(1)] for k in (faces, sides))
        if near is not None:
            faces, sides = (k[near[k].any(1)] for k in (faces, sides))
        if not len(faces) or not len(sides):
            return np.zeros(0, int)
        a, b, c = (x[faces[:, k]] for k in range(3))
        middle = (a + b + c) / 3.0
        reach = np.max([length(k - middle) for k in (a, b, c)], axis=0)
        trees = [(k, cKDTree(middle[k]), reach[k].max()) for k in alike(reach)]
        found = []
        for start in range(0, len(sides), BLOCK):
            some = sides[start : start + BLOCK]
            p, q = x[some[:, 0]], x[some[:, 1]]
            half = 0.5 * length(q - p)
            for i in alike(half):
                tree = cKDTree(0.5 * (p[i] + q[i]))
                for j, other, wide in trees:
                    pairs = tree.sparse_distance_matrix(other, half[i].max() + wide, output_type="ndarray")
                    e, f = i[pairs["i"]], j[pairs["j"]]
                    found += self.crossing(some, faces, (p, q), (a, b, c), e, f)
        return np.concatenate(found)

    def crossing(self, sides, faces, ends, corners, e, f):
        if self.layers > 1:
            apart = sides[e, 0] // self.count != faces[f, 0] // self.count
        else:
            # Neighbours share a node, or two nodes that are sewn together.
            apart = (self.place[sides[e]][:, :, None] != self.place[faces[f]][:, None]).all((1, 2))
        e, f = e[apart], f[apart]
        (p, q), (a, b, c) = ends, corners
        n = np.cross(b[f] - a[f], c[f] - a[f])
        s, t = (np.einsum("ij,ij->i", k[e] - a[f], n) for k in (p, q))
        k = s * t < 0
        e, f, n, s, t = (v[k] for v in (e, f, n, s, t))
        w = p[e] + (s / (s - t))[:, None] * (q[e] - p[e])
        inside = np.ones(len(e), bool)
        for u, v in ((a, b), (b, c), (c, a)):
            inside &= np.einsum("ij,ij->i", np.cross(v[f] - u[f], w - u[f]), n) >= 0
        return [sides[e[inside]].ravel(), faces[f[inside]].ravel()]

    def weld(self, x):
        """One value at every sewn node."""
        size = np.bincount(self.group)
        for k in range(x.shape[1]):
            x[self.node, k] = (np.bincount(self.group, x[self.node, k]) / size)[self.group]

    def spread(self, nodes, steps):
        """A share that falls from one at the nodes to nothing around them."""
        share = np.zeros(self.count)
        share[nodes % self.count] = 1.0
        for _ in range(steps):
            share = np.maximum(share, 0.75 * share[self.around].max(1))
            joined = np.zeros(self.group.max() + 1)
            np.maximum.at(joined, self.group, share[self.node])
            share[self.node] = joined[self.group]
        return share

    def smooth(self, x, share, times=4):
        for _ in range(times):
            x += (0.5 * share[:, None] * (x[self.around].mean(1) - x)).astype(x.dtype)
            self.weld(x)

    def patch(self, x, share):
        """Lay the shared part anew, as the smoothest cloth that joins the rest.

        Cloth that turns over along a fold is smooth and still crosses itself,
        so it does not come free little by little."""
        place = self.place[: self.count]
        inside = np.zeros(self.count, bool)
        inside[place[share > 0]] = True
        inside, rest = np.flatnonzero(inside), np.flatnonzero(~inside)
        ends = np.repeat(place, self.around.shape[1]), place[self.around.ravel()]
        joined = sparse.csr_matrix((np.ones(self.around.size), ends), (self.count, self.count))[inside]
        own = sparse.diags(np.asarray(joined.sum(1)).ravel()) - joined[:, inside]
        x[inside] = spsolve(own.tocsc(), joined[:, rest] @ x[rest])
        return x[place]

    def free(self, x, settle=None, rounds=120):
        """Return whether the cloth lies clear of itself.

        Where it stays crossed, settle is told how much each node is part of it."""
        near = None
        for turn in range(rounds):
            nodes = self.find(x.astype(float), near)
            if not len(nodes):
                if near is None:
                    return True
                near = None  # look at the whole garment once more
                continue
            share = self.spread(nodes, 4 + turn // 30)
            near = share > 0
            self.smooth(x, share)
            if settle:
                settle(share if turn >= PATIENCE else None)
        return False
