"""The heads of the women and their skin as tables, from the adult women of MakeHuman.

python tools/people/makehuman.py DATA SKINS WOMAN

DATA is the folder `data` of MakeHuman or of its add-on for Blender, SKINS the
folder with its skins, and WOMAN a light woman (light.py) whose map says where
each place of a head lies. The tool writes heads.npz with one head for each of
casts.py, and heads-skin.jpg with three skins in the layout of our map. Nobody
needs it again as long as casts.py stays as it is.

Only the base mesh and the shapes and skins of adult women are read, and only
the head of them. They are released under CC0 1.0. The record stands in
tools/people/README.md.

Lengths are millimetres on the Village axes. A place of the map is a row from
the throat up and a column from the middle of the face to her left.
"""

import gzip
import json
import sys
from functools import lru_cache
from pathlib import Path

import casts
import face
import numpy as np
from front import depth, opening
from PIL import Image
from scipy.interpolate import RBFInterpolator, RectBivariateSpline
from scipy.ndimage import distance_transform_edt, gaussian_filter, map_coordinates
from scipy.sparse import coo_matrix, vstack
from scipy.spatial import cKDTree
from skin import HEIGHT, SIDE, encoded, linear
from skull import ramp

HERE = Path(__file__).resolve().parent
ROWS, COLUMNS = np.arange(60.0, 949.0, 6.0), np.arange(-504.0, 505.0, 6.0)
#: The middle of her left eye in the game. Her head is made a little larger
#: about it, goes back, and gets a brow that stands out less.
EYE = np.array((31.7, -95.0, 1600.0))
SCALE, BACK, BROW, APART = 1.03, 8.3, 4.4, 28.8
#: Never the shapes of children.
NOT = "baby", "child"
#: Skins for a young woman (a mean of two), one of middle age and an old one.
SKINS = (
    ("young_caucasian_female/young_lightskinned_female_diffuse", "young_caucasian_female2/young_lightskinned_female_diffuse2"),
    ("middleage_caucasian_female/middleage_lightskinned_female_diffuse",),
    ("old_caucasian_female/old_lightskinned_female_diffuse",),
)
UNIT = 0.02  # millimetres for one step of the table
FROM = np.array((0.0, 0.0, 1600.0))  # what the table counts from


