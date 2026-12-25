"""What women wear on their heads: a kerchief, a veil and a wimple.

A kerchief is a square of linen folded over the hair and tied at the nape, for
work. A veil is a longer piece that is pinned at the crown and falls beside the
face to the shoulders. A wimple goes below the chin and covers throat and neck,
with its upper ends under the veil. The plaits are pinned up below all of them.

None of them is stiff: the upper part goes with the head and the lower with the
shoulders. Lengths are millimetres on the Village axes, heights are those of
the first resident and move with the stature. What is known about them stands
in docs/engineering/people/women.md.
"""

import numpy as np
from mesh import unit, write_item
from scipy.interpolate import PchipInterpolator
from scipy.ndimage import gaussian_filter, maximum_filter
from scipy.spatial import cKDTree

from . import finish, shirt, textile
from . import wear as marks
from .cord import line
from .coverage import strands
from .fit import studio
from .headwear import Shell, head, outward, soiled, way
from .panels import ramp
from .seams import running

ROWS, COLUMNS = 128, 384
SNUG = 3.6  # linen over the hair
THICK = 1.2
INTO = 0.16  # so far below its edge the linen lets hair be seen, as an angle
#: Turned from the middle of the brow round to the nape, and how far down from
#: the crown the edge of a kerchief lies there, in degrees.
TIED = (
    (0.0, 28.0, 48.0, 62.0, 74.0, 92.0, 125.0, 180.0),
    (57.0, 60.0, 70.0, 92.0, 122.0, 136.0, 139.0, 134.0),
)
#: The same for the part of a veil that crosses the brow. Beside the face it
#: falls from OPEN on.
PINNED = ((0.0, 30.0, 60.0, 180.0), (62.0, 65.0, 82.0, 90.0))
OPEN = (50.0, 64.0)
#: Where the hem of a veil lies if no shoulder is in its way.
FALL = ((0.0, 60.0, 90.0, 135.0, 180.0), (1486.0, 1480.0, 1462.0, 1416.0, 1392.0))
#: The upper edge of a wimple, from below the chin up to the temples and back.
CHIN = ((0.0, 18.0, 38.0, 54.0, 68.0, 80.0, 100.0, 180.0), (1500.0, 1503.0, 1519.0, 1546.0, 1584.0, 1618.0, 1640.0, 1590.0))
#: Its lower edge, on the breast and on the back.
BIB = ((0.0, 45.0, 90.0, 135.0, 180.0), (1384.0, 1400.0, 1436.0, 1420.0, 1408.0))
#: Bleached linen for those who can pay for it, and what most people have.
WHITE, PLAIN = 1.30, 1.02


def around(table, turn):
    """A table over the turn from the brow, alike on both sides."""
    return PchipInterpolator(*map(np.asarray, table))(np.abs(np.degrees(np.angle(np.exp(1j * np.asarray(turn))))))


class Round:
    """How far she reaches from an upright line, at each height and turn."""

    STEP, COLUMNS = 4.0, 180

    def __init__(self, points, middle, low, high):
        self.middle, self.low = middle, low
        d = points - middle
        own = (points[:, 2] > low) & (points[:, 2] < high)
        r, turn = np.hypot(d[own, 0], d[own, 1]), np.arctan2(d[own, 0], -d[own, 1])
        rows = int((high - low) / self.STEP) + 1
        at = np.rint((points[own, 2] - low) / self.STEP).astype(int).clip(0, rows - 1)
        column = np.rint(turn / (2 * np.pi) * self.COLUMNS).astype(int) % self.COLUMNS
        far = np.zeros((rows, self.COLUMNS))
        np.maximum.at(far, (at, column), r)
        for _ in range(20):
            far = np.where(far > 0, far, maximum_filter(far, 3, mode=("nearest", "wrap")))
        self.far = maximum_filter(far, 3, mode=("nearest", "wrap"))
        self.levels = low + self.STEP * np.arange(rows)

    def lines(self, turn):
        """The profile below each turn, from the lowest level upwards."""
        at = turn / (2 * np.pi) * self.COLUMNS % self.COLUMNS
        i, share = np.floor(at).astype(int), at % 1.0
        return self.far[:, i % self.COLUMNS] * (1 - share) + self.far[:, (i + 1) % self.COLUMNS] * share


