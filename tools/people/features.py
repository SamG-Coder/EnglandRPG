"""Skin, brows and lashes of a woman whose head came from another mesh.

heads.py calls this after her skin has its new shape. Small steps that the
change left are evened out, the lids are brought over the balls of the eyes, the
lips get round, and the short hairs that the generator gave a man are laid anew
as the brows and lashes of a woman. Lengths are millimetres on the Village axes
over the sole of the first resident. Her face looks along -y.
"""

import lids
import numpy as np
from front import depth, opening, rims
from scipy.interpolate import RegularGridInterpolator
from scipy.ndimage import gaussian_filter
from skull import ramp
from weld import Skin, capped

#: The brows: places outward from the middle, their height, half their breadth,
#: how steeply the hairs rise there in degrees, and how long they are.
BROW = (12.5, 17.0, 24.0, 32.0, 40.0, 47.0, 53.0)
HEIGHT = np.array((1617.0, 1618.4, 1620.0, 1621.5, 1622.2, 1620.9, 1617.8))
LEVEL = 1618.6  # of the brow of whom has no arch
HALF = 2.3, 3.5, 3.7, 3.3, 2.6, 1.7, 0.8
LEAN = 75.0, 55.0, 32.0, 16.0, 6.0, 2.0, 0.0
LENGTH = 5.0, 6.0, 7.0, 7.0, 6.5, 5.5, 4.5
LASH = 0.030, 0.017, 0.011  # linear colour
#: Rows and columns of the map: the corner of the mouth and the base of the nose,
#: and where they lie on the maid, for whom the places below were found.
MOUTH, BASE = (312.0, 120.0), (360.0, 0.0)
MAID = 20.0, 1538.5, 1557.6
SHORT = 22.0  # longer hairs belong to the head


def unit(q):
    return q / np.maximum(np.linalg.norm(q, axis=-1, keepdims=True), 1e-9)


def arch(cast):
    """The heights of her brows."""
    return LEVEL + (HEIGHT - LEVEL) * cast.arch


class Softened:
    """What is told from the near form and holds for both: where her mouth and
    her nose lie, the skin below the lids, and the lips."""

    def __init__(self, body, cast):
        rows, columns = body.at()
        q, spots = body.p[body.mapped], []
        for row, column in (MOUTH, BASE):
            far = np.hypot(rows - row, abs(columns) - column)
            k = np.argsort(far)[:8]
            spots.append((abs(q[k, 0]).mean(), q[k, 2].mean()))
        #: How much further out and up than on the maid.
        self.mouth = spots[0][0] - MAID[0], spots[0][1] - MAID[1]
        self.nose = spots[1][1] - MAID[2]
        self.below = below(body.p, body.skin, cast.years)
        self.lips = None


def skin(body, cast, soft, full):
    """Her skin in its last shape. Everything near it goes along."""
    p, t = body.p.copy(), body.skin
    front = p[:, 1] < -80
    add = np.zeros(len(p))
    add[front] = soft.below(p[front][:, [2, 0]])
    add[body.eyes()] = 0
    p[:, 1] += add
    p = even(calm(p, t, soft, 60 if full else 14), t, soft, 24.0 if full else 20.0)
    p = lids.cleared(p, body.item["sections"], body.t, t, cast.heavy)
    if soft.lips is None:
        soft.lips = lips(p, t, soft)
    own = np.zeros(len(p), bool)
    own[np.unique(t)] = True
    own &= p[:, 1] < -88
    p[own, 1] += soft.lips(p[own][:, [2, 0]]) * ramp(-88, -98, p[own, 1])
    body.p = p


