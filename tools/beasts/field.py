"""Bodies as distance fields: lofts, muscles and cords, blended on one grid.

Axes are those of the engine: +X to his left, -Y forward, +Z up, in metres.
Only the left half is worked out. The right half is its mirror image. With BEAST_CARD=1
the numbers are worked out on the graphics card, which takes seconds instead of minutes.
"""
import os

import numpy as np
import torch

FAR = 0.25
torch.set_default_device("cuda" if os.environ.get("BEAST_CARD") else "cpu")


def t(values):
    return torch.as_tensor(np.asarray(values, dtype=np.float32))


def read(tensor):
    """The numbers of a tensor, wherever it lies."""
    return tensor.detach().cpu().numpy()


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

    def press(self, brush, clip=0.03):
        """Push the skin out by as many metres as the brush says, or in where that is below zero."""
        low, high = brush.bounds()
        box = self.cut_box(low, high)
        if any(s.stop - s.start < 2 for s in box):
            return self
        axes = [a[s] for a, s in zip(self.axes, box)]
        # Only near the skin does it matter. Far from it the distances stay as they are.
        here = self.value[box]
        fade = (1 - (here.abs() - clip).clamp_min(0) / clip).clamp(0, 1)
        self.value[box] = here - brush.amount(axes) * fade
        return self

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


class Ridge:
    """A long swelling along a line on the skin, or a furrow where its height is below zero.

    Each point has a height and a width. `full` is the shape across: 2 is a soft wave,
    1.2 a sharp crest, 4 a flat top. With `side` the line is an edge instead: the skin is
    raised to the left (1) or to the right (-1) of the way along the line, as seen from his
    left, and falls back to nothing over `reach` metres. Points of two numbers lie in the side
    view, and the line counts for all the skin from `inner` metres beside his middle outwards.
    """

    def __init__(self, points, heights, widths, full=2.0, side=0, reach=0.06, inner=None, fine=48):
        n = len(points)
        points = np.asarray(points, float)
        self.flat = points.shape[1] == 2
        if self.flat:
            points = np.concatenate([np.zeros((n, 1)), points], 1)
        self.inner = 0.0 if inner is None else inner
        column = lambda v: np.broadcast_to(np.asarray(v, float).reshape(-1, 1), (n, 1))
        line = spline(np.concatenate([np.asarray(points, float), column(heights), column(widths)], 1), fine)
        self.line, self.high, self.wide = line[:, :3], line[:, 3], np.maximum(line[:, 4], 2e-4)
        self.full, self.side, self.reach = full, side, reach

    def bounds(self):
        r = 2.4 * (self.reach if self.side else 1.25 * self.wide.max())
        low, high = self.line.min(0) - r, self.line.max(0) + r
        if self.flat:
            low[0], high[0] = self.inner - 0.01, 1.0
        return low.tolist(), high.tolist()

    def amount(self, axes):
        x, y, z = axes[0][:, None, None], axes[1][None, :, None], axes[2][None, None, :]
        if self.flat:
            t = ((x - self.inner) / 0.012).clamp(0, 1)
            return self.across(torch.zeros(1, 1, 1), y, z) * t * t * (3 - 2 * t)
        return self.across(x, y, z)

    def across(self, x, y, z):
        best = high = wide = left = None
        for i in range(len(self.line) - 1):
            a, b = self.line[i], self.line[i + 1]
            d = b - a
            p = [x - float(a[0]), y - float(a[1]), z - float(a[2])]
            s = ((p[0] * float(d[0]) + p[1] * float(d[1]) + p[2] * float(d[2])) / (float(d @ d) + 1e-12)).clamp(0, 1)
            q = [p[j] - s * float(d[j]) for j in range(3)]
            far = q[0] ** 2 + q[1] ** 2 + q[2] ** 2
            h = float(self.high[i]) * (1 - s) + float(self.high[i + 1]) * s
            w = float(self.wide[i]) * (1 - s) + float(self.wide[i + 1]) * s
            # From his left, forward is to the left of the picture and up is up.
            l = q[2] * float(d[1]) - q[1] * float(d[2])
            if best is None:
                best, high, wide, left = far, h, w, l.expand_as(far)
            else:
                near = far < best
                best, high = torch.where(near, far, best), torch.where(near, h, high)
                wide, left = torch.where(near, w, wide), torch.where(near, l.expand_as(far), left)
        far = best.sqrt()
        if not self.side:
            return high * torch.exp(-((far / wide) ** self.full))
        on = far * torch.sign(left) * self.side
        t = (0.5 + 0.5 * on / wide).clamp(0, 1)
        # Beyond its two ends an edge fades out.
        for a, b in ((self.line[0], self.line[1]), (self.line[-1], self.line[-2])):
            d = (a - b) / np.linalg.norm(a - b)
            past = (x - float(a[0])) * float(d[0]) + (y - float(a[1])) * float(d[1]) + (z - float(a[2])) * float(d[2])
            high = high * torch.exp(-((past.clamp_min(0) / (0.35 * self.reach)) ** 2))
        return high * t * t * (3 - 2 * t) * torch.exp(-((far / self.reach) ** 2))