class Head:
    """Her head with the hair combed flat and the plaits pinned up behind."""

    def __init__(self, folder, body, skin, h):
        self.folder, self.body, self.h = folder, body, h
        self.p, self.n, bare = head(skin, h)
        self.middle = bare.middle
        self.brow = 1604.0 + h
        self.tree = cKDTree(self.p)
        flat = []
        for _, _, _, points in strands(folder, body):
            some = np.asarray(points[:: 7], float)
            some = some[some[:, 2] > 1575.0 + h]
            away = self.tree.query(some, distance_upper_bound=9.0)[0]
            flat.append(some[np.isfinite(away)])
        own = self.p[self.p[:, 2] > 1532.0 + h]
        self.shell = Shell(np.concatenate([own, *flat]), self.middle)

    def reach(self, polar, turn):
        """The shell with the coil of her plaits at the back of the head."""
        back = np.degrees(np.abs(np.angle(np.exp(1j * np.asarray(turn)))))
        coil = np.exp(-(((180.0 - back) / 44.0) ** 2) - ((np.degrees(polar) - 104.0) / 25.0) ** 2)
        return self.shell.reach(polar, turn) + SNUG + 19.0 * coil

    def hide(self, name, edge):
        """List the hair that the linen covers. What grows before its edge at
        the brow can be seen until it goes below it, and nothing else."""
        spans = []
        for first, end, _, points in strands(self.folder, self.body):
            root = np.asarray(points[first - first[0]], float)
            polar, turn, _ = self.shell.see(root)
            before = (polar > edge(turn) - 0.02) & (np.abs(turn) < 1.25) & (root[:, 2] > self.brow)
            # Brows and lashes.
            before |= (np.abs(root[:, 2] - self.brow) < 32.0) & (root[:, 1] < -66.0) & (np.abs(root[:, 0]) < 62.0)
            seen = np.zeros(len(first), np.int64)
            for k in np.flatnonzero(before):
                q = np.asarray(points[first[k] - first[0] : end[k] - first[0] : 3], float)
                polar, turn, r = self.shell.see(q)
                deep = edge(turn) - polar
                stop = (deep > INTO) | (deep > 0.0) & (r > self.reach(polar, turn) - 0.4)
                stop |= q[:, 2] < self.brow - 40.0
                seen[k] = 3 * (np.argmax(stop) if stop.any() else len(q))
            seen[seen < 9] = 0
            hides = np.column_stack((first + seen, end))
            hides = hides[hides[:, 0] < hides[:, 1]]
            if len(hides):
                # Strands that follow each other become one stretch.
                new = np.r_[True, hides[1:, 0] != hides[:-1, 1]]
                last = np.r_[new[1:], True]
                spans.append(np.column_stack((hides[new, 0], hides[last, 1])))
        with (self.folder / (name + ".cover")).open("xb") as f:
            np.vstack(spans).astype("<u4").tofile(f)


def turns(dense, wide, much=2.4):
    """Columns all round, more of them where the edge runs steeply."""
    turn = np.linspace(-np.pi, np.pi, COLUMNS + 1)
    more = np.cumsum(1.0 + much * np.exp(-(((np.abs(np.degrees(turn)) - dense) / wide) ** 2)))
    return np.interp(np.linspace(more[0], more[-1], COLUMNS + 1), more, turn)


