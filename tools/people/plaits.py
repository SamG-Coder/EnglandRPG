"""Long hair, parted in the middle and worn in two plaits.

Every hair grows from a root that the generator set. It lies over the skull on
the shortest way to the place behind the ear where its plait begins, over or
under its neighbours, and goes on into one of the three tresses. The plaits run
down beside the neck and rest on the breast, clear of smock and kirtle. All
lengths are millimetres on the Village axes, in the rest pose of the wearer.
"""

import numpy as np
from mesh import unit
from scipy.ndimage import gaussian_filter, gaussian_filter1d
from scipy.spatial import cKDTree

UP = np.array([0.0, 0.0, 1.0])
TRESSES = 3
WIDE = 9.0  # half the way of a tress from side to side
DEEP = 5.2
THICK = 8.2  # radius of one tress where the plait begins
TURN = 64.0  # length in which a tress comes back to its side
CLEAR = 21.0  # middle of a plait over the skin, with her clothes between
BARE = 12.0  # the same beside her neck
EAR = 0.35  # of what an ear stands off, her hair goes over so much
TUFT = 42.0  # loose hair below the band


def ease(x, a, b):
    t = np.clip((x - a) / (b - a), 0.0, 1.0)
    return t * t * (3 - 2 * t)


class Skull:
    """How far the head reaches in each direction from its middle."""

    ROWS, COLUMNS = 90, 120

    def __init__(self, skin, middle):
        self.middle = middle
        d = skin - middle
        r = np.linalg.norm(d, axis=1)
        row, column = self._cell(d / r[:, None])
        at = row.astype(int), column.astype(int) % self.COLUMNS
        far, low = np.zeros((self.ROWS + 1, self.COLUMNS)), np.full((self.ROWS + 1, self.COLUMNS), np.inf)
        np.maximum.at(far, at, r)
        np.minimum.at(low, at, r)
        known = far > 0
        far = np.where(known, np.minimum(low, 1e3) + EAR * (far - np.minimum(low, 1e3)), 0.0)
        wide = [gaussian_filter(k.astype(float), 1.6, mode=("nearest", "wrap")) for k in (far * known, known)]
        self.far = wide[0] / np.maximum(wide[1], 1e-6)

    def _cell(self, way):
        polar = np.arccos(np.clip(way[..., 2], -1, 1)) / np.pi * self.ROWS
        round_ = (np.arctan2(way[..., 1], way[..., 0]) / (2 * np.pi) % 1.0) * self.COLUMNS
        return polar, round_

    def reach(self, way):
        row, column = self._cell(way)
        i, j = np.minimum(row.astype(int), self.ROWS - 1), column.astype(int)
        u, v = row - i, column - j
        j, k = j % self.COLUMNS, (j + 1) % self.COLUMNS
        f = self.far
        return (f[i, j] * (1 - v) + f[i, k] * v) * (1 - u) + (f[i + 1, j] * (1 - v) + f[i + 1, k] * v) * u


def over(points, tree, skin, normals, clear):
    """Lift a line until it keeps its distance from the skin, and smooth it."""
    p = points.copy()
    for _ in range(60):
        away, k = tree.query(p, k=40)
        n = unit(normals[k].mean(1))
        height = ((p[:, None] - skin[k]) * n[:, None]).sum(2).min(1)
        p += n * np.clip(clear - height, 0.0, 6.0)[:, None]
        p[1:-1] = 0.25 * p[:-2] + 0.5 * p[1:-1] + 0.25 * p[2:]
    return p


def along(points, step):
    run = np.r_[0.0, np.cumsum(np.linalg.norm(np.diff(points, axis=0), axis=1))]
    s = np.arange(0.0, run[-1], step)
    return np.column_stack([np.interp(s, run, k) for k in points.T])