def below(p, t, years, deep=25.0):
    """How far the skin under the lower lids comes forward to go on from the edge
    of the lid to the cheek in one bow. The old keep more of the hollow."""
    s = 0.5
    x, z = -70 + (np.arange(280) + 0.5) * s, 1560 + (np.arange(200) + 0.5) * s
    d = depth(p, t, -70, 70, 1560, 1660, s)
    add = np.zeros_like(d)
    for side in (1, -1):
        across, low, _ = opening(p, t, side)
        out = side * x
        some = np.flatnonzero((out > 14) & (out < 60))
        edge = np.interp(out[some], across, gaussian_filter(low, 8))
        there = [np.nanmin(np.where(np.isfinite(d[:, i]) & (z < h - 0.3) & (z > h - 2.2), d[:, i], np.nan)) for i, h in zip(some, edge, strict=True)]
        for i, h, y in zip(some, edge, gaussian_filter(np.array(there), 3), strict=True):
            end = np.mean(d[(z > h - deep - 2) & (z < h - deep + 2), i])
            u = np.clip((h - z) / deep, 0, 1)
            bow = end + (y - end) * (1 - u) ** 1.7
            m = (z < h - 0.4) & (u < 1) & np.isfinite(d[:, i])
            add[m, i] = np.minimum(bow - d[:, i], 0)[m] * np.interp(out[i], (14, 24, 48, 60), (0.25, 0.85, 1, 0))
    add = gaussian_filter(add, (1.5, 4)) * (1 - 0.65 * years)
    return RegularGridInterpolator((z, x), add, bounds_error=False, fill_value=0)


def calm(p, t, soft, rounds=14):
    """Small lumps go: below the nose, beside the mouth, under the lids and at
    the edge of the jaw. A fold stays, for every second step swells again."""
    mesh = Skin(p, t)
    q = mesh.p
    x, y, z = abs(q[:, 0]), q[:, 1], q[:, 2]
    front = y < -60
    xm, zm, zn = x - soft.mouth[0], z - soft.mouth[1], z - soft.nose
    rim = rims(p, t).query(q[:, [0, 2]])[0]
    nose = np.exp(-((x / 9) ** 4)) * ramp(1586, 1574, zn) * ramp(1548, 1552, zn) * (y < -108) * (0.4 + 0.6 * ramp(1569, 1564, zn))
    corner = 0.8 * np.exp(-(((xm - 25) / 4.5) ** 2) - ((zm - 1538.5) / 4) ** 2) * (xm > 21.5) * (y < -95)
    lid = ramp(1.0, 3.5, rim) * ramp(26, 15, rim) * (z < 1599) * (x > 12) * (x < 62) * front
    hole = 0.8 * np.exp(-(((x - 9.5) / 7) ** 4)) * ramp(1545, 1549, zn) * ramp(1571, 1566, zn) * (y < -99)
    jaw = ramp(1516, 1508, z) * ramp(1478, 1488, z) * ramp(-20, -32, y)
    crease = 0.9 * ramp(33, 40, x) * ramp(1519, 1527, z) * ramp(1582, 1572, z) * ramp(-62, -74, y)
    beside = ramp(26, 29, xm) * ramp(57, 49, xm) * ramp(1511, 1520, zm) * ramp(1558, 1551, zm) * (y < -66)
    share = 0.6 * np.clip(nose + corner + lid + hole + jaw + crease + beside, 0, 1)[:, None]
    for k in range(rounds):
        q = q + share * (mesh.mean(q) - q) * (1 if k % 2 == 0 else -0.72)
    return mesh.moved(p, mesh.p + capped(q - mesh.p, 1.3 + 1.3 * beside[:, None]))


def even(p, t, soft, most, rounds=60):
    """Single faces of cheeks and chin that stand more than `most` degrees
    against the skin around them would be dark specks in low sun. They go."""
    mesh = Skin(p, t)
    q = mesh.p
    x, y, z = abs(q[:, 0]), q[:, 1], q[:, 2]
    s = 0.5
    d = depth(p, t, -75, 75, 1485, 1600, s)
    d = np.where(np.isfinite(d), d, 1e3)
    row, column = ((z - 1485) / s).astype(int), ((q[:, 0] + 75) / s).astype(int)
    seen = y < d[np.clip(row, 0, d.shape[0] - 1), np.clip(column, 0, d.shape[1] - 1)] + 2.5
    free = seen & (y < -28) & (z < 1590) & (z > 1503) & (x < 60)
    free &= ((x / (26 + soft.mouth[0])) ** 2 + ((z - soft.mouth[1] - 1538) / 11) ** 2 > 1) & ~((x < 24) & (z > 1546)) & ~((z > 1583) & (x < 58))
    faces = mesh.t[free[mesh.t].all(1)]
    if not len(faces):
        return p
    for _ in range(rounds):
        a, b, c = (q[faces[:, k]] for k in range(3))
        flat = np.cross(b - a, c - a)
        around = np.zeros_like(q)
        for k in range(3):
            np.add.at(around, faces[:, k], flat)
        for _ in range(3):
            around = mesh.mean(around) + around / 3
        lean = np.degrees(np.arccos(np.clip((unit(flat) * unit(unit(around)[faces].mean(1))).sum(1), -1, 1)))
        if not (lean > most).any():
            break
        w = np.zeros(len(q))
        w[faces[lean > most].ravel()] = 1.0
        for _ in range(2):
            w = np.maximum(w, 0.6 * mesh.mean(w))
        q = q + (0.6 * w * free)[:, None] * (mesh.mean(q) - q)
    return mesh.moved(p, mesh.p + capped(q - mesh.p, 2.2))


