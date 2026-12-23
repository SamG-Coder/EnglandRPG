"""An open bascinet after IV.467 of the Royal Armouries, about 1370.

One pointed skull of thin plate over a quilted canvas lining, small holes for
the lining along its edge, and thirteen pierced studs, the vervelles. A leather
band with the mail of the aventail buttons over them and a cord through the
studs holds it. See docs/history/armour.md. All in millimetres, Village axes.
"""

from dataclasses import dataclass

import numpy as np
from mesh import unit, vertex
from scipy.interpolate import PchipInterpolator
from scipy.spatial import cKDTree

from . import cord, leather
from . import wear as marks
from .fit import studio
from .hang import length
from .panels import ramp, triangles

NAME = "bascinet"
HEIGHT = 254.0
PLATE = 1.3
BAND = (9.0, 27.0)  # edges of the leather from the rim of the helmet
STUD = 18.0  # the middle of it
STUDS = 13
HOLE = 5.0
IRON = np.array([0.062, 0.058, 0.053])
DARK = np.array([0.050, 0.031, 0.020])
HIDE = np.array([0.105, 0.048, 0.022])
CANVAS = np.array([0.560, 0.450, 0.310])
#: Height above the lower rim, then half the width, the front and the back
#: from the upright through the point, which stands behind the middle.
FORM = np.array(
    [
        [0.0, 91.0, 122.0, 96.0],
        [22.0, 95.0, 125.0, 99.5],
        [52.0, 98.5, 129.5, 102.0],
        [82.0, 100.5, 133.0, 103.5],
        [110.0, 101.0, 134.0, 104.0],
        [138.0, 98.0, 129.5, 102.0],
        [164.0, 90.5, 118.5, 94.5],
        [188.0, 79.0, 100.5, 80.0],
        [210.0, 63.0, 77.0, 60.0],
        [229.0, 44.0, 49.5, 39.5],
        [243.0, 26.0, 28.0, 22.5],
        [251.0, 11.5, 12.0, 10.0],
        [254.0, 0.0, 0.0, 0.0],
    ]
)
#: The face: height of the straight sides, half its width there and the arch.
SIDES = np.array([[0.0, 67.0], [20.0, 71.0], [60.0, 75.5], [98.0, 77.0]])
ARCH = (77.0, 34.0)


@dataclass
class Head:
    """Where the helmet sits on a head."""

    rim: float  # height of its lower edge
    axis: float  # front to back place of the point
    size: float  # width and height against the form below
    deep: float  # front to back against it

    @classmethod
    def of(cls, skin):
        """Fit it to the skull, with room for the hair and the lining."""
        top = skin[:, 2].max()
        skull = skin[(skin[:, 2] > top - 95.0) & (skin[:, 2] < top - 75.0)]
        front, back = skull[:, 1].min(), skull[:, 1].max()
        size, deep = np.ptp(skull[:, 0]) / 171.0, (back - front) / 210.0
        return cls(top + (45.0 - HEIGHT) * size, 0.5 * (front + back) + 14.0 * deep, size, deep)