class Shapes:
    """The base mesh of MakeHuman and its shapes."""

    def __init__(self, data):
        self.data = Path(data)
        v, uv, f, fu, self.groups, group = [], [], [], [], {}, None
        for line in (self.data / "3dobjs/base.obj").read_text().splitlines():
            kind, *rest = line.split() or [""]
            if kind == "v":
                v.append([float(k) for k in rest[:3]])
            elif kind == "vt":
                uv.append([float(k) for k in rest[:2]])
            elif kind == "g":
                group = " ".join(rest)
            elif kind == "f":
                corner = [k.split("/") for k in rest]
                if group == "body":
                    f.append([int(k[0]) - 1 for k in corner])
                    fu.append([int(k[1]) - 1 for k in corner])
                else:
                    self.groups.setdefault(group, set()).update(int(k[0]) - 1 for k in corner)
        self.v, self.uv, self.f, self.fu = np.array(v), np.array(uv), np.array(f), np.array(fu)

    @lru_cache
    def target(self, name):
        """How far one shape moves each corner."""
        if any(k in name for k in NOT):
            raise ValueError(f"{name} is not the shape of a grown person")
        text = gzip.decompress((self.data / "targets" / f"{name}.target.gz").read_bytes()).decode()
        table = np.array([line.split()[:4] for line in text.splitlines() if line and line[0] != "#"], float).reshape(-1, 4)
        move = np.zeros_like(self.v)
        if table.size:
            move[table[:, 0].astype(int)] = table[:, 1:4]
        return move

    def single(self, name):
        """A shape, on both sides where it has two."""
        part, rest = name.split("/")
        if part in ("eyes", "ears", "cheek"):
            return self.target(f"{part}/l-{rest}") + self.target(f"{part}/r-{rest}")
        return self.target(name)

    def woman(self, old=0.0, weight=0.0, own=()):
        """A grown woman. `old` 0 is 25 and 1 is 90 years, `weight` goes from -1
        to 1, and `own` holds single shapes with their shares."""
        p = self.v.copy()
        heavy = {"min": max(-weight, 0.0), "average": 1.0 - abs(weight), "max": max(weight, 0.0)}
        for age, share in (("young", 1.0 - old), ("old", old)):
            if share <= 0:
                continue
            p += share * self.target(f"macrodetails/caucasian-female-{age}")
            for name, much in heavy.items():
                if much > 0:
                    p += share * much * self.target(f"macrodetails/universal-female-{age}-averagemuscle-{name}weight")
        for name, share in dict(own).items():
            p += share * self.single(name)
        return 100.0 * np.column_stack((p[:, 0], -p[:, 2], p[:, 1]))

    def man(self):
        """A grown man like the woman of 25."""
        p = self.v + self.target("macrodetails/caucasian-male-young") + self.target("macrodetails/universal-male-young-averagemuscle-averageweight")
        return 100.0 * np.column_stack((p[:, 0], -p[:, 2], p[:, 1]))

    def head(self, steps=2):
        """The head in finer faces: a matrix from all corners to the fine ones,
        the triangles, and the place of each of their corners in the skin."""
        p = self.woman()
        eye = p[sorted(self.groups["joint-l-eye"])].mean(0)
        own = (p[self.f][:, :, 2] > eye[2] - 260.0).all(1)
        ids, q = np.unique(self.f[own], return_inverse=True)
        q, uv = q.reshape(-1, 4), self.uv[self.fu[own]]
        m = coo_matrix((np.ones(len(ids)), (np.arange(len(ids)), ids)), (len(ids), len(p))).tocsr()
        for _ in range(steps):
            fine, q = halved(q, m.shape[0])
            m = fine @ m
            corners = [np.stack((uv[:, k], (uv[:, k] + uv[:, (k + 1) % 4]) / 2, uv.mean(1), (uv[:, k - 1] + uv[:, k]) / 2), 1) for k in range(4)]
            uv = np.stack(corners, 1).reshape(-1, 4, 2)
        return m, np.concatenate((q[:, :3], q[:, [0, 2, 3]])), np.concatenate((uv[:, :3], uv[:, [0, 2, 3]]))

    def placed(self, p):
        """The middle between her eyes where ours is."""
        a, b = (p[sorted(self.groups[k])] for k in ("helper-l-eye", "helper-r-eye"))
        return p - ((a.min(0) + a.max(0)) / 2 + (b.min(0) + b.max(0)) / 2) / 2 + [0.0, EYE[1], EYE[2]]


def halved(f, n):
    """One step of Catmull and Clark for the four-sided faces f over n corners:
    a matrix from the old corners to the new ones, and the new faces."""
    edges, inv, count = np.unique(np.sort(np.concatenate([f[:, [k, (k + 1) % 4]] for k in range(4)]), 1), axis=0, return_inverse=True, return_counts=True)
    many, some = len(f), len(edges)
    of = inv.reshape(4, many).T

    def table(value, row, column, shape):
        return coo_matrix((value, (row, column)), shape).tocsr()

    def diagonal(value):
        return table(value, np.arange(len(value)), np.arange(len(value)), (len(value),) * 2)

    each = np.repeat(np.arange(many), 4)
    middles = table(np.full(4 * many, 0.25), each, f.reshape(-1), (many, n))
    halves = table(np.full(2 * some, 0.5), np.repeat(np.arange(some), 2), edges.reshape(-1), (some, n))
    meet = table(np.ones(4 * many), of.reshape(-1), each, (some, many))
    rim = count == 1
    inner = diagonal(np.where(rim, 0.0, 0.5))
    edge = inner @ halves + inner @ (diagonal(1.0 / count) @ meet @ middles) + diagonal(np.where(rim, 1.0, 0.0)) @ halves
    valence = np.maximum(np.bincount(f.reshape(-1), minlength=n), 1).astype(float)
    around = diagonal(1.0 / valence) @ table(np.ones(4 * many), f.reshape(-1), each, (n, many))
    star = table(np.ones(2 * some), edges.reshape(-1), np.repeat(np.arange(some), 2), (n, some))
    star = diagonal(1.0 / np.maximum(np.asarray(star.sum(1)).reshape(-1), 1)) @ star
    inside = diagonal(1.0 / valence) @ around @ middles + diagonal(2.0 / valence) @ star @ halves + diagonal((valence - 3.0) / valence)
    border = table(np.ones(2 * rim.sum()), edges[rim].reshape(-1), np.repeat(np.flatnonzero(rim), 2), (n, some))
    along = diagonal(0.5 / np.maximum(np.asarray(border.sum(1)).reshape(-1), 1)) @ border @ halves
    on = np.zeros(n, bool)
    on[edges[rim]] = True
    corner = diagonal(np.where(on, 0.0, 1.0)) @ inside + diagonal(np.where(on, 1.0, 0.0)) @ (diagonal(np.full(n, 0.5)) + along)
    faces = [np.stack((f[:, k], n + of[:, k], n + some + np.arange(many), n + of[:, k - 1]), 1) for k in range(4)]
    return vstack((corner, edge, middles)).tocsr(), np.stack(faces, 1).reshape(-1, 4)


