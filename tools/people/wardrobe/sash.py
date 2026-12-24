"""A linen band or a rope round the waist, tied in a knot with hanging ends.

The band is the girdle of a poor man, which the law of 1363 wanted to be of
linen, and it holds an apron. The rope is that of a grey friar. Either goes
round the gathered cloth like the leather girdle and has no buckle. The ends
hang on the skirt and move with that. Lengths are millimetres.
"""

import numpy as np
from exterior import village
from mesh import unit, write_item
from scipy.ndimage import gaussian_filter1d

from . import finish, girdle, shirt, textile
from . import wear as marks
from .cord import SIDES, line
from .fit import studio
from .panels import ramp, refine_grid
from .seams import running
from .weave import Weave

HEMP = np.array([0.400, 0.300, 0.170])
ROPE = 5.4  # radius
AT = 26.0  # the knot lies so far to his left
STEP = 60.0  # between two nodes of the skirt that carry the ends


def band(pattern, tint):
    """Folded linen. It lies less flat than leather."""
    piece = pattern.cloth[0]
    p = refine_grid(pattern.base[piece.nodes], girdle.DETAIL)
    n = finish.normal_at(p)
    chart = np.moveaxis(np.indices(p.shape[:2]), 0, -1) / girdle.DETAIL
    uv = refine_grid(piece.st, girdle.DETAIL)
    x, y = np.moveaxis(uv, -1, 0)
    fold = 0.9 * np.sin(0.55 * y + 1.5 * np.sin(0.021 * x)) + 0.5 * np.sin(0.9 * y + 0.035 * x)
    p = p + (0.6 * fold)[..., None] * n
    p[:, -1] = p[:, 0]
    n = finish.normal_at(p)
    grain = textile.grain(uv, 1.17)
    colour = np.broadcast_to(tint * (1.0 + 0.07 * fold)[..., None], p.shape)
    yield finish.surface(p, n, colour, False, grain), chart
    yield from finish.turn(p, n, chart, tint, False, 2.0, grain=grain)
    yield running(p[2], n[2], tint, 4.4, 0.3, 71, chart=chart[2])


def rope(pattern, tint):
    """Twice round the waist, one turn above the other."""
    grid = pattern.base[pattern.cloth[0].nodes]
    out = finish.normal_at(grid)
    for row in (2.2, 5.8):
        i = int(row)
        path = grid[i] + (row - i) * (grid[i + 1] - grid[i]) + (ROPE - 2.0) * out[i]
        draw = line(path, ROPE, tint, lay=0.62, deep=0.12)
        rings = len(draw[1]) // SIDES
        run = np.r_[0.0, np.cumsum(np.linalg.norm(np.diff(path, axis=0), axis=1))]
        col = np.interp(np.linspace(0.0, run[-1], rings), run, np.arange(len(run)))
        yield draw, np.repeat(np.column_stack((np.full(rings, row), col)), SIDES, 0)


class Hang:
    """The line on which an end falls from the knot over the skirt. Where the
    skirt goes back it hangs free."""

    def __init__(self, front, outside, motion, long):
        start, left = village(front.project(np.array([AT, AT + 4.0]), np.zeros(2), 0.0)[0])
        self.side = unit((left - start) * [1.0, 1.0, 0.0])
        self.out = np.cross(self.side, [0.0, 0.0, 1.0])
        self.start = start
        p = outside[0] - start
        x, off = p @ self.side, p @ self.out
        near = (np.abs(x) < 26.0) & (off > -60.0) & (off < 220.0)
        x, down, off = x[near], -p[near, 2], off[near]
        self.down = np.arange(0.0, long + 10.0, 10.0)
        far = np.array([off[np.abs(down - d) < 9.0].max(initial=-60.0) for d in self.down])
        far[0] = max(far[0], 3.0)
        self.off = gaussian_filter1d(np.maximum.accumulate(far), 2.0, mode="nearest")
        rows = np.arange(0.0, long + STEP, STEP)
        places = np.stack([self(np.full(len(rows), k), rows, 0.0) for k in (-28.0, 28.0)], 1)
        self.nodes = motion.nearest(places.reshape(-1, 3)).reshape(len(rows), 2)
        self.motion = motion

    def __call__(self, x, down, lift):
        off = np.interp(down, self.down, self.off) + lift
        x, down, off = np.broadcast_arrays(x, down, off)
        return self.start + x[..., None] * self.side - down[..., None] * [0.0, 0.0, 1.0] + off[..., None] * self.out

    def bind(self, draw):
        p = draw[1][:, :3].astype(float) * 1000.0 - self.start
        chart = np.column_stack((-p[:, 2] / STEP, (p @ self.side + 28.0) / 56.0))
        self.motion.lay(self.nodes, chart)
        return draw


