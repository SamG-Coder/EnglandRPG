"""A skin round everything where a function of the place is less than nought. It is
made of cells of several sizes, small where somebody comes near, and has no seam
where one size meets another: every edge of the net that goes through the skin
joins the cells round it, whatever their size, and each of those has one corner."""
import sys
from concurrent.futures import ProcessPoolExecutor

import numpy as np

# Cells of the largest size to a side of a block, and how many sizes there may be.
WIDE = 8
# Two directions across each axis, so that the three turn to the right.
ACROSS = ((1, 2), (2, 0), (0, 1))


class Hands:
    """Several workers who all know the same function of the place."""

    def __init__(self, field, many=4):
        self.field, self.many, self.pool = field, many, None

    def __enter__(self):
        if self.many > 1:
            # They need this file and not the whole place that is being built.
            main = vars(sys.modules['__main__'])
            own = {k: main.pop(k) for k in ('__file__', '__spec__') if k in main}
            main['__spec__'] = None
            self.pool = ProcessPoolExecutor(self.many, initializer=_learn, initargs=(self.field, ))
            self.pool.submit(int).result()
            main.update(own)
        return self

    def __exit__(self, *_):
        if self.pool:
            self.pool.shutdown()

    def map(self, work, rows):
        if not self.pool:
            return [work(self.field, *row) for row in rows]
        # a few at a time, so that what is to do and what is done takes little room
        made, few = [], 6*self.many
        for k in range(0, len(rows), few):
            made += self.pool.map(_do, [(work, row) for row in rows[k:k+few]])
        return made

    def over(self, work, *columns, share=20000):
        """The same for long columns, a share of them at a time."""
        parts = np.array_split(np.arange(len(columns[0])), max(1, len(columns[0])//share))
        made = self.map(work, [tuple(c[own] for c in columns) for own in parts])
        return tuple(np.concatenate(q) for q in zip(*made))


_known = None


def _learn(field):
    global _known
    _known = field


def _do(job):
    work, row = job
    return work(_known, *row)


def key(q):
    """One number for three whole ones."""
    q = np.asarray(q, 'i8')+(1 << 20)
    return (q[..., 0] << 42) | (q[..., 1] << 21) | q[..., 2]


def within(field, block, level, cell, levels):
    """The edges of one block that go through the skin: where they begin in the
    smallest cells, along which axis, whether they lead out, and where they meet it."""
    lower = block*WIDE*2**(levels-1)
    step = 2**(levels-1)*2                     # it looks for the skin on a net twice as wide first
    n = WIDE//2
    on = np.ones((n, )*3, bool)
    known = None
    while True:
        # the corners of all cells that may hold it
        corner = np.zeros((n+1, )*3, bool)
        for a in (0, 1):
            for b in (0, 1):
                for c in (0, 1):
                    corner[a:n+a, b:n+b, c:n+c] |= on
        f = np.full(corner.shape, 9., 'f8')
        if known is not None:
            f[::2, ::2, ::2] = known
            corner[::2, ::2, ::2] &= known == 9.
        at = np.argwhere(corner)
        if len(at):
            f[corner] = field((lower+at*step)*cell)
        if step == 2**level:
            break
        size = step*cell
        low, high = np.full((n, )*3, 9.), np.full((n, )*3, -9.)
        for a in (0, 1):
            for b in (0, 1):
                for c in (0, 1):
                    q = f[a:n+a, b:n+b, c:n+c]
                    low, high = np.minimum(low, q), np.maximum(high, q)
        near = on & (low < 1.3*size) & (high > -1.3*size)
        if not near.any():
            return None
        on = near.repeat(2, 0).repeat(2, 1).repeat(2, 2)
        known, n, step = f, 2*n, step//2
    out = []
    inside = f < 0.
    for axis in range(3):
        a = [slice(None)]*3
        b = [slice(None)]*3
        a[axis], b[axis] = slice(None, -1), slice(1, None)
        a, b = tuple(a), tuple(b)
        cut = (inside[a] != inside[b]) & (f[a] != 9.) & (f[b] != 9.)
        at = np.argwhere(cut)
        if len(at):
            u, v = f[a][cut], f[b][cut]
            out.append(np.column_stack([lower+at*step, np.full(len(at), axis), np.full(len(at), level), u < 0., u/(u-v)]))
    return np.concatenate(out) if out else None


def some_blocks(field, blocks, level, cell, levels):
    made = [q for q in (within(field, b, int(l), cell, levels) for b, l in zip(blocks, level)) if q is not None]
    return np.concatenate(made) if made else np.empty((0, 7))


def skin(hands, blocks, level, cell, levels=3):
    """Corners and triangles of the skin in these blocks, which are given by whole
    numbers; level says for each of them which cells it has, nought for the
    smallest. Returns the corners, how large the cell of each is, and the triangles."""
    order = np.argsort(key(blocks))
    blocks, level = np.asarray(blocks)[order], np.asarray(level)[order]
    keys = key(blocks)
    parts = np.array_split(np.arange(len(blocks)), max(1, len(blocks)//24))
    rows = np.concatenate(hands.map(some_blocks, [(blocks[own], level[own], cell, levels) for own in parts]))
    at, axis, own, out, t = rows[:, :3].astype('i8'), rows[:, 3].astype(int), rows[:, 4].astype(int), rows[:, 5] > .5, rows[:, 6]
    wide = WIDE*2**(levels-1)

    def size_at(twice):
        """The size of the cells at a place that is given in half cells."""
        k = key(np.floor_divide(twice, 2*wide))
        i = np.searchsorted(keys, k).clip(0, len(keys)-1)
        return np.where(keys[i] == k, level[i], 99)
    middle = 2*at
    middle[np.arange(len(at)), axis] += 2**own
    first, second = np.array([a for a, _ in ACROSS])[axis], np.array([b for _, b in ACROSS])[axis]
    every = np.arange(len(at))
    round_ = []
    for a, b in ((-1, -1), (1, -1), (1, 1), (-1, 1)):
        q = middle.copy()
        q[every, first] += a
        q[every, second] += b
        round_.append(q)
    sizes = np.stack([size_at(q) for q in round_], 1)
    # an edge that has smaller cells beside it is theirs, and each is taken once
    good = sizes.min(1) >= own
    _, one = np.unique(np.stack([key(at), axis], 1)[good], axis=0, return_index=True)
    pick = np.where(good)[0][one]
    sizes = np.where(sizes[pick] == 99, own[pick, None], sizes[pick])
    p = at[pick].astype(float)
    p[np.arange(len(pick)), axis[pick]] += t[pick]*2.**own[pick]
    cells = np.stack([np.floor_divide(round_[k][pick], 2*2**sizes[:, k, None]) for k in range(4)], 1)
    names = (key(cells) << 0)*4+sizes
    names, back = np.unique(names, return_inverse=True)
    back = back.reshape(-1, 4)
    count = np.bincount(back.ravel(), minlength=len(names)).astype(float)
    v = np.stack([np.bincount(back.ravel(), np.repeat(p[:, k], 4), len(names)) for k in range(3)], 1)/count[:, None]
    big = np.zeros(len(names))
    big[back.ravel()] = (2.**sizes).ravel()
    q = np.where(out[pick, None], back, back[:, ::-1])
    # a face of four is cut along its shorter diagonal
    one, two = np.linalg.norm(v[q[:, 0]]-v[q[:, 2]], axis=1), np.linalg.norm(v[q[:, 1]]-v[q[:, 3]], axis=1)
    q = np.where((one <= two)[:, None], q, np.roll(q, -1, 1))
    f = np.concatenate([q[:, [0, 1, 2]], q[:, [0, 2, 3]]])
    f = f[(f[:, 0] != f[:, 1]) & (f[:, 1] != f[:, 2]) & (f[:, 0] != f[:, 2])]
    return v*cell, big*cell, f


def moved(field, v, size):
    corners = np.array([[1, 1, 1], [1, -1, -1], [-1, 1, -1], [-1, -1, 1]], float)
    e = .36*size
    f = np.stack([field(v+e[:, None]*c) for c in corners], 1)
    g = (f@corners)/(4.*e[:, None])
    long = np.linalg.norm(g, axis=1)
    far = np.clip(f.mean(1)/np.maximum(long, .25), -.45*size, .45*size)
    n = g/np.maximum(long, 1e-9)[:, None]
    return v-n*far[:, None], n


def pulled(hands, v, size):
    """The corners moved onto the skin itself, and which way it looks there, from
    the function and not from the triangles."""
    return hands.over(moved, v, size)


def folds(v, f):
    """Edges at which two triangles lie nearly face to face, or more than two meet."""
    e = np.sort(f[:, [0, 1, 1, 2, 2, 0]].reshape(-1, 2), 1).astype('i8')
    _, first, back, count = np.unique(e[:, 0]*len(v)+e[:, 1], return_index=True, return_inverse=True, return_counts=True)
    n = np.cross(v[f[:, 1]]-v[f[:, 0]], v[f[:, 2]]-v[f[:, 0]])
    n /= np.maximum(np.linalg.norm(n, axis=1, keepdims=True), 1e-12)
    # The sum of both is short where they look opposite ways, and four when they lie in one plane.
    both = np.stack([np.bincount(back.ravel(), np.repeat(n[:, k], 3), len(first)) for k in range(3)], 1)
    sharp = (count > 2) | ((count == 2) & ((both**2).sum(1) < 1.75))
    return e[first[sharp]]


def eased(v, n, f, times=12):
    """Where a crack or a lip is thinner than the cells, corners are pulled past
    each other and stand out like teeth. Those are drawn back between their
    neighbours until no two triangles fold together."""
    v, n = v.copy(), n.copy()
    moved_ = np.zeros(len(v), bool)
    # Only what lies round such places is looked at again.
    round_ = np.zeros(len(v), bool)
    round_[np.unique(folds(v, f))] = True
    for _ in range(3):
        round_[f[round_[f].any(1)]] = True
    f = f[round_[f].any(1)]
    a, b = f[:, [0, 1, 2]].ravel(), f[:, [1, 2, 0]].ravel()
    many = np.maximum(np.bincount(a, minlength=len(v))+np.bincount(b, minlength=len(v)), 1)
    for _ in range(times):
        bad = np.unique(folds(v, f))
        if not len(bad):
            break
        on = np.zeros(len(v), bool)
        on[bad] = True
        on &= round_
        mean = np.stack([np.bincount(a, v[b, k], len(v))+np.bincount(b, v[a, k], len(v)) for k in range(3)], 1)/many[:, None]
        v[on] += .6*(mean[on]-v[on])
        moved_ |= on
    face = np.cross(v[f[:, 1]]-v[f[:, 0]], v[f[:, 2]]-v[f[:, 0]])
    round_ = np.stack([sum(np.bincount(f[:, j], face[:, k], len(v)) for j in range(3)) for k in range(3)], 1)
    long = np.linalg.norm(round_, axis=1)
    on = moved_ & (long > 1e-12)
    n[on] = round_[on]/long[on][:, None]
    return v, n


def pieces(count, f):
    """Which piece each corner belongs to, for corners that triangles join."""
    from scipy.sparse import coo_matrix
    from scipy.sparse.csgraph import connected_components
    a, b = f[:, [0, 1]].ravel(), f[:, [1, 2]].ravel()
    return connected_components(coo_matrix((np.ones(len(a), 'i1'), (a, b)), (count, count)), False)


def rims(f):
    """Edges that belong to one triangle only, or to more than two."""
    e = np.sort(f[:, [0, 1, 1, 2, 2, 0]].reshape(-1, 2), 1)
    e, count = np.unique(e, axis=0, return_counts=True)
    return e[count == 1], e[count > 2]