class Swell:
    """A soft hill, or a dent where its height is below zero. `turn` holds its axes as rows."""

    def __init__(self, centre, axes, height, turn=None, full=2.0, inner=None):
        self.c, self.r, self.high, self.full = np.asarray(centre, float), np.asarray(axes, float), height, full
        self.flat = len(self.c) == 2
        self.inner = 0.0 if inner is None else inner
        if self.flat:
            # In the side view `turn` is the slope of the first axis in degrees, 0 level and 90 upright.
            a = np.radians(turn or 0)
            turn = [[1, 0, 0], [0, np.cos(a), np.sin(a)], [0, -np.sin(a), np.cos(a)]]
            self.c, self.r = np.array([0, *self.c]), np.array([1.0, *self.r])
        self.e = np.eye(3) if turn is None else np.asarray(turn, float)

    def bounds(self):
        reach = 2.3 * (np.abs(self.e) * self.r[:, None]).sum(0)
        low, high = self.c - reach, self.c + reach
        if self.flat:
            low[0], high[0] = self.inner - 0.01, 1.0
        return low.tolist(), high.tolist()

    def amount(self, axes):
        if self.flat:
            t = ((axes[0][:, None, None] - self.inner) / 0.012).clamp(0, 1)
            return self.hill([torch.zeros(1), axes[1], axes[2]]) * t * t * (3 - 2 * t)
        return self.hill(axes)

    def hill(self, axes):
        p = [axes[0][:, None, None] - float(self.c[0]), axes[1][None, :, None] - float(self.c[1]),
             axes[2][None, None, :] - float(self.c[2])]
        far = sum((sum(float(self.e[i][j]) * p[j] for j in range(3)) / float(self.r[i])) ** 2 for i in range(3))
        return self.high * torch.exp(-(far ** (self.full / 2)))


def ball(centre, axes, turn=None, full=2.0):
    """An ellipsoid. `turn` holds its three axes as rows, or it lies along X, Y and Z."""
    e = np.eye(3) if turn is None else np.asarray(turn, float)
    c = np.asarray(centre, float)
    m = Muscle(c - e[0] * axes[0], c + e[0] * axes[0], axes[1], axes[2], normal=e[2], full=full)
    return m