class Skull:
    """The outer face of the plate over angle and height."""

    ACROSS, UP = 512, 188

    def __init__(self, head):
        self.head = head
        s = head.size
        self.radii = PchipInterpolator(FORM[:, 0] * s, FORM[:, 1:] * s)
        # Even steps along the front profile, a little closer at the point.
        fine = np.linspace(0.0, HEIGHT * s, 4001)
        r = self.radii(fine)[:, 1]
        run = np.r_[0.0, np.cumsum(np.hypot(np.diff(fine), np.diff(r)))]
        self.up = np.interp(np.linspace(0.0, run[-1], self.UP + 1), run, fine)
        self.angle = np.linspace(0.0, 2 * np.pi, self.ACROSS + 1)
        self.point = self.at(self.angle[None], self.up[:, None])
        self.normal = self.facing(self.point)

    def at(self, angle, up):
        """Angle zero is the front. It grows towards his left."""
        s = self.head.size
        a, f, b = np.moveaxis(self.radii(np.clip(up, 0.0, HEIGHT * s)), -1, 0)
        c, d = np.cos(angle), np.sin(angle)
        full = 2.0 / (2.0 + 0.22 * ramp(up / s, 190.0, 110.0))
        x = a * np.sign(d) * np.abs(d) ** full
        y = -np.where(c >= 0, f, b) * np.sign(c) * np.abs(c) ** full
        x, y, up = np.broadcast_arrays(x, y * self.head.deep / s + self.head.axis, up)
        return np.stack((x, y, up + self.head.rim), -1)

    @staticmethod
    def facing(p):
        du = np.empty_like(p)
        du[:, 1:-1] = p[:, 2:] - p[:, :-2]
        du[:, 0] = du[:, -1] = p[:, 1] - p[:, -2]
        n = np.cross(du, np.gradient(p, axis=0))
        n = unit(n)
        n[-1] = [0.0, 0.0, 1.0]
        return n

    def metal(self):
        """Distance from the rim over the plate, below zero in the face."""
        s = self.head.size
        x = np.abs(self.point[..., 0]) / s
        up = np.broadcast_to(self.up[:, None] / s, x.shape)
        turn = np.cos(self.angle)[None]
        side = x - np.interp(up, *SIDES.T)
        wide, high = ARCH
        t = (up - SIDES[-1, 0]) / high
        arch = np.hypot(x / wide, t)
        arch = (arch - 1.0) * arch / np.maximum(np.hypot(x / wide**2, t / high), 1e-6)
        face = np.where(t > 0, arch, side)
        # The plate runs back from the face, so a step aside is longer there.
        face *= np.where(t > 0, 1.0, 1.35)
        face = np.where(turn > 0, face, 90.0)
        # The nape is cut out a little, so that he can lift his chin.
        low = up - 9.0 * ramp(-turn, 0.1, 0.9)
        soft = 9.0
        both = np.minimum(face, low)
        near = np.clip((soft - np.abs(face - low)) / soft, 0.0, 1.0)
        return (both - 0.25 * soft * near**2) * s


def clip(value, faces):
    """Cut triangles where the value falls below zero. New corners lie on the
    edges, so give the share of the way along each of them."""
    sign = value[faces] > 0
    count = sign.sum(1)
    whole = faces[count == 3]
    cut = {}
    pairs, extra = [], []
    base = len(value)

    def corner(a, b):
        key = (min(a, b), max(a, b))
        if key not in cut:
            cut[key] = base + len(pairs)
            lo, hi = key
            pairs.append((lo, hi, value[lo] / (value[lo] - value[hi])))
        return cut[key]

    for f, s in zip(faces[(count == 1) | (count == 2)], sign[(count == 1) | (count == 2)], strict=True):
        k = int(np.flatnonzero(s if s.sum() == 1 else ~s)[0])
        a, b, c = (int(f[(k + i) % 3]) for i in range(3))
        p, q = corner(a, b), corner(a, c)
        if s.sum() == 1:
            extra.append((a, p, q))
        else:
            extra += [(p, b, c), (p, c, q)]
    pairs = np.array(pairs, float).reshape(-1, 3)
    return np.concatenate((whole, np.array(extra, np.int64).reshape(-1, 3))), pairs


def loops(faces):
    """Closed outlines of the open edges, with the plate on their left."""
    e = np.concatenate((faces[:, :2], faces[:, 1:], faces[:, [2, 0]]))
    twin = {(int(a), int(b)) for a, b in e}
    step = {a: b for a, b in twin if (b, a) not in twin}
    out = []
    while step:
        start, k = next(iter(step.items()))
        ring = [start]
        del step[start]
        while k != start:
            ring.append(k)
            k = step.pop(k)
        out.append(np.array(ring))
    return sorted(out, key=len, reverse=True)