def lips(p, t, soft, round_=2.4, back=1.0):
    """How far each place of her mouth comes forward: the red of the upper lip is
    round, and the step below the lower one is soft."""
    s, wide, up = 0.5, soft.mouth[0], soft.mouth[1]
    d = depth(p, t, -36, 36, 1500 + up, 1567 + up, s)
    z, x = 1500 + (np.arange(d.shape[0]) + 0.5) * s, -36 + (np.arange(d.shape[1]) + 0.5) * s
    line, top = np.full(len(x), np.nan), np.full(len(x), np.nan)
    for i in np.flatnonzero(abs(x) <= 21 + wide):
        rows = np.flatnonzero((z > 1531) & (z < 1544))
        line[i] = up + z[rows[np.argmax(d[rows, i])]]
        rows = np.flatnonzero((z + up > line[i] + 3) & (z + up < line[i] + 13))
        top[i] = up + z[rows[np.argmin(d[rows, i])]]
    known = np.isfinite(line)
    line, top = (np.interp(x, x[known], gaussian_filter(k[known], 3)) for k in (line, top))
    across, high = np.meshgrid(x, z + up)
    across = abs(across)
    u = np.clip((high - line) / np.maximum(top - line, 3), 0, 1.6)
    fade = ramp(21 + wide, 13 + wide, across)
    by = -round_ * fade * np.where(u < 1, np.sin(np.pi * np.clip(u, 0, 1) ** 0.62), 0) + back * fade * np.exp(-(((high - top) / 2.6) ** 2))
    chin = (high < line - 6) & (high > line - 20) & (across < 20 + wide) & np.isfinite(d)
    smooth = gaussian_filter(np.where(np.isfinite(d), d, 0), (5, 2))
    share = 0.8 * ramp(20 + wide, 12 + wide, across) * ramp(0, 3, line - 5.5 - high) * ramp(20, 15, line - high)
    by = by + np.where(chin, np.clip(smooth - d, -1.6, 1.6), 0) * share
    return RegularGridInterpolator((z + up, x), gaussian_filter(by, 1.0), bounds_error=False, fill_value=0)


# The short hairs of her face.


def browed(root, size, rim):
    """Which hairs belong to the brows, by where they begin and how long they are."""
    x, y, z = abs(root[:, 0]), root[:, 1], root[:, 2]
    return (size < SHORT) & (y < -60) & (z > 1603) & (z < 1632) & (x < 58) & (x > 4) & (rim.query(root[:, [0, 2]])[0] > 2.5)


def hairs(body, cast, rim, full):
    """Lay brows and lashes on her skin. Gives the first and last corners of each."""
    import heads

    brow, lash = np.zeros((0, 2), int), np.zeros((0, 2), int)
    for t in body.hair:
        lo, hi = heads.hairs(t)
        there = browed(body.p[lo], np.linalg.norm(body.p[lo] - body.p[hi], axis=1), rim)
        if there.sum() < 20:
            continue
        k = np.flatnonzero(there)
        brows(body, cast, lo, hi, k, 1.0 if body.far else 0.8)
        brow = np.concatenate((brow, np.column_stack((lo[k], hi[k]))))
        k = lashes(body, lo, hi, rim)
        lash = np.concatenate((lash, np.column_stack((lo[k], hi[k]))))
    if not full:
        for i in np.random.default_rng(5).choice(len(brow), int(cast.few * len(brow)), replace=False):
            hidden(body.p, *brow[i])
    return brow, lash


def hidden(p, first, last):
    """Put a hair away inside the head. Its corners stay in the file."""
    p[first : last + 1] = np.array((0, 0, 1650.0)) + 0.05 * (p[first : last + 1] - p[first])