class Plait:
    """The middle line of one plait with its directions."""

    STEP = 2.0

    def __init__(self, line, out):
        self.line = along(line, self.STEP)
        self.way = unit(np.gradient(self.line, axis=0))
        out = np.column_stack([np.interp(np.linspace(0, 1, len(self.line)), np.linspace(0, 1, len(out)), k) for k in out.T])
        self.out = unit(out - (out * self.way).sum(1, keepdims=True) * self.way)
        self.side = np.cross(self.way, self.out)
        self.long = self.STEP * (len(self.line) - 1)

    def at(self, s, tress, spot):
        """Places at so many millimetres along, for hairs that lie at a spot
        in the round of their tress."""
        x = np.clip(s / self.STEP, 0, len(self.line) - 1.001)
        i = x.astype(int)
        f = (x - i)[..., None]
        p, out, side, way = (k[i] * (1 - f) + k[i + 1] * f for k in (self.line, self.out, self.side, self.way))
        p = p + way * np.maximum(s - self.long, 0.0)[..., None]
        phase = 2 * np.pi * (s / TURN + tress / TRESSES)
        band = self.long - TUFT
        size = 1.0 - 0.34 * s / self.long
        # Tight below the band, then loose.
        knot = np.exp(-(((s - band) / 7.0) ** 2))
        open_ = ease(s, band - 12.0, band)
        begin = ease(s, -6.0, 34.0)
        size = size * (1 - 0.42 * knot)
        # A tress swells where it lies on top and is drawn in below the others.
        size = size * (1 + 0.11 * np.sin(2 * phase) * (1 - open_) * begin)
        a = WIDE * size * np.sin(phase) * (1 - open_) * begin
        b = DEEP * size * np.sin(2 * phase) * (1 - open_) * begin
        r = THICK * size * (1 + 0.35 * open_ * (1 - knot)) * (1 + 0.2 * (1 - begin))
        flat = 1.0 - 0.08 * (1 - open_)
        return p + side * (a + r * spot[..., 0])[..., None] + out * (b + flat * r * spot[..., 1])[..., None]


def plait(side, start, skin, normals, tree, low):
    """Straight down behind the ear, then over the shoulder to the breast."""
    x, y, z = start
    guide = np.array(
        [
            (x, y, z),
            (x + 2, y, z - 34),
            (x + 7, y - 8, z - 62),
            (x + 14, y - 40, z - 92),
            (x + 18, y - 82, z - 134),
            (x + 19, y - 128, 0.5 * (z - 134 + low)),
            (x + 14, y - 135, low),
        ]
    ) * [side, 1, 1]
    line = along(guide, 5.0)
    bare = ease(line[:, 2], z - 95, z - 45)
    close = 3.5 * ease(line[:, 2], z - 30, z)
    line = over(line, tree, skin, normals, CLEAR + (BARE - CLEAR) * bare - close)
    n = unit(normals[tree.query(line, k=300)[1]].mean(1))
    for _ in range(12):
        n[1:-1] = 0.25 * n[:-2] + 0.5 * n[1:-1] + 0.25 * n[2:]
    return Plait(line, unit(n))


def disc(count, rng, rim=0.62):
    """Spots in a round tress, more of them near its surface."""
    a = rng.uniform(0, 2 * np.pi, count)
    r = np.sqrt(rng.uniform(0, 1, count))
    r = np.where(rng.random(count) < rim, 1.0 - 0.22 * rng.random(count) ** 1.5, r)
    return np.column_stack((r * np.cos(a), r * np.sin(a)))


def swirl(p, size, seed):
    """Smooth random ways, alike for hairs that lie together."""
    rng = np.random.default_rng(seed)
    k = rng.normal(size=(24, 3)) / size
    phase = rng.uniform(0, 2 * np.pi, (24, 3))
    w = rng.normal(size=(24, 3)) / np.sqrt(12.0)
    return np.stack([(np.sin(p @ k.T + phase[:, i]) * w[:, i]).sum(-1) for i in range(3)], -1)


def smoothed(p, rounds):
    p = p.copy()
    for _ in range(rounds):
        p[:, 1:-1] = 0.25 * p[:, :-2] + 0.5 * p[:, 1:-1] + 0.25 * p[:, 2:]
    return p


def hairline(roots, skin, brow, rng):
    """A few more roots before the first ones, so that the hair begins in a
    round line and thinly. A man's goes back at the temples."""
    x, y, z = np.abs(skin[:, 0]), skin[:, 1], skin[:, 2] - brow
    # Lowest over the temples, where his hair has gone back.
    low = 45.0 - 1.5 * np.exp(-np.square(x / 14.0)) - 27.0 * ease(x, 26.0, 62.0)
    there = (z > low) & (z < 72.0) & (x < 66.0) & (y < -48.0)
    p = skin[there]
    depth = z[there] - low[there]
    away = cKDTree(roots).query(p)[0]
    keep = (away > 0.7) & (rng.random(len(p)) < ease(depth, -1.0, 9.0) * 0.30 + 0.02)
    p, depth = p[keep], depth[keep]
    p = p[rng.permutation(len(p))]
    # No two of them closer than those behind.
    first = np.unique(np.round(p / 0.9), axis=0, return_index=True)[1]
    return p[first], 0.50 + 0.45 * ease(depth[first], 0.0, 9.0)