class Rim:
    """The edge of the helmet from the middle of the brow round to his left."""

    def __init__(self, skull, points):
        run = np.r_[0.0, np.cumsum(length(np.diff(np.vstack((points, points[:1])), axis=0)))]
        at = np.arange(0.0, run[-1], 1.0)
        closed = np.vstack((points, points[:1]))
        p = np.stack([np.interp(at, run, k) for k in closed.T], -1)
        for _ in range(6):
            p = (np.roll(p, 1, 0) + 2 * p + np.roll(p, -1, 0)) / 4
        first = np.argmax(p[:, 2] - 1000.0 * (p[:, 1] > skull.head.axis) - 3.0 * np.abs(p[:, 0]))
        p = np.roll(p, -first, 0)
        if p[40, 0] < 0:
            p = np.roll(p[::-1], 1, 0)
        self.point = p
        self.skull = skull
        self.tree = cKDTree(skull.point.reshape(-1, 3))
        self.flat = skull.normal.reshape(-1, 3)
        self.normal = self.outward(p)
        way = unit(np.roll(p, -1, 0) - np.roll(p, 1, 0))
        self.into = unit(np.cross(self.normal, way))
        middle = np.array([0.0, skull.head.axis, skull.head.rim + 200.0])
        if ((middle - p) * self.into).sum(1).mean() < 0:
            self.into = -self.into

    def outward(self, p):
        away, k = self.tree.query(p, k=4)
        w = 1.0 / (away + 0.05)
        return unit((self.flat[k] * w[..., None]).sum(1))

    def inside(self, k, depth, lift=0.0):
        """Places on the plate at a distance from the edge."""
        p, n = self.point[k], self.normal[k]
        into = self.into[k]
        for _ in range(6):
            p = p + into * (np.asarray(depth) / 6.0)[..., None]
            n = self.outward(p)
            near = self.tree.query(p, k=1)[1]
            q = self.tree.data[near]
            p = p - n * ((p - q) * n).sum(-1, keepdims=True)
            into = unit(into - n * (into * n).sum(-1, keepdims=True))
        return p + n * np.asarray(lift)[..., None], n

    def held(self):
        """Steps of the edge that carry the band, from cheek to cheek."""
        s = self.skull.head.size
        top = self.skull.head.rim + 86.0 * s
        low = np.flatnonzero((self.point[:, 2] < top) | (self.point[:, 1] > self.skull.head.axis))
        return low


def hammered(p):
    """Soft waves of the hammer that planishing leaves, and pits of old rust."""
    q = p.reshape(-1, 3)
    wave = marks.field(q, 19.0, 61) + 0.5 * marks.field(q, 9.0, 62)
    pits = ramp(marks.field(q, 2.3, 63) + 0.55 * marks.field(q, 17.0, 64), 1.5, 2.8)
    return (0.16 * wave - 0.14 * pits).reshape(p.shape[:-1]), pits.reshape(p.shape[:-1])


def plate(p, n, pits, edge):
    """Used iron: scoured with sand and oiled, grey, with fine dark specks
    where rust sat. `edge` is the distance from the rim, which stays browner."""
    q = p
    cloud, broken, fine = (marks.field(q, k, 71 + i) for i, k in enumerate((41.0, 13.0, 1.7)))
    speck = ramp(0.8 * fine + 0.6 * broken + 0.5 * cloud, 0.3, 3.4)
    # Scratches run every way, most of them round the skull.
    scratch = np.zeros(len(q))
    for k, (turn, size) in enumerate(((0.0, 1.0), (0.9, 0.7), (-0.7, 0.8))):
        c, s = np.cos(turn), np.sin(turn)
        along = np.arctan2(q[:, 0], q[:, 1]) * 95.0
        u, w = c * along + s * q[:, 2], c * q[:, 2] - s * along
        line = marks.field(np.column_stack((u / 34.0, w / 0.9, np.full(len(q), 9.0 * k))), 1.0, 74 + k)
        scratch = np.maximum(scratch, size * ramp(line, 1.7, 2.6))
    brown = np.clip(0.12 + 0.05 * cloud + 0.05 * broken, 0.0, 0.4) + 0.62 * speck + 0.5 * pits
    brown = np.clip(brown + 0.3 * ramp(edge, 10.0, 0.0), 0.0, 1.0)
    colour = IRON * (1.0 + 0.06 * cloud)[:, None]
    colour = colour + (0.75 * brown)[:, None] * (DARK - colour)
    rough = 0.45 + 0.02 * broken + 0.02 * fine + 0.24 * brown - 0.05 * scratch
    shine = 0.33 * (1.0 - 0.72 * brown) + 0.05 * scratch
    return vertex(p * 0.001, n, colour, np.clip(rough, 0.3, 0.9), np.clip(shine, 0.04, 0.5))