def warped(q):
    """Her head at our size, with her eyes where ours stand."""
    q = q.copy()
    z = q[:, 2] = (q[:, 2] - EYE[2]) * SCALE + EYE[2]
    high = np.clip((z - 1594.0) / 22.0, 0, 1)
    y = (q[:, 1] - EYE[1]) * SCALE + EYE[1] + BACK
    q[:, 1] = (q[:, 1] - EYE[1]) * SCALE + EYE[1] + BACK + BROW * high * high * (3 - 2 * high) * np.clip((-60.0 - (y - BACK)) / 40.0, 0, 1)
    x = q[:, 0] * SCALE
    near = np.exp(-(((abs(x) - 30.0) / 24.0) ** 2) / 2 - ((z - EYE[2]) / 20.0) ** 2 / 2)
    q[:, 0] = x + np.sign(x) * (EYE[0] - APART * SCALE) * near * np.clip(abs(x) / 12.0, 0, 1)
    return q


def facing(p, t):
    n = np.zeros_like(p)
    across = np.cross(p[t[:, 1]] - p[t[:, 0]], p[t[:, 2]] - p[t[:, 0]])
    for k in range(3):
        np.add.at(n, t[:, k], across)
    return n / np.maximum(np.linalg.norm(n, axis=1, keepdims=True), 1e-12)


def shares(q, a, b, c):
    """The nearest place of each face a, b, c to q, as shares of its corners."""
    ab, ac = b - a, c - a

    def dot(x, y):
        return (x * y).sum(1)

    d1, d2, d3, d4, d5, d6 = dot(ab, q - a), dot(ac, q - a), dot(ab, q - b), dot(ac, q - b), dot(ab, q - c), dot(ac, q - c)
    va, vb, vc = d3 * d6 - d5 * d4, d5 * d2 - d1 * d6, d1 * d4 - d3 * d2
    w = np.stack((va, vb, vc), 1) / np.maximum(va + vb + vc, 1e-12)[:, None]
    zero, one, tiny = np.zeros(len(q)), np.ones(len(q)), 1e-12

    def put(where, x, y, z):
        w[where] = np.stack((x, y, z), 1)[where]

    t = (d4 - d3) / np.maximum((d4 - d3) + (d5 - d6), tiny)
    put((va <= 0) & (d4 - d3 >= 0) & (d5 - d6 >= 0), zero, 1 - t, t)
    t = d2 / np.where(abs(d2 - d6) < tiny, tiny, d2 - d6)
    put((vb <= 0) & (d2 >= 0) & (d6 <= 0), 1 - t, zero, t)
    t = d1 / np.where(abs(d1 - d3) < tiny, tiny, d1 - d3)
    put((vc <= 0) & (d1 >= 0) & (d3 <= 0), 1 - t, t, zero)
    put((d6 >= 0) & (d5 <= d6), zero, zero, one)
    put((d3 >= 0) & (d4 <= d3), zero, one, zero)
    put((d1 <= 0) & (d2 <= 0), one, zero, zero)
    return w


