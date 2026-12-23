"""Straps, ropes, cloth and iron, laid on a body that is given as distances.

A cord is pulled tight round him in a plane and then lies on his skin or bridges a
hollow. Everything else goes along such a line: a strap with round edges, a rope of
three strands, a bar of iron. Lengths are metres.
"""
import numpy as np
from scipy.ndimage import gaussian_filter1d
from scipy.spatial import ConvexHull, cKDTree

import mesh
from coat import ramp, unit
from hair import Body


class Over(Body):
    """Him with what lies on him already: cloth that is so thick at each place, and round ropes."""

    def __init__(self, skin, thick=(), ropes=()):
        self.skin, self.thick = skin, thick
        self.ropes = [(cKDTree(even(p, 0.001, loop)), r) for p, r, loop in ropes]

    def far(self, p):
        far = self.skin.far(p)
        for thick in self.thick:
            far = far - thick(p)
        for tree, r in self.ropes:
            far = np.minimum(far, tree.query(p)[0] - r)
        return far

    def out(self, p):
        h = 0.002 * np.eye(3)
        return unit(np.stack([self.far(p + e) - self.far(p - e) for e in h], 1))


class Air(Body):
    """Nothing is in the way."""

    def __init__(self):
        pass

    def far(self, p):
        return np.ones(len(p))


def even(p, step, loop=False, soft=1.5):
    """The same line with places at even distances, its corners rounded."""
    if loop:
        p = np.concatenate([p, p[:1]])
    far = np.concatenate([[0], np.linalg.norm(np.diff(p, axis=0), axis=1).cumsum()])
    count = max(int(round(far[-1] / step)), 3)
    at = np.linspace(0, far[-1], count + 1)
    q = np.stack([np.interp(at, far, p[:, i]) for i in range(3)], 1)
    if loop:
        return gaussian_filter1d(q[:-1], soft, axis=0, mode="wrap")
    out = gaussian_filter1d(q, soft, axis=0, mode="nearest")
    out[[0, -1]] = q[[0, -1]]
    return out


def girt(body, middle, out, up, start, end, lift, step=0.004, tight=True, reach=0.45):
    """A cord laid round him in the plane of `out` and `up` and pulled tight, from one angle to another.

    `middle` lies within him. The angles go from `out` to `up`, in degrees.
    """
    out, up, loop = unit(np.asarray(out, float)), unit(np.asarray(up, float)), end - start > 359
    a = np.radians(np.linspace(start, end, 721)[: 720 if loop else None])
    ray = np.cos(a)[:, None] * out + np.sin(a)[:, None] * up
    r = np.arange(0.0, reach, 0.002)
    far = body.far((middle + r[:, None, None] * ray).reshape(-1, 3)).reshape(len(r), -1) - lift
    # The first place from within where he ends. An ear may stand farther out.
    i = np.maximum((far > 0).argmax(0), 1)
    k = np.arange(len(a))
    size = r[i] - 0.002 * far[i, k] / np.maximum(far[i, k] - far[i - 1, k], 1e-9)
    q = size[:, None] * np.stack([np.cos(a), np.sin(a)], 1)
    if tight:
        whole = end - start > 180
        hull = ConvexHull(q if whole else np.concatenate([q, [[0, 0]]])).vertices
        q = q[np.union1d(hull[hull < len(q)], [] if loop else [0, len(q) - 1]).astype(int)]
    return even(middle + q[:, :1] * out + q[:, 1:] * up, step, loop)


def taut(body, places, lift, step=0.004, rounds=60, loop=False):
    """A cord laid over some places on him and pulled a little, so that it bridges the hollows."""
    p = even(np.asarray(places, float), step, loop, 0.01)
    ends = p[[0, -1]].copy()
    for _ in range(rounds):
        q = 0.5 * (np.roll(p, 1, 0) + np.roll(p, -1, 0))
        p = body.clear(p + 0.7 * (q - p), lift, 1)
        if not loop:
            p[[0, -1]] = ends
    return even(p, step, loop, 1.0)


