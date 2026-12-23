"""One of the two bellows of an open forge, in ten parts that the program moves.

    blender.exe tools/blender/bellows.py fixtures/life/bellows.bin

The origin lies on the ground below the hinge and +X points from the fire to
the handle. Part 0 is the trestle with the lower board and its iron, part 1
the upper board with its handle, and parts 2 to 9 are the folds of the leather
from the lower to the upper one. Everything is made as it lies when the upper
board is flat. For an angle A between 4 and 24 degrees the program turns part
1 by A about the Y axis through the hinge, and fold k by A * (k + 0.5) / 8.

All folds are the same strip, bent outwards in the middle, so that they slide
into each other when the bellows close. Where two of them meet they are as far
apart as an eighth of the largest angle.

R: the Saxon smithy at Wharram is thought to have had bellows worked by hand or
foot (S. Wrathmell, A History of Wharram Percy, 2012, p. 158, G. McDonnell, E.
Blakelock and S. Rubinson), and none have been found. Two of them for one
hearth, so that one blows while the other fills. C: the shape of the boards,
all measures and the trestle. The size follows from what one arm can lift.
"""
from pathlib import Path
import sys

import numpy as np

import hewn
import objects
import smithy
from hewn import TAU, ease, lines, mix
from smithy import rough_lumps, unit

HINGE = 0.650  # its height. The Y axis through it is what everything turns about
LOWER, UPPER = (0.594, 0.620), (0.658, 0.682)  # from the under to the upper side of the boards
LONG, WIDE = 0.86, 0.40  # the leather, from the hinge to its end, and across
HANDLE, CROSS, STICK = (1.12, 0.0, 0.67), 0.16, 0.028  # the middle of the cross piece, its length and thickness
FOLDS, LARGEST = 8, 24.0  # and the largest angle in degrees
PIPE = (0.0170, 0.624, -0.30)  # the radius of the iron, its height and how far it goes into the hearth
DEEP = 0.06  # of the legs below the ground
FIRST = 300  # which wood of its tile the chart gets
HIDE, HIDE_PITCH = (540, 800), (0.0011, 0.00045)  # rows of the chart with leather, and metres of a texel there
MIDDLE = 262  # the row in the middle of the wood that is left above it
TAIL = 0.026  # half the breadth of the plank in the middle, which goes on as the handle
HOLE = (0.405, 0.478, 0.016, 0.092)  # the valve, along X and Y


def half(x):
    """Half the breadth of the boards at each place along them."""
    x = np.asarray(x, dtype=float)
    t = np.clip(x / LONG, 0, 1)
    body = 0.062 + (0.5 * WIDE - 0.062) * np.sin(0.5 * np.pi * np.clip(t / 0.70, 0, 1)) ** 1.25
    end = np.sqrt(np.clip(1 - np.clip((t - 0.70) / 0.30, 0, 1) ** 2.3, 0, 1))
    return body * end


def outline(many=170):
    """The edge of the leather, once round from the hinge: points in the plane,
    the way out, and how far along each one lies."""
    x = LONG * (1 - np.cos(np.linspace(0, np.pi, 6001))) / 2
    x = np.concatenate([x, x[-2::-1]])
    y = half(x) * np.concatenate([np.ones(6001), -np.ones(6000)])
    run = np.append(0, np.cumsum(np.hypot(np.diff(x), np.diff(y))))
    at = np.linspace(0, run[-1], many)
    p = np.column_stack([np.interp(at, run, x), np.interp(at, run, y)])
    step = np.gradient(p, axis=0)
    # From the hinge along +Y to the end and back along -Y, the way out is left of it.
    out = unit(np.column_stack([-step[:, 1], step[:, 0]]))
    return p, out, at


def on_hide(u, v):
    """The chart for leather: along the edge of a board, and up to 0.11 m across."""
    return np.stack([u / (1024 * HIDE_PITCH[0]), (HIDE[0] + 4 + v / HIDE_PITCH[1]) / 1024], axis=-1)