class Near:
    """Finds the nearest place on a surface."""

    def __init__(self, p, t):
        self.p, self.t, self.n, self.tree = p, t, facing(p, t), cKDTree(p)
        order = np.argsort(t.ravel())
        self.face = order // 3
        self.at = np.searchsorted(t.ravel()[order], np.arange(len(p) + 1))

    def __call__(self, q, ways=None, few=4):
        """The face, the shares of its corners and the distance. Faces that look
        another way than `ways` do not count."""
        _, i = self.tree.query(q, few)
        best, f, w = np.full(len(q), np.inf), np.zeros(len(q), int), np.zeros((len(q), 3))
        for j in range(few):
            for m in range(np.diff(self.at).max()):
                a = self.at[i[:, j]] + m
                there = a < self.at[i[:, j] + 1]
                g = self.face[np.minimum(a, len(self.face) - 1)]
                corner = self.p[self.t[g]]
                s = shares(q, *corner.transpose(1, 0, 2))
                far = (((s[..., None] * corner).sum(1) - q) ** 2).sum(1)
                if ways is not None:
                    far = far + np.where((self.n[self.t[g]].mean(1) * ways).sum(1) < 0.35, 900.0, 0.0)
                better = there & (far < best)
                best[better], f[better], w[better] = far[better], g[better], s[better]
        return f, w, np.sqrt(best)


def outside(p, t, cell=1.6, near=2.5):
    """Which corners can be seen from outside: not those in the mouth and in the
    nostrils."""
    n = facing(p, t)
    if ((p - [0.0, -20.0, 1590.0]) * n).sum(1).mean() < 0:
        n = -n
    parts = ((1 / 3, 1 / 3, 1 / 3), (0.5, 0.5, 0.0), (0.0, 0.5, 0.5), (0.5, 0.0, 0.5))
    dense = np.concatenate([p] + [np.einsum("k,ikj->ij", np.array(w), p[t]) for w in parts])
    out = np.zeros(len(p), bool)
    for a in np.radians(np.arange(-100, 101, 20)):
        for u in np.radians((-35, 0, 25)):
            d = np.array((np.sin(a) * np.cos(u), -np.cos(a) * np.cos(u), np.sin(u)))
            right = np.cross(d, [0.0, 0.0, 1.0])
            right /= np.linalg.norm(right)
            k = np.floor(np.column_stack((dense @ right, dense @ np.cross(right, d))) / cell).astype(int)
            k -= k.min(0)
            key = k[:, 0] * 4000 + k[:, 1]
            top = np.full(key.max() + 1, -1e9)
            np.maximum.at(top, key, dense @ d)
            out |= (p @ d > top[key[: len(p)]] - near) & (n @ d > 0.25)
    return out


#: Places of our first head beside those of hers, as x and z from the front:
#: nose, lips, chin and brow.
FRONT = (
    ((0, 1554.5), (0, 1559)), ((14, 1564), (16, 1568)), ((11, 1558), (14.3, 1561.5)), ((5, 1561), (8.5, 1568)),
    ((0, 1603), (0, 1609)), ((0, 1585), (0, 1590)), ((0, 1545.5), (0, 1546.5)), ((6.5, 1548), (7, 1547.8)),
    ((16, 1545), (15, 1545)), ((0, 1534), (0, 1540)), ((12, 1534), (11, 1541)), ((20, 1534.5), (18, 1540)),
    ((26, 1538), (23.3, 1538.8)), ((0, 1521.5), (0, 1528)), ((12, 1522.5), (11, 1529.5)), ((20, 1528), (17, 1533)),
    ((0, 1514), (0, 1524)), ((0, 1503), (0, 1516)), ((15, 1503), (14, 1515)), ((0, 1640), (0, 1645)),
    ((30, 1622), (30, 1617)), ((45, 1615), (44, 1613)),
)
#: Places along the edge of the jaw by how far back they lie, and where an ear
#: begins above and below, from the side.
JAW = (-100, -98), (-85, -83), (-70, -70)
EARS = ((-26, 1571), (-31, 1558)), ((-22, 1613), (-24, 1605))


def beside(p, x, z):
    """The skin that somebody in front of her sees at x and z."""
    order = np.argsort(np.hypot(p[:, 0] - x, p[:, 2] - z) + 1000.0 * (p[:, 1] > -60))[:14]
    a = p[order]
    a = a[a[:, 1] < a[:4, 1].min() + 4][:4]
    w = 1.0 / (np.hypot(a[:, 0] - x, a[:, 2] - z) + 0.05) ** 2
    return w @ a / w.sum()