class Track:
    """A line on him with three directions at each place: along it, out from him, and across."""

    def __init__(self, body, p, loop=False, touch=0.004, soft=5, out=None):
        self.body, self.p, self.loop = body, p, loop
        d = np.roll(p, -1, 0) - np.roll(p, 1, 0) if loop else np.gradient(p, axis=0)
        self.t = unit(d)
        mode = "wrap" if loop else "nearest"
        if out is None:
            n, near = body.out(p), body.far(p)
            on = np.flatnonzero(near < near.min() + touch)
            # Where it hangs free it turns from the last place that touches to the next.
            i = np.arange(len(p))
            n = np.stack([np.interp(i, on, n[on, k], period=len(p) if loop else None) for k in range(3)], 1)
            n = gaussian_filter1d(n, soft, axis=0, mode=mode)
        else:
            n = np.broadcast_to(out, p.shape)
        self.n = unit(n - self.t * (n * self.t).sum(1, keepdims=True))
        self.b = np.cross(self.t, self.n)
        self.s = np.concatenate([[0], np.linalg.norm(np.diff(p, axis=0), axis=1).cumsum()])

    def part(self, a, b):
        """The piece from one length to another."""
        keep = (self.s >= a - 1e-6) & (self.s <= b + 1e-6)
        other = Track.__new__(Track)
        other.body, other.loop = self.body, False
        other.p, other.t, other.n, other.b = (v[keep] for v in (self.p, self.t, self.n, self.b))
        other.s = self.s[keep] - self.s[keep][0]
        return other

    def at(self, s):
        """Place and directions at a length."""
        i = int(np.abs(self.s - s).argmin())
        return self.p[i], self.t[i], self.n[i], self.b[i]


class Mesh:
    """Corners with their normals, their places on a swatch in metres, and how near an edge they are."""

    def __init__(self, p, n, uv, t, edge=None):
        self.p, self.n, self.uv = p, n, uv
        self.edge = np.zeros(len(p)) if edge is None else edge
        face = np.cross(p[t[:, 1]] - p[t[:, 0]], p[t[:, 2]] - p[t[:, 0]])
        # The corners of all triangles go round so that they look the way most of their corners do.
        t = t[:, ::-1] if (face * n[t].sum(1)).sum() < 0 else t
        self.t = t[mesh.area(p, t) > 1e-13]

    def moved(self, shift):
        return Mesh(self.p + shift, self.n, self.uv, self.t, self.edge)

    def smooth(self):
        """With normals that come from the faces, for things of changing thickness."""
        self.n = mesh.normals(self.p, self.t)
        return self

    def mirrored(self):
        flip = np.array([-1, 1, 1])
        return Mesh(self.p * flip, self.n * flip, self.uv, self.t, self.edge)


def join(parts):
    first = np.concatenate([[0], np.cumsum([len(m.p) for m in parts])])
    out = Mesh.__new__(Mesh)
    out.p, out.n, out.uv, out.edge = (np.concatenate([getattr(m, k) for m in parts]) for k in ("p", "n", "uv", "edge"))
    out.t = np.concatenate([m.t + f for m, f in zip(parts, first)])
    return out


def keep(m, mask):
    """Only those faces of a mesh, with the corners that they need."""
    t = m.t[mask]
    used, t = np.unique(t, return_inverse=True)
    out = Mesh.__new__(Mesh)
    out.p, out.n, out.uv, out.edge, out.t = m.p[used], m.n[used], m.uv[used], m.edge[used], t.reshape(-1, 3)
    return out


def rounded(far, reach):
    """From nearly 0 at an end to 1 at `reach`, like the outline of a round corner."""
    x = np.clip((np.asarray(far) + 0.12 * reach) / (1.12 * reach), 0, 1)
    return np.sqrt(1 - (1 - x) ** 2)


def corners(a, b, radius, count, steps=10):
    """Numbers from a to b, close together at both ends, so that a round corner of a sheet comes out round."""
    turn = radius * (1 - np.cos(np.linspace(0, np.pi / 2, steps, endpoint=False)))
    return np.concatenate([a + turn, np.linspace(a + radius, b - radius, count), (b - turn)[::-1]])


def cut_round(far, half, radius):
    """Half the width of a sheet with round corners, so far from its end."""
    x = np.minimum(far, radius)
    return half - radius + np.sqrt(np.maximum(radius**2 - (radius - x) ** 2, 0))


def quads(rows, columns, loop=False):
    a = np.arange(rows * columns).reshape(rows, columns)
    b = np.roll(a, -1, 0) if loop else a[1:]
    a = a if loop else a[:-1]
    p, q, r, s = a[:, :-1], b[:, :-1], a[:, 1:], b[:, 1:]
    return np.concatenate([np.stack([p, q, r], 2).reshape(-1, 3), np.stack([r, q, s], 2).reshape(-1, 3)])