def on_wood(u, v):
    """The chart for wood: along its grain, and up to 0.064 m to each side."""
    return np.stack([u / hewn.GRAIN, (MIDDLE + v / hewn.ROW) / 1024], axis=-1)


def chart():
    """Wood and iron as for the gates of the yard, with leather in place of a
    third of the wood. One part of the model has one chart."""
    planes = hewn.atlas(FIRST)
    hide = smithy.plainer(smithy.leather(HIDE[1] - HIDE[0], 1024, HIDE_PITCH), (8, 12, 24), 28)
    return smithy.merged(1024, 1024, (0, 0, planes), (HIDE[0], 0, hide))


def strip(p, out, at, profile, seed, shift, pucker, tint=1.0):
    """Leather along the edge. The profile holds, for every point of the edge,
    how far out and how high each row lies."""
    far, high = profile
    rows = far.shape[0]
    p3 = np.stack([p[:, 0] + far * out[:, 0], p[:, 1] + far * out[:, 1], high], axis=-1)
    q = p3 * [1, 1, 2.0] + [0, 0, 3.0 * seed]
    # It gathers in small pleats where the edge is round.
    turn = np.abs(np.gradient(np.unwrap(np.arctan2(out[:, 1], out[:, 0])), at))
    turn = np.convolve(np.pad(turn, 6, mode="edge"), np.ones(13) / 13, mode="valid")
    pleat = np.sin(at * TAU / 0.031 + 2.2 * np.sin(at * 9 + seed)) * np.clip(turn / 9, 0.12, 1)
    bump = pucker * (0.0022 * pleat + 0.0016 * rough_lumps(q, 0.045, seed))
    fade = np.sin(np.linspace(0, np.pi, rows))[:, None]
    p3[..., :2] += (bump * fade)[..., None] * out
    along = np.linalg.norm(np.diff(p3, axis=0), axis=2).max(axis=1)
    v = np.append(0, np.cumsum(along))[:, None] + shift
    uv = on_hide(np.broadcast_to(at, far.shape) + 0.07 * seed, np.broadcast_to(v, far.shape))
    # Rows run up and columns against the clock seen from above, which looks inwards.
    return smithy.sheet(p3[::-1], uv[::-1], 1.0, tint if np.ndim(tint) < 2 else tint[::-1])


def reach(x):
    """Half the height of a fold, so that two of them just meet when open."""
    return np.maximum(x, 0) * np.tan(np.radians(0.5 * LARGEST / FOLDS)) * 1.02 + 0.0030


def fold(k):
    p, out, at = outline()
    high = reach(p[:, 0])
    s = np.array([-1.0, -0.72, -0.42, -0.18, 0.0, 0.18, 0.42, 0.72, 1.0])[:, None]
    # A rounded ridge outwards. The back of the fold lies between the boards.
    far = 0.003 - 0.92 * high * (np.sqrt(s * s + 0.035) - np.sqrt(0.035)) - 0.002
    q = np.stack(np.broadcast_arrays(p[:, 0], p[:, 1], s * 0.01 + k), axis=-1)
    tone = 1 + 0.14 * rough_lumps(q, 0.09, k)
    tone = tone * (0.62 + 0.38 * ease(0.95, 0.15, np.abs(s)))
    # The ridges are worn lighter.
    tone = tone[..., None] * mix(np.ones(3), [1.35, 1.28, 1.18], 0.8 * ease(0.40, 0.0, np.abs(s)) * np.ones_like(tone))
    return smithy.thrifty(*strip(p, out, at, (far, HINGE + s * high), k + 1, 0.0045 * k, 1.0, tone))


