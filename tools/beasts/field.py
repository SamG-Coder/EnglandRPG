"""Bodies as distance fields: lofts, muscles and cords, blended on one grid.

Axes are those of the engine: +X to his left, -Y forward, +Z up, in metres.
Only the left half is worked out. The right half is its mirror image.
"""
import numpy as np
import torch

FAR = 0.25


def t(values):
    return torch.as_tensor(np.asarray(values, dtype=np.float32))


def join(a, b, k):
    """The two bodies as one, with a fillet about k wide."""
    if k <= 0:
        return torch.minimum(a, b)
    h = (k - (a - b).abs()).clamp_min(0) / k
    return torch.minimum(a, b) - h * h * k * 0.25


def carve(a, b, k):
    """The first body without the second."""
    return -join(-a, b, k)


class Field:
    """Distances on a grid of straight lines that need not be evenly spaced."""

    def __init__(self, x, y, z, fill=FAR):
        self.axes = [t(x), t(y), t(z)]
        self.value = torch.full([len(a) for a in self.axes], fill)

    def cut_box(self, low, high):
        box = []
        for axis, a, b in zip(self.axes, low, high):
            i = int(torch.searchsorted(axis, float(a)))
            j = int(torch.searchsorted(axis, float(b), right=True))
            box.append(slice(max(i - 1, 0), min(j + 1, len(axis))))
        return tuple(box)

    def part(self, low, high):
        """An empty field on the same lines, for a body that is built apart."""
        box = self.cut_box(low, high)
        other = Field.__new__(Field)
        other.axes = [a[s] for a, s in zip(self.axes, box)]
        other.value = torch.full([len(a) for a in other.axes], FAR)
        other.box = box
        return other

    def _with(self, shape, k, how):
        low, high = shape.bounds()
        margin = k + 0.04
        box = self.cut_box([v - margin for v in low], [v + margin for v in high])
        if any(s.stop - s.start < 2 for s in box):
            return self
        axes = [a[s] for a, s in zip(self.axes, box)]
        d = shape.distance(axes)
        if getattr(shape, "even", True):
            d = d / steepness(d, axes)
        self.value[box] = how(self.value[box], d.clamp(-FAR, FAR), k)
        return self

    def add(self, shape, k=0.02):
        return self._with(shape, k, join)

    def cut(self, shape, k=0.01):
        return self._with(shape, k, carve)

    def soften(self, width):
        """Let skin and fat round off everything smaller than about `width`."""
        for axis, line in enumerate(self.axes):
            gap = torch.gradient(line)[0]
            w = torch.exp(-0.5 * ((line[:, None] - line[None]) / width) ** 2) * gap[None]
            w = w / w.sum(1, keepdim=True)
            self.value = torch.tensordot(w, self.value, dims=([1], [axis])).movedim(0, axis)
        return self

    def add_part(self, other, k=0.03):
        self.value[other.box] = join(self.value[other.box], other.value, k)
        return self


def steepness(d, axes):
    """How fast the values grow. Dividing by it turns a rough field into metres."""
    g = torch.gradient(d, spacing=[a for a in axes], edge_order=1)
    return (g[0] ** 2 + g[1] ** 2 + g[2] ** 2).sqrt_().clamp_(0.35, 4.0)


def spline(rows, count):
    """A smooth curve through the rows, evenly spaced by length."""
    from scipy.interpolate import CubicSpline

    rows = np.asarray(rows, float)
    if len(rows) == 2:
        s = np.linspace(0, 1, count)[:, None]
        return rows[0] + (rows[1] - rows[0]) * s
    steps = np.linalg.norm(np.diff(rows[:, :3], axis=0), axis=1)
    s = np.concatenate([[0], np.cumsum(np.maximum(steps, 1e-5))])
    return CubicSpline(s, rows, bc_type="natural")(np.linspace(0, s[-1], count))