def slab(p, n, half, uv, loop=False, back=True):
    """A sheet with round edges. `p` is a grid of places in the middle of it, `half` is half its thickness."""
    rows, columns = p.shape[:2]
    half = np.broadcast_to(half, (rows, columns))
    n = unit(n)
    du = np.roll(p, -1, 0) - np.roll(p, 1, 0) if loop else np.gradient(p, axis=0)
    dv = np.gradient(p, axis=1)
    # Out of the sheet at its ends and at its sides, at whatever angle its lines meet there.
    eu, ev = unit(np.cross(dv, n)), unit(np.cross(n, du))
    eu, ev = eu * np.sign((eu * du).sum(2, keepdims=True)), ev * np.sign((ev * dv).sum(2, keepdims=True))
    inner = lambda k: (np.r_[0, 0, 0:k, k - 1, k - 1], np.r_[2, 1, np.zeros(k, int), 1, 2], np.r_[-1, -1, np.zeros(k, int), 1, 1])
    i, li, si = inner(rows) if not loop else (np.arange(rows), np.zeros(rows, int), np.zeros(rows, int))
    j, lj, sj = inner(columns)
    ii, jj = np.meshgrid(i, j, indexing="ij")
    level = np.maximum(li[:, None], lj[None])
    way = eu[ii, jj] * (si * (li > 0))[:, None, None] + ev[ii, jj] * (sj * (lj > 0))[None, :, None]
    way = unit(way - n[ii, jj] * (way * n[ii, jj]).sum(2, keepdims=True)) * (level > 0)[..., None]
    turn = level * np.pi / 4
    c, s, h = np.cos(turn)[..., None], np.sin(turn)[..., None], half[ii, jj][..., None]
    flat = uv[ii, jj] + np.stack([np.broadcast_to((si * (li > 0))[:, None], level.shape), np.broadcast_to((sj * (lj > 0))[None], level.shape)], 2) * h * turn[..., None]
    faces = quads(len(i), len(j), loop)
    out = []
    for side in (1, -1) if back else (1,):
        q = p[ii, jj] + way * h * s + side * n[ii, jj] * h * c
        m = way * s + side * n[ii, jj] * c
        out.append(Mesh(q.reshape(-1, 3), m.reshape(-1, 3), flat.reshape(-1, 2), faces, level.reshape(-1) / 2))
    return join(out)


def strap(track, wide, thick, lift=0.0, across=5, ends=(1.0, 1.0), back=True, bend=0.5):
    """A strap along a line. It bends a little across where he is round, and may grow narrow at its ends."""
    half = np.full(len(track.p), wide / 2 - thick / 2)
    s, whole = track.s, track.s[-1]
    for at, share in ((s, ends[0]), (whole - s, ends[1])):
        if share < 1:
            half = np.minimum(half, wide / 2 * (share + (1 - share) * rounded(at, 0.6 * wide)))
    v = np.linspace(-1, 1, across)
    g = track.p[:, None] + track.b[:, None] * (half[:, None] * v)[..., None] + track.n[:, None] * (lift + thick / 2)
    lack = np.clip(lift + thick / 2 + 0.0005 - track.body.far(g.reshape(-1, 3)).reshape(g.shape[:2]), 0, 0.02)
    lack = bend * lack + (1 - bend) * lack.max(1, keepdims=True)
    lack = np.maximum(lack, gaussian_filter1d(lack, 3, axis=0, mode="wrap" if track.loop else "nearest"))
    g = g + track.n[:, None] * lack[..., None]
    dv = np.gradient(g, axis=1)
    n = np.cross(track.t[:, None], dv)
    n *= np.sign((n * track.n[:, None]).sum(2, keepdims=True))
    uv = np.stack(np.broadcast_arrays(s[:, None], half[:, None] * v), 2)
    return slab(g, n, thick / 2, uv, track.loop, back)