def wisps(roots, skull, brow, rng, count=70):
    """Short fine hairs at the temples that no plait has caught."""
    x, y, z = np.abs(roots[:, 0]), roots[:, 1], roots[:, 2] - brow
    first = np.flatnonzero((x > 46.0) & (y < -38.0) & (y > -80.0) & (z > 4.0) & (z < 52.0))
    own = roots[rng.choice(first, min(count, len(first)), replace=False)]
    n = len(own)
    long = rng.uniform(16.0, 62.0, n)
    u = np.linspace(0.0, 1.0, 9)
    way = np.stack((np.zeros(n), rng.uniform(0.15, 0.75, n), -np.ones(n)), 1)
    curl = rng.uniform(0.1, 0.9, n)[:, None] * long[:, None] / 60.0
    path = own[:, None] + way[:, None] * (long[:, None] * u)[..., None]
    path[..., 1] += 14.0 * np.sin(np.pi * curl * u) - 5.0 * u
    d = unit(path - skull.middle)
    far = skull.reach(d) + 0.4 + rng.uniform(0.8, 5.0, n)[:, None] * np.sin(0.5 * np.pi * u) ** 1.5
    p = skull.middle + d * far[..., None]
    p[:, 0] = own
    r = 0.030 * (1 - 0.6 * u**2) * np.ones((n, 1))
    return p, r, "scalp"


def grow(roots, skin, normals, colour, *, brow, count=30_000, seed=26, low=1150.0):
    """Hairs as a list of arrays: points, radius, colour and roughness."""
    rng = np.random.default_rng(seed)
    tree = cKDTree(skin)
    top = roots[:, 2].max()
    middle = np.array([0.0, 0.5 * (roots[:, 1].min() + roots[:, 1].max()), top - 88.0])
    head = skin[skin[:, 2] > top - 215.0]
    skull = Skull(head, middle)
    lobe = head[np.abs(head[:, 0]) > np.abs(head[:, 0]).max() - 14.0]
    ear = np.array([0.0, np.median(lobe[:, 1]), lobe[:, 2].min()])
    gather = np.array([58.0, ear[1] + 32.0, ear[2] - 2.0])

    # Sideburns belong to a man.
    keep = ~((roots[:, 1] < ear[1] - 6.0) & (roots[:, 2] < ear[2] + 52.0) & (np.abs(roots[:, 0]) > 45))
    roots = roots[keep]
    roots = roots[rng.permutation(len(roots))[:count]]
    more, thin = hairline(roots, skin, brow, rng)
    roots, fine = np.concatenate((roots, more)), np.r_[np.ones(len(roots)), thin]
    # The parting wanders by a millimetre or two.
    part = 1.4 * np.sin(roots[:, 1] / 17.0) + 0.8 * np.sin(roots[:, 1] / 6.1 + 1.0)
    hairs = []
    for side in (-1, 1):
        start = gather * [side, 1, 1]
        rope = plait(side, gather, skin, normals, tree, low)
        here = (np.sign(roots[:, 0] - part) == side) | (roots[:, 0] - part == 0)
        hairs.append(combed(roots[here], fine[here], start, rope, skull, skin, normals, tree, rng))
        hairs.append(wisps(roots[here], skull, brow, rng))
        hairs.append(tresses(rope, rng))
        hairs.append(band(rope))
    return [(p, r, tint(p, kind, colour, rng), 0.38) for p, r, kind in hairs]