def laid(p, tint, seams=True, rows=None):
    """Both sides of a piece of linen with its hem. Row 0 is the crown or the
    upper edge and `rows` says which rows have a hem."""
    n = outward(p) if rows is None else sided(p)
    down = np.cumsum(np.r_[np.zeros((1, p.shape[1])), np.linalg.norm(np.diff(p, axis=0), axis=-1)], axis=0)
    lift = 0.7 * ramp(down[-1] - down, 10.5, 8.5)
    if rows is not None:
        lift = lift + 0.7 * ramp(down, 10.5, 8.5)
    p = p + lift[..., None] * n
    p[:, -1] = p[:, 0]
    n = outward(p) if rows is None else sided(p)
    turn = np.linspace(-np.pi, np.pi, p.shape[1])
    grain = textile.grain(np.stack((np.broadcast_to(95.0 * turn, down.shape), down), -1), 1.17)
    cloud = marks.field(p.reshape(-1, 3), 26.0, 47).reshape(down.shape)
    colour = tint * shirt.DYE * (1.0 + 0.04 * cloud)[..., None]
    q, m = studio(p), studio(n)
    i, j = len(p) // 2, p.shape[1] // 3
    flip = np.dot(np.cross(q[i, j + 1] - q[i, j], q[i + 1, j] - q[i, j]), m[i, j]) < 0.0
    yield finish.surface(q, m, colour, flip, grain)
    yield finish.surface(q - THICK * m, -m, 0.8 * colour, not flip, grain)
    ends = (-1,) if rows is None else (0, -1)
    chart = np.zeros((*p.shape[:2], 2))
    for draw, _ in finish.turn(q, m, chart, tint * shirt.DYE, flip, THICK, ends, grain=grain):
        yield draw
    if seams:
        index = np.arange(len(p))
        for end in ends:
            edge = down[-1] - 9.0 if end else down[0] + 9.0
            row = [np.interp(k, run, index) for k, run in zip(edge, down.T, strict=True)]
            a, b = (np.stack([[np.interp(k, index, c) for k, c in zip(row, g.T, strict=True)] for g in np.moveaxis(f, -1, 0)], -1) for f in (q, m))
            yield running(a, unit(b), tint * shirt.DYE, 4.0, 0.3, 61)


def sided(p):
    """Directions of a tube round the neck, away from it."""
    n = finish.normal_at(p)
    out = p - p.mean(1, keepdims=True)
    return n if (n * out)[..., :2].sum() > 0 else -n


def written(folder, slot, name, parts):
    item = write_item(folder, slot, name, marks.marked(parts, soiled(0.02)))
    if not (folder / "short-linen.maps").exists():
        textile.linen(folder / "short-linen.maps")
    return dict(item, fabric="linen", swatch="short-linen")


def tied(own, outside, tint=PLAIN):
    """The kerchief with its knot at the nape and the corner that hangs there."""
    h, middle = own.h, own.middle
    turn = turns(62.0, 15.0)
    edge = lambda a: np.radians(around(TIED, a))
    share = np.linspace(0.0, 1.0, ROWS + 1)[:, None]
    polar = share * edge(turn)
    r = own.reach(polar, turn)
    p = middle + r[..., None] * way(polar, turn)
    at = np.radians([130.0]), np.array([np.pi])
    knot = (middle + (own.reach(*at) + 3.0)[:, None] * way(*at))[0]
    # Folds run from the temples together at the knot.
    off = p - knot
    far = np.linalg.norm(off, axis=-1)
    about = np.arctan2(off[..., 2], np.abs(off[..., 0]) + 1.0)
    side = np.sign(np.sin(turn))
    pull = ramp(far, 150.0, 25.0) * ramp(far, 4.0, 16.0)
    r = r + 3.0 * pull * (0.6 + np.cos(13.0 * about + 0.9 * side + 0.012 * far))
    flat = p.reshape(-1, 3)
    slack = (marks.field(flat, 30.0, 44) + 0.5 * marks.field(flat, 13.0, 45)).reshape(r.shape)
    r = r + 1.1 * slack * ramp(share, 0.05, 0.3)
    # Two flat pleats where the square was folded over at the temples.
    pleat = np.abs(np.degrees(turn)) - 40.0 - 26.0 * share
    r = r + 1.6 * ramp(pleat, -3.0, 0.0) * ramp(pleat, 16.0, 2.0) * ramp(share, 0.35, 0.8)
    p = middle + r[..., None] * way(polar, turn)

    def parts():
        yield from (("cloth", *it[1:]) for it in laid(p, tint))
        yield from corner(own, outside, knot, tint)
        yield from bow(knot, tint)

    name = "linen-kerchief"
    item = written(own.folder, "veil", name, parts())
    own.hide(name, edge)
    return dict(item, covers=own.body["asset"])


