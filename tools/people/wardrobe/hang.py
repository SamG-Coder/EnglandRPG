"""Hang cut pieces on a standing man, in millimetres on the Village axes.

Cloth hardly stretches, shears easily and bends with the measured stiffness
of the fabric. Position based steps move it under its own weight. The arms
start lifted and come down. Then the wearer bends his elbows and turns to both
sides, so the cloth slides into folds from the armpit, the belt and the elbow
and keeps the creases of wear.
"""

import math
from dataclasses import dataclass

import numpy as np
from scipy.interpolate import CubicSpline
from scipy.ndimage import gaussian_filter1d, maximum_filter, minimum_filter
from rig.stance import aside
from scipy.spatial import ConvexHull, cKDTree

from . import cut as pattern
from .cut import Layout
from .panels import ramp
from .tangle import Tangle, length

FLOAT = np.float32
AXIS = 20.0  # depth of the upright line through the trunk
SECTORS = 200
PRESSED = 0.6  # share of its room that cloth can lose between arm and ribs
HANDS = np.array([-420.0, 470.0], FLOAT)  # first cell of the space around them


@dataclass(frozen=True)
class Cloth:
    mass: float  # kg per square metre
    bend: float  # newton metres
    shear: float  # newtons per metre
    fold: float  # radius of the sharpest fold
    thick: float  # between two parts of the garment that touch
    close: float = 1.0  # share of its length to which a thread slides together

    def sharpest(self, step):
        """Least distance between the ends of two equal steps in a fold."""
        return 2.0 * step * np.cos(np.minimum(0.5 * step / self.fold, 1.1))


LINEN = Cloth(0.19, 30e-6, 12.0, 2.2, 4.8)
# Fulled wool over linen moves as one heavy cloth.
WOOL = Cloth(0.59, 90e-6, 30.0, 5.5, 7.0)
# A felled seam has three or four layers. The other joins are only lines
# between two grids on the uncut cloth.
FELLED = {"side": 2.5, "shoulder": 2.5, "armhole": 2.5, "under": 2.5}


def pairs(size, axis, start):
    """Slices of every second neighbour along one axis of a grid."""
    n = (size - start) // 2
    first = [slice(None)] * 2
    second = [slice(None)] * 2
    first[axis] = slice(start, start + 2 * n, 2)
    second[axis] = slice(start + 1, start + 1 + 2 * n, 2)
    return tuple(first), tuple(second)