def turned(track, bar, back, wide, thick):
    """The end of a strap that goes round a bar, below the start of the line, and lies on itself again."""
    n, t, far = track.n[0], -track.t[0], bar + thick / 2 + 0.0003
    middle = track.p[0] + n * (far + thick / 2)
    a = np.linspace(0, np.pi, 11)[:, None]
    ray = np.sin(a) * t - np.cos(a) * n
    keep = (track.s > 0.004) & (track.s < back)
    high = thick * 1.5 + (2 * far - thick) * ramp(0.7 * back, 0.0, track.s[keep])
    p = np.concatenate([middle + far * ray, track.p[keep] + track.n[keep] * high[:, None]])
    out = np.concatenate([ray, track.n[keep]])
    line = Track(Air(), p, out=out)
    return strap(line, wide, thick, -thick / 2, 5, (1.0, 0.8), True, 0.0), middle


def frames(p, loop=False, up=None):
    """Directions along a line, and two across it that do not turn about it, or that keep to `up`."""
    t = unit(np.roll(p, -1, 0) - np.roll(p, 1, 0) if loop else np.gradient(p, axis=0))
    if up is not None:
        u = np.broadcast_to(np.asarray(up, float), p.shape)
        u = unit(u - t * (u * t).sum(1, keepdims=True))
        return t, u, np.cross(t, u)
    u = np.zeros_like(p)
    first = np.eye(3)[np.abs(t[0]).argmin()]
    u[0] = unit(first - t[0] * (first @ t[0]))
    for i in range(1, len(p)):
        u[i] = unit(u[i - 1] - t[i] * (u[i - 1] @ t[i]))
    if loop:
        # What is left over at the end is shared out along the way.
        last = unit(u[-1] - t[0] * (u[-1] @ t[0]))
        turn = np.arctan2(np.cross(last, u[0]) @ t[0], last @ u[0]) * np.arange(len(p)) / len(p)
        u = u * np.cos(turn)[:, None] + np.cross(t, u) * np.sin(turn)[:, None]
    return t, u, np.cross(t, u)


def rod(p, size, sides=10, loop=False, up=None, square=2.0, caps=True, bump=None):
    """A bar along a line. `size` is its radius, or half its height along `up` and half its width."""
    size = np.asarray(size, float)
    size = np.broadcast_to(size if size.ndim == 2 else size.reshape(-1, 1), (len(p), 2))
    if caps and not loop:
        # Round ends.
        ends = np.array([(1.0, 0.02), (0.86, 0.5), (0.5, 0.86)])
        t = unit(np.gradient(p, axis=0))
        a, b = size[0].min(), size[-1].min()
        p = np.concatenate([p[0] - t[0] * a * ends[:, :1], p, p[-1] + t[-1] * b * ends[::-1, :1]])
        size = np.concatenate([size[0] * ends[:, 1:], size, size[-1] * ends[::-1, 1:]])
        if up is not None and np.ndim(up) == 2:
            up = np.concatenate([np.repeat(up[:1], 3, 0), up, np.repeat(up[-1:], 3, 0)])
        bump = None if bump is None else np.concatenate([bump[:3] * 0, bump, bump[:3] * 0])
    _, u, v = frames(p, loop, up)
    a = np.linspace(0, 2 * np.pi, sides + 1)
    c, s = np.cos(a), np.sin(a)
    r = (np.abs(c) ** square + np.abs(s) ** square) ** (-1 / square)
    r = np.broadcast_to(r, (len(p), sides + 1)) * (1 if bump is None else 1 + bump)
    q = p[:, None] + u[:, None] * (r * c * size[:, :1])[..., None] + v[:, None] * (r * s * size[:, 1:])[..., None]
    s = np.concatenate([[0], np.linalg.norm(np.diff(p, axis=0), axis=1).cumsum()])
    if loop:
        # The swatch has to start anew somewhere.
        q, s = np.concatenate([q, q[:1]]), np.append(s, s[-1] + np.linalg.norm(p[-1] - p[0]))
    d = np.gradient(q, axis=0)
    e = np.roll(q[:, :-1], -1, 1) - np.roll(q[:, :-1], 1, 1)
    e = np.concatenate([e, e[:, :1]], 1)
    if loop:
        d[0] = d[-1] = q[1] - q[-2]
    n = np.cross(d, e)
    out = q - np.concatenate([p, p[:1]] if loop else [p])[:, None]
    n = unit(n * np.sign((n * out).sum(2, keepdims=True) + 1e-12))
    if caps and not loop:
        n[[0, -1]] = (q[[0, -1]].mean(1) - q[[2, -3]].mean(1))[:, None]
        n = unit(n)
    uv = np.stack(np.broadcast_arrays(s[:, None], a * size.mean(1).max()), 2)
    return Mesh(q.reshape(-1, 3), n.reshape(-1, 3), uv.reshape(-1, 2), quads(len(q), sides + 1))