def corner(own, outside, knot, tint):
    """The corner of the square below the knot, on the nape and the collar."""
    cloud = np.concatenate((own.p, outside))
    cloud = cloud[(cloud[:, 1] > 0.0) & (np.abs(cloud[:, 0]) < 90.0)]
    down = np.linspace(0.0, 1.0, 40)[:, None]
    u = np.linspace(-1.0, 1.0, 41)[None]
    long = 128.0
    half = 58.0 * (1.0 - down) ** 0.85 + 3.0
    x = half * u + 4.0 * np.sin(2.6 * down)
    z = np.broadcast_to(knot[2] + 6.0 - long * down, x.shape) - 10.0 * u * u * (1 - down)
    tree = cKDTree(cloud[:, (0, 2)])
    near = tree.query(np.stack((x, z), -1).reshape(-1, 2), k=24)[1]
    back = cloud[near, 1].max(1).reshape(x.shape)
    back = np.maximum(gaussian_filter(np.maximum(back, knot[1] - 9.0 - 30.0 * down), 1.5), back)
    fold = 3.2 * np.cos(9.0 * u + 1.2 * np.sin(3.0 * down)) * ramp(down, 1.0, 0.1)
    y = back + 7.0 + fold + 4.0 * np.sin(np.pi * down)
    p = np.stack((x, y, z), -1)
    n = finish.normal_at(p, loop=False)
    n = n if n[..., 1].mean() > 0 else -n
    yield from patch(p, n, tint)


def patch(p, n, tint):
    """A loose piece seen from both sides."""
    q, m = studio(p), studio(n)
    i, j = p.shape[0] // 3, p.shape[1] // 2
    flip = np.dot(np.cross(q[i, j + 1] - q[i, j], q[i + 1, j] - q[i, j]), m[i, j]) < 0.0
    across = np.cumsum(np.r_[0.0, np.linalg.norm(np.diff(p[0], axis=0), axis=-1)])
    down = np.cumsum(np.r_[0.0, np.linalg.norm(np.diff(p[:, j], axis=0), axis=-1)])
    grain = textile.grain(np.stack(np.broadcast_arrays(across[None], down[:, None]), -1), 1.17)
    colour = np.broadcast_to(tint * shirt.DYE, p.shape)
    yield finish.surface(q, m, colour, flip, grain)
    yield finish.surface(q - THICK * m, -m, 0.8 * colour, not flip, grain)


def bow(knot, tint):
    """Two ends tied once over each other."""
    dye = tint * shirt.DYE
    t = np.linspace(0.0, 2.0 * np.pi, 21)
    for tilt, wide in ((0.35, 15.0), (-0.45, 13.0)):
        ring = np.stack((wide * np.cos(t), 5.0 + 6.5 * np.sin(t), 7.0 * np.sin(t + tilt)), -1)
        yield line(studio(knot + ring), 5.6, dye, False)
    for side, long in ((-1.0, 62.0), (1.0, 74.0)):
        d = np.linspace(0.0, 1.0, 22)[:, None]
        u = np.linspace(-1.0, 1.0, 11)[None]
        half = 5.0 + 11.0 * ramp(d, 0.0, 0.7)
        x = side * (10.0 + 0.62 * long * np.sin(1.25 * d)) + side * 0.3 * half * u
        z = 2.0 - long * d**1.4 + half * u * (0.85 - 0.4 * d)
        y = 11.0 + 7.0 * np.sin(np.pi * d) + 2.6 * np.cos(4.2 * u + side) + 0.0 * x
        p = knot + np.stack(np.broadcast_arrays(x, y, z), -1)
        n = finish.normal_at(p, loop=False)
        n = n if n[..., 1].mean() > 0 else -n
        yield from patch(p, n, tint)