def skirt(low):
    """The leather that is nailed round the edge of a board."""
    p, out, at = outline()
    high = reach(p[:, 0])
    if low:
        rows = [(0.0020, LOWER[0] + 0.0030), (0.0034, LOWER[0] + 0.006), (0.0036, 0.5 * sum(LOWER)),
                (0.0036, LOWER[1] - 0.004), (0.0016, LOWER[1] + 0.002), (-0.0060, LOWER[1] + 0.012),
                (-0.0165, LOWER[1] + 0.024), (-0.9, HINGE + 0.006)]  # fmt: skip
    else:
        rows = [(-0.9, HINGE - 0.005), (-0.012, HINGE + 0.001), (0.0010, UPPER[0] - 0.0015),
                (0.0036, UPPER[0] + 0.003), (0.0036, 0.5 * sum(UPPER)), (0.0034, UPPER[1] - 0.005),
                (0.0020, UPPER[1] - 0.0025)]  # fmt: skip
    far = np.array([np.full(len(p), a) if a > -0.5 else -0.86 * high - 0.004 for a, _ in rows])
    z = np.array([np.full(len(p), b) for _, b in rows])
    q = np.stack(np.broadcast_arrays(p[:, 0], p[:, 1], z), axis=-1)
    tone = np.array([1.05, 1.0, 0.95]) * (0.92 + 0.14 * rough_lumps(q, 0.08, 20 + low))[..., None]
    return strip(p, out, at, (far, z), 11 + low, 0.004, 0.35, tone)


def plank(name, x, low, high, side, seed, tone, start, gone=(), y=None, grip=False):
    """A piece of a board. low and high give y of its two edges along X, and
    side holds z of its two faces. The end of a handle is worn round."""
    y = np.concatenate([[0, 0.03], np.linspace(0.12, 0.88, 6), [0.97, 1]]) if y is None else y
    z = np.array([side[0], side[0] + 0.0025, 0.5 * sum(side), side[1] - 0.0025, side[1]])
    stock = hewn.Stock(np.unique(np.round(x, 6)), y, z, gone)
    p, first = stock.points, stock.lattice.copy()
    a, b = low(first[:, 0]), high(first[:, 0])
    p[:, 1] = a + (b - a) * first[:, 1]
    middle, across = 0.5 * sum(side), 2 * first[:, 1] - 1
    if grip:
        round_ = ease(0.89, 0.97, first[:, 0])
        up = (p[:, 2] - middle) * (1 + 0.20 * round_) * (1 - 0.42 * round_ * np.abs(across) ** 3)
        p[:, 1] *= 1 - 0.30 * round_ * (np.abs(p[:, 2] - middle) / (0.5 * (side[1] - side[0]))) ** 3
        p[:, 2] = middle + up
    stock.grown = np.column_stack([p[:, 0], p[:, 1] - 0.5 * (a.min() + b.max()), p[:, 2] - middle])
    stock.wear(3, 0.8)
    p[:, 2] += 0.0011 * rough_lumps(p * [0.25, 1, 0], 0.05, seed)
    n, m = rough_lumps(p * [0.4, 1, 1], 0.10, seed + 1), rough_lumps(p * [0.3, 1, 1], 0.035, seed + 2)
    shade = np.array(tone) * (0.80 + 0.10 * n + 0.06 * m)[:, None]
    # Soot on the side of the fire, grease where the hand goes.
    shade = mix(shade, np.array([0.40, 0.34, 0.28]), 0.70 * ease(0.40, 0.02, p[:, 0] + 0.10 * n))
    if grip:
        shade = mix(shade, np.array([0.80, 0.56, 0.36]), 0.75 * ease(0.88, 1.0, p[:, 0] + 0.03 * n))
    broad = float(b.max() - a.min())
    squeeze = min(1.0, 0.124 / broad)

    def place(q, way):
        if way[1] == "x":
            return hewn.across(0.4 * q[:, 1], q[:, 2])
        return on_wood(q[:, 0] + start, squeeze * q[:, 1] if way[1] == "z" else q[:, 2] + 0.03)

    return stock.shell(name, place, 0.92, np.clip(shade, 0.03, 1.95))