def rope(p, radius, loop=False, lay=6.6, seed=1):
    """Three strands laid round each other, each of some yarns. Its corners know how deep they lie."""
    s = np.concatenate([[0], np.linalg.norm(np.diff(p, axis=0), axis=1).cumsum()])
    whole = s[-1] + (np.linalg.norm(p[-1] - p[0]) if loop else 0)
    turns = whole / (lay * radius)
    turns = round(turns) if loop else turns
    _, u, v = frames(p, loop)
    out = []
    for k in range(3):
        a = 2 * np.pi * (s / whole * turns + k / 3)
        way = u * np.cos(a)[:, None] + v * np.sin(a)[:, None]
        q = p + way * 0.50 * radius
        # Its yarns wind the other way.
        b = np.linspace(0, 2 * np.pi, 13)
        bump = 0.055 * np.cos(3 * (b[None] + 1.6 * a[:, None]))
        m = rod(q, 0.525 * radius, 12, loop, way, 2.0, True, bump)
        # The threads of a linen swatch, drawn out along the yarns, serve as fibres.
        s_, across = m.uv.T
        m.uv = np.stack([0.30 * s_, across + 0.525 * radius * 1.6 * 2 * np.pi * turns / whole * s_ + 0.021 * k], 1)
        out.append(m)
    m = join(out)
    from scipy.spatial import cKDTree

    m.edge = np.clip(cKDTree(p).query(m.p)[0] / radius, 0, 1.05)
    return m


def coil(track, s, radius, turns, wire):
    """The middle line of a cord that is wound round another."""
    a = np.linspace(0, 2 * np.pi * turns, int(26 * turns))
    at = s + (a / (2 * np.pi) - turns / 2) * 2.02 * wire
    p, n, b = (np.stack([np.interp(at, track.s, v[:, k]) for k in range(3)], 1) for v in (track.p, unit(track.n), unit(track.b)))
    r = (radius + wire * 0.92)
    r = r * np.interp(a, [0, 1.0, a[-1] - 1.0, a[-1]], [0.55, 1, 1, 0.55])
    return p + r[:, None] * (np.cos(a)[:, None] * n + np.sin(a)[:, None] * b)


def dome(p, n, radius, high):
    """The head of a nail."""
    n = unit(np.asarray(n, float))
    u = unit(np.cross(n, np.eye(3)[np.abs(n).argmin()]))
    v = np.cross(n, u)
    a, b = np.linspace(0, 2 * np.pi, 11), np.linspace(0, np.pi / 2, 4)
    way = np.cos(a)[:, None] * u + np.sin(a)[:, None] * v
    q = p + radius * np.cos(b)[:, None, None] * way + high * np.sin(b)[:, None, None] * n
    m = np.cos(b)[:, None, None] * way * high + np.sin(b)[:, None, None] * n * radius
    return Mesh(q.reshape(-1, 3), unit(m.reshape(-1, 3)), np.zeros((q.size // 3, 2)), quads(4, 11))


def drape(body, y, arcs, lift, step=0.003):
    """Places on him by how far they are from the middle of his back, down his left side, one row for each `y`."""
    p = body.land(np.stack([0 * y, y, 0 * y + 1.7], 1), np.array([0, 0, -1.0])) + [0, 0, lift]
    rows, count = [p], int(np.ceil(arcs.max() / step)) + 1
    for _ in range(count):
        n = body.out(p) * [1, 0, 1]
        n = unit(n)
        q = p + step * np.stack([n[:, 2], 0 * y, -n[:, 0]], 1)
        for _ in range(2):
            n = body.out(q)
            flat = n * [1, 0, 1]
            q = q - flat * ((body.far(q) - lift) / np.maximum((flat * flat).sum(1), 0.2))[:, None]
        p = q
        rows.append(p)
    line = np.stack(rows, 1)
    far = np.concatenate([np.zeros((len(y), 1)), np.linalg.norm(np.diff(line, axis=1), axis=2).cumsum(1)], 1)
    arcs = np.broadcast_to(arcs, (len(y), arcs.shape[-1]))
    return np.stack([np.stack([np.interp(arcs[i], far[i], line[i, :, k]) for k in range(3)], 1) for i in range(len(y))])