class Sheet:
    """One piece of the cut with its threads, bias, bends and long spans."""

    def __init__(self, x, flat, cloth, doubled):
        self.x = x
        h, w = x.shape[:2]
        across = np.gradient(flat, axis=1)
        along = np.gradient(flat, axis=0)
        width, height = length(across), length(along)
        self.area = np.abs(across[..., 0] * along[..., 1] - across[..., 1] * along[..., 0])

        def span(a, b):
            return length(flat[b] - flat[a]).astype(FLOAT)

        self.threads = []
        for axis in (0, 1):
            for start in (0, 1):
                a, b = pairs(x.shape[axis], axis, start)
                self.threads.append((a, b, span(a, b)))
        self.bias = []
        for start in (0, 1):
            n = (h - start) // 2
            r, s = slice(start, start + 2 * n, 2), slice(start + 1, start + 1 + 2 * n, 2)
            left, right = slice(None, -1), slice(1, None)
            for a, b in [((r, left), (s, right)), ((r, right), (s, left))]:
                self.bias.append((a, b, span(a, b)))
        self.bends = []
        self.folds = []
        for axis in (0, 1):
            step, other = (height, width) if axis == 0 else (width, height)
            for start in range(3):
                count = len(range(start, x.shape[axis] - 2, 3))
                if not count:
                    continue
                ends = 3 * (count - 1) + 1
                idx = []
                for k in range(3):
                    t = [slice(None)] * 2
                    t[axis] = slice(start + k, start + k + ends, 3)
                    idx.append(tuple(t))
                j = idx[1]
                # Energy B k^2 / 2 over the area of a node, k = |d2| / step^2.
                stiffness = cloth.bend * doubled[j] * other[j] * step[j] * 1e-6
                stiffness /= np.maximum(step[j] * 1e-3, 1e-4) ** 4
                square = (step[j] ** 2 * 1e-3).astype(FLOAT)
                self.bends.append(
                    (axis, idx, (1.0 / stiffness).astype(FLOAT), np.zeros(square.shape, FLOAT), square)
                )
                # The thickness of the cloth ends a fold before it is sharp.
                near = cloth.sharpest(0.5 * span(idx[0], idx[2]))
                self.folds.append((idx[0], idx[2], near.astype(FLOAT)))
        self.spans = [self._span(flat, k) for k in (8, 4, 2) if not (h - 1) % k and not (w - 1) % k]

    def _span(self, flat, k):
        """Taut length of long steps along the cloth, so weight reaches the
        shoulders within one step of the solver."""
        coarse = flat[::k, ::k]
        edges = []
        for axis in (0, 1):
            fine = length(np.diff(flat, axis=axis))
            run = np.add.reduceat(fine, np.arange(0, fine.shape[axis], k), axis=axis)
            run = run[:, ::k] if axis == 0 else run[::k]
            for start in (0, 1):
                if coarse.shape[axis] - start < 2:
                    continue
                a, b = pairs(coarse.shape[axis], axis, start)
                edges.append((a, b, run[a].astype(FLOAT)))

        def tent(n):
            t = np.arange(n) / k
            i = np.minimum(t.astype(int), (n - 1) // k - 1)
            m = np.zeros((n, (n - 1) // k + 1), FLOAT)
            m[np.arange(n), i] = 1.0 - (t - i)
            m[np.arange(n), i + 1] += t - i
            return m

        return k, edges, tent(flat.shape[0]), tent(flat.shape[1])

    def face(self):
        """Outward direction at every node."""
        u = np.empty_like(self.x)
        v = np.empty_like(self.x)
        x = self.x
        u[:, 1:-1] = x[:, 2:] - x[:, :-2]
        u[:, 0], u[:, -1] = x[:, 1] - x[:, 0], x[:, -1] - x[:, -2]
        v[1:-1] = x[2:] - x[:-2]
        v[0], v[-1] = x[1] - x[0], x[-1] - x[-2]
        n = np.cross(u, v)
        self.normal = n / (length(n)[..., None] + 1e-6)

    def settle(self, limit, keep):
        """A bend sharper than the limit leaves part of itself in the cloth."""
        self.face()
        for _, (i, j, m), _, rest, square in self.bends:
            curl = np.einsum("...k,...k->...", self.x[i] - 2 * self.x[j] + self.x[m], self.normal[j])
            extra = curl - rest
            rest += keep * np.sign(extra) * np.maximum(np.abs(extra) - limit * square, 0.0)
            np.clip(rest, -110.0 * square, 110.0 * square, out=rest)

    def press(self, where, firm):
        """Folds that a garment has kept for years are set in the cloth."""
        self.face()
        for _, (i, j, m), give, rest, _ in self.bends:
            curl = np.einsum("...k,...k->...", self.x[i] - 2 * self.x[j] + self.x[m], self.normal[j])
            rest[where[j]] = curl[where[j]]
            give[where[j]] /= firm


class Drape:
    """All pieces of one garment, sewn at coincident nodes."""

    def __init__(self, layout, flat, cloth, start, doubled=None):
        self.layout = layout
        self.x = start.astype(FLOAT).copy()
        self.v = np.zeros_like(self.x)
        self.old = self.x.copy()
        self.cloth = cloth
        self.sheets = {}
        first = layout.starts()
        for name, chart in flat.items():
            shape = chart.shape[:2]
            view = self.x[first[name] : first[name] + shape[0] * shape[1]].reshape(*shape, 3)
            stiff = np.ones(shape) if doubled is None else doubled[name]
            self.sheets[name] = Sheet(view, chart.astype(float), cloth, stiff)
        area = np.concatenate([s.area.ravel() for s in self.sheets.values()])
        mass = np.maximum(area, 1.0) * 1e-6 * cloth.mass
        self.group, self.node = layout.sewn()
        self.groups = self.group.max() + 1
        joined = np.bincount(self.group, mass[self.node], self.groups)
        mass[self.node] = joined[self.group]
        self.share = (1.0 / np.bincount(self.group)).astype(FLOAT)
        self.w = (1.0 / mass).astype(FLOAT)
        self.light = {
            name: self.w[first[name] : first[name] + s.area.size].reshape(s.area.shape)
            for name, s in self.sheets.items()
        }
        self.seam(np.concatenate([g.reshape(-1, 2) for g in flat.values()]))
        self.contacts = []
        self.weld()

    def seam(self, flat):
        """Bending across the seams, as inside the pieces."""
        rows, stiff = [], []
        for name, run in self.layout.across():
            a = flat[run[:, 1]]
            width = np.hypot(*np.gradient(a, axis=0).T)
            rows.append(run)
            stiff.append(self.cloth.bend * FELLED.get(name.split("-")[0], 1.0) * width)
        self.joint = np.concatenate(rows).T
        i, a, b, m = self.joint
        first, second = length(flat[i] - flat[a]), length(flat[m] - flat[b])
        give = (first + second) / (2.0 * np.concatenate(stiff))
        self.reach = [(1.0 / k).astype(FLOAT)[:, None] for k in (first, second)]
        self.give = give.astype(FLOAT)[:, None]
        self.closest = self.cloth.sharpest(0.5 * (first + second)).astype(FLOAT)

    def flex(self, inverse, load):
        x, w = self.x, self.w[:, None]
        i, a, b, m = self.joint
        p, q = self.reach
        d = (x[i] - x[a]) * p + (x[m] - x[b]) * q
        at = self.give * inverse
        total = (w[i] * p * p + w[m] * q * q + w[a] * (p + q) ** 2) * FLOAT(1e6) + at
        g = -(d + at * load) / total
        load += g
        g *= FLOAT(0.7e6)
        x[i] += g * w[i] * p
        x[m] += g * w[m] * q
        g *= w[a] * (p + q)
        x[a] -= g
        x[b] -= g

    def weld(self):
        m = self.x[self.node]
        centre = np.stack([np.bincount(self.group, m[:, k], self.groups) for k in range(3)], 1)
        self.x[self.node] = (centre.astype(FLOAT) * self.share[:, None])[self.group]

    def normals(self):
        for sheet in self.sheets.values():
            sheet.face()
        return np.concatenate([s.normal.reshape(-1, 3) for s in self.sheets.values()])

    def _long(self):
        for level in range(3):
            moved = False
            for sheet in self.sheets.values():
                if level >= len(sheet.spans):
                    continue
                k, edges, up, over = sheet.spans[level]
                before = sheet.x[::k, ::k]
                y = before.copy()
                for a, b, limit in edges:
                    d = y[b] - y[a]
                    size = length(d)
                    d *= (0.5 * np.maximum(size - limit, 0.0) / (size + 1e-6))[..., None]
                    y[a] += d
                    y[b] -= d
                y -= before
                if np.abs(y).max() > 1e-4:
                    moved = True
                    sheet.x += np.tensordot(up, np.tensordot(over, y, (1, 1)), (1, 1))
            if moved:
                self.weld()

    def solve(self, dt, sweeps):
        inverse = 1.0 / (dt * dt)
        slack = FLOAT(inverse / self.cloth.shear)
        joint = np.zeros((self.joint.shape[1], 3), FLOAT)
        memory = {}
        for name, sheet in self.sheets.items():
            sheet.face()
            memory[name] = (
                [np.zeros(b[2].shape, FLOAT) for b in sheet.bias],
                [np.zeros((*b[2].shape, 3), FLOAT) for b in sheet.bends],
            )
        close = self.cloth.close
        for _ in range(sweeps):
            self._long()
            for name, sheet in self.sheets.items():
                x, w = sheet.x, self.light[name]
                shear, bend = memory[name]
                for (a, b, rest), load in zip(sheet.bias, shear, strict=True):
                    d = x[b] - x[a]
                    size = length(d)
                    g = -((size - rest) * 1e-3 + slack * load) / (w[a] + w[b] + slack)
                    load += g
                    d *= (g * 1e3 / (size + 1e-6))[..., None]
                    x[a] -= d * w[a][..., None]
                    x[b] += d * w[b][..., None]
                for (_, (i, j, m), give, rest, _), load in zip(sheet.bends, bend, strict=True):
                    d = x[i] - 2 * x[j] + x[m] - rest[..., None] * sheet.normal[j]
                    at = give * FLOAT(inverse)
                    total = w[i] + 4 * w[j] + w[m] + at
                    g = -(d * FLOAT(1e-3) + at[..., None] * load) / total[..., None]
                    load += g
                    g *= 1e3
                    x[i] += g * w[i][..., None]
                    x[j] -= 2 * g * w[j][..., None]
                    x[m] += g * w[m][..., None]
            self.flex(FLOAT(inverse), joint)
            for name, sheet in self.sheets.items():
                x, w = sheet.x, self.light[name]
                for a, b, rest in sheet.threads:
                    d = x[b] - x[a]
                    size = length(d)
                    c = (size - rest) / ((size + 1e-6) * (w[a] + w[b]))
                    if close < 1.0:
                        # Links slide together before they push back.
                        less = np.minimum(size - FLOAT(close) * rest, 0.0)
                        c = np.where(size < rest, less / ((size + 1e-6) * (w[a] + w[b])), c)
                    # Threads resist a pull at once and buckle under a push.
                    d *= np.where(size < rest, FLOAT(0.6) * c, c)[..., None]
                    x[a] += d * w[a][..., None]
                    x[b] -= d * w[b][..., None]
                for a, b, least in sheet.folds:
                    d = x[b] - x[a]
                    size = length(d)
                    d *= (FLOAT(0.3) * np.maximum(least - size, 0.0) / (size + 1e-3))[..., None]
                    x[a] -= d
                    x[b] += d
            i, _, _, m = self.joint
            d = self.x[m] - self.x[i]
            size = length(d)
            d *= (FLOAT(0.3) * np.maximum(self.closest - size, 0.0) / (size + 1e-3))[:, None]
            self.x[i] -= d
            self.x[m] += d
            self.weld()
            for contact in self.contacts:
                contact.project(self)
        self.weld()

    def step(self, dt, sweeps, weight, drag):
        self.old[:] = self.x
        self.v *= FLOAT(math.exp(-drag * dt))
        self.v[:, 2] -= FLOAT(9810.0 * weight * dt)
        self.v *= np.minimum(1.0, 2500.0 / (length(self.v) + 1e-6))[:, None]
        self.x += self.v * FLOAT(dt)
        self.solve(dt, sweeps)
        self.v[:] = (self.x - self.old) / FLOAT(dt)

    def grids(self):
        return {name: sheet.x.astype(float) for name, sheet in self.sheets.items()}

    def press(self, where, firm):
        for name in ("front", "back"):
            self.sheets[name].press(where[self.layout.grid(name)], firm)


def tube(points, low, high, step=6.0, sectors=SECTORS, centre=(0.0, AXIS)):
    """Largest radius around an upright line, smoothed over ties and knots."""
    x, y = points[:, 0] - centre[0], points[:, 1] - centre[1]
    rows = int(round((high - low) / step)) + 1
    i = np.rint((points[:, 2] - low) / step).astype(int)
    j = np.rint(np.arctan2(y, x) / (2 * np.pi) * sectors).astype(int) % sectors
    keep = (i >= 0) & (i < rows)
    radius = np.zeros((rows, sectors))
    np.maximum.at(radius, (i[keep], j[keep]), np.hypot(x, y)[keep])
    for _ in range(sectors // 2):
        # Cloth bridges the hollow between two thighs.
        empty = radius < 25.0
        if not empty.any():
            break
        near = np.stack([np.roll(radius, k, axis) for k, axis in [(1, 1), (-1, 1)]])
        full = near >= 25.0
        radius[empty] = ((near * full).sum(0) / np.maximum(full.sum(0), 1))[empty]
        if not radius.any(axis=1).all():
            radius = np.where(radius.any(axis=1)[:, None], radius, np.roll(radius, -1, 0))
    radius = maximum_filter(radius, 3, mode=("nearest", "wrap"))
    radius = gaussian_filter1d(radius, 1.5, axis=1, mode="wrap")
    return gaussian_filter1d(radius, 1.3, axis=0, mode="nearest")


def filled(radius):
    """The same tube without hollows round it. Heavy wool goes straight across
    from one thigh to the other and shows nothing of what lies between."""
    a = np.arange(radius.shape[1]) / radius.shape[1] * 2 * np.pi
    way = np.stack((np.cos(a), np.sin(a)), 1)
    out = np.empty_like(radius)
    for row, r in zip(out, radius, strict=True):
        face = ConvexHull(way * r[:, None]).equations
        ahead = face[:, :2] @ way.T
        row[:] = np.where(ahead > 1e-9, -face[:, 2:] / np.maximum(ahead, 1e-9), np.inf).min(0)
    return out


def longer(radius, low, down, step=6.0):
    """The same tube further down. A long skirt falls round both legs and not
    between them."""
    rows = int((low - down) / step)
    wide = radius[:12].max(0)
    share = ramp(np.arange(rows)[:, None], rows - 1.0, rows - 16.0)
    legs = radius[0] + share * (wide - radius[0])
    return np.concatenate((legs, radius)), low - rows * step


def shell(radius, low, step=6.0, centre=(0.0, AXIS)):
    """Points and outward directions on a tube."""
    rows, sectors = radius.shape
    a = np.arange(sectors) / sectors * 2 * np.pi
    z = np.broadcast_to((low + step * np.arange(rows))[:, None], radius.shape)
    p = np.stack((radius * np.cos(a) + centre[0], radius * np.sin(a) + centre[1], z), -1)
    around = np.roll(p, -1, 1) - np.roll(p, 1, 1)
    n = np.cross(around, np.gradient(p, axis=0))
    return p.reshape(-1, 3), (n / length(n)[..., None]).reshape(-1, 3)


def sparse(points, normals, cell):
    """One point in each small cube and direction, whatever the mesh density."""
    k = np.floor(points / cell).astype(np.int64)
    k -= k.min(0)
    size = k.max(0) + 1
    key = (k[:, 0] * size[1] + k[:, 1]) * size[2] + k[:, 2]
    key = key * 8 + (normals > 0) @ np.array([4, 2, 1])
    return np.unique(key, return_index=True)[1]


class Man:
    """The dressed body under a garment. He can lift his arms and bend them."""

    def __init__(self, skin, normals, under, stature, spread, cell=7.0, inset=(0.0, 0.0), calf=None):
        self.h = h = stature
        self.spread = spread
        self.inset = inset
        # The legs carry the cloth down to here.
        self.calf = 208.0 + 0.2 * h if calf is None else calf
        # A heel that lifts pushes a skirt to the ankles from farther down.
        self.low = self.calf if calf is None else calf - 60.0
        self.shoulder = np.array([204.0 - inset[0], 19.0, 1409.0 + 0.956 * h])
        self.wrist = 854.0 + 0.478 * h
        self.pit = 1150.0 + 0.75 * h
        w = self.arm(skin)
        x, z = np.abs(skin[:, 0]), skin[:, 2]
        upper = ((w > 0.5) | (z > self.pit)) & (z < 1560.0 + h)
        body = (w < 0.02) & (z > 900.0) & (z < self.pit + 30.0) & (x < 200.0)
        self.trunk = np.concatenate([skin[body], *under])
        self.radius = tube(self.trunk, 480.0, self.pit)
        rest, out = shell(self.radius, 480.0)
        if calf is not None:
            self.radius = filled(self.radius)
            rest, out = shell(*longer(self.radius, 480.0, calf - 40.0))
        k = np.flatnonzero(upper)
        k = k[sparse(skin[k], normals[k], cell)]
        self.upper = len(k)
        p, n = level(skin[k], skin[upper], normals[upper], 40)
        # Cloth over the chest and back also bridges the small forms there.
        chest = (w[k] < 0.2) & (z[k] < 1440.0 + h)
        broad = np.flatnonzero(upper & (w < 0.4))
        broad = broad[sparse(skin[broad], normals[broad], 4.5)]
        p[chest], n[chest] = level(skin[k][chest], skin[broad], normals[broad], 470, 55.0)
        # Bare skin from the armpit to the cord of the braies. It stretches
        # with a lifted arm, unlike the round shell that carries the drape.
        ribs = (w < 0.02) & (z > 1062.0 + 0.7 * h) & (z <= self.pit) & (x < 200.0)
        ribs = np.flatnonzero(ribs)
        ribs = ribs[sparse(skin[ribs], normals[ribs], cell)]
        broad = np.flatnonzero((w < 0.4) & (z > 1030.0 + 0.7 * h) & (z < self.pit + 60.0))
        broad = broad[sparse(skin[broad], normals[broad], 4.5)]
        self.ribs = level(skin[ribs], skin[broad], normals[broad], 160, 32.0)
        self.points = np.concatenate([p, rest])
        self.normals = np.concatenate([n, out])
        self.weight = np.concatenate([w[k], np.zeros(len(rest))])

    def over(self, p):
        """Height of points over the standing body."""
        near = cKDTree(self.points).query(p, workers=4)[1]
        return ((p - self.points[near]) * self.normals[near]).sum(-1)

    def arm(self, p):
        """How far a point belongs to the arm. Arm and ribs part below the pit."""
        x, z = np.abs(p[:, 0]), p[:, 2] - 0.7 * self.h
        x = aside(x, z, self.inset)
        limit = np.interp(
            z,
            [800, 900, 960, 1000, 1080, 1120, 1160, 1195],
            [235, 222, 200, 190, 183, 183, 187, 190],
        )
        wide = math.degrees(self.spread) - 3.15
        limit += wide * np.interp(z, [800.0, 1160.0], [9.0, 0.0])
        t = ramp(z, 1172.0, 1262.0)
        w = ramp(x - limit, -3.0, 3.0) * (1 - t) + ramp(x, 128.0, 226.0) * t
        return w * ramp(z, 1492.0, 1392.0)

    def limb(self, side):
        """Middle of the hanging arm, from above the shoulder to the hand, with
        the distance of each point above the wrist."""
        own = (self.points[:, 0] * side > 0) & (self.weight > 0.97)
        p = self.points[own]
        line = []
        for z in np.arange(1180.0 + 0.8 * self.h, 800.0 + 0.45 * self.h, -20.0):
            q = p[np.abs(p[:, 2] - z) < 12.0]
            line.append([*(0.5 * (q.min(0) + q.max(0)))[:2], z])
        line = np.array(line)
        line[1:-1] = (line[:-2] + 2 * line[1:-1] + line[2:]) / 4
        top = self.shoulder * [side, 1, 1]
        out = np.array([side, 0.0, 0.0])
        above = [top - 30 * out + [0, 0, 150], top + 2 * out + [0, 0, 55], top + 6 * out]
        line = np.vstack([*above, 0.5 * (top + line[0]) + 4 * out, line])
        s = np.r_[0.0, np.cumsum(length(np.diff(line, axis=0)))]
        return line, np.interp(-self.wrist, -line[:, 2], s) - s

    def pose(self, lift=0.0, bend=0.0, twist=0.0, turn=0.0):
        """Arms lifted sideways, elbows bent, the chest twisted on the hips
        and the whole man turned on his feet."""
        p, n = self.points, self.normals
        if bend:
            p, n = self._bend(p, n, bend)
        p, n = self.lift(p, n, self.weight, lift)
        if twist or turn:
            high = ramp(self.points[:, 2], 950.0 + 0.7 * self.h, 1230.0 + 0.75 * self.h)
            a = turn + twist * np.maximum(high, self.weight > 0.5)
            c, s = np.cos(a), np.sin(a)
            centre = np.array([0.0, AXIS, 0.0])

            def spin(v):
                return np.stack((v[:, 0] * c - v[:, 1] * s, v[:, 0] * s + v[:, 1] * c, v[:, 2]), 1)

            p, n = spin(p - centre) + centre, spin(n)
        return p, n

    def _bend(self, p, n, angle):
        centre = np.array([0.0, 30.0, 1111.0 + 0.674 * self.h])
        a = angle * ramp(p[:, 2] - centre[2], 45.0, -45.0) * (self.weight > 0.5)
        c, s = np.cos(a), np.sin(a)

        def turn(v):
            return np.stack((v[:, 0], v[:, 1] * c + v[:, 2] * s, v[:, 2] * c - v[:, 1] * s), 1)

        return turn(p - centre) + centre, turn(n)

    def lift(self, p, n, weight, angle):
        side = np.where(p[:, 0] >= 0, 1.0, -1.0)
        c, s = np.cos(angle * weight), np.sin(angle * weight)
        pivot = np.stack([side * self.shoulder[0], *(np.full(len(p), k) for k in self.shoulder[1:])], 1)

        def turn(v):
            x = v[:, 0] * side
            return np.stack((side * (x * c - v[:, 2] * s), v[:, 1], x * s + v[:, 2] * c), 1)

        return turn(p - pivot) + pivot, turn(n)


def level(points, near, normals, count, reach=0.0):
    """Smooth directions, raised to clear small bumps of the skin around them.

    With a reach, a single bump becomes a low rise that cloth can span."""
    distance, i = cKDTree(near).query(points, k=count, workers=4)
    n = normals[i].mean(1)
    n /= length(n)[:, None] + 1e-9
    bump = np.einsum("ijk,ik->ij", near[i] - points[:, None], n)
    rise = np.percentile(bump, 80, axis=1)
    if reach:
        fall = np.maximum(1.0 - (distance / reach) ** 2, 0.0) ** 2
        rise += (np.maximum(bump - rise[:, None], 0.0) * fall).max(1)
    return points + n * rise[:, None], n


class Skin:
    """The posed body under the cloth, with friction.

    A node rests on a smooth blend of the skin around it. The nearest point
    alone would leave a flat facet in tight cloth, as on a shoulder."""

    def __init__(self, points, normals, gap, friction, limb, skirt):
        self.gap, self.friction = gap, friction
        self.limb, self.trunk, self.skirt = limb, np.flatnonzero(~limb), skirt
        self.points = points.astype(FLOAT)
        self.normals = normals.astype(FLOAT)
        self.moved = np.zeros_like(self.points)
        self.node = np.zeros(0, int)
        self.near = np.zeros((0, 7), int)
        self.share = np.zeros((0, 7), FLOAT)

    def move(self, points, normals):
        points = points.astype(FLOAT)
        self.moved = points - self.points
        self.points = points
        self.normals = normals.astype(FLOAT)
        self._blend()

    def search(self, drape):
        nodes, near, share = [], [], []
        for own, node in ((slice(None), ~self.skirt), (self.trunk, self.skirt)):
            tree = cKDTree(self.points[own], balanced_tree=False, compact_nodes=False)
            distance, k = tree.query(drape.x[node], k=self.near.shape[1], workers=4)
            found = distance[:, 0] < 60.0
            distance, k = distance[found], np.arange(len(self.points))[own][k[found]]
            n = self.normals[k]
            alike = np.maximum(np.einsum("ijk,ik->ij", n, n[:, 0]), 0.0)
            w = (1.0 - (distance / (distance[:, -1:] + 1e-3)) ** 2) ** 2 * alike**4 + 1e-6
            nodes.append(np.flatnonzero(node)[found])
            near.append(k)
            share.append(w / w.sum(1, keepdims=True))
        self.node, self.near = np.concatenate(nodes), np.concatenate(near)
        self.share = np.concatenate(share).astype(FLOAT)
        self._blend()
        self._hands()

    def _blend(self):
        """Place, direction and last movement of the skin under each node."""
        fields = self.points, self.normals, self.moved
        self.at, n, self.gone = (np.einsum("ij,ijk->ik", self.share, v[self.near]) for v in fields)
        self.out = n / (length(n)[:, None] + FLOAT(1e-9))

    def _hands(self):
        """How far the skirt may reach out where a hand or forearm hangs."""
        p = self.points[self.limb]
        self.inner = {}
        for side in (1.0, -1.0):
            own = p[p[:, 0] * side > 0]
            i = np.clip(((own[:, 1:] - HANDS) / 12.0).astype(int), 0, 63)
            reach = np.full((64, 64), 9999.0)
            np.minimum.at(reach, tuple(i.T), own[:, 0] * side)
            reach[[0, -1]] = reach[:, [0, -1]] = 9999.0
            self.inner[side] = minimum_filter(reach, 5).astype(FLOAT) - self.gap

    def beside(self, x):
        """The skirt always stays inside the hands."""
        i = np.clip(((x[self.skirt, 1:] - HANDS) / 12.0).astype(int), 0, 63)
        out = x[self.skirt, 0]
        for side, reach in self.inner.items():
            out -= side * np.clip(side * out - reach[tuple(i.T)], 0.0, 2.0)
        x[self.skirt, 0] = out

    def project(self, drape, pressed=None):
        """Keep the cloth off the skin. Deep in an armpit it is pressed thin."""
        x, i = drape.x, self.node
        self.beside(x)
        gap = self.gap
        if pressed is not None:
            gap = (gap * (1.0 - PRESSED * pressed[i])).astype(FLOAT)
        depth = gap - np.einsum("ij,ij->i", x[i] - self.at, self.out)
        hit = np.flatnonzero((depth > 0) & (depth < 45.0))
        i, depth, n = i[hit], depth[hit], self.out[hit]
        p = x[i] + n * depth[:, None]
        slip = p - drape.old[i] - self.gone[hit]
        slip -= n * np.einsum("ij,ij->i", slip, n)[:, None]
        hold = np.minimum(1.0, self.friction * depth / (length(slip) + 1e-6))
        x[i] = p - slip * hold[:, None]


def folded(ring, width, edge, size, lean):
    """Lay a closed line in folds until it is as long as the cloth.

    The folds lie between the given shares of the line. Each has its own depth
    and leans to one side. Return the line, its share at every point and the
    depth of the deepest fold."""
    run = np.r_[0.0, np.cumsum(length(np.diff(ring, axis=0)))]
    if run[-1] >= width:
        raise ValueError("The garment is too narrow for its belt")
    t = run / run[-1]
    k = (np.searchsorted(edge, t, side="right") - 1) % len(edge)
    wide = (np.roll(edge, -1) - edge) % 1.0
    wave = size[k] * (0.5 - 0.5 * np.cos(2 * np.pi * ((t - edge[k]) % 1.0) / wide[k]))
    out = ring / length(ring)[:, None]
    way = out + lean[k][:, None] * np.column_stack((-out[:, 1], out[:, 0]))

    def fold(height):
        p = ring + height * wave[:, None] * way
        return p, np.r_[0.0, np.cumsum(length(np.diff(p, axis=0)))]

    low, high = 0.0, 400.0
    for _ in range(40):
        middle = 0.5 * (low + high)
        if fold(middle)[1][-1] < width:
            low = middle
        else:
            high = middle
    p, run = fold(low)
    return p, run / run[-1], low * size.max()


class Folds:
    """Folds in which the wearer lays a skirt, one at each gore.

    Every row of the skirt gets a line round the hips that is as long as the
    cloth. The guide only starts the folds. Then it lets go of them."""

    def __init__(self, man, level, clear, seed):
        self.level, self.clear, self.seed = level, clear, seed
        # Below the hips the skirt hangs free of the legs.
        rows = int((level - 480.0) / 6.0) - 4
        self.hips = np.maximum.accumulate(man.radius[rows::-1], axis=0)[::-1]
        self.closed = 0.0
        self.arranged = 0.0
        self.turned = 0.0

    def ring(self, radius, steps=2048):
        a = np.linspace(0.0, 2 * np.pi, steps + 1)
        at = np.arange(SECTORS + 1) / SECTORS * 2 * np.pi
        r = np.interp(a, at, np.append(radius, radius[0])) + self.clear
        return r[:, None] * np.column_stack((np.cos(a), np.sin(a)))

    @staticmethod
    def along(flat, row):
        """Whole girth of a row and the share of it at each column, from the
        left side seam over the back and then over the front."""
        run = np.concatenate([length(np.diff(flat[name][row], axis=0)) for name in ("back", "front")])
        run = np.r_[0.0, np.cumsum(run)]
        half = len(run) // 2
        return run[-1], np.concatenate((run[: half + 1], run[half:])) / run[-1]

    @staticmethod
    def lay(line, share, at):
        """Both side seams lie as far to the front as to the back."""
        angle = np.unwrap(np.arctan2(line[:, 1], line[:, 0]))
        first = 0.5 * (np.interp(np.pi, angle, share) - 0.5)
        at = (at + first) % 1.0
        return np.column_stack([np.interp(at, share, k) for k in line.T])

    def fit(self, layout, depth, place, flat):
        self.arrange(layout, depth, place, flat, 0.0, np.random.default_rng(self.seed))

    def arrange(self, layout, depth, place, flat, drop, rng):
        """Targets for the rows further than `drop` below the given place."""
        depth = depth[:: pattern.ROWS // layout.rows]
        # A crest at each gore and a hollow between two of them.
        crest = [0.25 * (1.0 + np.array(pattern.GORES[name])) for name in ("back", "front")]
        crest = np.concatenate((crest[0], crest[1] + 0.5))
        edge = np.sort((crest + 0.5 * ((np.roll(crest, -1) - crest) % 1.0)) % 1.0)
        size, lean = rng.uniform(0.7, 1.0, len(edge)), rng.uniform(-0.4, 0.4, len(edge))
        # The deepest ones hang in front and behind, clear of the hands.
        middle = edge + 0.5 * ((np.roll(edge, -1) - edge) % 1.0)
        size *= 1.0 + 0.6 * np.abs(np.sin(2 * np.pi * middle))
        low = np.flatnonzero(depth < place - drop)
        target = [[], []]
        for r in low:
            z = self.level + depth[r] - place
            ring = self.ring(self.hips[int(np.clip((z - 480.0) / 6.0, 0, len(self.hips) - 1))])
            width, at = self.along(flat, r)
            line, share, _ = folded(ring, width, edge, size, lean)
            for to, half in zip(target, np.split(self.lay(line, share, at), 2), strict=True):
                to.append(half)
        grids = [layout.grid(name) for name in ("back", "front")]
        self.skirt = np.concatenate([g[low].ravel() for g in grids])
        self.folds = np.concatenate([np.concatenate(k) for k in target]).astype(FLOAT)
        # They begin softly at the waist.
        share = ramp(depth[low], place - drop, place - drop - 60.0)
        self.share = np.tile(np.repeat(share, grids[0].shape[1]), 2)

    def carry(self, drape, turned):
        """The skirt follows when the wearer turns."""
        self.turned = turned

    def search(self, drape):
        pass

    def guide(self, x, nodes, place, share):
        c, s = math.cos(self.turned), math.sin(self.turned)
        turn = np.array([[c, s], [-s, c]], FLOAT)
        d = place @ turn + np.array([0.0, AXIS], FLOAT) - x[nodes, :2]
        x[nodes, :2] += d * np.minimum(share, 3.0 / (length(d) + 1e-6))[:, None].astype(FLOAT)

    def project(self, drape):
        if self.arranged:
            self.guide(drape.x, self.skirt, self.folds, 0.15 * self.arranged * self.share)


class Belt(Folds):
    """A strap that presses the cloth to the waist in small uneven pleats."""

    def __init__(self, man, level, half, clear, seed):
        super().__init__(man, level, clear, seed)
        self.half = half
        self.radius = tube(man.trunk, level - 48.0, level + 48.0)[7:10].max(0)

    def fit(self, layout, depth, place, flat):
        """Grip the rows of the cut that belong under the strap."""
        rng = np.random.default_rng(self.seed)
        ring = self.ring(self.radius)
        count = round(length(np.diff(ring, axis=0)).sum() / 66.0)
        edge = np.cumsum(rng.uniform(0.7, 1.35, count))
        edge = (edge - edge[0]) / edge[-1] * (count - 1) / count
        size, lean = rng.uniform(0.62, 1.0, count), rng.uniform(-0.6, 0.6, count)
        self.arrange(layout, depth, place, flat, self.half + 34.0, rng)
        depth = depth[:: pattern.ROWS // layout.rows]
        rows = np.flatnonzero(np.abs(depth - place) < 0.92 * self.half)
        grids = [layout.grid(name) for name in ("back", "front")]
        self.rows = np.concatenate([g[rows].ravel() for g in grids])
        rise = np.repeat(depth[rows] - place, grids[0].shape[1])
        self.rise = np.tile(rise, 2).astype(FLOAT)
        self.over = np.concatenate([g[rows[-1] + 1 :].ravel() for g in grids])
        self.under = np.concatenate([g[: rows[0]].ravel() for g in grids])
        self.trunk = layout.starts()["front-left"]
        width, at = self.along(flat, rows[0])
        line, share, height = folded(ring, width, edge, size, lean)
        self.room = self.clear + height
        halves = np.split(self.lay(line, share, at), 2)
        self.place = np.concatenate([np.tile(k, (len(rows), 1)) for k in halves]).astype(FLOAT)

    def carry(self, drape, turned):
        """The strap takes the cloth beneath it along when the wearer turns."""
        a = turned - self.turned
        self.turned = turned
        if a:
            c, s = math.cos(a), math.sin(a)
            for v in (drape.x, drape.old):
                x, y = v[self.rows, 0], v[self.rows, 1] - AXIS
                v[self.rows, 0], v[self.rows, 1] = x * c - y * s, x * s + y * c + AXIS

    def project(self, drape):
        x = drape.x
        i = self.rows
        self.guide(x, i, self.place, 0.25 * self.closed)
        super().project(drape)
        x[i, 2] += FLOAT(0.5 * self.closed) * (self.level + self.rise - x[i, 2])
        # The rest folds above and below the strap, never behind it.
        room = FLOAT(self.half + 2.0 - 160.0 * (1.0 - self.closed))
        x[self.over, 2] = np.maximum(x[self.over, 2], self.level + room)
        x[self.under, 2] = np.minimum(x[self.under, 2], self.level - room)
        off = np.abs(x[: self.trunk, 2] - self.level)
        k = np.flatnonzero(off < self.half + 4.0)
        y = x[k, 1] - AXIS
        radius = np.hypot(x[k, 0], y)
        a = (np.arctan2(y, x[k, 0]) - self.turned) / (2 * np.pi) * SECTORS % SECTORS
        j = a.astype(int)
        waist = self.radius[j % SECTORS] * (1 - a + j) + self.radius[(j + 1) % SECTORS] * (a - j)
        # The strap has rounded edges and tightens gradually.
        lip = 3.0 * np.clip((off[k] - self.half) / 4.0, 0.0, 1.0) + 140.0 * (1.0 - self.closed)
        excess = np.minimum(np.maximum(radius - waist - self.room - lip, 0.0), 6.0)
        pull = (excess / np.maximum(radius, 1.0)).astype(FLOAT)
        x[k, 0] -= x[k, 0] * pull
        x[k, 1] -= y * pull


class Slit:
    """Limits how far the two sides of the neck opening fall apart.

    The facing is firm. It takes the cloth around it along, so the neck line
    does not stretch and kink at the corner."""

    FACING = 70.0

    def __init__(self, layout, flat, gap):
        low, top = layout.slit()
        rows = np.arange(low, top + 1)
        self.edge, self.around = [], []
        for name, column in (("front-left", 0), ("front-right", -1)):
            grid, g = layout.grid(name), flat[name]
            away, row = cKDTree(g[rows, column]).query(g.reshape(-1, 2))
            near = np.flatnonzero(away < self.FACING)
            share = 0.5 + 0.5 * np.cos(np.pi * away[near] / self.FACING)
            self.edge.append(grid[rows, column])
            self.around.append((grid.ravel()[near], row[near], share[:, None].astype(FLOAT)))
        self.most = (gap * np.linspace(0.0, 1.0, len(rows)) ** 0.8).astype(FLOAT)

    def search(self, drape):
        pass

    def project(self, drape):
        x = drape.x
        left, right = self.edge
        d = x[right] - x[left]
        size = length(d)
        d *= (0.4 * np.maximum(size - self.most, 0.0) / (size + 1e-4))[:, None]
        for sign, (node, row, share) in zip((1, -1), self.around, strict=True):
            x[node] += sign * share * d[row]


class Layers:
    """Keeps separate parts of the same garment from passing through.

    Two parts that face each other remember on which side they met."""

    def __init__(self, start, gap, near):
        self.start, self.gap, self.near = start.copy(), gap, near
        self.forget()

    def forget(self):
        """After a fold has been freed, the old sides are no longer right."""
        self.known = np.zeros(1, np.int64)
        self.met = np.zeros(1, FLOAT)

    def search(self, drape):
        x = drape.x
        tree = cKDTree(x, balanced_tree=False, compact_nodes=False)
        close = tree.query_pairs(self.gap * 1.7, output_type="ndarray")
        # Neighbours on the uncut cloth may of course touch.
        apart = length(self.start[close[:, 0]] - self.start[close[:, 1]]) > self.near
        a, b = np.sort(close[apart], axis=1).T
        key = a.astype(np.int64) * len(x) + b
        order = np.argsort(key)
        a, b, key = a[order], b[order], key[order]
        normal = drape.normals()
        across = normal[a] - normal[b]
        size = length(across)
        across /= size[:, None] + 1e-6
        d = x[b] - x[a]
        height = np.einsum("ij,ij->i", d, across)
        clear = (size >= 1.2) & (np.abs(height) > 0.4 * length(d))
        side = np.where(clear, np.sign(height), 0.0)
        at = np.minimum(np.searchsorted(self.known, key), len(self.known) - 1)
        old = (self.known[at] == key) & (self.met[at] != 0.0)
        side = np.where(old, self.met[at], side).astype(FLOAT)
        if len(key):
            self.known, self.met = key, side
        self.a, self.b = a, b
        self.across = (across * side[:, None]).astype(FLOAT)
        self.facing = (size >= 1.2) & (side != 0.0)

    def project(self, drape):
        x = drape.x
        d = x[self.b] - x[self.a]
        size = length(d)
        height = np.einsum("ij,ij->i", d, self.across)
        beside = np.sqrt(np.maximum(size**2 - height**2, 0.0))
        need = self.gap * np.sqrt(np.maximum(1.0 - (beside / (1.25 * self.gap)) ** 2, 0.0))
        push = np.where(self.facing, need - height, self.gap - size)
        hit = np.flatnonzero(push > 0.0)
        a, b = self.a[hit], self.b[hit]
        way = np.where(self.facing[hit, None], self.across[hit], d[hit] / (size[hit, None] + 1e-4))
        push = way * np.minimum(0.5 * push[hit], 1.5)[:, None]
        # Many contacts on one node share the correction between them.
        share = np.bincount(a, minlength=len(x)) + np.bincount(b, minlength=len(x))
        share = 1.0 / np.maximum(0.5 * share, 1.0)
        for k in range(3):
            total = np.bincount(b, push[:, k], len(x)) - np.bincount(a, push[:, k], len(x))
            x[:, k] += (share * total).astype(FLOAT)


def oval(perimeter, flat=0.86, steps=720):
    """An ellipse of a given girth, with the share of the girth at each point."""
    t = np.linspace(0.0, 2 * np.pi, steps + 1)
    p = np.column_stack((np.cos(t), flat * np.sin(t)))
    s = np.r_[0.0, np.cumsum(length(np.diff(p, axis=0)))]
    return p * (perimeter / s[-1]), s / s[-1]


def wrap(cut, flat, man, lift, pit):
    """First guess. Each piece is bent round the body close to its flat size."""
    placed = {}
    depth, width, _ = pattern.courses(cut)
    t = np.linspace(0.0, 0.5, 2 * pattern.HALF + 1)
    for name, offset in (("front", 0.5), ("back", 0.0)):
        grid = np.zeros((*flat[name].shape[:2], 3))
        for r, half in enumerate(width):
            p, s = oval(4.0 * half)
            grid[r, :, 0] = np.interp(t + offset, s, p[:, 0])
            grid[r, :, 1] = np.interp(t + offset, s, p[:, 1]) + 2.0
            grid[r, :, 2] = pit + depth[r]
        placed[name] = grid
    for name, side in (("left", 1.0), ("right", -1.0)):
        line, above = man.limb(side)

        def at(s, line=line, above=above):
            return np.stack([np.interp(-s, -above, k) for k in line.T], -1)

        chart = flat[name]
        half = np.maximum(np.abs(chart[:, :1, 0]), np.abs(chart[:, -1:, 0]))
        a = np.pi * chart[..., 0] / half
        along = at(chart[..., 1] + 12.0) - at(chart[..., 1] - 12.0)
        along /= length(along)[..., None]
        back = np.array([0.0, side, 0.0])
        up = np.cross(along, back)
        up *= np.sign(up[..., :1] * side) / length(up)[..., None]
        back = np.cross(up, along)
        back *= np.sign(back[..., 1:2] * side)
        ring = np.cos(a)[..., None] * up + np.sin(a)[..., None] * back
        p = (at(chart[..., 1]) + half[..., None] / np.pi * ring).reshape(-1, 3)
        placed[name] = man.lift(p, np.zeros_like(p), np.ones(len(p)), lift)[0].reshape(ring.shape)
    top = np.array([0.0, 24.0, 1512.0 + man.h])
    for name in pattern.YOKES:
        face, side = name.split("-")
        first = name in ("front-left", "back-right")
        edge = placed[face][-1]
        # The left half of the front lies at the end of its row, and the
        # left half of the back at the start.
        base = edge[pattern.HALF :] if first else edge[: pattern.HALF + 1][::-1]
        crown = placed[side][-1]
        hole = crown[: pattern.YOKE + 1] if first else crown[pattern.YOKE :][::-1]
        centre = flat[name][:, 0 if first else -1]
        height = np.interp(centre[:, 1], [0.0, centre[-1, 1]], [pit, top[2]])
        middle = 0.86 if face == "front" else 0.97
        y = base[0, 1]
        fall = np.interp(height, [pit, pit + 215.0, top[2]], [y, middle * y, top[1]])
        sign = 1.0 if side == "left" else -1.0
        neck = np.stack((sign * np.abs(centre[:, 0]), fall, height), 1)
        neck[0] = base[0]
        t = np.linspace(0.0, 1.0, pattern.HALF + 1)[:, None]
        grid = pattern.fill(base, neck[-1] * (1 - t) + hole[-1] * t, neck, hole)
        placed[name] = grid if first else grid[:, ::-1]
    return np.concatenate([placed[name].reshape(-1, 3) for name in pattern.NAMES])


def rumple(drape, flat, count, sharp, seed, span):
    """Old creases of wear, as rest curvature at random places on the cloth."""
    rng = np.random.default_rng(seed)
    for name, sheet in drape.sheets.items():
        chart = flat[name]
        low, high = chart.reshape(-1, 2).min(0), chart.reshape(-1, 2).max(0)
        across, along = np.gradient(chart, axis=1), np.gradient(chart, axis=0)
        cell = np.median(length(across))
        across /= length(across)[..., None]
        along /= length(along)[..., None]
        curl = np.zeros((2, *chart.shape[:2]))
        for _ in range(int(count * np.prod(high - low) / 1e6)):
            angle = rng.random() * np.pi
            t = np.array([math.cos(angle), math.sin(angle)])
            q = np.array([-t[1], t[0]])
            d = chart - (low + rng.random(2) * (high - low))
            s = d @ t
            half = 0.5 * rng.uniform(*span)
            off = d @ q - rng.normal(0.0, 0.0022) * s * s
            depth = sharp * rng.uniform(0.35, 1.0) * (1.0 if rng.random() < 0.58 else -1.0)
            ridge = depth * np.exp(-((off / max(4.5, 0.55 * cell)) ** 2))
            ridge *= np.clip(3.0 * (1.0 - np.abs(s) / half), 0.0, 1.0)
            curl[0] += ridge * (along @ q) ** 2
            curl[1] += ridge * (across @ q) ** 2
        for axis, (_, j, _), _, rest, square in sheet.bends:
            rest += (curl[axis][j] * square).astype(FLOAT)


def run(drape, man, skin, start, plan, dt, sweeps, crease=None):
    """Follow a list of (seconds, pose, weight, drag) from a starting pose."""
    at = np.array(start, float)
    count = 0
    for seconds, pose, weight, drag in plan:
        steps = round(seconds / dt)
        first, last = at, np.array(pose, float)
        for k in range(1, steps + 1):
            at = first + (last - first) * ramp(k / steps, 0.0, 1.0)
            if (last != first).any():
                skin.move(*man.pose(*at))
                for contact in drape.contacts:
                    if isinstance(contact, Folds):
                        contact.carry(drape, at[3])
            else:
                skin.moved[:] = 0.0
            if count % 6 == 0:
                for contact in drape.contacts:
                    contact.search(drape)
            drape.step(dt, sweeps, weight, drag)
            count += 1
            if crease and count % 10 == 0:
                for sheet in drape.sheets.values():
                    sheet.settle(*crease)
        at = last


def hems(flat, double, cuff):
    """Turned edges are two or three cloths thick and hold a smoother curve."""
    stiff = {}
    for name, chart in flat.items():
        stiff[name] = np.ones(chart.shape[:2])
        if name not in pattern.YOKES:
            depth = cuff if name in pattern.SLEEVES else 22.0
            height = np.r_[0.0, np.cumsum(length(np.diff(chart[:, chart.shape[1] // 2], axis=0)))]
            stiff[name][height < depth] = double
    return stiff


def skirt(layout, depth, waist):
    """Which nodes belong to the front or back below the waist."""
    low = np.zeros(layout.count(), bool)
    rows = depth[:: pattern.ROWS // layout.rows] < waist
    for name in ("front", "back"):
        low[layout.grid(name)[rows]] = True
    return low


@dataclass(frozen=True)
class Wear:
    """How a garment is worn and what the wearing leaves in the cloth."""

    cloth: Cloth
    gap: float  # clear of the skin or the layer beneath
    slit: float  # widest opening of the neck slit
    creases: tuple  # per square metre, coarse and fine
    sharp: tuple  # curvature of these creases per metre
    span: tuple  # their length
    crease: tuple  # curvature that begins to set, coarse and fine
    seed: int
    cuff: float = 22.0  # depth of the firm end of a sleeve
    firm: float = 8.0  # how much more a set fold resists than flat cloth
    moves: tuple = (
        # Seconds, then degrees of arm lift, elbow, twist and turn, then drag.
        # Ever smaller turns leave folds behind without a twist in the garment.
        (0.20, (0.0, 78.0, 0.0, 0.0), 4.0),
        (0.20, (8.0, 45.0, 20.0, 14.0), 3.0),
        (0.26, (2.0, 70.0, -16.0, -12.0), 3.0),
        (0.22, (7.0, 30.0, 10.0, 7.0), 3.0),
        (0.18, (0.0, 12.0, -5.0, -4.0), 3.0),
        (0.14, (0.0, 0.0, 0.0, 0.0), 3.0),
    )
    rest: tuple = ((0.30, 2.5), (0.55, 6.0))  # then he stands still
    keep: float = 0.0  # how much of its hold on a skirt the guide keeps at the end


def hang(cut, man, wear, pit, folds, waist=None):
    """Return the fine grids of the hanging garment. It is gathered so far
    below the armpit, or else where its skirt opens."""
    place = -(cut.flare if waist is None else waist)
    lift = math.radians(26.0)
    still = (0.0, 0.0, 0.0, 0.0)
    fine = pattern.pieces(cut)
    start = wrap(cut, fine, man, lift, pit)
    half = Layout(*(n // 2 for n in (pattern.ROWS, pattern.HALF, pattern.YOKE, pattern.SLEEVE)))
    whole = Layout()
    split = dict(zip(pattern.NAMES, np.split(start, np.cumsum([g[..., 0].size for g in fine.values()])[:-1]), strict=True))
    flat = {name: g[::2, ::2] for name, g in fine.items()}
    rough = np.concatenate(
        [split[name].reshape(*g.shape[:2], 3)[::2, ::2].reshape(-1, 3) for name, g in fine.items()]
    )
    drape = Drape(half, flat, wear.cloth, rough, hems(flat, 4.5, wear.cuff))
    depth = pattern.courses(cut)[0]
    limb = man.weight > 0.5
    below = skirt(half, depth, place)
    rumple(drape, flat, wear.creases[0], wear.sharp[0], wear.seed, wear.span)
    skin = Skin(*man.pose(lift), wear.gap, 0.0, limb, below)
    drape.contacts = [skin]
    dt = 1.0 / 240.0
    raised = (lift, 0.0, 0.0, 0.0)
    run(drape, man, skin, raised, [(0.10, raised, 0.0, 40.0), (0.10, raised, 0.5, 12.0)], dt, 7)
    skin.friction = 0.3
    thick = wear.cloth.thick
    drape.contacts = [Layers(rough, thick + 3.0, 24.0), Slit(half, flat, wear.slit), skin]
    folds.fit(half, depth, place, flat)
    drape.contacts.insert(2, folds)
    for k in range(8):
        folds.closed = folds.arranged = (k + 1) / 8
        pose = [(lift * (8 - k - n) / 8, 0.0, 0.0, 0.0) for n in (0, 1)]
        run(drape, man, skin, pose[0], [(0.045, pose[1], 1.0, 4.0)], dt, 7)
    crease = wear.crease[0], 0.25
    plan = [(t, np.radians(pose), 1.0, drag) for t, pose, drag in wear.moves]
    run(drape, man, skin, still, plan, dt, 7, crease)
    drape.press(below, wear.firm)
    for k in range(5):
        folds.arranged = max(1.0 - k / 5, wear.keep)
        run(drape, man, skin, still, [(0.05, still, 1.0, 6.0)], dt, 7, crease)
    folds.arranged = wear.keep
    run(drape, man, skin, still, [(t, still, 1.0, drag) for t, drag in wear.rest], dt, 7, crease)
    # Twice as many nodes on the same smooth surface.
    grids = []
    for name, sheet in drape.sheets.items():
        h, w = fine[name].shape[:2]
        x = sheet.x.astype(float)
        x = CubicSpline(np.arange(x.shape[0]), x, axis=0)(np.linspace(0, x.shape[0] - 1, h))
        x = CubicSpline(np.arange(x.shape[1]), x, axis=1)(np.linspace(0, x.shape[1] - 1, w))
        grids.append(x.reshape(-1, 3))
    drape = Drape(whole, fine, wear.cloth, np.concatenate(grids), hems(fine, 4.5, wear.cuff))
    tangle = Tangle(whole)
    rumple(drape, fine, wear.creases[1], wear.sharp[1], wear.seed, wear.span)
    below = skirt(whole, depth, place)
    skin = Skin(man.points, man.normals, wear.gap, 0.35, limb, below)

    def settle(pressed=None):
        skin.search(drape)
        skin.project(drape, pressed)

    tangle.free(drape.x, settle)
    drape.contacts = [Layers(start, thick, 2.4 * thick), Slit(whole, fine, wear.slit), skin]
    drape.press(below, wear.firm)
    folds.fit(whole, depth, place, fine)
    drape.contacts.insert(2, folds)
    plan = [(0.08, still, 1.0, 12.0), (0.25, still, 1.0, 8.0)]
    run(drape, man, skin, still, plan, 1.0 / 360.0, 7, (wear.crease[1], 0.2))
    # The body can push a small crumple back into itself. Then it is smoothed
    # without the body, which moves it by a millimetre or two.
    if not tangle.free(drape.x, settle) and not tangle.free(drape.x):
        raise ValueError("The hung cloth still passes through itself")
    return fine, drape