def boards(upper):
    """Three planks for the upper board, whose middle one is the handle, and
    two for the lower one, with the hole of the valve in one of them."""
    fine = ((0.60, 0.80, 0.018), (0.80, 0.845, 0.0075), (0.845, 0.8555, 0.0030))
    side = UPPER if upper else LOWER
    inner = TAIL + 0.0006 if upper else 0.0006
    brown = (1.18, 0.96, 0.70)
    x = lines((0.004, 0.08, 0.019), (0.08, 0.60, 0.028), *fine)

    def edge(t):
        return np.maximum(half(t), inner + 0.002) + 0.0012 * np.sin(23 * t)

    if not upper:
        x = lines((0.004, HOLE[0], 0.0267), (*HOLE[:2], 0.018), (HOLE[1], 0.60, 0.0244), *fine)
        at = 0.5 * (HOLE[0] + HOLE[1])
        a, b = (float((y - inner) / (edge(np.array(at)) - inner)) for y in HOLE[2:])
        y = np.concatenate([[0, a], np.linspace(a, b, 5)[1:-1], [b], np.linspace(b, 1, 5)[1:-1], [0.985, 1]])
        gone = [((HOLE[0], a, -9), (HOLE[1], b, 9))]
        return [plank("Lower", x, lambda t: 0 * t + inner, edge, side, 3, brown, 0.52, gone, y),
                plank("Lower", x, lambda t: -edge(t), lambda t: 0 * t - inner, side, 6, brown, 0.95)]  # fmt: skip

    def tail(t):
        return TAIL - 0.0085 * ease(0.90, 1.06, t)

    end = HANDLE[0] + 0.020
    long = lines((0.004, 0.08, 0.019), (0.08, 0.86, 0.030), (0.86, end - 0.006, 0.016), (end - 0.006, end, 0.003))
    across = np.concatenate([[0, 0.06], np.linspace(0.2, 0.8, 5), [0.94, 1]])
    pale = (1.25, 1.00, 0.72)
    return [plank("Upper", x, lambda t: 0 * t + inner, edge, side, 3, brown, 0.0),
            plank("Upper", x, lambda t: -edge(t), lambda t: 0 * t - inner, side, 6, brown, 0.71),
            plank("Handle", long, lambda t: -tail(t), tail, side, 9, pale, 0.31, (), across, True)]  # fmt: skip


def timber(name, a, b, wide, thick, start, up=(0, 0, 1.0), taper=1.0, tone=(1.02, 0.88, 0.68), wet=False):
    """A squared piece of wood from a to b."""
    a, b = np.asarray(a, dtype=float), np.asarray(b, dtype=float)
    long = np.linalg.norm(b - a)
    way = (b - a) / long
    side = unit(np.cross(up, way))
    top = np.cross(way, side)
    stock = hewn.Stock(lines((0, 0.004, 0.004), (0.004, long - 0.004, 0.035), (long - 0.004, long, 0.004)),
                       np.linspace(-0.5, 0.5, 5) * wide, np.linspace(-0.5, 0.5, 5) * thick)  # fmt: skip
    p, first = stock.points, stock.lattice.copy()
    p[:, 1:] *= (1 + (taper - 1) * first[:, 0] / long)[:, None]
    p += 0.0022 * rough_lumps(p * [0.35, 1, 1] + 7 * start, 0.045, 8)[:, None] * stock.normals()
    stock.grown = p.copy()
    stock.wear(4, 0.9)
    q = a + p[:, :1] * way + p[:, 1:2] * side + p[:, 2:] * top
    n = rough_lumps(q, 0.08, 9)
    shade = np.array(tone) * (0.80 + 0.14 * n)[:, None]
    if wet:
        shade = mix(shade, np.array([0.50, 0.38, 0.26]), 0.8 * ease(0.13, 0.02, q[:, 2] + 0.03 * n))
    stock.points = q

    def place(g, face):
        if face[1] == "x":
            return hewn.across(g[:, 1], g[:, 2])
        v = g[:, 1] if face[1] == "z" else g[:, 2]
        return on_wood(g[:, 0] + start, np.clip(0.8 * v + 0.012 * hewn.WAYS.index(face) - 0.03, -0.064, 0.064))

    return stock.shell(name, place, 1.0, np.clip(shade, 0.03, 1.95))


