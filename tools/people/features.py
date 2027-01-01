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
from scipy.interpolate import CubicSpline, LinearNDInterpolator, RegularGridInterpolator
from scipy.ndimage import gaussian_filter, grey_opening
from scipy.spatial import cKDTree
from skull import ramp
from weld import Skin

#: The brows: places outward from the middle, their height, half their breadth,
#: how steeply the hairs rise there in degrees, and how long they are.
BROW = (12.5, 17.0, 24.0, 32.0, 40.0, 47.0, 53.0)
HEIGHT = np.array((1617.4, 1618.7, 1620.3, 1621.8, 1622.4, 1621.0, 1618.1))
LEVEL = 1619.0  # of the brow of whom has no arch
HALF = 2.4, 3.3, 3.4, 3.0, 2.4, 1.7, 1.0
LEAN = 75.0, 55.0, 32.0, 16.0, 6.0, 2.0, 0.0
LENGTH = 5.5, 6.8, 7.8, 7.8, 7.0, 6.0, 4.6
LASH = 0.030, 0.017, 0.011  # linear colour
#: Rows and columns of the map: the corner of the mouth and the base of the nose,
#: and where they lie on the maid, for whom the places below were found.
MOUTH, BASE = (312.0, 120.0), (360.0, 0.0)
MAID = 20.0, 1538.5, 1557.6
SHORT = 22.0  # longer hairs belong to the head
ABOVE = 1645.0  # no brow reaches so high, also not when a new forehead has raised it
CORNER_UP = 1.8  # millimetres that the corners of a calm mouth lie above those of the men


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


def skin(body, cast, soft, full):
    """Her skin in its last shape. Everything near it goes along."""
    p, t = body.p.copy(), body.skin
    front = p[:, 1] < -80
    add = np.zeros(len(p))
    add[front] = soft.below(p[front][:, [2, 0]])
    add[body.eyes()] = 0
    p[:, 1] += add
    if cast.lines and not body.far:
        p += creased(body, p, cast.lines)
    p = unfolded(cornered(p, t, soft), t)
    p = lids.cleared(p, body.item["sections"], body.t, t, 0.7 * cast.heavy)
    turning = body.turning()
    body.p = lids.evened(p, t, np.flatnonzero(body.eyes() & ~turning))


#: The two folds that years make in the shape of a face, as columns and rows of the
#: map: from the wing of the nose past the mouth, and from its corner down. With
#: how much the cheek rolls over them, how deep they are and how broad, in mm.
CREASES = (
    (((60, 398), (72, 376), (92, 350), (112, 318), (124, 288), (127, 262)), 1.5, 1.5, 2.3),
    (((112, 300), (118, 282), (120, 258), (114, 236)), 0.8, 0.8, 1.9),
)


def creased(body, p, lines):
    """How far her skin goes for the folds beside her mouth. A line in the map of
    the skin is a scratch. A fold is the edge of a cheek that lies on the lip."""
    rows, columns = body.at()
    own = np.flatnonzero(body.mapped)
    k = np.flatnonzero((rows > 200) & (rows < 440) & (abs(columns) < 260))
    at = LinearNDInterpolator(np.column_stack((rows[k], columns[k])), p[own[k]])
    mesh = Skin(p, body.skin)
    n, move = mesh.ways(), np.zeros_like(p)
    ways = np.zeros_like(p)
    ways[mesh.own] = n * np.sign(-n[:, 1:2] + 1e-9)
    skin = np.unique(body.skin)
    skin = skin[(p[skin][:, 1] < -55) & (p[skin][:, 2] > 1490) & (p[skin][:, 2] < 1585)]
    for side in (1, -1):
        for points, roll, deep, wide in CREASES:
            c, r = np.array(points, float).T
            u = np.linspace(0, 1, 60)
            v = np.linspace(0, 1, len(c))
            way = at(np.column_stack((CubicSpline(v, r)(u), side * CubicSpline(v, c)(u))))
            way, u = way[np.isfinite(way[:, 0])], u[np.isfinite(way[:, 0])]
            far, who = cKDTree(way).query(p[skin])
            course = np.gradient(way, axis=0)[who]
            off = p[skin] - way[who]
            # Outward of the fold lies the cheek.
            out = np.sign((course[:, 2] * off[:, 0] - course[:, 0] * off[:, 2]) * -side) * far
            share = ramp(0.0, 0.18, u[who]) * ramp(1.0, 0.62, u[who])
            h = roll * np.exp(-(((out - 6.0) / 5.0) ** 2)) - deep * np.exp(-((out / wide) ** 2))
            move[skin] += (lines * share * h)[:, None] * ways[skin]
    return move


def unfolded(p, t, most=30.0, rounds=80):
    """Below the chin the map folds, and single faces lie on their backs there. They
    show as dark slits. Their corners go to the middle of those around them until
    none stands more than `most` degrees against the skin beside it."""
    mesh = Skin(p, t)
    q = mesh.p
    free = (q[:, 2] > 1445) & (q[:, 2] < 1516) & (q[:, 1] < -35) & (q[:, 1] > -112) & (abs(q[:, 0]) < 68)
    faces = mesh.t[free[mesh.t].all(1)]
    if not len(faces):
        return p
    for _ in range(rounds):
        a, b, c = (q[faces[:, k]] for k in range(3))
        flat = np.cross(b - a, c - a)
        around = np.zeros_like(q)
        for k in range(3):
            np.add.at(around, faces[:, k], flat)
        for _ in range(4):
            around = mesh.mean(around) + around / 3
        lean = np.degrees(np.arccos(np.clip((unit(flat) * unit(unit(around)[faces].mean(1))).sum(1), -1, 1)))
        if not (lean > most).any():
            break
        w = np.zeros(len(q))
        w[faces[lean > most].ravel()] = 1.0
        w = np.maximum(w, 0.7 * mesh.mean(w))
        q = q + (0.6 * w * free)[:, None] * (mesh.mean(q) - q)
    return mesh.moved(p, q)


