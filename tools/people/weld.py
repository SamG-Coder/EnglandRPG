"""Skin as one surface. A file holds a corner several times where its map or its
directions change, and whoever smooths it like that tears it open."""

import face
import numpy as np
from scipy.sparse import coo_matrix


class Skin:
    """The faces t of some skin with one corner for each place in millimetres.
    p are the places, t the faces between them."""

    def __init__(self, p, t):
        self.own, who = np.unique(t, return_inverse=True)
        _, first, self.same = np.unique(np.round(p[self.own] * 1000).astype(np.int64), axis=0, return_index=True, return_inverse=True)
        self.same = self.same.reshape(-1)
        self.p, self.t = p[self.own][first], self.same[who.reshape(-1)].reshape(-1, 3)
        e = np.concatenate((self.t[:, [0, 1]], self.t[:, [1, 2]], self.t[:, [2, 0]]))
        e = np.concatenate((e, e[:, ::-1]))
        n = len(self.p)
        self.beside = coo_matrix((np.ones(len(e)), (e[:, 0], e[:, 1])), (n, n)).tocsr()
        self.beside.data[:] = 1
        self.count = np.maximum(np.asarray(self.beside.sum(1)).reshape(-1), 1)

    def mean(self, value):
        """The mean of the neighbours of each corner."""
        total = self.beside @ value
        return total / (self.count if value.ndim == 1 else self.count[:, None])

    def moved(self, p, q):
        """All places p of the file, the skin at its new places q."""
        p = p.copy()
        p[self.own] += (q - self.p)[self.same]
        return p

    def ways(self):
        """The directions of the corners of the file that belong to the skin,
        the same on both sides of a seam."""
        n = face.upright(self.p, self.t)
        n /= np.maximum(np.linalg.norm(n, axis=1, keepdims=True), 1e-9)
        return n[self.same]


def capped(by, most):
    """Shifts that never go further than `most`, without an edge."""
    far = np.linalg.norm(by, axis=1, keepdims=True)
    return by * most * np.tanh(far / most) / np.maximum(far, 1e-6)