def trestle():
    out = []
    for k, (x, lean) in enumerate(((0.115, -0.075), (0.655, 0.075))):
        out.append(timber("Beam", (x, -0.225, 0.562), (x, 0.225, 0.562), 0.062, 0.062, 0.21 + 0.3 * k))
        for y in (-0.165, 0.165):
            foot = np.array([x + lean, np.sign(y) * 0.205, -DEEP])
            out.append(timber("Leg", (x, y, 0.565), foot, 0.050, 0.046, 0.37 * k + y, (1.0, 0, 0), 0.84, wet=True))
    for y in (-0.186, 0.186):
        out.append(timber("Rail", (0.050, y, 0.225), (0.720, y, 0.225), 0.026, 0.040, 0.7 + y))
    # The block at the hinge, into which the pipe is let.
    out.append(timber("Head", (-0.112, 0, 0.6235), (0.036, 0, 0.6235), 0.158, 0.059, 0.9, tone=(0.66, 0.56, 0.44)))
    # A batten under the lower board keeps it from splitting.
    out.append(timber("Batten", (0.350, -0.150, 0.5835), (0.350, 0.150, 0.5835), 0.045, 0.021, 0.15))
    return out


def battens():
    """Two across the upper board, nailed from above, and a cross piece of ash."""
    out, z = [], UPPER[1] + 0.0085
    for k, (x, w, tone) in enumerate(((0.200, 0.088, (0.60, 0.50, 0.40)), (0.620, 0.165, (0.95, 0.78, 0.58)))):
        out.append(timber("Batten", (x, -w, z), (x, w, z), 0.044, 0.019, 0.33 * k + 0.1, tone=tone))
    z = np.concatenate([[-0.5, -0.488, -0.46], np.linspace(-0.42, 0.42, 15), [0.46, 0.488, 0.5]]) * CROSS
    r = 0.5 * STICK * np.array([0.72, 0.90, 0.985, *(1 + 0.02 * np.cos(np.linspace(0, 9, 15))), 0.985, 0.90, 0.72])
    around = 22
    q = np.arange(around) * TAU / around
    cut = 1 + 0.018 * objects.noise(5, len(z), around, (3, 2.5))
    x, high = HANDLE[0] + r[:, None] * np.cos(q) * cut, HANDLE[2] + r[:, None] * np.sin(q) * cut
    ring = np.stack([x, np.broadcast_to(z[:, None], cut.shape), high], axis=-1)
    loop = np.append(np.arange(around), around) * TAU / around * 0.5 * STICK
    uv = on_wood(*np.meshgrid(z + 1.1, loop - 0.02, indexing="ij"))
    out.append(objects.shell("Cross", ring, uv, 0.72, np.array([1.02, 0.74, 0.50])))
    return out


def pipe():
    """Iron that was beaten round a mandrel, with a flange on the block."""
    r, z, end = PIPE
    x = np.concatenate([[-0.108, -0.1125, -0.1165, -0.1175, -0.119], np.linspace(-0.125, end, 24)])
    far = np.concatenate([[0.040, 0.042, 0.0415, 0.036, r + 0.004], np.linspace(r + 0.0010, r - 0.0025, 24)])
    around = 28
    q = np.arange(around) * TAU / around
    shape = 1 + 0.02 * np.cos(2 * q + 1) + 0.012 * np.cos(5 * q)
    y, high = far[:, None] * shape * np.cos(q), z + far[:, None] * shape * np.sin(q)
    ring = np.stack([np.broadcast_to(x[:, None], y.shape), y, high], axis=-1)
    u = np.broadcast_to((x[0] - x)[:, None], (len(x), around + 1))
    v = far[:, None] * np.linspace(0, 1, around + 1) * 1.9 + 0.004
    return objects.shell("Pipe", ring, hewn.iron_at(u, v), 0.95, np.array([0.95, 0.88, 0.80]))