def brows(body, cast, lo, hi, which, thin, seed=1):
    """Every hair of the brows gets a place in them, by the arch of her cast."""
    p, rng = body.p, np.random.default_rng(seed)
    d = depth(p, body.skin, -70, 70, 1560, 1660, 0.5)
    z, x = 1560 + (np.arange(d.shape[0]) + 0.5) * 0.5, -70 + (np.arange(d.shape[1]) + 0.5) * 0.5
    at = RegularGridInterpolator((z, x), gaussian_filter(np.where(np.isfinite(d), d, 0), 2), bounds_error=False, fill_value=None)
    high = arch(cast)
    outward = p[lo[which]][:, 0]
    for side in (1, -1):
        k = which[outward * side > 0]
        n = len(k)
        u = ((np.argsort(rng.permutation(n)) + rng.uniform(0, 1, n)) / n) ** 0.95
        x = BROW[0] + u * 40.5
        off = np.clip(rng.normal(0, 0.5, n), -1, 1)
        z = np.interp(x, BROW, high) + cast.lift + off * np.interp(x, BROW, HALF) * cast.wide
        slope = np.interp(x + 0.5, BROW, high) - np.interp(x - 0.5, BROW, high)
        lean = np.degrees(np.arctan(slope)) + np.interp(x, BROW, LEAN) * np.where(off > 0, 0.55, 1.0)
        lean = np.radians(lean - 14 * np.clip(off, 0, 1) + rng.normal(0, 7, n))
        right, up = np.cos(lean), np.sin(lean)
        out = x + cast.apart
        y, further = at(np.column_stack((z, out * side))), at(np.column_stack((z + 2 * up, (out + 2 * right) * side)))
        way = unit(np.column_stack((side * right, (further - y) / 2 - 0.12, up)))
        size = np.interp(x, BROW, LENGTH) * rng.uniform(0.6, 1.1, n)
        straight(p, lo, hi, k, np.column_stack((side * out, y - 0.02, z)), way, size, thin)


def between(a, b):
    """The turn that brings unit a to unit b."""
    c, k = np.cross(a, b), a @ b
    m = np.array(((0, -c[2], c[1]), (c[2], 0, -c[0]), (-c[1], c[0], 0)))
    return np.eye(3) + m + m @ m / (1 + max(k, -0.98))


def straight(p, lo, hi, which, root, way, size, thin):
    """Hairs put elsewhere, stretched along and made thinner."""
    for j, i in enumerate(which):
        q = p[lo[i] : hi[i] + 1]
        first = q[:3].mean(0)
        whole = q[-1] - first
        long = np.linalg.norm(whole)
        axis = whole / max(long, 1e-6)
        r = q - first
        s = r @ axis
        turn = between(axis, way[j])
        p[lo[i] : hi[i] + 1] = root[j] + (s * min(size[j] / max(long, 0.3), 12))[:, None] * way[j] + thin * (r - s[:, None] * axis) @ turn.T


def bent(p, lo, hi, which, root, first, last, size, thin):
    """Hairs put elsewhere as bows that leave along `first` and end along `last`."""
    u = np.linspace(0, 1, 33)[:, None]
    for j, i in enumerate(which):
        w = p[lo[i] : hi[i] + 1].reshape(-1, 3, 3)
        middle = w.mean(1)
        way = unit(first[j] * (1 - u) + last[j] * u)
        line = np.vstack((np.zeros(3), np.cumsum((way[1:] + way[:-1]) / 2, 0))) * size[j] / 32
        for k, at in enumerate(np.linspace(0, 32, len(w)).round().astype(int)):
            across = np.cross(way[at], (0, 0, 1.0))
            if np.linalg.norm(across) <= 0.1:
                across = np.cross(way[at], (1.0, 0, 0))
            across = unit(across)
            wide = np.linalg.norm(w[k] - middle[k], axis=1).mean() * thin
            a = 2 * np.pi * np.arange(3) / 3
            w[k] = root[j] + line[at] + wide * (np.cos(a)[:, None] * across + np.sin(a)[:, None] * np.cross(way[at], across))
        p[lo[i] : hi[i] + 1] = w.reshape(-1, 3)