class Slit:
    """The opening between two lids, seen from the middle of the ball.

    `along` runs from the rear corner to the front one. `rows` give the two edges in degrees
    above the middle at each place along it, from the rear corner (-`rear`) to the front one.
    """
    even = False

    def __init__(self, centre, radius, gaze, along, rear, front, rows, reach=0.05):
        from scipy.interpolate import PchipInterpolator

        self.c, self.r, self.reach = np.asarray(centre, float), radius, reach
        g = np.asarray(gaze, float) / np.linalg.norm(gaze)
        a = np.asarray(along, float) - g * (np.asarray(along, float) @ g)
        a /= np.linalg.norm(a)
        u = np.cross(g, a)
        self.g, self.a, self.u = g, a, u if u[2] > 0 else -u
        self.rear, self.front = rear, front
        rows = np.asarray(rows, float)
        self.table = PchipInterpolator(rows[:, 0], rows[:, 1:])(np.linspace(0, 1, 256)).astype(np.float32)

    def bounds(self):
        return (self.c - self.reach).tolist(), (self.c + self.reach).tolist()

    def at(self, across, high, r):
        """A place by its two angles as seen from the middle of the ball, so far from it."""
        h, w = np.radians(high), np.radians(across)
        return self.c + r * (np.cos(h) * (np.cos(w) * self.g + np.sin(w) * self.a) + np.sin(h) * self.u)

    def edges(self, across):
        """How high the two lids stand above each place along the slit, in degrees."""
        s = ((across + self.rear) / (self.front + self.rear)).clamp(0, 1) * 255
        i = s.long().clamp(0, 254)
        f, rows = s - i, t(self.table).to(s.dtype)
        return tuple(rows[i, k] * (1 - f) + rows[i + 1, k] * f for k in range(2))

    def angles(self, axes):
        """Each place by its two angles as seen from the middle of the ball, and how far from it."""
        p = [axes[0][:, None, None] - float(self.c[0]), axes[1][None, :, None] - float(self.c[1]),
             axes[2][None, None, :] - float(self.c[2])]
        dot = lambda v: sum(float(v[i]) * p[i] for i in range(3))
        g, a, u = dot(self.g), dot(self.a), dot(self.u)
        r = (g * g + a * a + u * u).sqrt().clamp_min(1e-6)
        return torch.rad2deg(torch.atan2(a, g)), torch.rad2deg(torch.asin((u / r).clamp(-1, 1))), r

    def distance(self, axes):
        across, high, r = self.angles(axes)
        top, low = self.edges(across)
        outside = torch.maximum(torch.maximum(high - top, low - high), torch.maximum(across - self.front, -self.rear - across))
        return torch.maximum(torch.deg2rad(outside) * r, self.r - r)


class Plate:
    """A brush that brings the skin of a lid down on the ball, as far as `rows` say.

    A row holds the degrees from the edge of the lid, how high the skin may lie there in
    metres from the middle of the ball, and how much the brush does. `ends` are the two
    ranges over which it fades out towards the corners, in degrees to the side. `lid` is 0
    for the upper lid and 1 for the lower one.
    """
    EDGE = 80.0

    def __init__(self, field, slit, rows, ends, reach=0.045, lid=0):
        import look
        from scipy.ndimage import gaussian_filter

        self.slit, self.reach = slit, reach
        turn = np.radians(np.linspace(-self.EDGE, self.EDGE, 161))
        a, u = np.meshgrid(np.sin(turn), np.sin(turn), indexing="ij")
        g = np.sqrt(np.clip(1 - a * a - u * u, 0, None))
        ways = g[..., None] * slit.g + a[..., None] * slit.a + u[..., None] * slit.u
        r = np.arange(0.0225, reach, 0.0003)
        far = read(look.Sampler(field)(t((slit.c + r[:, None, None, None] * ways).reshape(-1, 3)))).reshape(len(r), *a.shape)
        # The first place from within where the skin ends.
        out = (far > 0).argmax(0)
        i, j = np.indices(a.shape)
        before, after = far[np.maximum(out - 1, 0), i, j], far[out, i, j]
        lies = r[out] - 0.0003 * np.clip(after / np.maximum(after - before, 1e-6), 0, 1)
        lies = np.where((out > 0) & (g > 0.02), lies, 0)
        across, high = np.degrees(np.arctan2(a, g)), np.degrees(np.arcsin(u))
        off = high - np.interp(across, np.linspace(-slit.rear, slit.front, 256), slit.table[:, lid])
        off = -off if lid else off
        rows = np.asarray(rows, float)
        may, much = (np.interp(off, rows[:, 0], rows[:, k]) for k in (1, 2))
        soft = lambda a, b, x: np.clip((x - a) / (b - a), 0, 1) ** 2 * (3 - 2 * np.clip((x - a) / (b - a), 0, 1))
        deep = np.maximum(lies - may, 0)
        aside = np.degrees(np.arcsin(a))
        deep = deep * soft(0.016, 0.009, deep) * much * soft(*ends[0], aside) * soft(*ends[1], aside) * soft(-14, -4, off)
        self.table = t(gaussian_filter(deep, 1.6))

    def bounds(self):
        return (self.slit.c - self.reach).tolist(), (self.slit.c + self.reach).tolist()

    def amount(self, axes):
        p = [axes[i].reshape([-1 if k == i else 1 for k in range(3)]) - float(self.slit.c[i]) for i in range(3)]
        g, a, u = (sum(float(v[i]) * p[i] for i in range(3)) for v in (self.slit.g, self.slit.a, self.slit.u))
        r = (g * g + a * a + u * u).sqrt().clamp_min(1e-6)
        n = len(self.table)
        x, y = ((torch.rad2deg(torch.asin((v / r).clamp(-1, 1))) + self.EDGE).clamp(0, n - 1.001) for v in (a, u))
        i, j = x.long(), y.long()
        e, f = x - i, y - j
        d = self.table
        low, high = d[i, j] * (1 - f) + d[i, j + 1] * f, d[i + 1, j] * (1 - f) + d[i + 1, j + 1] * f
        return -(low * (1 - e) + high * e) * (g > 0)