def closed(shape):
    """The faces of a dome whose last row is its one highest point."""
    grid = np.arange(np.prod(shape)).reshape(shape)
    grid[:, -1] = grid[:, 0]
    grid[-1] = grid[-1, 0]
    faces = triangles(grid)
    return faces[(faces != np.roll(faces, 1, 1)).all(1)]


def skullcap(skull, holes):
    """The plate with its edge and its holes. Also the outline of the edge."""
    p, n = skull.point, skull.normal
    metal = skull.metal()
    flat = p.reshape(-1, 3)
    value = metal.ravel().copy()
    if len(holes):
        away, _ = cKDTree(holes).query(flat)
        value = np.minimum(value, away - 1.5)
    # No corner may lie on the outline itself.
    value = np.where(np.abs(value) < 0.02, 0.02, value)
    faces, pairs = clip(value, closed(p.shape[:2]))
    lo, hi, t = pairs[:, 0].astype(int), pairs[:, 1].astype(int), pairs[:, 2:]

    def grow(field):
        f = field.reshape(len(flat), -1)
        return np.concatenate((f, f[lo] * (1 - t) + f[hi] * t))

    rise, pits = hammered(p)
    point, normal = grow(p), unit(grow(n))
    rise, pits, edge = grow(rise)[:, 0], grow(pits)[:, 0], grow(metal)[:, 0]
    used, faces = np.unique(faces, return_inverse=True)
    faces = faces.reshape(-1, 3)
    point, normal, rise, pits, edge = (a[used] for a in (point, normal, rise, pits, edge))
    return point, normal, rise, pits, edge, faces


def shell(skull, holes):
    """Outer face, inner face and the edge between them, as iron."""
    point, normal, rise, pits, edge, faces = skullcap(skull, holes)
    outer = point + rise[:, None] * normal
    # The relief turns the light, so take the directions from the surface.
    turned = np.zeros_like(outer)
    a, b, c = (outer[faces[:, k]] for k in range(3))
    area = np.cross(b - a, c - a)
    for k in range(3):
        for d in range(3):
            turned[:, d] += np.bincount(faces[:, k], area[:, d], len(outer))
    turned = unit(turned)
    turned *= np.sign((turned * normal).sum(1, keepdims=True))
    yield plate(outer, turned, pits, edge), faces
    inner = point - PLATE * normal
    back = plate(inner, -turned, 0.5 + 0.0 * pits, edge)
    back[:, 8:11] *= 0.6
    back[:, 3] = np.clip(back[:, 3] + 0.25, 0.0, 0.95)
    back[:, 7] *= 0.35
    yield back, faces[:, ::-1]
    for ring in loops(faces):
        if len(ring) < 6:
            continue
        out = np.roll(ring, -1)
        way = unit(outer[out] - outer[np.roll(ring, 1)])
        side = unit(np.cross(way, normal[ring]))
        # A filed edge, a little round on both sides.
        levels = [(0.0, 0.0, 0.35), (0.22, 0.22, 0.9), (PLATE - 0.22, 0.22, -0.9), (PLATE, 0.0, -0.35)]
        rows = [outer[ring] - d * normal[ring] + e * side for d, e, _ in levels]
        ways = [unit(side + k * normal[ring]) for *_, k in levels]
        p, n = np.array(rows), np.array(ways)
        p, n = (np.concatenate((v, v[:, :1]), 1) for v in (p, n))
        grid = np.arange(p[..., 0].size).reshape(p.shape[:2])
        t = triangles(grid)
        a, b, c = (p.reshape(-1, 3)[t[:, k]] for k in range(3))
        f = np.cross(b - a, c - a)
        if (f * n.reshape(-1, 3)[t[:, 0]]).sum() < 0:
            t = t[:, ::-1]
        yield plate(p.reshape(-1, 3), n.reshape(-1, 3), np.zeros(p[..., 0].size), np.zeros(p[..., 0].size)), t