def combed(roots, fine, start, rope, skull, skin, normals, tree, rng):
    n = len(roots)
    first = unit(roots - skull.middle)
    last = unit(start - skull.middle)[None]
    u = np.r_[0.0, 0.012, 0.03, 0.06, np.linspace(0.11, 1.0, 13)]
    steps = len(u)
    angle = np.arccos(np.clip((first * last).sum(1), -1, 1))[:, None]
    # It is combed to the back before it turns down, behind the brow.
    way = (np.sin((1 - u) * angle) / np.sin(angle))[..., None] * first[:, None]
    way += (np.sin(u * angle) / np.sin(angle))[..., None] * last[:, None]
    fore = ease(roots[:, 1], start[1] - 40.0, start[1] - 110.0)[:, None]
    back = np.sin(np.pi * u**0.8) * 0.16 * angle * fore
    way = unit(way + back[..., None] * np.array([0.0, 1.0, 0.25]))
    layer = 2.0 + 5.6 * rng.random(n) ** 1.3
    stray = rng.random(n) < 0.02
    layer += stray * rng.uniform(2.0, 9.0, n)
    lift = layer[:, None] * (0.45 * (1 - np.exp(-60.0 * u)) + 0.55 * (1 - np.exp(-6.0 * u)))
    bend = swirl(roots, 9.0, 7) * 2.2 + rng.normal(size=(n, 3)) * 0.7
    p = skull.middle + way * (skull.reach(way) + lift)[..., None]
    p[:, 0] = roots
    ripple = (np.sin(np.pi * u) * ease(u, 0.0, 0.2))[None, :, None]
    p += ripple * bend[:, None]
    p += (stray[:, None, None] * ripple) * rng.normal(size=(n, 1, 3)) * 3.0
    # Into the plait: each hair has its tress and its spot there.
    tress = rng.integers(0, TRESSES, n)
    spot = disc(n, rng)
    s = np.array([6.0, 14.0, 24.0, 36.0, 50.0])
    into = rope.at(np.broadcast_to(s, (n, len(s))), tress[:, None], np.broadcast_to(spot[:, None], (n, len(s), 2)))
    share = ease(u, 0.66, 1.0)[None, :, None]
    p += share * (into[:, :1] - p[:, -1:])
    p = np.concatenate((p, into[:, 1:]), axis=1)
    p = smoothed(p, 3)
    # Nothing goes into the skin.
    q = p[:, 1:].reshape(-1, 3)
    away, k = tree.query(q, k=6)
    normal = unit(normals[k].mean(1))
    height = ((q[:, None] - skin[k]) * normal[:, None]).sum(2).min(1)
    deep = away[:, 0] < 25.0
    least = np.minimum(0.6 + 0.8 * lift[:, 1:], 4.5)
    least = np.concatenate((least, np.full((n, p.shape[1] - steps), 0.7)), 1).ravel()
    rise = np.where(deep, np.maximum(least - height, 0.0), 0.0)
    p[:, 1:] += gaussian_filter1d((normal * rise[:, None]).reshape(n, -1, 3), 0.8, axis=1, mode="nearest")
    q = p[:, 1:].reshape(-1, 3)
    height = ((q[:, None] - skin[k]) * normal[:, None]).sum(2).min(1)
    q[deep] += normal[deep] * np.maximum(0.6 * least[deep] - height[deep], 0.0)[:, None]
    p[:, 1:] = q.reshape(n, -1, 3)
    r = (fine * rng.uniform(0.040, 0.056, n))[:, None] * np.ones(p.shape[1])
    r[:, 0] *= 0.8
    return p, r, "scalp"


def tresses(rope, rng, count=4300):
    """The hairs that show all the way down the plait."""
    tress = np.arange(count) % TRESSES
    spot = disc(count, rng, 0.8)
    s = np.arange(-4.0, rope.long, 5.2)
    # They end at different lengths in the tuft.
    end = rope.long - rng.uniform(0.0, 26.0, count)
    s = np.minimum(np.broadcast_to(s, (count, len(s))), end[:, None])
    loose = 0.05 * rng.normal(size=(count, 1, 2)) + 0.045 * np.sin(
        s[..., None] / rng.uniform(9, 26, (count, 1, 1)) + rng.uniform(0, 6.3, (count, 1, 2))
    )
    stray = (rng.random(count) < 0.035)[:, None, None] * rng.normal(size=(count, 1, 2)) * 0.55
    stray = stray * np.sin(s[..., None] / 37.0 + rng.uniform(0, 6.3, (count, 1, 1))) ** 2
    p = rope.at(s, tress[:, None], spot[:, None] + loose + stray)
    r = np.broadcast_to(rng.uniform(0.046, 0.062, count)[:, None], s.shape).copy()
    r *= 1 - 0.5 * ease(s, end[:, None] - 14.0, end[:, None])
    return p, r, "plait"


def band(rope):
    """A woollen thread wound round the end of the plait."""
    turns, each = 13, 14
    a = np.arange(turns * each + 1) / each * 2 * np.pi
    s = rope.long - TUFT - 4.5 + 9.0 * np.arange(len(a)) / len(a)
    p = rope.at(s, np.zeros(len(a)), np.zeros((len(a), 2)))
    x = np.clip(s / rope.STEP, 0, len(rope.line) - 1.001).astype(int)
    r = 6.1
    p = rope.line[x] + rope.way[x] * (s - x * rope.STEP)[:, None]
    p = p + r * (np.cos(a)[:, None] * rope.side[x] + 0.8 * np.sin(a)[:, None] * rope.out[x])
    return p[None], np.full((1, len(a)), 0.42), "wool"


def tint(p, kind, colour, rng):
    n, m = p.shape[:2]
    if kind == "wool":
        return np.broadcast_to(np.array([0.30, 0.045, 0.030]), p.shape)
    each = np.exp(rng.normal(0.0, 0.16, n))[:, None, None]
    warm = np.exp(rng.normal(0.0, 0.05, (n, 1, 3)))
    # Sun has bleached what is old.
    age = np.linspace(0.90, 1.0, m) if kind == "scalp" else np.linspace(1.0, 1.16, m)
    return np.clip(colour * each * warm * age[None, :, None], 0, 1)