class Cup:
    """An ear: a shell round a bowed line, open on one side and drawn out to a point.

    `rows` hold for shares of the way from root to tip: how far the line has moved aside,
    half the width, how deep the shell is, and where the opening begins on the way from the
    bottom of the shell (-1) to its other side (1).
    """
    even = False

    def __init__(self, root, tip, open_way, rows, thick):
        from scipy.interpolate import PchipInterpolator

        self.a, self.b, self.thick = np.asarray(root, float), np.asarray(tip, float), thick
        self.axes3 = frame(self.b - self.a, open_way)
        self.length = np.linalg.norm(self.b - self.a)
        rows = np.asarray(rows, float)
        self.table = PchipInterpolator(rows[:, 0], rows[:, 1:])(np.linspace(0, 1, 24)).astype(np.float32)
        self.size = rows[:, 1:4].__abs__().max()

    def bounds(self):
        r = 2 * self.size
        return (np.minimum(self.a, self.b) - r).tolist(), (np.maximum(self.a, self.b) + r).tolist()

    def distance(self, axes):
        p = [axes[0][:, None, None] - float(self.a[0]), axes[1][None, :, None] - float(self.a[1]),
             axes[2][None, None, :] - float(self.a[2])]
        u, w, n = [sum(float(r[i]) * p[i] for i in range(3)) for r in self.axes3]
        at = (u / self.length).clamp(0, 1) * 23
        i = at.long().clamp(0, 22)
        f = (at - i)[..., None]
        rows = t(np.concatenate([2 * self.table[:1] - self.table[1:2], self.table, 2 * self.table[-1:] - self.table[-2:-1]]))
        a, b, c, d = rows[i], rows[i + 1], rows[i + 2], rows[i + 3]
        smooth = b + 0.5 * f * (c - a + f * (2 * a - 5 * b + 4 * c - d + f * (3 * (b - c) + d - a)))
        aside, wide, deep, gate = (smooth[..., k] for k in range(4))
        w = w - aside

        def tube(wide, deep):
            r = (w * w + n * n).sqrt().clamp_min(1e-6)
            return r * (1 - 1 / ((w / wide.clamp_min(4e-4)) ** 2 + (n / deep.clamp_min(4e-4)) ** 2).sqrt().clamp_min(0.05))

        past = torch.maximum(-u, u - self.length)
        shell = torch.maximum(tube(wide, deep), past)
        hollow = tube(wide - self.thick, deep - self.thick)
        # The opening is cut off level, and its edge stays round.
        shell = -join(-shell, -(n - gate * deep), 0.003)
        return -join(-shell, hollow, 0.002)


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