def turned(profile, base, axis, steps=14):
    """A small body of revolution standing on the plate."""
    side = unit(np.cross(axis, [0.31, 0.52, 0.80]))
    other = np.cross(axis, side)
    a = np.linspace(0.0, 2 * np.pi, steps + 1)
    ring = np.cos(a)[:, None] * side + np.sin(a)[:, None] * other
    r, h = np.array(profile).T
    p = base + r[:, None, None] * ring + h[:, None, None] * axis
    dr, dh = np.gradient(r), np.gradient(h)
    n = unit(dh[:, None, None] * ring - dr[:, None, None] * axis)
    grid = np.arange(p[..., 0].size).reshape(p.shape[:2])
    t = triangles(grid)
    q, m = p.reshape(-1, 3), n.reshape(-1, 3)
    f = np.cross(q[t[:, 1]] - q[t[:, 0]], q[t[:, 2]] - q[t[:, 0]])
    return q, m, t if (f * m[t[:, 0]]).sum() > 0 else t[:, ::-1]


def studs(rim, places):
    """Short tubes of iron, riveted through the plate."""
    p, n = rim.inside(places, np.full(len(places), STUD))
    profile = [(4.8, 0.0), (4.8, 0.6), (3.7, 1.0), (3.6, 9.0), (3.5, 9.7), (3.1, 10.0)]
    profile += [(2.6, 9.8), (2.4, 9.2), (2.4, 5.0), (0.0, 5.0)]
    for base, axis in zip(p, n, strict=True):
        q, m, t = turned(profile, base, axis)
        yield plate(q, m, np.zeros(len(q)), np.full(len(q), 30.0)), t
    # The ends are peened over inside.
    for base, axis in zip(p - (PLATE + 0.1) * n, -n, strict=True):
        q, m, t = turned([(3.6, 0.0), (3.2, 0.9), (1.8, 1.5), (0.0, 1.7)], base, axis, 10)
        yield plate(q, m, np.zeros(len(q)), np.full(len(q), 30.0)), t


def soft(draw, gloss, rough):
    """Leather, thread and canvas keep their own shape and have no metal."""
    _, v, t = draw
    v[:, 14] = -1.0
    v[:, 12:14] = 0.0
    v[:, 7] = gloss
    v[:, 3] = rough
    return v, t