class Loft:
    """A tube of changing section along a curve in the side view.

    A station is (y, z, turn, x, front, back, outer, inner, middle, nf, nb):
    the place of its centre, the direction of "front" in the side view in degrees
    (0 forward, 90 up), how far the section reaches to the front, back, outside
    and inside, where along front it is widest, and how square the front and back
    halves are (2 is round, 4 nearly a box).
    """

    def __init__(self, stations, fine=96, cap=0.02):
        from scipy.interpolate import PchipInterpolator, CubicSpline

        rows = np.asarray(stations, float)
        step = np.linalg.norm(np.diff(rows[:, :2], axis=0), axis=1)
        s = np.concatenate([[0], np.cumsum(step)])
        at = np.linspace(0, s[-1], fine)
        centre = CubicSpline(s, rows[:, [0, 1, 3]], bc_type="natural")(at) if len(rows) > 2 else \
            np.stack([np.interp(at, s, rows[:, i]) for i in (0, 1, 3)], 1)
        rest = PchipInterpolator(s, rows[:, [2, 4, 5, 6, 7, 8, 9, 10]])(at)
        self.centre, self.rest = centre.astype(np.float32), rest.astype(np.float32)
        self.cap = cap
        turn = np.radians(rest[:, 0])
        self.up = np.stack([-np.cos(turn), np.sin(turn)], 1).astype(np.float32)
        along = np.gradient(centre[:, :2], axis=0)
        across = np.stack([-self.up[:, 1], self.up[:, 0]], 1)
        sign = np.sign((across * along).sum(1, keepdims=True))
        self.along = (across * sign).astype(np.float32)

    def bounds(self):
        c, up, r = self.centre, self.up, self.rest
        ends = np.concatenate([c[:, :2] + up * r[:, 1:2], c[:, :2] - up * r[:, 2:3]])
        return ([float((c[:, 2] - r[:, 4]).min()), *ends.min(0)],
                [float((c[:, 2] + r[:, 3]).max()), *ends.max(0)])

    def distance(self, axes):
        x, y, z = axes
        yy, zz = torch.meshgrid(y, z, indexing="ij")
        c, along, up = t(self.centre), t(self.along), t(self.up)
        # Which section a point lies in depends only on the side view.
        dy, dz = yy[None] - c[:, 0, None, None], zz[None] - c[:, 1, None, None]
        g = dy * along[:, 0, None, None] + dz * along[:, 1, None, None]
        v = dy * up[:, 0, None, None] + dz * up[:, 1, None, None]
        n = len(c)
        crossing = (g[:-1] >= 0) & (g[1:] < 0)
        cost = torch.where(crossing, v[:-1].abs(), torch.full_like(v[:-1], 9.0))
        j = cost.argmin(0)
        found = cost.gather(0, j[None])[0] < 8.0
        g0, g1 = g.gather(0, j[None])[0], g.gather(0, (j + 1)[None])[0]
        s = j + (g0 / (g0 - g1).clamp_min(1e-9)).clamp(0, 1)
        s = torch.where(found, s, torch.where(g[0] < 0, torch.zeros_like(s), torch.full_like(s, n - 1.0)))
        past = torch.maximum(-g[0], g[-1])
        i = s.long().clamp(0, n - 2)
        f = (s - i)[..., None]
        at = lambda a: a[i] * (1 - f) + a[i + 1] * f
        cc, uu, rr = at(c), at(up), at(t(self.rest))
        v = (yy - cc[..., 0]) * uu[..., 0] + (zz - cc[..., 1]) * uu[..., 1]
        front, back, outer, inner, middle, nf, nb = [rr[..., q] for q in range(1, 8)]
        b = v - middle
        high = torch.where(b > 0, front - middle, back + middle).clamp_min(1e-4)
        power = torch.where(b > 0, nf, nb)
        across = x[:, None, None] - cc[..., 2][None]
        wide = torch.where(across > 0, outer[None], inner[None]).clamp_min(1e-4)
        a = (across.abs() / wide).clamp_min(1e-6) ** power[None]
        h = (b.abs() / high).clamp_min(1e-6) ** power
        size = (a + h[None]) ** (1 / power[None])
        r = (across ** 2 + (b ** 2)[None]).sqrt()
        d = r * (1 - 1 / size.clamp_min(0.05))
        return -join(-d, -past[None].expand_as(d), self.cap)


def frame(axis, normal):
    a = np.asarray(axis, float)
    a = a / np.linalg.norm(a)
    n = np.asarray(normal, float)
    n = n - a * (n @ a)
    n = n / np.linalg.norm(n)
    return np.stack([a, np.cross(n, a), n])