class Match:
    """Which place of her head belongs to each place of our map."""

    def __init__(self, shapes, woman):
        self.shapes = shapes
        self.fine, self.t, self.uv = shapes.head()
        plain = self.fine @ shapes.placed(shapes.woman())
        hers = warped(plain)
        ours, edge = first(woman)
        self.ok = ~np.isnan(ours[..., 0])
        self.ours = o = ours[self.ok]
        seen = outside(hers, self.t)
        self.open = np.flatnonzero(seen[self.t].all(1))
        near = Near(hers, self.t[self.open])
        source, goal = self.marks(o, plain, hers, edge)
        guess = RBFInterpolator(source, goal - source, kernel="thin_plate_spline", smoothing=2.0)(o)
        self.trust(o, edge)
        x = o + self.fitted(o, guess, near, hers)
        f, w, _ = near(x)
        self.face, self.share = self.open[f], w
        self.off = x - (w[..., None] * hers[self.t[self.face]]).sum(1)
        self.x = x
        self.hers = hers

    @staticmethod
    def marks(o, plain, hers, edge):
        a, b = [], []
        for (x, z), (u, w) in FRONT:
            for side in (1, -1) if x else (1,):
                a.append(beside(o, side * x, z))
                b.append(warped(beside(plain, side * u, w)[None])[0])
        middle, theirs = o[abs(o[:, 0]) < 4], abs(plain[:, 0]) < 2
        a.append(middle[middle[:, 1].argmin()])
        b.append(hers[theirs][plain[theirs][:, 1].argmin()])
        for side in (1, -1):
            for y, u in JAW:
                k = o[(abs(o[:, 1] - y) < 2) & (o[:, 0] * side > 8) & (o[:, 2] > 1490)]
                m = plain[(abs(plain[:, 1] - u) < 1.5) & (plain[:, 0] * side > 8) & (plain[:, 0] * side < 62) & (plain[:, 2] > 1496)]
                a.append(k[(abs(k[:, 0]) - k[:, 2]).argmax()])
                b.append(warped(m[(abs(m[:, 0]) - m[:, 2]).argmax()][None])[0])
            for (y, z), (u, w) in EARS:
                k, m = o[o[:, 0] * side > 30], plain[plain[:, 0] * side > 30]
                a.append(k[np.hypot(k[:, 1] - y, k[:, 2] - z).argmin()])
                b.append(warped(m[np.hypot(m[:, 1] - u, m[:, 2] - w).argmin()][None])[0])
        still = np.concatenate((edge[::6], edge[::6] * [-1, 1, 1], o[o[:, 2] < 1462][::60]))
        return np.concatenate((a, still)), np.concatenate((b, still))

    def trust(self, o, edge):
        """Where the nearest place counts: not at the ears, the edges of the
        lids, the nostrils and between the lips."""
        rows, columns = (k[self.ok] for k in np.meshgrid(ROWS, COLUMNS, indexing="ij"))
        x, y, z = o.T
        eye = cKDTree(edge * [1, 0.4, 1]).query(np.column_stack((abs(x), 0.4 * y, z)))[0] + 99.0 * (y > -80)
        self.neck = ramp(1492, 1470, z)
        self.ear = ramp(352, 372, abs(columns)) * ramp(396, 410, rows) * (1 - ramp(566, 580, rows))
        hole = np.exp(-(((abs(x) - 6) / 4) ** 2) - ((z - 1559) / 3.5) ** 2) * (y < -100)
        slit = np.exp(-(((rows - 321) / 7) ** 2)) * (1 - ramp(96, 112, abs(columns)))
        sure = np.maximum(ramp(150, 190, rows) * (z > 1470), self.neck) * (1 - self.ear)
        self.sure = sure * ramp(2.5, 8, eye) * (1 - np.clip(1.6 * hole, 0, 1)) * (1 - slit)
        self.rows, self.columns = rows, columns

    def spread(self, value, weight, wide):
        """The weighed mean around each place, alike on both sides."""
        total, much = np.zeros((*self.ok.shape, 3)), np.zeros(self.ok.shape)
        total[self.ok], much[self.ok] = value * weight[:, None], weight
        total, much = (total + total[:, ::-1] * [-1, 1, 1]) / 2, (much + much[:, ::-1]) / 2
        n = np.stack([gaussian_filter(total[..., k], wide, mode="constant", truncate=5) for k in range(3)], -1)
        m = gaussian_filter(much, wide, mode="constant", truncate=5)
        return (n / np.maximum(m, 1e-12)[..., None])[self.ok], m[self.ok]

    def fitted(self, o, by, near, hers):
        """The shifts that lay our skin onto hers, from broad ones to fine ones."""
        index = np.full(self.ok.size, -1)
        index[self.ok.ravel()] = np.arange(self.ok.sum())
        cells = np.arange(self.ok.size).reshape(self.ok.shape)
        cells = np.stack((cells[:-1, :-1], cells[:-1, 1:], cells[1:, 1:], cells[1:, :-1]), -1).reshape(-1, 4)
        cells = cells[self.ok.ravel()[cells].all(1)]
        t = index[np.concatenate((cells[:, :3], cells[:, [0, 2, 3]]))]
        sign = np.sign((facing(o, t) * (o - [0.0, -20.0, 1590.0])).sum(1).mean())
        for wide in (6, 5, 4, 3.5, 3, 2.5, 2.2, 1.9, 1.6, 1.4, 1.2, 1, 0.9, 0.8, 0.7, 0.6):
            f, w, far = near(o + by, facing(o + by, t) * sign)
            goal = o + (1 - self.neck)[:, None] * ((w[..., None] * hers[near.t[f]]).sum(1) - o)
            by = by + self.spread(goal - o - by, self.sure * np.exp(-((far / 6) ** 2)) + 1e-4, wide)[0]
            # Over the places without a match the field runs on from around them.
            for round_ in (1.5, 3, 6):
                soft, much = self.spread(by, self.sure + 1e-7, round_)
                by = by + ((1 - self.sure) * np.clip(30 * much, 0, 1))[:, None] * (soft - by)
        return by

    def grid(self, value):
        out = np.full((*self.ok.shape, 3), np.nan)
        out[self.ok] = value
        return out

    def head(self, cast):
        """One woman's head on the grid of our map, as if the first resident wore
        it."""
        q = warped(self.fine @ self.shapes.placed(self.shapes.woman(cast.old, cast.weight, cast.own)))
        d = (self.share[..., None] * q[self.t[self.face]]).sum(1) + self.off - self.ours
        for side in (1, -1):
            # An ear goes as one piece, by the mean of the skin round it.
            c = self.columns * side
            ring = (c > 330) & (c < 372) & (self.rows > 400) & (self.rows < 575) & (self.sure > 0.8)
            own = (self.ear > 0.02) & (c > 0)
            d[own] += self.ear[own, None] * (d[ring].mean(0) - d[own])
        # Below the nose both fold in another way: there ours goes along with
        # the skin around it, and the lip begins a little higher.
        x, y, z = self.ours.T
        base = np.exp(-((abs(x) / 12.5) ** 4) - ((z - 1557.5) / 5.5) ** 4) * (y < -106)
        weight = np.clip(1 - 1.5 * base, 0, 1) * (self.sure > 0.5)
        field, much = np.nan_to_num(self.grid(d * weight[:, None])), np.nan_to_num(self.grid(np.repeat(weight[:, None], 3, 1)))
        soft = np.stack([gaussian_filter(field[..., k], 2.5) / np.maximum(gaussian_filter(much[..., k], 2.5), 1e-9) for k in range(3)], -1)[self.ok]
        d += np.clip(1.5 * base, 0, 1)[:, None] * (soft - d)
        d[:, 2] += 2.6 * np.exp(-((x / 6.5) ** 2)) * ramp(1562.5, 1556.5, z) * ramp(1549, 1553.5, z) * (y < -109)
        return full(self.grid(self.ours + d))

    def skin(self, skins, *names):
        """The colour of her skin on our map of the head, 512 by 512."""
        gone = distance_transform_edt(~self.ok, return_indices=True)[1]
        place = self.grid(self.x)[gone[0], gone[1]]
        at = np.arange(512) * 2 + 1.0
        rows, columns = np.meshgrid(np.clip(at, ROWS[0], ROWS[-1]), np.clip(at - 512, COLUMNS[0], COLUMNS[-1]), indexing="ij")
        p = np.column_stack([RectBivariateSpline(ROWS, COLUMNS, place[..., k], kx=1, ky=1).ev(rows.ravel(), columns.ravel()) for k in range(3)])
        f, w, _ = Near(self.hers, self.t[self.open])(p, None, 3)
        uv = (w[..., None] * self.uv[self.open[f]]).sum(1)
        sheets = []
        for name in names:
            sheet = linear(np.asarray(Image.open(Path(skins) / f"{name}.png").convert("RGB")))
            spot = (1 - uv[:, 1]) * sheet.shape[0] - 0.5, uv[:, 0] * sheet.shape[1] - 0.5
            sheets.append(np.stack([map_coordinates(sheet[..., k], spot, order=1, mode="nearest") for k in range(3)], -1))
        return np.mean(sheets, 0).reshape(512, 512, 3)