def strap(rim, held, places):
    """The band that carries the mail, slotted over the studs."""
    first, last = held
    step = np.arange(first, last + 1, 2)
    across = np.linspace(BAND[0], BAND[1], 15)
    rows = []
    for depth in across:
        rows.append(rim.inside(step, np.full(len(step), depth))[0])
    p = np.array(rows)
    normal = np.stack([rim.outward(r) for r in p])
    near = np.full(p.shape[:2], 1e9)
    seat, _ = rim.inside(places, np.full(len(places), STUD))
    near = np.minimum(near, cKDTree(seat).query(p)[0])
    # Leather lies on the plate, swells beside each stud and thins at its edge.
    t = np.abs(np.linspace(-1.0, 1.0, len(across)))[:, None]
    lift = 2.3 - 0.9 * t**4 + 0.7 * np.exp(-(((near - 6.0) / 3.0) ** 2)) + 0.25 * leather.wear_field(p, 9.0)
    p = p + lift[..., None] * normal
    q = p.reshape(-1, 3)
    n = np.cross(np.gradient(p, axis=1), np.gradient(p, axis=0))
    n = unit(n)
    n *= np.sign((n * normal).sum(-1, keepdims=True))
    grain = marks.field(q, 1.6, 81) + 0.6 * marks.field(q, 0.9, 82)
    dark = np.exp(-(((near.ravel() - 4.0) / 2.6) ** 2))
    shade = 1.0 + 0.10 * grain + 0.16 * marks.field(q, 17.0, 83) - 0.45 * dark
    shade -= 0.25 * np.repeat(t.ravel() ** 6, p.shape[1])
    grid = np.arange(len(q)).reshape(p.shape[:2])
    tri = triangles(grid)
    f = np.cross(q[tri[:, 1]] - q[tri[:, 0]], q[tri[:, 2]] - q[tri[:, 0]])
    if (f * normal.reshape(-1, 3)[tri[:, 0]]).sum() < 0:
        tri = tri[:, ::-1]
    v = vertex(q * 0.001, n.reshape(-1, 3), HIDE * np.clip(shade, 0.25, 1.6)[:, None], 0.62 - 0.05 * grain, 0.036)
    yield v, tri
    # Its cut edges.
    for row, beside in ((0, 1), (-1, -2)):
        out = unit(p[row] - p[beside])
        at, up = p[row], normal[row]
        g = np.array([at, at + 0.5 * out - 0.6 * up, at + 0.4 * out - 1.6 * up, at - 2.3 * up])
        m = np.array([unit(out + normal[row]), out, out, unit(out - normal[row])])
        grid = np.arange(g[..., 0].size).reshape(g.shape[:2])
        tri, flat = triangles(grid), g.reshape(-1, 3)
        f = np.cross(flat[tri[:, 1]] - flat[tri[:, 0]], flat[tri[:, 2]] - flat[tri[:, 0]])
        if (f * m.reshape(-1, 3)[tri[:, 0]]).sum() < 0:
            tri = tri[:, ::-1]
        yield vertex(flat * 0.001, m.reshape(-1, 3), np.broadcast_to(HIDE * 0.8, flat.shape), 0.8, 0.02), tri


def laces(rim, held, places):
    """The cord through the studs, tied off at both ends."""
    first, last = held
    turns = []
    span = np.arange(first + 4, last - 3, 5)
    lift = np.full(len(span), 6.4)
    away = np.min(np.abs(span[:, None] - places[None]), axis=1)
    lift -= 1.5 * ramp(away, 6.0, 22.0)
    p, _ = rim.inside(span, np.full(len(span), STUD) + 0.6 * np.sin(span * 0.21), lift)
    turns.append(cord.line(studio(p), 1.45, np.array([0.330, 0.225, 0.130])))
    for k in (0, -1):
        knot = p[k]
        side = unit(p[k] - p[1 if k == 0 else -2])
        n = rim.outward(knot[None])[0]
        up = np.cross(side, n)
        a = np.linspace(0.0, 2.2 * np.pi, 12)[:, None]
        loop = knot + 2.6 * (np.cos(a) * up + np.sin(a) * n) + side * np.linspace(-1.0, 3.0, 12)[:, None]
        turns.append(cord.line(studio(loop), 1.3, np.array([0.320, 0.218, 0.126])))
        tail = knot + np.linspace(0.0, 1.0, 6)[:, None] * (5.0 * side - 24.0 * np.array([0, 0, 1.0]) + 2.0 * n)
        turns.append(cord.line(studio(tail), 1.25, np.array([0.335, 0.230, 0.134])))
    for draw in turns:
        yield soft(draw, 0.03, 0.85)