class Muscle:
    """A spindle from a to b, flat along its normal, bowed by `bend` metres."""

    def __init__(self, a, b, width, thick, normal=(1, 0, 0), full=2.6, bend=0.0, sway=0.0, lean=0.0):
        self.a, self.b = np.asarray(a, float), np.asarray(b, float)
        self.width, self.thick, self.full = width, thick, full
        self.bend, self.sway, self.lean = bend, sway, lean
        self.axes3 = frame(self.b - self.a, normal)
        self.half = np.linalg.norm(self.b - self.a) / 2

    def bounds(self):
        m = (self.a + self.b) / 2
        reach = np.abs(self.axes3[0]) * self.half + np.abs(self.axes3[1]) * (self.width + abs(self.sway)) \
            + np.abs(self.axes3[2]) * (self.thick + abs(self.bend))
        return (m - reach).tolist(), (m + reach).tolist()

    def local(self, axes):
        m = (self.a + self.b) / 2
        p = [axes[0][:, None, None] - float(m[0]), axes[1][None, :, None] - float(m[1]),
             axes[2][None, None, :] - float(m[2])]
        return [sum(float(r[i]) * p[i] for i in range(3)) for r in self.axes3]

    def distance(self, axes):
        u, w, n = self.local(axes)
        u = u / self.half
        belly = (1 - u.clamp(-1, 1) ** 2)
        n = n - self.bend * belly
        w = w - self.sway * belly
        wide = self.width * (1 + self.lean * u.clamp(-1, 1))
        side = ((w / wide) ** 2 + (n / self.thick) ** 2).clamp_min(1e-12)
        e = self.full
        size = (side ** (e / 2) + u.abs().clamp_min(1e-6) ** e) ** (1 / e)
        r = (w ** 2 + n ** 2 + (u * self.half) ** 2).sqrt()
        return r * (1 - 1 / size.clamp_min(0.05))


class Cord:
    """A round string through points, each with a radius. For tendons, veins and ridges."""
    even = False

    def __init__(self, points, radii, fine=28, flat=1.0, normal=(1, 0, 0)):
        rows = np.concatenate([np.asarray(points, float), np.broadcast_to(np.asarray(radii, float).reshape(-1, 1), (len(points), 1))], 1)
        line = spline(rows, fine)
        self.line, self.radius = line[:, :3], np.maximum(line[:, 3], 1e-4)
        self.flat, self.normal = flat, np.asarray(normal, float) / np.linalg.norm(normal)

    def bounds(self):
        r = self.radius.max()
        return (self.line.min(0) - r).tolist(), (self.line.max(0) + r).tolist()

    def distance(self, axes):
        x, y, z = axes[0][:, None, None], axes[1][None, :, None], axes[2][None, None, :]
        best = None
        for i in range(len(self.line) - 1):
            a, b = self.line[i], self.line[i + 1]
            d = b - a
            length = float(d @ d) + 1e-12
            p = [x - float(a[0]), y - float(a[1]), z - float(a[2])]
            s = ((p[0] * float(d[0]) + p[1] * float(d[1]) + p[2] * float(d[2])) / length).clamp(0, 1)
            q = [p[j] - s * float(d[j]) for j in range(3)]
            r = float(self.radius[i]) * (1 - s) + float(self.radius[i + 1]) * s
            square = q[0] ** 2 + q[1] ** 2 + q[2] ** 2
            if self.flat != 1.0:
                n = q[0] * float(self.normal[0]) + q[1] * float(self.normal[1]) + q[2] * float(self.normal[2])
                square = square + n * n * (1 / self.flat ** 2 - 1)
            here = square.sqrt() - r
            best = here if best is None else torch.minimum(best, here)
        return best


def ball(centre, axes, turn=None, full=2.0):
    """An ellipsoid. `turn` holds its three axes as rows, or it lies along X, Y and Z."""
    e = np.eye(3) if turn is None else np.asarray(turn, float)
    c = np.asarray(centre, float)
    m = Muscle(c - e[0] * axes[0], c + e[0] * axes[0], axes[1], axes[2], normal=e[2], full=full)
    return m