def full(x, wide=6.0, share=0.9):
    """No hollow between the cheekbone, the jaw and the ear: there the skin is
    one even bow."""
    ok = np.isfinite(x[..., 0])
    weight = np.maximum(gaussian_filter(ok.astype(float), wide), 1e-6)
    soft = np.stack([gaussian_filter(np.where(ok, x[..., k], 0.0), wide) for k in range(3)], -1) / weight[..., None]
    side, y, z = abs(x[..., 0]), x[..., 1], x[..., 2]
    m = ramp(36, 46, side) * ramp(-97, -86, y) * ramp(-40, -52, y) * ramp(1513, 1527, z) * ramp(1590, 1578, z)
    return x + share * np.nan_to_num(m)[..., None] * (soft - x)


def first(woman):
    """The head of a light woman on the grid, and the edge of her left eye."""
    folder = Path(woman)
    man = json.loads((folder / "resident.json").read_text())
    item = next(i for i in man["items"] if i["slot"] == "body")
    _, v, t = face.corners(folder, item)
    p = 1000.0 * (v[:, :3].astype("f8") - [0.0, 0.0, man["motion"].get("stature", 0.0)])
    own = face.on_map(v, item, t)
    place = np.column_stack((v[:, 13] * HEIGHT, v[:, 12] * SIDE - SIDE // 2)).astype("f8")
    rows, columns = np.meshgrid(ROWS, COLUMNS, indexing="ij")
    q = np.column_stack((rows.ravel(), columns.ravel()))
    grid, tree = np.full((len(q), 3), np.nan), cKDTree(q)
    skin = t[: item["sections"][0]["triangles"]]
    for f in skin[own[skin].all(1)]:
        a, b, c = place[f]
        middle = (a + b + c) / 3
        reach = max(np.linalg.norm(k - middle) for k in (a, b, c))
        m = np.array((b - a, c - a)).T
        if reach > 60 or abs(np.linalg.det(m)) < 1e-9:
            continue
        near = np.array(tree.query_ball_point(middle, reach + 0.01), int)
        if not len(near):
            continue
        w = np.linalg.solve(m, (q[near] - a).T).T
        w = np.column_stack((1 - w.sum(1), w))
        inside = (w > -1e-6).all(1)
        grid[near[inside]] = w[inside] @ p[f]
    x, low, high = opening(p, skin)
    sheet = depth(p, skin, 0.0, 64.0, 1570.0, 1630.0, 0.5)
    edge = []
    for z in (low - 0.5, high + 0.5):
        edge.append(np.column_stack((x, sheet[((z - 1570.0) / 0.5).astype(int), (x / 0.5).astype(int)], z)))
    edge = np.concatenate(edge)
    return grid.reshape(len(ROWS), len(COLUMNS), 3), edge[np.isfinite(edge[:, 1])]


def packed(grid):
    """A table that runs smoothly over rows and columns, as small steps."""
    k = np.round((grid - FROM) / UNIT).astype("<i4")
    if abs(k).max() > 32_000:
        raise ValueError("a head reaches beyond the table")
    k = k.astype("<i2")
    for axis in (-3, -2):
        k = np.diff(k, axis=axis, prepend=np.zeros_like(k.take([0], axis)))
    return k


def main(data, skins, woman):
    match = Match(Shapes(data), woman)
    grids = {}
    for name, cast in casts.CASTS.items():
        x = match.head(cast)
        gone = distance_transform_edt(np.isnan(x[..., 0]), return_indices=True)[1]
        grids[name] = packed(x[gone[0], gone[1]])
        print("HEAD", name, flush=True)
    np.savez_compressed(HERE / "heads.npz", there=match.ok, names=list(grids), heads=np.stack(list(grids.values())))
    sheet = np.concatenate([match.skin(skins, *names) for names in SKINS], 1)
    Image.fromarray(np.round(encoded(np.clip(sheet, 0, 1))).astype("u1")).save(HERE / "heads-skin.jpg", quality=93, subsampling=0)


if __name__ == "__main__":
    main(*sys.argv[1:])