def wound(hang, x, down, radius, tint, rounds=3, **how):
    """A knot, drawn as the turns of the cord round itself."""
    t = np.linspace(0.0, 1.0, 14 * rounds)
    a = 2 * np.pi * rounds * t
    far = 1.45 * radius
    path = hang(x + far * np.cos(a), down + 2.0 * radius * rounds * (t - 0.5) * 0.92, 1.35 * radius + far * np.sin(a))
    return line(studio(path), radius, tint, **how)


def strip(hang, x, long, wide, tint, seed):
    """One loose end of a band of linen, seen from both sides."""
    rng = np.random.default_rng(seed)
    d = np.linspace(4.0, long, 60)[:, None]
    u = np.linspace(-1.0, 1.0, 13)[None]
    turn = 0.5 * np.sin(0.02 * d + rng.uniform(0, 6)) + 0.25
    half = 0.5 * wide * (0.45 + 0.55 * ramp(d, 0.0, 60.0))
    across = x * (1.0 + 0.012 * d) + 4.0 * np.sin(0.018 * d + rng.uniform(0, 6)) + half * u * np.cos(turn)
    lift = 3.5 + np.abs(half * np.sin(turn)) + half * u * np.sin(turn) + 1.4 * np.cos(4.0 * u + 0.03 * d)
    p = studio(hang(across, np.broadcast_to(d, across.shape), lift))
    n = finish.normal_at(p, loop=False)
    if n[..., 2].mean() < 0.0:
        n = -n
    flip = np.dot(np.cross(p[5, 6] - p[5, 5], p[6, 5] - p[5, 5]), n[5, 5]) < 0.0
    grain = textile.grain(np.stack(np.broadcast_arrays(0.5 * wide * u, d), -1), 1.17)
    yield finish.surface(p, n, np.broadcast_to(tint, p.shape), flip, grain)
    yield finish.surface(p - 1.2 * n, -n, np.broadcast_to(0.8 * tint, p.shape), not flip, grain)


def ends(folder, kind, front, outside, motion, tint):
    """The knot and what hangs from it."""
    if kind == "rope":
        hang = Hang(front, outside, motion, 520.0)
        how = dict(lay=0.62, deep=0.12)

        def parts():
            yield wound(hang, 0.0, 0.0, ROPE, tint, **how)
            for x, long, knots in ((4.0, 500.0, (250.0, 355.0, 460.0)), (-9.0, 118.0, (96.0,))):
                d = np.linspace(4.0, long, 40)
                yield line(studio(hang(x + 3.0 * np.sin(0.011 * d), d, 1.2 * ROPE)), ROPE, tint, **how)
                for k in knots:
                    yield wound(hang, x + 3.0 * np.sin(0.011 * k), k, 0.92 * ROPE, 0.96 * tint, **how)

    else:
        hang = Hang(front, outside, motion, 240.0)

        def parts():
            yield wound(hang, 0.0, 0.0, 5.6, tint, 2, turns=False)
            yield from strip(hang, 5.0, 205.0, 21.0, tint, 5)
            yield from strip(hang, -7.0, 158.0, 21.0, 0.97 * tint, 6)

    def tied():
        for draw in parts():
            yield hang.bind(draw)

    name = f"{kind}-ends"
    item = write_item(folder, "ends", name, marks.marked(tied(), handled))
    motion.write(folder / (name + ".cloth"), item["vertices"], cloth=None, slit=0.0, rides=True)
    return item


def handled(v):
    """Hands tie it every morning."""
    p = v[:, :3].astype(float) * 1000.0
    patch = marks.field(p, 24.0, 51)
    v[:, 8:11] *= 1.0 + 0.05 * patch[:, None]
    marks._soil(v, 0.05 * (1.0 + 0.4 * patch), marks.CLOTH)


def make(folder, torso, h, outside, motion, kind="linen"):
    """The band or the rope as the girdle, and its ends as a second item. The
    `band` of an apron goes round twice and is tucked in, without ends."""
    pattern = girdle.cut(torso, h)
    front = girdle.Front(pattern)
    fixed = np.zeros(len(pattern.base))
    solver = Weave(pattern, pattern.base, fixed, fixed)
    tint = HEMP if kind == "rope" else 0.86 * shirt.DYE
    ring = rope(pattern, tint) if kind == "rope" else band(pattern, tint)
    name = "rope-girdle" if kind == "rope" else "linen-girdle"
    item = write_item(folder, "girdle", name, marks.marked(solver.panel(0, ring, 1), handled))
    solver.write(folder / (name + ".cloth"), item["vertices"])
    if not (folder / "short-linen.maps").exists():
        textile.linen(folder / "short-linen.maps")
    loose = () if kind == "band" else (ends(folder, kind, front, outside, motion, tint),)
    for one in (item, *loose):
        yield dict(one, fabric="linen", swatch="short-linen")