def lashes(body, lo, hi, rim, seed=4):
    """The upper ones grow out of the edge of the lid forwards and then bend up,
    the lower ones are short and go down. Gives which hairs they are."""
    p, t, rng = body.p, body.skin, np.random.default_rng(seed)
    root = p[lo]
    size = np.linalg.norm(root - p[hi], axis=1)
    own = np.flatnonzero((size < SHORT) & (root[:, 1] < -60) & (root[:, 2] < 1612.5) & (root[:, 2] > 1580) & (rim.query(root[:, [0, 2]])[0] < 4))
    upper, outward = root[own][:, 2] > 1599.5, root[own][:, 0]
    s = 0.25
    for side in (1, -1):
        x, low, high = opening(p, t, side)
        d = depth(p * [side, 1, 1], t, 8, 56, 1588, 1614, s)

        def edge(across, line, step, x=x, d=d):
            z = np.interp(across, x, np.convolve(np.pad(line, 6, mode="edge"), np.ones(13) / 13, "valid")) + step
            row = ((z - 1588 - s / 2) / s).round().astype(int).clip(0, d.shape[0] - 1)
            column = ((across - 8 - s / 2) / s).round().astype(int).clip(0, d.shape[1] - 1)
            y = d[row, column]
            known = np.isfinite(y)
            order = np.argsort(across[known])
            y = np.interp(across, across[known][order], y[known][order])
            order = np.argsort(across)
            y[order] = np.convolve(np.pad(y[order], 4, mode="edge"), np.ones(9) / 9, "valid")
            return np.column_stack((across, y, z))

        for up in (True, False):
            k = own[(upper == up) & (outward * side > 0)]
            n = len(k)
            if n < 4:
                continue
            u = (np.arange(n) + rng.uniform(0.1, 0.9, n)) / n
            wide = x.max() - x.min()
            at = x.min() + wide * (0.12 + 0.86 * u if up else 0.25 + 0.68 * u)
            fan = np.interp((at - x.min()) / wide, (0, 0.35, 0.6, 1), (-0.55, -0.12, 0.15, 1.05))

            def stray(much, n=n):
                return rng.normal(0, much, n)

            if up:
                place = edge(at, high, 0.35)
                first = np.column_stack((0.55 * fan + stray(0.08), -np.ones(n), -0.12 + stray(0.08)))
                last = np.column_stack((0.75 * fan + stray(0.12), -0.62 + stray(0.1), 0.80 + stray(0.1)))
                long = np.interp(u, (0, 0.3, 0.7, 1), (4.2, 6.6, 8.2, 7.6)) * rng.uniform(0.45, 1.08, n)
                place[:, 2] += rng.uniform(-0.25, 0.45, n)
            else:
                place = edge(at, low, -0.35)
                first = np.column_stack((0.4 * fan + stray(0.1), -np.ones(n), -0.5 + stray(0.1)))
                last = np.column_stack((0.5 * fan + stray(0.15), np.full(n, -0.7), -0.75 + stray(0.1)))
                long = rng.uniform(1.8, 3.8, n)
            for w in (place, first, last):
                w[:, 0] *= side
            bent(p, lo, hi, k, place, first, last, long, 1.05 if up else 0.7)
    return own


def coloured(body, cast, brow, lash):
    """Brows a little darker than the hair of her head, and dark lashes."""
    import heads

    lo, hi = heads.hairs(body.hair[-1])
    long = np.linalg.norm(body.p[lo] - body.p[hi], axis=1) > 60
    tone = np.minimum(np.median(body.v[lo[long], 8:11], 0) * cast.shade, 0.9)
    for table, colour in ((brow, tone), (lash, LASH)):
        for a, b in table:
            body.v[a : b + 1, 8:11] = colour


def directed(body, old):
    """The directions of her skin after it has moved. In the face they come from
    the new shape alone."""
    import face

    own = np.unique(body.skin)
    n = unit(body.v[own, 4:7] + (face.upright(body.p, body.skin) - face.upright(old, body.skin))[own])
    new = Skin(body.p, body.skin).ways()
    new *= -1 if (new * n).sum(1).mean() < 0 else 1
    share = (ramp(1462, 1482, body.p[own][:, 2]) * ramp(-5, -30, body.p[own][:, 1]))[:, None]
    body.v[own, 4:7] = unit(n + share * (new - n))