def even(far, high, broad):
    """Not nearer than any of these places, and without their steps. On a
    shoulder a small step down is a long way out."""
    top = maximum_filter(far, (2 * high + 1, 2 * broad + 1), mode=("nearest", "wrap"))
    return gaussian_filter(top, (0.5 * high, 0.5 * broad), mode=("nearest", "wrap"))


def under(cloud, middle, turn, table, limit, h):
    """How far down a piece can hang at each turn before it meets a shoulder."""
    want = around(table, turn) + h
    far = cloud.lines(turn)
    out = far > np.broadcast_to(limit, turn.shape)
    out &= cloud.levels[:, None] < middle[2] - 60.0
    meets = np.where(out.any(0), cloud.levels[len(out) - 1 - np.argmax(out[::-1], axis=0)], -np.inf)
    low = np.maximum(want, meets + 9.0)
    return even(low[None], 0, 10)[0]


def fallen(own, outside, tint=WHITE):
    """The veil, pinned at the crown."""
    h, middle = own.h, own.middle
    turn = turns(0.5 * sum(OPEN), 9.0, 5.0)
    away = np.abs(np.degrees(turn))
    cloud = Round(np.concatenate((own.p, outside)), middle, 1360.0 + h, middle[2] + 20.0)
    polar = np.linspace(0.0, 0.5 * np.pi, 80)[:, None]
    r = own.reach(polar, turn)
    top = middle + r[..., None] * way(polar, turn)
    ring = r[-1]
    bottom = under(cloud, middle, turn, FALL, ring + np.interp(away, (90.0, 150.0), (8.0, 60.0)), h)
    levels = np.linspace(0.0, 1.0, 121)[1:, None]
    z = middle[2] + levels * (bottom - middle[2])
    deep = middle[2] - z
    body = np.stack([np.interp(k, cloud.levels, c) for k, c in zip(z.T, cloud.lines(turn).T, strict=True)], -1)
    wide = ring * (1.0 - 0.07 * ramp(deep, 0.0, 130.0))
    # It hangs free in soft folds that open towards the hem.
    wave = np.cos(9.0 * turn + 1.4 * np.sin(3.0 * turn + 0.4)) + 0.5 * np.cos(17.0 * turn + 2.0 * np.sin(2.0 * turn + 1.3))
    free = ramp(deep, 0.0, 150.0) * ramp(away, 58.0, 84.0)
    wide = wide + 10.0 * free * wave
    # The front edge turns a little outwards.
    wide = wide + 5.0 * ramp(deep, 10.0, 120.0) * ramp(away, 78.0, 60.0)
    wide = np.maximum(gaussian_filter(np.maximum(wide, body + 7.0), (3.0, 2.0), mode=("nearest", "wrap")), even(body, 2, 5) + 6.0)
    lower = middle + np.stack((wide * np.sin(turn), -wide * np.cos(turn), z - middle[2]), -1)
    path = np.concatenate((top, lower))
    run = np.cumsum(np.r_[np.zeros((1, len(turn))), np.linalg.norm(np.diff(path, axis=0), axis=-1)], axis=0)
    brow = np.radians(around(PINNED, turn))
    short = np.array([np.interp(b, polar[:, 0], c) for b, c in zip(brow, run[: len(polar)].T, strict=True)])
    long = short + (run[-1] - short) * ramp(away, *OPEN)
    s = np.linspace(0.0, 1.0, ROWS + 1)[:, None] * long
    p = np.stack([[np.interp(k, b, c) for k, b, c in zip(s.T, run.T, g.T, strict=True)] for g in np.moveaxis(path, -1, 0)], -1)
    p = np.swapaxes(p, 0, 1)
    flat = p.reshape(-1, 3)
    slack = (marks.field(flat, 34.0, 48) + 0.4 * marks.field(flat, 14.0, 49)).reshape(s.shape)
    p = p + (1.1 * slack * ramp(s, 10.0, 60.0))[..., None] * outward(p)
    p[:, -1] = p[:, 0]
    name = "linen-veil"
    item = written(own.folder, "veil", name, laid(p, tint))
    own.hide(name, lambda a: np.where(np.abs(np.degrees(a)) < 0.5 * sum(OPEN), np.radians(around(PINNED, a)), np.pi))
    return dict(item, covers=own.body["asset"])