def cornered(p, t, soft, rise=CORNER_UP):
    """The corners of her mouth. The gap between the lips of the generator runs on
    for some millimetres beyond their red and bends down there, which looks like a
    moustache or like grief. Seen from the front it is filled, and the corners rise
    a little."""
    s, wide, high = 0.5, MAID[0] + soft.mouth[0], MAID[1] + soft.mouth[1]
    x0, z0 = wide - 14.0, high - 18.0
    x, z = x0 + (np.arange(64) + 0.5) * s, z0 + (np.arange(72) + 0.5) * s
    across, up = np.meshgrid(x - wide, z - high)
    # Above the corner the end of the upper lip lies in a pit, which begins farther in.
    inner = -2.5 - 3.5 * ramp(0.5, 2.0, up)
    share = ramp(inner, inner + 4.0, across) * ramp(13, 8, across) * ramp(-13, -8, up) * ramp(9, 5, up)
    new = p.copy()
    skin = np.unique(t)
    for side in (1, -1):
        d = depth(p * [side, 1, 1], t, x0, x0 + 32.0, z0, z0 + 36.0, s)
        known = np.isfinite(d)
        d = np.where(known, d, np.max(d[known]))
        level = gaussian_filter(grey_opening(d, size=(15, 5)), (2.2, 2.0))
        field = [RegularGridInterpolator((z, x), k, bounds_error=False, fill_value=v) for k, v in ((share * np.minimum(level - d, 0), 0.0), (d, -1e3))]
        q = p[skin] * [side, 1, 1]
        at = q[:, [2, 0]]
        # What lies deeper is the inside of the lips and stays.
        new[skin, 1] += field[0](at) * ramp(3.5, 0.8, q[:, 1] - field[1](at)) * (q[:, 0] > 0)
        near = np.exp(-(((q[:, 0] - wide - 1.0) / 6.5) ** 2) - ((q[:, 2] - high + 1.5) / 7.0) ** 2) * ramp(-70, -80, q[:, 1])
        new[skin, 2] += rise * near * (q[:, 0] > 0)
    mesh = Skin(new, t)
    q = mesh.p
    x, z = abs(q[:, 0]) - wide, q[:, 2] - high
    inner = 0.5 - 4.0 * ramp(1.0, 2.5, z)
    last = (ramp(inner, inner + 2.5, x) * ramp(12, 7, x) * ramp(-12, -7, z) * ramp(9, 5, z) * ramp(-70, -80, q[:, 1]))[:, None]
    for _ in range(4):
        q = q + 0.6 * last * (mesh.mean(q) - q)
    return mesh.moved(new, q)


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


# The short hairs of her face.


def browed(root, size, rim):
    """Which hairs belong to the brows, by where they begin and how long they are."""
    x, y, z = abs(root[:, 0]), root[:, 1], root[:, 2]
    return (size < SHORT) & (y < -60) & (z > 1603) & (z < ABOVE) & (x < 58) & (x > 4) & (rim.query(root[:, [0, 2]])[0] > 2.5)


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
        off = np.clip(rng.normal(0, 0.52, n), -1.5, 1.5)
        z = np.interp(x, BROW, high) + cast.lift + off * np.interp(x, BROW, HALF) * cast.wide
        slope = np.interp(x + 0.5, BROW, high) - np.interp(x - 0.5, BROW, high)
        lean = np.degrees(np.arctan(slope)) + np.interp(x, BROW, LEAN) * np.where(off > 0, 0.55, 1.0)
        lean = np.radians(lean - 14 * np.clip(off, 0, 1) + rng.normal(0, 13, n))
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
                long = np.interp(u, (0, 0.3, 0.7, 1), (4.2, 6.6, 8.2, 7.6)) * rng.uniform(0.40, 0.95, n)
                place[:, 2] += rng.uniform(-0.25, 0.45, n)
            else:
                place = edge(at, low, -0.35)
                first = np.column_stack((0.4 * fan + stray(0.1), -np.ones(n), -0.5 + stray(0.1)))
                last = np.column_stack((0.5 * fan + stray(0.15), np.full(n, -0.7), -0.75 + stray(0.1)))
                long = rng.uniform(1.8, 3.8, n)
            for w in (place, first, last):
                w[:, 0] *= side
            bent(p, lo, hi, k, place, first, last, long, 0.55 if up else 0.45)
    return own


def coloured(body, cast, brow, lash):
    """Brows a little darker than the hair of her head, and dark lashes."""
    import heads

    lo, hi = heads.hairs(body.hair[-1])
    long = np.linalg.norm(body.p[lo] - body.p[hi], axis=1) > 60
    tone = np.minimum(np.median(body.v[lo[long], 8:11], 0) * cast.shade, 0.9)
    rng = np.random.default_rng(3)
    for a, b in brow:
        # No two hairs of a brow are equally dark, and plucked ones grow again.
        body.v[a : b + 1, 8:11] = np.minimum(tone * np.exp(rng.normal(0, 0.28)), 0.9)
    for a, b in lash:
        body.v[a : b + 1, 8:11] = LASH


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