def nails():
    """Broad heads round both boards, closer where the edge is round."""
    p, out, at = outline(1400)
    low, up = [], []
    s = 0.075
    rng = np.random.default_rng(19)
    while s < at[-1] - 0.07:
        i = np.searchsorted(at, s + rng.normal(0, 0.003))
        for z, store in ((0.5 * sum(LOWER), low), (0.5 * sum(UPPER), up)):
            store.append((*(p[i] + out[i] * 0.0046), z + rng.normal(0, 0.0022), *out[i], 0.0))
        s += 0.040
    low, up = np.array(low), np.array(up)

    def place(n):
        return 0.30 + 0.03 * (n % 5), 0.80 + 0.012 * (n % 3), 1.6, 1.6

    tone = np.array([0.90, 0.80, 0.70])
    rows = ((0.200, (-0.055, 0.0, 0.057)), (0.620, (-0.130, -0.045, 0.043, 0.128)))
    top = [(x, y, UPPER[1] + 0.0175) for x, row in rows for y in row]
    a = smithy.studs(low[:, :3], low[:, 3:], 0.0125, place, tone)
    b = smithy.studs(up[:, :3], up[:, 3:], 0.0125, place, tone)
    c = smithy.studs(top, np.tile([0.0, 0, 1], (len(top), 1)), 0.014, place, tone)
    return a, [b, c]


def hinge(upper):
    """A strap of thick leather from the block to the upper board."""
    y = np.linspace(-0.056, 0.056, 9)
    if upper:
        path = np.array([(0.085, UPPER[1] + 0.0050), (0.045, UPPER[1] + 0.0052), (0.010, UPPER[1] + 0.0050),
                         (0.0015, UPPER[1] + 0.0010), (-0.0010, UPPER[0] + 0.004),
                         (-0.0010, HINGE + 0.0040)])  # fmt: skip
    else:
        path = np.array([(0.014, HINGE + 0.0048), (-0.004, HINGE + 0.0060), (-0.030, HINGE + 0.0060),
                         (-0.080, HINGE + 0.0062), (-0.095, HINGE + 0.0058), (-0.0985, HINGE + 0.0020)])  # fmt: skip
    t = np.linspace(0, len(path) - 1, 16)
    line = np.column_stack([np.interp(t, np.arange(len(path)), path[:, k]) for k in (0, 1)])
    run = np.append(0, np.cumsum(np.hypot(*np.diff(line, axis=0).T)))
    broad = np.broadcast_to(y, (16, 9)) * (1 + 0.02 * np.sin(run * 90))[:, None]
    p = np.stack([np.broadcast_to(line[:, :1], (16, 9)), broad, np.broadcast_to(line[:, 1:], (16, 9))], axis=-1)
    p[..., 2] += 0.0008 * rough_lumps(p, 0.03, 31)
    uv = on_hide(np.broadcast_to(y, (16, 9)) + 0.9, np.broadcast_to(run[:, None], (16, 9)) + 0.004)
    return smithy.sheet(p[::-1], uv[::-1], 1.0, np.array([0.80, 0.78, 0.76]))


def flap():
    """The valve: a piece of leather that lies on its hole and is lifted by the
    air that comes in."""
    x, y = np.meshgrid(np.linspace(0.387, 0.497, 8), np.linspace(-0.002, 0.108, 8), indexing="ij")
    p = np.stack([x, y, LOWER[1] + 0.003 + 0.05 * (x - 0.385)], axis=-1)
    uv = on_hide(y + 0.5, x - 0.387)
    up = smithy.sheet(p, uv, 1.0, 0.8)
    down = smithy.sheet(p[::-1] - [0, 0, 0.002], uv[::-1], 1.0, 0.8)
    return [up, down]


def main():
    low, up = nails()
    fixed = [*boards(False), *trestle(), pipe(), skirt(True), hinge(False), *flap(), low]
    moved = [*boards(True), *battens(), skirt(False), hinge(True), *up]
    parts = [("wood", chart(), [hewn.packed(*it) for it in fixed]), ("wood", None, [hewn.packed(*it) for it in moved])]
    parts += [("leather", None, [fold(k)]) for k in range(FOLDS)]
    objects.write(Path(sys.argv[-1]), parts)
    print(f"The hinge lies at (0, 0, {HINGE:.3f}), the middle of the handle at {HANDLE}")


if __name__ == "__main__":
    main()