def taut(near, sag):
    """The linen spans what lies hollow between chin and breast."""
    k = np.arange(len(near))
    hull = [0]
    for i in k[1:]:
        while len(hull) > 1:
            a, b = hull[-2:]
            if (near[b] - near[a]) * (i - a) > (near[i] - near[a]) * (b - a):
                break
            hull.pop()
        hull.append(i)
    over = np.interp(k, hull, near[hull])
    return near + (over - near) * (1.0 - sag)


def bound(own, outside, tint=WHITE):
    """The wimple over throat and neck."""
    h, middle = own.h, own.middle
    turn = turns(60.0, 20.0, 1.2)
    cloud = Round(np.concatenate((own.p, outside)), middle, 1360.0 + h, middle[2] + 40.0)
    top = around(CHIN, turn) + h
    low = under(cloud, middle, turn, BIB, np.interp(np.abs(np.degrees(turn)), (0.0, 50.0, 90.0), (140.0, 130.0, 118.0)), h)
    share = np.linspace(0.0, 1.0, ROWS + 1)[:, None]
    z = top + share * (low - top)
    body = np.stack([np.interp(k, cloud.levels, c) for k, c in zip(z.T, cloud.lines(turn).T, strict=True)], -1)
    wide = np.stack([taut(c, 0.18) for c in body.T], -1)
    wide = np.maximum(gaussian_filter(wide, (2.0, 3.0), mode=("nearest", "wrap")), even(body, 2, 5))
    away = np.degrees(np.abs(turn))
    # It hangs in shallow bows from one side of the face to the other.
    bow_ = z - h - 24.0 * (away / 60.0) ** 2 + 5.0 * marks.field(np.stack((60.0 * turn + 0.0 * z, 0.4 * z, 0.0 * z), -1).reshape(-1, 3), 24.0, 50).reshape(z.shape)
    fold = np.cos(bow_ / 4.4 + 1.1 * np.sin(2.0 * turn)) + 0.7 * np.cos(bow_ / 7.3 + 1.7)
    wide = wide + 3.4 + 1.7 * (1.2 + fold) * ramp(share, 0.04, 0.25) * ramp(share, 1.0, 0.8)
    p = middle + np.stack((wide * np.sin(turn), -wide * np.cos(turn), z - middle[2]), -1)
    p[:, -1] = p[:, 0]
    return written(own.folder, "wimple", "linen-wimple", laid(p, tint, rows=(0, -1)))


def make(folder, body, skin, outside, h, wear):
    """All that she wears on her head, over the outside of her kirtle."""
    own = Head(folder, body, skin, h)
    collar = outside[outside[:, 2] > 1340.0 + h]
    if "wimple" in wear:
        item = bound(own, collar)
        yield item
        v = np.fromfile(folder / (item["asset"] + ".bin"), "<f4", 16 * item["vertices"]).reshape(-1, 16)
        # The veil goes over it.
        collar = np.concatenate((collar, v[:, :3].astype(float) * 1000.0))
    if "kerchief" in wear:
        yield tied(own, collar)
    if "veil" in wear:
        yield fallen(own, collar)
