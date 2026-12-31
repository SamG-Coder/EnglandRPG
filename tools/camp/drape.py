"""Cloth that hangs as cloth does. A piece is a net of points with threads between them,
which gravity pulls on until it is at rest: linen over a line, a cloak from its peg.
Nothing in it is drawn, only how it was cut and where it was hung. Lengths are in metres."""
import numpy as np
from scipy.spatial import cKDTree

import kit

# It falls slowly here, since only the way it hangs in the end is wanted.
FALL = 3.
STEP = 1/300


def coloured(pairs, count):
    """The threads in groups in which no point comes twice, so each group is one step."""
    left, groups = np.arange(len(pairs)), []
    while len(left):
        # Of all threads that want a point the first one gets it.
        owner = np.full(count, len(pairs))
        np.minimum.at(owner, pairs[left].ravel(), np.repeat(left, 2))
        won = (owner[pairs[left]] == left[:, None]).all(1)
        groups.append(left[won])
        left = left[~won]
    return groups


class Net:
    """Points in rest, triangles, and threads: along both ways of the weave, across it,
    and over two cells against bending."""

    def __init__(self):
        self.flat, self.at, self.tri, self.uv, self.side = [], [], [], [], []
        self.pairs, self.give = [], []
        self.count = 0

    def sheet(self, on, flat, at, stiff, side=1., sewn=None):
        """The points of a grid where on. flat is where they lie in the cut cloth, and
        sewn has the points of another sheet to which this one is sewn, else -1."""
        n, m = on.shape
        ids = np.full((n, m), -1) if sewn is None else sewn.copy()
        on = on & (ids < 0)
        ids[on] = np.arange(on.sum())+self.count
        self.count += int(on.sum())
        self.flat.append(flat[on])
        self.at.append(at[on])
        self.side.append(np.full(int(on.sum()), side))
        for di, dj, give in ((1, 0, 0.), (0, 1, 0.), (1, 1, 2e-5), (1, -1, 2e-5), (2, 0, stiff), (0, 2, stiff), (4, 0, 5.*stiff), (0, 4, 5.*stiff)):
            a = ids[:n-di, max(0, -dj):m-max(0, dj)]
            b = ids[di:, max(0, dj):m+min(0, dj)]
            keep = (a >= 0) & (b >= 0)
            self.thread(np.stack([a[keep], b[keep]], 1), give)
        a, b, c, d = ids[:-1, :-1], ids[1:, :-1], ids[1:, 1:], ids[:-1, 1:]
        keep = (np.stack([a, b, c, d]) >= 0).all(0)
        a, b, c, d = (q[keep] for q in (a, b, c, d))
        turn = np.arange(len(a)) % 2 == 0
        tri = np.where(turn[:, None], np.stack([a, b, c, a, c, d], 1), np.stack([a, b, d, b, c, d], 1)).reshape(-1, 3)
        self.tri.append(tri if side > 0. else tri[:, ::-1])
        return ids

    def thread(self, pairs, give):
        self.pairs.append(pairs)
        self.give.append(np.full(len(pairs), give))

    def close(self, crumple=0., seed=0):
        self.flat, self.at, self.tri, self.side = (np.concatenate(q) for q in (self.flat, self.at, self.tri, self.side))
        self.pairs, self.give = np.concatenate(self.pairs), np.concatenate(self.give)
        d = self.flat[self.pairs[:, 0]]-self.flat[self.pairs[:, 1]]
        self.rest = np.linalg.norm(d, axis=1)
        if crumple:
            # It was wrung out by hand: here the cloth has more length than there.
            from quick import noise
            mid = self.flat[self.pairs].mean(1)
            more = noise(np.concatenate([mid, self.side[self.pairs[:, :1]]*3.], 1)[:, :3]+seed*7.3, .055)-.5
            self.rest = self.rest*(1.+crumple*2.*more*(self.rest < .05))
        return self

    def hang(self, held=(), keep=None, seconds=6., apart=.006, drag=1.6, own=True, tied=None):
        """Let it fall until it is at rest. keep(points, before) puts them back out of what is
        solid. tied says from which point each hangs, and no cloth lets it be farther
        from there than it was cut."""
        p = self.at.copy()
        last = p.copy()
        free = np.ones(len(p))
        free[list(held)] = 0.
        groups = [(self.pairs[g], self.rest[g], self.give[g]/STEP**2) for g in coloured(self.pairs, len(p))]
        near = np.empty((0, 2), int)
        steps = int(seconds/STEP)
        if tied is not None:
            reach = np.linalg.norm(self.flat-self.flat[tied], axis=1)*1.004+.001
        grown = float(np.median(self.rest))
        for k in range(steps):
            # It swings less and less.
            damp = np.exp(-(drag+5.*max(0., k/steps-.6))*STEP)
            v = (p-last)*damp
            fast = np.linalg.norm(v, axis=1, keepdims=True)
            v = v*np.minimum(1., .25*grown/np.maximum(fast, 1e-9))
            last = p.copy()
            p = p+(v+[0., 0., -FALL*STEP**2])*free[:, None]
            for ids, rest, give in groups:
                a, b = ids.T
                d = p[a]-p[b]
                size = np.maximum(np.linalg.norm(d, axis=1), 1e-9)
                pull = (size-rest)/((np.maximum(free[a]+free[b], 1e-9)+give)*size)
                pull = np.where(free[a]+free[b] > 0., pull, 0.)[:, None]
                p[a] -= d*pull*free[a, None]
                p[b] += d*pull*free[b, None]
            if tied is not None:
                d = p-p[tied]
                size = np.maximum(np.linalg.norm(d, axis=1), 1e-9)
                p = np.where(((size > reach) & (free > 0.))[:, None], p[tied]+d*(reach/size)[:, None], p)
            if own and k % 4 == 0:
                near = cKDTree(p).query_pairs(apart*1.6, output_type='ndarray')
                if len(near):
                    near = near[np.linalg.norm(self.flat[near[:, 0]]-self.flat[near[:, 1]], axis=1)+9.*(self.side[near[:, 0]] != self.side[near[:, 1]]) > 1.7*apart]
            if own and len(near):
                a, b = near.T
                d = p[a]-p[b]
                size = np.maximum(np.linalg.norm(d, axis=1), 1e-9)
                push = (.45*np.maximum(apart-size, 0.)/size)[:, None]*d
                np.add.at(p, a, push*free[a, None])
                np.add.at(p, b, -push*free[b, None])
            if keep is not None:
                p = keep(p, last)
        self.p = p
        return self

    def normals(self):
        a, b, c = (self.p[self.tri[:, k]] for k in range(3))
        face = np.cross(b-a, c-a)
        n = np.zeros_like(self.p)
        for k in range(3):
            np.add.at(n, self.tri[:, k], face)
        return kit.unit(n+1e-12)

    def rim(self):
        """The edges that belong to one triangle only, the way round it runs."""
        e = np.concatenate([self.tri[:, [0, 1]], self.tri[:, [1, 2]], self.tri[:, [2, 0]]])
        key = np.sort(e, 1)
        _, first, many = np.unique(key[:, 0].astype(np.int64)*len(self.p)+key[:, 1], return_index=True, return_counts=True)
        return e[first[many == 1]]

    def lay(self, mesh, tone, kind, thick, rough=.95, through=0.):
        """Both sides of it, and its edges. Through what is thin some light comes, and
        then one sheet without a thickness is enough."""
        n = self.normals()
        tone = np.broadcast_to(tone, self.p.shape)
        if through:
            mesh.add(self.p, n, self.flat[:, :2], tone, kind, self.tri, rough, through)
            return
        mesh.add(self.p+.5*thick*n, n, self.flat[:, :2], tone, kind, self.tri, rough)
        mesh.add(self.p-.5*thick*n, -n, self.flat[:, :2], tone*.96, kind, self.tri[:, ::-1], rough)
        e = self.rim()
        a, b = e.T
        out = kit.unit(np.cross(self.p[b]-self.p[a], n[a]+n[b])+1e-12)
        q = np.stack([self.p[a]+.5*thick*n[a], self.p[b]+.5*thick*n[b], self.p[b]-.5*thick*n[b], self.p[a]-.5*thick*n[a]], 1)
        f = np.arange(len(e))[:, None]*4
        uv = np.stack([self.flat[a, :2], self.flat[b, :2], self.flat[b, :2]+[0., thick], self.flat[a, :2]+[0., thick]], 1)
        shade = np.stack([tone[a], tone[b], tone[b], tone[a]], 1)
        mesh.add(q.reshape(-1, 3), np.repeat(out, 4, 0), uv.reshape(-1, 2), shade.reshape(-1, 3), kind,
                 np.concatenate([f+[0, 2, 1], f+[0, 3, 2]]), rough)