class Slit:
    """The opening between two lids, seen from the middle of the ball.

    `along` runs from the rear corner to the front one, `up` to the brow. The edges
    are given in degrees from the middle: the two corners, then the upper and the lower lid.
    """
    even = False

    def __init__(self, centre, radius, gaze, along, rear, front, upper, lower, reach=0.05):
        self.c, self.r, self.reach = np.asarray(centre, float), radius, reach
        g = np.asarray(gaze, float) / np.linalg.norm(gaze)
        a = np.asarray(along, float) - g * (np.asarray(along, float) @ g)
        a /= np.linalg.norm(a)
        u = np.cross(g, a)
        self.g, self.a, self.u = g, a, u if u[2] > 0 else -u
        self.rear, self.front, self.upper, self.lower = rear, front, upper, lower

    def bounds(self):
        return (self.c - self.reach).tolist(), (self.c + self.reach).tolist()

    def edges(self, across):
        """How high the two lids stand above each place along the slit, in degrees."""
        s = ((across + self.rear) / (self.front + self.rear)).clamp(0, 1)
        arch = (4 * s * (1 - s)).clamp_min(0)
        # The upper lid is highest in front of the middle, and the front corner is drawn down.
        top = self.upper * arch ** 0.60 * (1 + 0.30 * (s - 0.5))
        low = -self.lower * arch ** 0.80 * (1 - 0.20 * (s - 0.5))
        droop = -9.0 * s ** 3
        return top + droop, low + droop

    def distance(self, axes):
        p = [axes[0][:, None, None] - float(self.c[0]), axes[1][None, :, None] - float(self.c[1]),
             axes[2][None, None, :] - float(self.c[2])]
        dot = lambda v: sum(float(v[i]) * p[i] for i in range(3))
        g, a, u = dot(self.g), dot(self.a), dot(self.u)
        r = (g * g + a * a + u * u).sqrt().clamp_min(1e-6)
        across = torch.rad2deg(torch.atan2(a, g))
        high = torch.rad2deg(torch.asin((u / r).clamp(-1, 1)))
        top, low = self.edges(across)
        outside = torch.maximum(torch.maximum(high - top, low - high), torch.maximum(across - self.front, -self.rear - across))
        return torch.maximum(torch.deg2rad(outside) * r, self.r - r)


class Socket:
    """Everything outside a ball and inside a cone about the gaze."""
    even = False

    def __init__(self, centre, radius, gaze, wide, reach=0.055):
        self.c, self.r, self.wide, self.reach = np.asarray(centre, float), radius, wide, reach
        self.g = np.asarray(gaze, float) / np.linalg.norm(gaze)

    def bounds(self):
        return (self.c - self.reach).tolist(), (self.c + self.reach).tolist()

    def distance(self, axes):
        p = [axes[0][:, None, None] - float(self.c[0]), axes[1][None, :, None] - float(self.c[1]),
             axes[2][None, None, :] - float(self.c[2])]
        r = (p[0] ** 2 + p[1] ** 2 + p[2] ** 2).sqrt().clamp_min(1e-6)
        ahead = sum(float(self.g[i]) * p[i] for i in range(3)) / r
        off = torch.rad2deg(torch.acos(ahead.clamp(-1, 1))) - self.wide
        return torch.maximum(torch.deg2rad(off) * r, self.r - r)


class Sheet:
    """A thin cut along a line in the side view, straight through from side to side."""
    even = False

    def __init__(self, line, half, wide):
        self.line, self.half, self.wide = np.asarray(line, float), half, wide

    def bounds(self):
        low, high = self.line.min(0) - self.half, self.line.max(0) + self.half
        return [-self.wide, *low], [self.wide, *high]

    def distance(self, axes):
        yy, zz = torch.meshgrid(axes[1], axes[2], indexing="ij")
        best = None
        for a, b in zip(self.line[:-1], self.line[1:]):
            d = b - a
            s = (((yy - a[0]) * d[0] + (zz - a[1]) * d[1]) / (d @ d)).clamp(0, 1)
            here = ((yy - a[0] - s * d[0]) ** 2 + (zz - a[1] - s * d[1]) ** 2).sqrt() - self.half
            best = here if best is None else torch.minimum(best, here)
        return torch.maximum(best[None].expand(len(axes[0]), -1, -1), (axes[0].abs() - self.wide)[:, None, None]).float()


class HalfSpace:
    even = False

    def __init__(self, normal, offset, low, high):
        self.n, self.o, self.low, self.high = np.asarray(normal, float), offset, low, high

    def bounds(self):
        return list(self.low), list(self.high)

    def distance(self, axes):
        x, y, z = axes[0][:, None, None], axes[1][None, :, None], axes[2][None, None, :]
        return (x * float(self.n[0]) + y * float(self.n[1]) + z * float(self.n[2]) - self.o)