def lining(skull, rim):
    """Canvas gores, stuffed, sewn to the edge and drawn together at the crown."""
    p, n = skull.point[::2, ::2], skull.normal[::2, ::2]
    metal = skull.metal()[::2, ::2]
    gores = 10
    turn = skull.angle[::2] / (2 * np.pi) * gores
    beside = np.abs(turn - np.rint(turn))
    swell = np.sqrt(np.clip(1.0 - (1.0 - 2.0 * beside) ** 2, 0.0, 1.0))
    deep = PLATE + 1.6 + ramp(metal, 1.0, 26.0) * (2.4 + 4.6 * swell[None] * ramp(skull.up[::2, None] / skull.head.size, 236.0, 180.0))
    inner = p - deep[..., None] * n
    q = inner.reshape(-1, 3)
    rise = 0.35 * marks.field(q, 12.0, 91) + 0.2 * marks.field(q, 5.0, 92)
    q = q - rise[:, None] * n.reshape(-1, 3)
    value = np.where(np.abs(metal - 2.2) < 0.02, 0.02, metal - 2.2).ravel()
    faces, pairs = clip(value, closed(p.shape[:2])[:, ::-1])
    lo, hi, t = pairs[:, 0].astype(int), pairs[:, 1].astype(int), pairs[:, 2:]
    q = np.concatenate((q, q[lo] * (1 - t) + q[hi] * t))
    used, faces = np.unique(faces, return_inverse=True)
    faces, q = faces.reshape(-1, 3), q[used]
    way = np.zeros_like(q)
    a, b, c = (q[faces[:, k]] for k in range(3))
    area = np.cross(b - a, c - a)
    for k in range(3):
        for d in range(3):
            way[:, d] += np.bincount(faces[:, k], area[:, d], len(q))
    grime = 1.0 - 0.22 * np.clip(marks.field(q, 30.0, 93) + 0.6, 0.0, 1.0) + 0.04 * marks.field(q, 1.2, 94)
    yield vertex(q * 0.001, way, CANVAS * grime[:, None], 0.95, 0.02), faces
    # The edge is folded against the plate.
    for ring in loops(faces):
        if len(ring) < 40:
            continue
        edge = q[ring]
        wall = np.array([edge, edge + rim.outward(edge) * (deep.min() - PLATE)])
        wall = np.concatenate((wall, wall[:, :1]), 1)
        out = unit(wall[1] - wall[0])
        side = np.cross(unit(np.roll(wall[0], -1, 0) - np.roll(wall[0], 1, 0)), out)
        grid = np.arange(wall[..., 0].size).reshape(wall.shape[:2])
        tri = triangles(grid)
        tri = np.concatenate((tri, tri[:, ::-1]))
        wall = wall.reshape(-1, 3)
        colour = np.broadcast_to(CANVAS * 0.8, wall.shape)
        yield vertex(wall * 0.001, np.tile(side, (2, 1)), colour, 0.95, 0.02), tri


def stitches(rim, places):
    """Running stitches through the holes along the edge, from the outside."""
    p, n = rim.inside(places, np.full(len(places), HOLE), np.full(len(places), 0.2))
    for k in range(0, len(places) - 1, 2):
        i = np.arange(places[k], places[k + 1] + 1, 3) if places[k + 1] > places[k] else places[k : k + 2]
        q, _ = rim.inside(i, np.full(len(i), HOLE), np.full(len(i), 0.75))
        run = np.vstack((p[k] - 1.3 * n[k], q, p[k + 1] - 1.3 * n[k + 1]))
        yield soft(cord.line(studio(run), 0.52, np.array([0.400, 0.310, 0.200]), False), 0.028, 0.9)


def sit(skin):
    """Fit the helmet on a head: the plate, its edge, the part of the edge that
    carries the band, and the steps along it for the studs and the lining."""
    skull = Skull(Head.of(skin))
    found = skullcap(skull, np.zeros((0, 3)))
    rim = Rim(skull, found[0][loops(found[-1])[0]])
    held = rim.held()
    held = int(held[0]), int(held[-1])
    places = np.rint(np.linspace(held[0] + 9, held[1] - 9, STUDS)).astype(int)
    count = 2 * round(len(rim.point) / 26.0)
    holes = np.rint((np.arange(count) + 0.5) * len(rim.point) / count).astype(int)
    return skull, rim, held, places, holes


def metal(skull, rim, places, holes):
    """The plate and its studs. The holes for the lining go through it."""
    centres, _ = rim.inside(holes, np.full(len(holes), HOLE))
    for draws in (shell(skull, centres), studs(rim, places)):
        for v, t in draws:
            yield ("metal", "head"), v, t


def rest(skull, rim, held, places, holes):
    """Leather, cord, canvas and thread."""
    for draws in (strap(rim, held, places), laces(rim, held, places), lining(skull, rim), stitches(rim, holes)):
        for v, t in draws:
            yield ("other", "head"), v, t
