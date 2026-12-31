"""Tools of a house, a dairy and a garden for the living village: distaff and
spindle, a baker's peel, a churn, two baskets, a yoke for two pails, a spade, a
bill hook and a mallet.

    blender.exe -b --factory-startup -P tools/blender/house_tools.py -- [NAME ...] fixtures/life

Distaff, peel and spade have their origin at the butt end and lie along +Z. The
broad side of the peel looks to +X, and so does the front of the spade. Bill
hook and mallet have it in the middle of the closed hand, as the hatchet has,
and strike towards +X. What stands has it below the middle of its bottom.

Parts, all of them in the place that they have at rest:
  distaff   the stick, the wool on it
  spade     the wood, its iron. They move as one, and so do those of the bill hook
  spindle   the spindle, which hangs below the origin by its notch, what has been
            spun on it, and one metre of thread above, to be scaled along Z
  churn     the churn with its lid, the dasher, which goes up by 0.30 m
  basket-lid  the basket, its lid, which turns about Y at x -0.176, z 0.270
  yoke      the beam, the cord with a hook at -X, the same at +X. The nape of the
            neck is at the origin and the face looks to +Y. The cords hang from
            x -0.432 and 0.432, z 0.004, and carry at z -0.588

What each of them rests on stands in docs/history/tools.md with its sources.
"""
from pathlib import Path
import sys

import numpy as np

sys.path.insert(0, str(Path(__file__).parent))
import farm_wood as wood  # noqa: E402
import objects  # noqa: E402
from farm_wood import CORD, HAZEL, IRON, SPLIT, TAU, back, unit  # noqa: E402
from hewn import ease, mix  # noqa: E402

WOOL = np.array([0.74, 0.70, 0.62])
MOST = 1.98  # the game takes no tint above two
UP = np.array([0.0, 0.0, 1.0])


def rows(a, b, step):
    return np.linspace(a, b, max(2, int(round((b - a) / step)) + 1))


def straight(z, x=0.0, y=0.0):
    return np.stack(np.broadcast_arrays(x, y, z), axis=1).astype(float)


def carved(z, wide, thick, x=0.0, y=0.0, corner=1.0, tint=1.0, rough=1.0, seed=1, around=40, dents=0.02, start=0.0,
           ends=(True, True)):
    """A piece cut from one board along +Z: wide along Y and thick along X. The
    grain runs over the front and comes back over the other side. tint and rough
    are functions of the height and of the place across it from -1 to 1."""
    z = np.asarray(z, dtype=float)
    wide, thick, x, y, corner = (np.broadcast_to(v, len(z))[:, None] for v in (wide, thick, x, y, corner))
    a = np.arange(around) * TAU / around
    c, s = (np.sign(v) * np.abs(v) ** corner for v in (np.cos(a), np.sin(a)))
    cut = 1 + dents * objects.noise(seed, max(len(z), 8), around, (2.2, 2.5))[: len(z)]
    rings = np.stack([x - 0.5 * thick * s * cut, y - 0.5 * wide * c * (1 + 0.3 * (cut - 1)), z[:, None] + 0 * s], axis=-1)
    # Metres from the middle of the front, so that the grain is as straight as in a
    # board and the outline cuts through it.
    far = np.concatenate([np.zeros((len(z), 1)), np.cumsum(np.linalg.norm(np.diff(np.concatenate([rings, rings[:, :1]], axis=1), axis=1), axis=2), axis=1)], axis=1)
    half = around // 2
    way = np.where(np.arange(around + 1) <= half, far - far[:, [half // 2]], far[:, [half + half // 2]] - far)
    uv = wood.on_ash(0.5 + 0.48 * (2 * np.abs(((way / (0.96 * wood.ROUND) + 0.5) % 2) - 1) - 1), (start + z - z[0])[:, None])
    high, across = np.meshgrid(z, -np.cos(np.arange(around + 1) * TAU / around), indexing="ij")
    front = -np.sin(np.arange(around + 1) * TAU / around) * np.ones_like(high)
    shells = wood.skin(rings, uv, rough(high, across) if callable(rough) else rough, 1.0, ends)
    colour = tint(high, across, front) if callable(tint) else np.ones((*high.shape, 3)) * tint
    shells[0][0][:, 8:11] = colour.reshape(-1, 3)
    for lid, _ in shells[1:]:
        lid[:, 8:11] = colour[0 if lid[0, 2] < z.mean() else -1].mean(axis=0) * 0.9
    return shells


def rod(path, radius, field=HAZEL, tint=1.0, around=7, at=(0.0, 0.0), up=UP, ends=(True, True), rough=1.0):
    """A round stick of any thickness. Its map goes half way round and back."""
    path = np.asarray(path, dtype=float)
    _, side, over = wood.frame(path, up)
    radius = np.broadcast_to(np.asarray(radius, dtype=float), len(path))
    a = np.arange(around) * TAU / around
    rings = path[:, None] + radius[:, None, None] * (np.cos(a)[:, None] * side[:, None] + np.sin(a)[:, None] * over[:, None])
    run = np.append(0, np.cumsum(np.linalg.norm(np.diff(path, axis=0), axis=1)))
    room = 0.5 * field[2] * field[4] - 0.0006
    half = np.minimum(0.5 * np.pi * radius, room - abs(at[0]))[:, None]
    uv = wood.on(field, at[0] + half * (1 - 2 * np.abs(2 * np.arange(around + 1) / around - 1)), wood.along(field, run, at[1])[:, None])
    lid = np.repeat(wood.on(field, at[0], 0.0)[None], around + 1, axis=0)
    return wood.skin(rings, uv, rough, tint, ends, end_uv=None if field is HAZEL else lid)


def ribbon(path, out, wide, thick, field, at=(0.0, 0.0), tint=1.0, rough=1.0, corner=0.35, around=10):
    """A flat strip of any width. Both of its faces have the same piece of the map."""
    path = np.asarray(path, dtype=float)
    _, side, out = wood.frame(path, out)
    wide, thick = (0.5 * np.broadcast_to(v, len(path))[:, None] for v in (wide, thick))
    q = (np.arange(around) + 0.5) * TAU / around
    a, b = (np.sign(v) * np.abs(v) ** corner for v in (np.cos(q), np.sin(q)))
    rings = path[:, None] + (wide * a)[..., None] * side[:, None] + (thick * b)[..., None] * out[:, None]
    run = np.append(0, np.cumsum(np.linalg.norm(np.diff(path, axis=0), axis=1)))
    room = 0.5 * field[2] * field[4] - 0.0006 - abs(at[0])
    uv = wood.on(field, at[0] + np.minimum(wide, room) * np.append(a, a[0]), wood.along(field, run, at[1])[:, None])
    return wood.skin(rings, uv, rough, tint, (True, True), end_uv=np.repeat(wood.on(field, at[0], 0.0)[None], around + 1, axis=0))


def steel(n=128):
    """Iron that a stone has made bright. What is black from the forge or rusty is this
    one with a dark tint."""
    line, fine = objects.noise(295, n, n, (22, 0.7)), objects.noise(296, n, n, (0.9, 0.9))
    cloud, pit = objects.noise(297, n, n, (12, 12)), np.clip(objects.noise(298, n, n, (2.2, 2.2)) - 1.2, 0, 1)
    colour = np.array([184, 183, 178]) * (1 + 0.04 * line + 0.03 * fine + 0.04 * cloud - 0.20 * pit)[..., None]
    return objects.chart(colour, 0.92 + 0.05 * fine, 0.000012 * line - 0.00006 * pit, (0.0006, 0.0006), 0.72)


BLACK, RUST = np.array([0.105, 0.100, 0.096]), np.array([0.250, 0.108, 0.050])


def steeled(shells):
    """What was laid on the iron of the large chart lies on this one instead."""
    for v, _ in shells:
        v[:, 12:14] *= [wood.WIDE * IRON[4] / 0.0768, wood.HIGH * IRON[5] / 0.0768]
    return shells


def on_steel(u, v):
    """Metres on iron. The chart repeats both ways."""
    return np.stack(np.broadcast_arrays(np.asarray(u, dtype=float) / 0.0768, np.asarray(v, dtype=float) / 0.0768), axis=-1)


def bow(z, low, high, x, y):
    t = np.clip((z - low) / (high - low), 0, 1)
    return straight(z, x * np.sin(np.pi * t), y * np.sin(np.pi * t))


# Spinning


def fleece(n=128):
    """Raw wool, combed. It repeats both ways."""
    fibre, lock = objects.noise(291, n, n, (0.8, 14)), objects.noise(292, n, n, (4, 24))
    cloud = objects.noise(293, n, n, (16, 20))
    colour = np.array([222, 211, 189]) * (1 + 0.05 * fibre + 0.05 * lock + 0.03 * cloud)[..., None]
    return objects.chart(colour, 0.93 + 0.02 * fibre, 0.00006 * fibre + 0.00010 * lock, (0.0006, 0.0015))


def woollen(shells):
    """What was laid on the split rod of the large chart lies on the wool instead."""
    for v, _ in shells:
        v[:, 12:14] *= [wood.WIDE / 128, wood.HIGH / 128]
    return shells


def spun(rng, count, ring, long, tint, radius=0.00035):
    """Loose fibres that stand off wool. ring gives points and the way outwards."""
    p, out = ring(count)
    way = unit(rng.normal(0, 1, (count, 3)) + 0.9 * out)
    parts = []
    t = np.linspace(0, 1, 4)[:, None]
    for q, d, far, bend in zip(p, way, rng.uniform(*long, count), rng.normal(0, 0.35, (count, 3)), strict=True):
        parts += rod(q + d * far * t + bend * far * t**2, radius * (1.1 - 0.7 * t[:, 0]), SPLIT, tint * rng.uniform(0.85, 1.1), 3,
                     (rng.uniform(-0.012, 0.012), rng.uniform(-0.2, 0.2)), (0.3, 0.2, 1.0), (False, False))
    return parts


def distaff():
    rng = np.random.default_rng(201)
    top = 0.96
    z = np.concatenate([[0, 0.0008, 0.0025, 0.006], rows(0.014, top - 0.008, 0.024), [top - 0.004, top - 0.001, top]])
    r = np.interp(z, [0, 0.45, 0.70, top - 0.02, top], [0.0098, 0.0090, 0.0080, 0.0068, 0.0052])
    hands = lambda at, _: np.maximum(wood.palms(at, (0.34, 0.20)), 0.5 * ease(0.75, 0.4, at))
    stick = wood.pole(bow(z, 0, top, 0.006, -0.004), r, 16, seed=202, start=0.1, edge=0.003,
                      rough=lambda at, turn: wood.worn(hands(at, turn))[1], tint=lambda at, turn: wood.worn(hands(at, turn))[0],
                      lumps=((0.31, 1.0, 0.10), (0.57, 4.2, 0.12)))  # fmt: skip
    # Combed wool laid round the upper end, thickest in its middle.
    low, high = 0.640, 0.985
    n, around = 46, 44
    s = np.linspace(0, 1, n)
    zz = low + (high - low) * s
    far = 0.058 * np.interp(s, [0, 0.05, 0.16, 0.34, 0.55, 0.78, 0.92, 0.98, 1], [0.16, 0.38, 0.72, 0.98, 1.0, 0.78, 0.46, 0.22, 0.04])
    a = np.arange(around) * TAU / around
    # It hangs in soft locks which turn a little on their way down.
    lock = 0.040 * np.cos(5 * a + 3.0 * s[:, None] + 1) + 0.022 * np.cos(9 * a - 4.5 * s[:, None])
    soft = 0.040 * objects.noise(203, n, around, (2.4, 2.6)) + 0.022 * objects.noise(204, n, around, (1.0, 2.2))
    rr = far[:, None] * (1 + lock + soft)
    droop = 0.006 * np.sin(2 * s)
    rings = np.stack([-rr * np.cos(a) + droop[:, None], rr * np.sin(a) * 0.94, np.broadcast_to(zz[:, None], rr.shape)], axis=-1)
    across = 0.0155 * (1 - 2 * np.abs(2 * np.arange(around + 1) / around - 1))
    uv = wood.on(SPLIT, across + 0 * zz[:, None], back(1.6 * zz[:, None] + 0.05 * np.sin(3 * TAU * np.arange(around + 1) / around), 0.36))
    shells = wood.skin(rings, uv, 1.0, 1.0, (True, True), end_uv=np.repeat(wood.on(SPLIT, 0.0, 0.0)[None], around + 1, axis=0))
    shade = 0.80 + 3.2 * np.concatenate([lock + soft, (lock + soft)[:, :1]], axis=1)
    shells[0][0][:, 8:11] = (np.clip(shade, 0.62, 1.08)[..., None] * WOOL).reshape(-1, 3)
    for lid, _ in shells[1:]:
        lid[:, 8:11] = WOOL * 0.85
    wool = shells

    def ring(count):
        t, q = rng.uniform(0.05, 0.97, count), rng.uniform(0, TAU, count)
        f = np.interp(t, s, far) * (1 + 0.040 * np.cos(5 * q + 3 * t + 1) + 0.022 * np.cos(9 * q - 4.5 * t)) * 0.97
        out = np.stack([-np.cos(q), np.sin(q), 0 * q], axis=1)
        return out * f[:, None] * [1, 0.94, 1] + UP * (low + (high - low) * t)[:, None] + [0.004, 0, 0], out
    wool += spun(rng, 620, ring, (0.010, 0.038), WOOL * 0.95, 0.00028)
    # A ribbon goes round it crosswise and is tied, so that it stays there.
    for sign in (-1, 1):
        t = np.linspace(0.16, 0.84, 64)
        q = sign * (TAU * 1.75 * (t - 0.16) / 0.68) + 0.4
        # It sinks into the wool a little.
        col = (q % TAU) / TAU * around
        i, j = np.clip((t * (n - 1)).astype(int), 0, n - 2), col.astype(int) % around
        u, v = t * (n - 1) - i, col - col.astype(int)
        at = lambda a_, b_: rr[a_, b_ % around]
        f = (at(i, j) * (1 - v) + at(i, j + 1) * v) * (1 - u) + (at(i + 1, j) * (1 - v) + at(i + 1, j + 1) * v) * u
        f = np.convolve(np.pad(f, 3, mode="edge"), np.hanning(9)[1:-1] / np.hanning(9).sum(), mode="valid") + 0.0010
        path = np.stack([-f * np.cos(q) + 0.006 * np.sin(2 * t), 0.94 * f * np.sin(q), low + (high - low) * t], axis=1)
        wool += wood.strip(path, unit((path - [0.004, 0, 0]) * [1, 1, 0]), 0.0085, 0.0012, SPLIT, (0, 0.05), np.array([0.24, 0.13, 0.08]), around=6)
    # Some of it is drawn out to where the fingers of the left hand take it.
    t = np.linspace(0, 1, 26)
    path = np.stack([0.046 + 0.050 * t, 0.012 * np.sin(2 * t), 0.735 - 0.115 * t - 0.020 * np.sin(np.pi * t)], axis=1)
    wool += rod(path, np.interp(t, [0, 0.3, 0.7, 1], [0.0120, 0.0062, 0.0028, 0.0010]), SPLIT, WOOL * 0.95, 9, (0, 0.05), (0, 1, 0), (False, False))
    return stick, woollen(wool)


def spindle():
    """It hangs with its whorl below, and what has been spun is wound above that."""
    rng = np.random.default_rng(211)
    low, notch = -0.245, -0.012
    z = np.concatenate([[low, low + 0.0006, low + 0.002, low + 0.005], rows(low + 0.010, -0.030, 0.0065), [-0.022, -0.0165, -0.0135, notch, -0.0105, -0.007, -0.002, 0.002, 0.0035]])
    r = np.interp(z, [low, low + 0.022, low + 0.040, low + 0.075, -0.09, -0.03, -0.0165, notch, -0.007, -0.001, 0.0035],
                  [0.0022, 0.0042, 0.0050, 0.0058, 0.0044, 0.0032, 0.0030, 0.0019, 0.0030, 0.0032, 0.0016])  # fmt: skip
    stick = wood.pole(straight(z), r, 16, seed=212, start=0.2, edge=0, flats=0.008, tint=np.ones((len(z), 17, 3)) * [0.98, 0.80, 0.58], rough=0.62)
    # A whorl of bone, turned and drilled, with two lines cut round it.
    high = low + 0.036 + np.array([-0.0072, -0.0072, -0.0066, -0.0046, -0.0040, -0.0034, 0.0, 0.0030, 0.0036, 0.0042, 0.0062, 0.0068, 0.0068])
    far = np.array([0.0055, 0.0125, 0.0148, 0.0163, 0.0159, 0.0165, 0.0172, 0.0165, 0.0159, 0.0162, 0.0140, 0.0118, 0.0055])
    q = np.arange(36) * TAU / 36
    ring = np.stack([-far[:, None] * np.cos(q), far[:, None] * np.sin(q), np.broadcast_to(high[:, None], (len(high), 36))], axis=-1)
    run = np.append(0, np.cumsum(np.hypot(np.diff(high), np.diff(far))))
    line = np.interp(np.arange(len(high)), np.arange(len(high)), [1, 1, 1, 1, 0.45, 1, 1, 1, 0.45, 1, 1, 1, 1])
    shells = wood.skin(ring, wood.on(SPLIT, 0.0150 * (1 - 2 * np.abs(2 * np.arange(37) / 36 - 1)), (run - 0.5 * run[-1])[:, None]), 1.0, 1.0, (False, False))
    shells[0][0][:, 8:11] = (line[:, None, None] * np.array([1.45, 1.88, 1.95]) * np.ones((len(high), 37, 1))).reshape(-1, 3)
    stick += shells
    # Thread, turn beside turn, in a body like a pear.
    a = np.linspace(0, TAU * 112, 112 * 10)
    t = a / a[-1]
    span = low + 0.050, -0.105
    zz = span[0] + (span[1] - span[0]) * np.abs((6.6 * t) % 2 - 1) * (1 - 0.12 * t) + rng.normal(0, 0.0003, len(a))
    body = lambda h: 0.0055 + 0.0118 * np.sin(np.pi * np.clip((h - span[0]) / (span[1] - span[0]), 0, 1)) ** 0.8 * (1 - 0.35 * (h - span[0]) / (span[1] - span[0]))
    f = body(zz) * (0.93 + 0.12 * t) * (1 + 0.015 * rng.normal(0, 1, len(a)))
    path = np.stack([-f * np.cos(a), f * np.sin(a), zz], axis=1)
    cop = rod(path, 0.00095, SPLIT, WOOL * 0.92, 4, (0, 0.0), unit(path * [1, 1, 0] + 1e-9))
    h = np.linspace(span[0] - 0.002, span[1] + 0.002, 18)
    q = np.arange(24) * TAU / 24
    f = np.maximum(body(h) - 0.0006, 0.004)
    ring = np.stack([-f[:, None] * np.cos(q), f[:, None] * np.sin(q), np.broadcast_to(h[:, None], (18, 24))], axis=-1)
    cop += wood.skin(ring, wood.on(SPLIT, 0.015 * (1 - 2 * np.abs(2 * np.arange(25) / 24 - 1)), (h - h.mean())[:, None]), 1.0, WOOL * 0.62)
    # From there it goes up along the wood and is caught in the notch.
    s = np.linspace(0, 1, 20)
    up = np.stack([0.0050 * np.cos(5 * s) * (1 - 0.35 * s), 0.0050 * np.sin(5 * s) * (1 - 0.35 * s), span[1] + (notch - span[1]) * s], axis=1)
    q = np.linspace(5, 5 + 2.4 * TAU, 30)
    hitch = np.stack([0.0026 * np.cos(q), 0.0026 * np.sin(q), notch + 0.0010 * np.sin(q * 0.41)], axis=1)
    end = np.array([[0.0030, 0.0004, -0.006], [0.0032, 0.0002, 0.001], [0.0012, 0.0, 0.0050], [0.0, 0.0, 0.008]])
    cop += rod(np.concatenate([up[:-1], hitch, end]), 0.00075, SPLIT, WOOL * 0.95, 5, (0, 0.03), (0.31, 0.2, 0.93))
    # The thread, never quite even, with fibres that were not caught.
    z = np.linspace(0.006, 1.0, 150)
    thick = 0.00062 * (1 + 0.16 * objects.noise(213, 150, 1, (1, 3))[:, 0])
    path = straight(z, 0.0004 * np.sin(23 * z), 0.0004 * np.cos(19 * z) - 0.0004)
    thread = rod(path, thick, SPLIT, WOOL, 6, (0, 0.0), (0, 1, 0))
    thread += spun(rng, 90, lambda n: (straight(rng.uniform(0.02, 0.98, n)), unit(rng.normal(0, 1, (n, 3)) * [1, 1, 0.2])), (0.004, 0.014), WOOL, 0.00016)
    return stick, woollen(cop), woollen(thread)


# Oven and garden


def peel():
    """One piece of ash, thin in front, so that it goes under the loaf."""
    end, neck = 1.74, 1.27
    z = np.concatenate([[0, 0.0008, 0.0025, 0.006], rows(0.014, neck - 0.02, 0.024), rows(neck, neck + 0.16, 0.010), rows(neck + 0.175, end - 0.03, 0.013),
                        [end - 0.020, end - 0.012, end - 0.006, end - 0.002, end]])  # fmt: skip
    wide = np.interp(z, [0, 0.02, 0.8, neck], [0.031, 0.034, 0.033, 0.034])
    wide = wide + (0.292 - 0.034) * ease(neck, neck + 0.15, z) ** 1.25
    wide = wide * np.interp(z, [end - 0.06, end - 0.020, end - 0.006, end], [1.0, 0.965, 0.90, 0.80])
    thick = np.interp(z, [0, 0.02, neck, neck + 0.10, neck + 0.18, end - 0.12, end - 0.02, end], [0.027, 0.030, 0.030, 0.024, 0.0155, 0.0125, 0.0050, 0.0026])
    corner = np.interp(z, [neck, neck + 0.12], [1.0, 0.42])
    x = 0.004 * np.sin(np.pi * z / end) - 0.006 * ease(neck + 0.05, end, z)
    burnt = objects.noise(221, 200, 41, (6, 14))

    def black(at, across):
        cloud = burnt[np.clip((at / end * 199).astype(int), 0, 199), np.clip(((across + 1) * 20).astype(int), 0, 40)]
        return np.clip(0.85 * ease(end - 0.05, end, at + 0.012 * cloud) + 0.55 * ease(0.86, 1.0, np.abs(across)) * ease(neck + 0.14, neck + 0.30, at) + 0.12 * cloud * (at > neck + 0.12), 0, 0.92)

    def tint(at, across, front):
        hold = np.maximum(wood.palms(at, (0.22, 0.16), (0.78, 0.22)), 0.35 * ease(neck, 0.6, at))
        colour = wood.worn(hold, 0, (0.70, 0.62, 0.50), (0.98, 0.80, 0.57))[0]
        # Flour stays in the grain of the side that carries the loaves.
        cloud = burnt[np.clip((at / end * 199).astype(int), 0, 199), np.clip(((across + 1) * 20).astype(int), 0, 40)]
        flour = np.clip(0.42 + 0.22 * cloud, 0, 0.8) * ease(neck + 0.10, neck + 0.22, at) * (front > 0.1)
        colour = mix(colour, [1.55, 1.75, 2.05], flour * 0.62)
        return mix(colour, [0.13, 0.11, 0.09], black(at, across))

    parts = carved(z, wide, thick, x, 0.004 * np.sin(np.pi * z / neck) * (z < neck), corner, tint,
                   lambda at, across: 1.0 - 0.42 * np.maximum(wood.palms(at, (0.22, 0.16), (0.78, 0.22)), 0), 222, 52, 0.012)
    # A crack that began at the front and was stopped with two pegs.
    s = np.linspace(0, 1, 16)
    for side in (1, -1):
        high = end - 0.004 - 0.20 * s
        face = np.interp(high, z, x) + side * (0.5 * np.interp(high, z, thick) + 0.0002)
        crack = np.stack([face, 0.048 + 0.004 * np.sin(9 * s) - 0.006 * s, high], axis=1)
        parts += wood.strip(crack, [side, 0, 0], np.interp(s, [0, 0.8, 1], [0.0022, 0.0014, 0.0004]), 0.0007, SPLIT, (0, 0), 0.07, around=6)
        for at in (1.665, 1.575):
            parts += wood.stud([np.interp(at, z, x) + side * 0.5 * np.interp(at, z, thick), 0.045, at], [side, 0, 0], 0.0048, 0.0014, SPLIT, (0, 0.1), tint=0.55)
    return (parts,)


def spade():
    """One piece of ash. The blade stands to one side of the shaft, where the foot
    goes, and iron is nailed round its edge."""
    top, neck, end = 0.0, 0.735, 1.080
    z = np.concatenate([rows(0.012, neck - 0.06, 0.024), rows(neck - 0.05, neck + 0.045, 0.006), rows(neck + 0.055, end, 0.014)])
    wide = np.interp(z, [0, 0.3, neck - 0.05], [0.036, 0.034, 0.038])
    # One shoulder is square, the other falls away along the shaft.
    left = -0.5 * wide - (0.066 - 0.019) * ease(neck - 0.03, neck + 0.045, z) ** 1.4
    right = 0.5 * wide + (0.118 - 0.019) * ease(neck - 0.008, neck + 0.014, z) ** 0.8
    thick = np.interp(z, [0, 0.3, neck - 0.03, neck + 0.06, neck + 0.16, end], [0.031, 0.030, 0.033, 0.026, 0.0185, 0.0110])
    corner = np.interp(z, [neck - 0.04, neck + 0.02], [1.0, 0.40])
    x = 0.004 * np.sin(np.pi * z / neck) * (z < neck) - 0.010 * ease(neck, end, z) ** 1.3

    smear = objects.noise(236, 220, 41, (4, 5)) + 0.6 * objects.noise(237, 220, 41, (1.6, 2.2))

    def soil(at, across):
        # Earth has dried on it in smears, thickest above the iron.
        cloud = smear[np.clip((at / end * 219).astype(int), 0, 219), np.clip(((across + 1) * 20).astype(int), 0, 40)]
        return np.clip(0.22 * ease(neck - 0.10, neck + 0.10, at) + (0.38 + 0.26 * cloud) * ease(neck + 0.05, neck + 0.24, at), 0, 0.92)

    def tint(at, across, front):
        hold = wood.palms(at, (0.08, 0.10), (0.47, 0.17))
        return wood.worn(hold, soil(at, across), (0.62, 0.55, 0.46), (0.94, 0.76, 0.54))[0]

    parts = carved(z, right - left, thick, x, 0.5 * (left + right), corner, tint,
                   lambda at, across: 1.0 - 0.45 * wood.palms(at, (0.08, 0.10), (0.47, 0.17)), 231, 44, 0.022)
    # The cross-bar for the upper hand is pegged on.
    y = np.concatenate([[-0.066, -0.0655, -0.064, -0.060], rows(-0.050, 0.050, 0.010), [0.060, 0.064, 0.0655, 0.066]])
    r = np.interp(np.abs(y), [0, 0.03, 0.055, 0.066], [0.0172, 0.0160, 0.0152, 0.0144])
    grip = lambda at, turn: 0.35 + 0.65 * wood.palms(at, (0.066, 0.055))
    parts += wood.pole(np.stack([0 * y, y, 0.0165 + 0.002 * np.cos(20 * y)], axis=1), r, 20, up=(1, 0, 0), seed=232, start=0.4, edge=0.004,
                       tint=lambda at, turn: wood.worn(grip(at, turn))[0], rough=lambda at, turn: wood.worn(grip(at, turn))[1])
    for side in (-1, 1):
        parts += wood.stud([side * 0.0166, 0.002, 0.020], [side, 0, 0], 0.0050, 0.0016, SPLIT, tint=0.6)
    # The iron: a sharp mouth and two arms that go up the sides of the wood.
    low, sharp = end - 0.052, end + 0.036
    at = np.concatenate([[low, low + 0.0008, low + 0.003], rows(low + 0.012, end, 0.010), rows(end + 0.006, sharp - 0.006, 0.006), [sharp - 0.003, sharp - 0.001, sharp]])
    l, r = np.interp(at, z, left) - 0.0035, np.interp(at, z, right) + 0.0035
    hollow = np.interp(at, [end + 0.004, sharp - 0.010, sharp], [1.0, 0.965, 0.90])
    middle, half = 0.5 * (l + r), 0.5 * (r - l) * hollow
    deep = np.interp(at, [low, low + 0.003, end - 0.004, end + 0.010, sharp - 0.004, sharp], [0.0165, 0.0198, 0.0166, 0.0096, 0.0024, 0.0010])
    deep = np.maximum(deep, np.where(at < end, np.interp(at, z, thick) + 0.0032, 0))
    around = 48
    a = np.arange(around) * TAU / around
    c, s = (np.sign(v) * np.abs(v) ** 0.36 for v in (np.cos(a), np.sin(a)))
    dent = 1 + 0.03 * objects.noise(233, len(at), around, (3, 2))
    rings = np.stack([np.interp(at, z, x)[:, None] - 0.5 * deep[:, None] * s * dent, middle[:, None] - half[:, None] * c, np.broadcast_to(at[:, None], (len(at), around))], axis=-1)
    # The middle of its edge has worn away most.
    rings[..., 2] -= (0.012 * (1 - (c * 1.0) ** 2) * ease(end, sharp, at)[:, None])
    uv = on_steel(0.19 * (1 - np.abs(2 * np.arange(around + 1) / around - 1)), (at - low)[:, None])
    worn = ease(end + 0.002, sharp, at)[:, None]
    shells = wood.skin(rings, uv, (1.0 - 0.40 * worn) * np.ones(around + 1), 1.0, (False, True), end_uv=np.repeat(on_steel(0.0, 0.0)[None], around + 1, axis=0))
    rust = np.clip(0.42 + 0.34 * objects.noise(234, len(at), around + 1, (5, 4)), 0, 0.95)
    colour = mix(np.ones((len(at), around + 1, 3)) * BLACK * 1.5, RUST, rust)
    # Earth rubs the mouth bright.
    shells[0][0][:, 8:11] = mix(colour, [0.62, 0.60, 0.57], 0.85 * worn * np.ones(around + 1)).reshape(-1, 3)
    iron = shells
    for sign, side in ((-1, left), (1, right)):
        up = rows(neck + 0.105, low + 0.012, 0.012)
        edge = np.interp(up, z, side)
        wide = np.interp(up, [neck + 0.105, neck + 0.118, low], [0.008, 0.0180, 0.0225])
        arm = wood.strip(np.stack([np.interp(up, z, x), edge + sign * 0.0012, up], axis=1), [0, sign, 0], wide, 0.0036, IRON, (0.0, 0.02 * sign), mix(BLACK * 1.5, RUST, 0.55), around=10)
        iron += steeled(arm)
        for h in (neck + 0.135, neck + 0.205):
            iron += steeled(wood.stud([np.interp(h, z, x), np.interp(h, z, side) + sign * 0.0028, h], [0, sign, 0], 0.0046, 0.0024, IRON, (0.03, 0.02), tint=RUST * 0.8))
    return parts, iron


# Dairy


def staves(rng, count, high, radius, wall, bottom, shades=(0.62, 0.92)):
    """Cleft staves beside each other, up the outside, over the rim and down inside."""
    parts = []
    wide = TAU / count
    q = np.array([-0.5, -0.488, -0.46, -0.25, 0, 0.25, 0.46, 0.488, 0.5])
    sink = np.array([0.0015, 0.0008, 0, 0, 0, 0, 0, 0.0008, 0.0015])
    for k in range(count):
        a = (k + q) * wide
        top, off = high + rng.uniform(-0.0015, 0.0015), rng.normal(0, 0.0005)
        z = np.concatenate([[0.0006, 0.004], rows(0.03, high - 0.03, 0.055), [top - 0.0035, top - 0.0010]])
        zi = np.concatenate([[top - 0.0010, top - 0.0035], rows(high - 0.04, bottom + 0.03, 0.09), [bottom - 0.004]])
        out = radius(z) + off - np.interp(z, [0, 0.004, top - 0.0035, top], [0.0022, 0, 0, 0.0014])
        inner = radius(zi) - wall + 0.0014 * (zi > top - 0.002)
        grid = np.array([np.stack([(r - way * sink) * np.cos(a), (r - way * sink) * np.sin(a), 0 * a + h], axis=1)
                         for h, r, way in [*zip(z, out, np.ones(len(z)), strict=True), *zip(zi, inner, -np.ones(len(zi)), strict=True)]])
        run = np.append(0, np.cumsum(np.linalg.norm(np.diff(grid[:, 4], axis=0), axis=1)))
        half = 0.5 * wide * radius(0.0)
        middle = rng.uniform(half + 0.002, wood.ROUND - half - 0.002)
        uv = wood.on_ash((middle + radius(0.0) * (a - a[4]) * rng.choice([-1, 1])) / wood.ROUND, rng.uniform(0, wood.GRAIN) + (run * rng.choice([-1, 1]))[:, None])
        shade = rng.uniform(*shades) * np.array([1.0, rng.uniform(0.84, 0.90), rng.uniform(0.66, 0.78)])
        height = np.concatenate([z, zi])[:, None]
        wet = 0.5 * ease(0.06, 0.0, height)
        dark = 1 - 0.45 * np.array([1, 0.35, 0, 0, 0, 0, 0, 0.35, 1])
        tint = mix(np.ones((len(height), 9, 3)), [0.50, 0.44, 0.37], np.broadcast_to(wet, (len(height), 9))) * shade * dark[None, :, None]
        v, faces = wood.skin(grid, uv, 1.0 - 0.25 * ease(high - 0.02, high, height) * np.ones(9), 1.0, (False, False), closed=False)[0]
        v[:, 8:11] = tint.reshape(-1, 3)
        parts.append((v, faces[:, ::-1]))
    return parts


def hoop(rng, radius, z, k, size=(0.021, 0.0066)):
    """A split hazel rod with its bark outside. Its ends lie over each other."""
    start, lap = rng.uniform(0, TAU), 0.55
    t = np.linspace(0, TAU + lap, 62)
    a = start + t
    far = radius(z) + 0.5 * size[1] + 0.0003 + 0.0056 * ease(TAU - 0.10, TAU + 0.07, t)
    path = np.stack([far * np.cos(a), far * np.sin(a), z + 0.0018 * np.sin(2 * a + k)], axis=1)
    notch = np.exp(-(((t - 0.20) / 0.035) ** 2)) + np.exp(-(((t - TAU - 0.30) / 0.035) ** 2))
    wide = size[0] * rng.uniform(0.9, 1.08) * np.interp(t, [0, 0.12, TAU + lap - 0.2, TAU + lap], [0.45, 1, 1, 0.4]) * (1 - 0.3 * notch)
    return ribbon(path, np.stack([np.cos(a), np.sin(a), 0 * a - 0.08], axis=1), wide, size[1], HAZEL, (0, 0.09 * k), rng.uniform(0.85, 1.2), corner=0.75, around=10)


def disc(z0, z1, radius, seed, tint, hole=0.0, notches=0, around=48, rough=1.0):
    """A round board with its grain along X, with a hole in it or pieces cut out of
    its rim."""
    a = np.arange(around) * TAU / around
    r = radius * (1 + 0.008 * np.cos(2 * a + seed))
    if notches:
        r = r * (1 - 0.46 * ease(0.30, 0.62, np.cos(notches * a)))
    share = [(hole / radius, z0), (0.94, z0), (1.0, z0 + 0.0025), (1.0, z1 - 0.0025), (0.94, z1), (hole / radius, z1)]
    rings = []
    for s, z in share:
        rr = np.full(around, hole) if hole and s == hole / radius else s * r
        rings.append(np.stack([-rr * np.cos(a), rr * np.sin(a), np.full(around, z)], axis=1))
    if hole:
        rings.append(rings[0].copy())
    rings = np.repeat(np.array(rings), 2, axis=0)[1:-1] if hole else np.array(rings)
    loop = np.concatenate([rings, rings[:, :1]], axis=1)
    uv = wood.on_ash(0.5 + 0.92 * loop[..., 1] / (2.05 * radius), loop[..., 0] + 0.13 * seed + 0.3 * loop[..., 2])
    return wood.skin(rings, uv, rough, tint, (False, False))


CHURN, MOUTH, CHURN_FOOT = 0.640, 0.0885, 0.142


def churn_radius(z):
    return CHURN_FOOT + (MOUTH - CHURN_FOOT) * np.asarray(z) / CHURN


def churn():
    rng = np.random.default_rng(241)
    parts = staves(rng, 12, CHURN, churn_radius, 0.0125, 0.030)
    parts += disc(0.016, 0.030, float(churn_radius(0.02)) - 0.010, 1, np.array([0.42, 0.35, 0.27]))
    for k, z in enumerate((0.032, 0.062, 0.300, 0.330, 0.560, 0.590)):
        parts += hoop(rng, churn_radius, z, k)
    # The lid lies in the mouth on a ledge and has a hole for the staff.
    parts += disc(CHURN - 0.014, CHURN + 0.007, 0.0755, 2, np.array([0.82, 0.68, 0.50]), hole=0.0170)
    parts += disc(CHURN + 0.0070, CHURN + 0.0185, 0.0330, 3, np.array([0.76, 0.62, 0.45]), hole=0.0165, around=32)
    # The dasher: a staff, and a round board with six pieces cut out of it.
    low, top = 0.040, 1.080
    z = np.concatenate([[low - 0.004, low - 0.003], rows(low + 0.004, top - 0.012, 0.026), [top - 0.006, top - 0.0025, top - 0.0008, top]])
    hold = lambda at, _: wood.palms(at + low, (0.86, 0.13), (1.02, 0.07))
    wet = lambda at: 0.75 * ease(0.70, 0.50, at + low)
    dash = wood.pole(bow(z, low, top, 0.0015, 0.001), np.interp(z, [low, 0.7, top], [0.0128, 0.0126, 0.0120]), 18, seed=242, start=0.05, edge=0.004,
                     tint=lambda at, turn: mix(wood.worn(hold(at, turn), 0, (0.80, 0.70, 0.56))[0], [1.05, 1.02, 0.98], wet(at)),
                     rough=lambda at, turn: 1 - 0.45 * np.maximum(hold(at, turn), 0.5 * wet(at)))
    dash += disc(low, low + 0.021, 0.0690, 4, np.array([1.02, 0.96, 0.86]), notches=6, around=72)
    dash += disc(low + 0.021, low + 0.036, 0.0260, 5, np.array([0.95, 0.88, 0.76]), around=28)
    dash += wood.stud([0.0255, 0, low + 0.0285], [1, 0, 0], 0.0045, 0.0020, SPLIT, tint=0.8)
    return parts, dash


# Baskets


def weave(rng, radius, heights, stakes, thick, tint, points=5, swell=0.86):
    """Rods that go before one stake and behind the next, row upon row."""
    parts = []
    for k, z in enumerate(heights):
        q = np.arange(stakes // 2 * points) * TAU / (stakes // 2 * points)
        r = radius(z) + swell * thick * np.cos(0.5 * stakes * q + np.pi * k)
        high = z + 0.0010 * np.sin(2 * q + 1.7 * k) + rng.normal(0, 0.0003, len(q))
        ring = np.stack([-r * np.cos(q), r * np.sin(q), high], axis=1)
        own = thick * rng.uniform(0.88, 1.10)
        tone = np.asarray(tint) * rng.uniform(0.70, 1.18) * [1, rng.uniform(0.94, 1.02), rng.uniform(0.85, 1.05)]
        parts += wood.loop(ring, unit(ring * [1, 1, 0]), 2 * own, 2 * own, HAZEL, (rng.uniform(-0.004, 0.004), 0.05 * k), tone, 1.0, 1.0, 4)
    return parts


def rope(path, up, thick, turns, strands, tint, rng, closed=False, field=HAZEL):
    """Rods twisted round each other along a path."""
    ahead, side, over = wood.frame(path, up)
    t = np.linspace(0, 1, len(path), endpoint=not closed)
    parts = []
    for k in range(strands):
        a = TAU * (k / strands + turns * t)
        own = path + 1.12 * thick * (np.cos(a)[:, None] * side + np.sin(a)[:, None] * over)
        out = np.cos(a)[:, None] * side + np.sin(a)[:, None] * over
        tone = np.asarray(tint) * rng.uniform(0.75, 1.15)
        if closed:
            parts += wood.loop(own, out, 2 * thick, 2 * thick, field, (0, 0.06 * k), tone, 1.0, 1.0, 5)
        else:
            parts += rod(own, thick, field, tone, 6, (0, 0.06 * k), out)
    return parts


def bottom(rng, radius, high, thick, tint, reach=0.0):
    """Eight sticks that cross each other, and rods woven round them from the middle."""
    parts = []
    for k in range(8):
        a, layer = np.pi * k / 8, high + (0.6 if k % 2 else -0.6) * thick
        s = np.linspace(-1, 1, 9)
        path = np.stack([radius * s * np.cos(a), radius * s * np.sin(a), layer + 0 * s], axis=1)
        parts += rod(path, 1.05 * thick, HAZEL, tint * rng.uniform(0.7, 0.95), 6, (0, 0.05 * k))
    n = int((radius - 0.022) / (1.95 * thick))
    for k in range(n):
        r = 0.022 + (radius - 0.022) * k / (n - 1)
        q = np.arange(36) * TAU / 36
        ring = np.stack([-r * np.cos(q), r * np.sin(q), high + 0.95 * thick * np.cos(8 * q + np.pi * k) + reach * (1 - (r / radius) ** 2)], axis=1)
        parts += wood.loop(ring, UP, 1.9 * thick, 1.9 * thick, HAZEL, (0, 0.04 * k), tint * rng.uniform(0.72, 1.15), 1.0, 1.0, 4)
    return parts


OSIER = np.array([1.30, 1.18, 0.98])


def sides(rng, radius, high, rows_, stakes, thick, tint):
    parts = weave(rng, radius, np.linspace(0.010, high - 0.010, rows_), stakes, thick, tint)
    for k in range(stakes):
        a = TAU * k / stakes
        z = np.linspace(0.004, high + 0.002, 8)
        r = radius(z)
        lean = rng.normal(0, 0.012)
        path = np.stack([-r * np.cos(a + lean * z / high), r * np.sin(a + lean * z / high), z], axis=1)
        parts += rod(path, 0.95 * thick, HAZEL, tint * rng.uniform(0.62, 0.95), 6, (0, 0.03 * k), (np.cos(a), -np.sin(a), 0))
    # Its border: the ends of the stakes, bent over and twisted round each other.
    q = np.arange(110) * TAU / 110
    ring = np.stack([-radius(high) * np.cos(q), radius(high) * np.sin(q), 0 * q + high + 0.004], axis=1)
    return parts + rope(ring, UP, 1.02 * thick, 20, 3, tint * 0.95, rng, closed=True)


def basket():
    """An open one that hangs from the arm by its bow."""
    rng = np.random.default_rng(251)
    high, thick = 0.215, 0.0034
    radius = lambda z: 0.128 + 0.062 * np.sin(0.5 * np.pi * np.clip(np.asarray(z) / high, 0, 1)) ** 0.8
    parts = bottom(rng, float(radius(0.0)), 0.009, thick, OSIER, 0.006)
    parts += sides(rng, radius, high, 27, 26, thick, OSIER)
    # The bow is a hazel rod, with thinner ones wound round it.
    t = np.linspace(0, np.pi, 46)
    far = float(radius(high)) + 0.001
    path = np.stack([-far * np.sign(np.cos(t)) * np.abs(np.cos(t)) ** 0.82, 0 * t, high - 0.075 + 0.285 * np.sin(t) ** 0.72], axis=1)
    path[0, 2] = path[-1, 2] = high - 0.115
    parts += rod(path, 0.0072, HAZEL, np.array([1.05, 0.95, 0.80]), 10, (0, 0.05), (0, 1, 0))
    parts += rope(path[3:-3], (0, 1, 0), 0.0030, 6.5, 4, OSIER * 0.9, rng)
    # Where it goes into the side a withy is wound round it and the border.
    for side in (-1, 1):
        s = np.linspace(0, 1, 40)
        a = TAU * 4 * s
        wind = np.stack([side * (far + 0.0150 * np.cos(a)), 0.014 * (2 * s - 1) + 0.0135 * np.sin(0.5 * a), high + 0.004 + 0.0145 * np.sin(a)], axis=1)
        parts += rod(wind, 0.0024, HAZEL, OSIER * 0.8, 6, (0, 0.02), (0, 1, 0))
    return (parts,)


HINGE = (-0.176, 0.270)


def basket_with_lid():
    rng = np.random.default_rng(252)
    high, thick = 0.262, 0.0035
    radius = lambda z: 0.136 + 0.034 * np.sin(np.pi * np.clip(0.10 + 0.62 * np.asarray(z) / high, 0, 1)) ** 0.9 + 0.004 * np.asarray(z) / high
    parts = bottom(rng, float(radius(0.0)), 0.009, thick, OSIER * 0.9, 0.004)
    parts += sides(rng, radius, high, 32, 26, thick, OSIER * 0.92)
    rim = float(radius(high))
    # A small grip on each side.
    for side in (-1, 1):
        t = np.linspace(0, np.pi, 22)
        grip = np.stack([0.052 * np.cos(t), side * (rim - 0.002 + 0.026 * np.sin(t)), high - 0.050 + 0.030 * np.sin(t)], axis=1)
        parts += rope(grip, (0, side, 0.3), 0.0034, 4, 3, OSIER * 0.85, rng)
    # The lid is woven round flat slats, and a little domed.
    lid = []
    dome = lambda r: high + 0.014 + 0.020 * (1 - (np.asarray(r) / rim) ** 2)
    for k in range(8):
        a = np.pi * k / 8
        s = np.linspace(-1, 1, 11)
        r = (rim + 0.002) * s
        path = np.stack([r * np.cos(a), r * np.sin(a), dome(r) + (0.0012 if k % 2 else -0.0012)], axis=1)
        lid += ribbon(path, UP, 0.0130, 0.0030, SPLIT, (0, 0.06 * k), np.array([0.80, 0.66, 0.50]) * rng.uniform(0.85, 1.1), around=8)
    n = 24
    for k in range(n):
        r = 0.026 + (rim - 0.020) * k / (n - 1)
        q = np.arange(48) * TAU / 48
        ring = np.stack([-r * np.cos(q), r * np.sin(q), dome(r) + 0.0036 * np.cos(8 * q + np.pi * k)], axis=1)
        lid += wood.loop(ring, UP, 2.0 * thick, 1.9 * thick, HAZEL, (0, 0.04 * k), OSIER * rng.uniform(0.70, 1.10), 1.0, 1.0, 4)
    q = np.arange(100) * TAU / 100
    ring = np.stack([-(rim + 0.008) * np.cos(q), (rim + 0.008) * np.sin(q), 0 * q + dome(rim) - 0.001], axis=1)
    lid += rope(ring, UP, 0.0032, 17, 3, OSIER * 0.88, rng, closed=True)
    t = np.linspace(0, np.pi, 20)
    lid += rope(np.stack([0.040 * np.cos(t), 0 * t, dome(0.03) + 0.001 + 0.030 * np.sin(t)], axis=1), (0, 1, 0), 0.0030, 3.5, 3, OSIER * 0.85, rng)
    # Two rings of withy hold it at the back, and a loop with a peg in front.
    for y in (-0.045, 0.045):
        a = np.arange(26) * TAU / 26
        ring = np.stack([HINGE[0] + 0.012 * np.cos(a) + 0.5 * y * y / 0.18, y + 0.003 * np.sin(2 * a), HINGE[1] + 0.013 * np.sin(a)], axis=1)
        lid += wood.loop(ring, unit(ring - [HINGE[0], y, HINGE[1]]), 0.0052, 0.0046, HAZEL, (0, 0), OSIER * 0.75, 1.0, 1.0, 7)
    t = np.linspace(0, 1, 18)
    loop = np.stack([rim + 0.012 + 0.008 * np.sin(np.pi * t), 0.012 * np.cos(np.pi * t * 0.98) * (1 - 0.25 * np.sin(np.pi * t)), dome(rim) - 0.052 * np.sin(np.pi * t)], axis=1)
    lid += rod(loop, 0.0022, HAZEL, OSIER * 0.7, 6, (0, 0), (1, 0, 0.1))
    peg = np.stack([np.full(9, rim + 0.0170), np.linspace(-0.034, 0.034, 9), np.full(9, dome(rim) - 0.036)], axis=1)
    parts += rod(peg, np.interp(np.abs(np.linspace(-1, 1, 9)), [0, 0.7, 1], [0.0040, 0.0038, 0.0024]), SPLIT, 0.62, 8, (0, 0.1), (1, 0, 0))
    return parts, lid


# Carrying


ARM, DROP = 0.432, -0.588


def yoke():
    """A beam that was hollowed for the neck and shoulders."""
    rng = np.random.default_rng(261)
    x = np.concatenate([[-0.470, -0.4692, -0.467, -0.462], rows(-0.450, 0.450, 0.0125), [0.462, 0.467, 0.4692, 0.470]])
    far = np.abs(x)
    # Seen from above it goes round the neck, and its arms come forward again.
    y = -0.038 * np.exp(-((far / 0.085) ** 4)) - 0.012 + 0.018 * ease(0.15, 0.45, far)
    wide = np.interp(far, [0, 0.06, 0.12, 0.20, 0.30, 0.42, 0.452, 0.462, 0.470], [0.070, 0.078, 0.112, 0.108, 0.070, 0.046, 0.044, 0.040, 0.030])
    thick = np.interp(far, [0, 0.10, 0.20, 0.32, 0.452, 0.462, 0.470], [0.034, 0.031, 0.030, 0.034, 0.031, 0.028, 0.020])
    z = 0.020 + 0.012 * np.cos(np.pi * np.minimum(far / 0.21, 1)) - 0.020 * ease(0.22, 0.47, far)
    around = 40
    a = np.arange(around) * TAU / around
    c, s = (np.sign(v) * np.abs(v) ** 0.72 for v in (np.cos(a), np.sin(a)))
    cut = 1 + 0.022 * objects.noise(262, len(x), around, (3, 2.5))
    # The way on is +X here, so the ring begins behind and goes over the top.
    ring = np.stack([np.broadcast_to(x[:, None], (len(x), around)), y[:, None] - 0.5 * wide[:, None] * c * cut, z[:, None] + 0.5 * thick[:, None] * s * cut], axis=-1)
    # A hollow below for the shoulders, and a groove round each end for the cord.
    below = np.clip(-s, 0, 1)
    ring[..., 2] += (0.010 * np.exp(-(((far - 0.145) / 0.075) ** 4)))[:, None] * below
    groove = np.exp(-(((far - ARM) / 0.0062) ** 4))
    middle = np.stack([0 * x, y, z], axis=1)
    ring[..., 1:] -= (0.115 * groove)[:, None, None] * (ring[..., 1:] - middle[:, None, 1:])
    turn = 1 - np.abs(2 * np.arange(around + 1) / around - 1)
    uv = wood.on_ash(0.02 + 0.96 * turn, (x + 0.6)[:, None])
    rub = np.maximum(np.exp(-(((far - 0.14) / 0.10) ** 4)), 0.55 * np.exp(-(((far - 0.33) / 0.07) ** 4)))
    colour, rough = wood.worn(rub[:, None] * np.ones(around + 1), 0.0, (0.66, 0.58, 0.48), (0.96, 0.76, 0.52))
    colour = colour * (1 - 0.40 * groove)[:, None, None]
    beam = wood.skin(ring, uv, rough, 1.0)
    beam[0][0][:, 8:11] = colour.reshape(-1, 3)
    for lid, _ in beam[1:]:
        lid[:, 8:11] = [0.60, 0.51, 0.40]
    if (np.cross(*(beam[0][0][beam[0][1][len(beam[0][1]) // 2], :3][k] - beam[0][0][beam[0][1][len(beam[0][1]) // 2][0], :3] for k in (1, 2)))
            @ beam[0][0][beam[0][1][len(beam[0][1]) // 2][0], 4:7]) < 0:  # fmt: skip
        raise ValueError("the beam is inside out")
    out = [beam]
    for side in (-1, 1):
        parts = []
        zz, yy = float(np.interp(ARM, x, z)), float(np.interp(ARM, x, y))
        q = np.arange(30) * TAU / 30
        for k in (-1, 1):
            loop = np.stack([side * ARM + 0.0026 * k + 0.0008 * np.sin(q), yy + 0.0232 * np.cos(q), zz + 0.0172 * np.sin(q)], axis=1)
            parts += wood.loop(loop, unit(loop - [side * ARM, yy, zz]), 0.0056, 0.0056, CORD, (0, 0.01 * k), 0.92, 1.0, 1.0, 8)
        low = zz - 0.017
        s = np.linspace(0, 1, 70)
        hook = DROP + 0.120
        path = np.stack([side * ARM + 0.003 * np.sin(3 * s) * side, yy * (1 - s) ** 2 + 0.002 * np.sin(5 * s), low + (hook - low) * s], axis=1)
        parts += rope(path, (0, 1, 0), 0.0027, 17, 3, np.array([0.95, 0.92, 0.86]), rng, field=CORD)
        for h in (low - 0.006, hook + 0.012):
            knot = np.arange(24) * TAU / 24
            for k in range(3):
                loop = np.stack([side * ARM + (0.0080 + 0.0012 * k) * np.cos(knot), 0.0076 * np.sin(knot) + (yy if h > -0.1 else 0.0), h + 0.0042 * (k - 1) + 0.0030 * np.sin(knot + 2 * k)], axis=1)
                parts += wood.loop(loop, unit(loop - [side * ARM, yy if h > -0.1 else 0.0, h]), 0.0052, 0.0052, CORD, (0, 0.01 * k), 0.88, 1.0, 1.0, 7)
        # The hook is a crook of hazel, cut where a branch leaves the stem.
        t = np.linspace(0, 1, 30)
        turn_ = np.pi * 1.12 * ease(0.42, 1.0, t)
        step = np.stack([side * np.sin(turn_), 0 * t, -np.cos(turn_)], axis=1) * 0.230 / 29
        way = np.concatenate([[[0, 0, 0]], np.cumsum(step[:-1], axis=0)])
        way = way - [way[:, 0][np.argmin(way[:, 2])], 0, way[:, 2].min() - 0.0065]
        shift = np.interp(t, [0, 0.35], [1, 0])[:, None] * np.array([-way[0, 0], 0, 0])
        path = way + shift + [side * ARM, 0, DROP]
        parts += rod(path, np.interp(t, [0, 0.05, 0.5, 0.9, 1], [0.0062, 0.0080, 0.0076, 0.0060, 0.0040]), HAZEL, np.array([1.2, 1.05, 0.85]), 12, (0, 0.05), (0, 1, 0), rough=0.8)
        out.append(parts)
    return tuple(out)


# Edge and blow


def bill_hook():
    """A broad blade with a beak in front, for hedges and faggots."""
    parts = []
    z = np.concatenate([[0.056, 0.064, 0.074, 0.084], rows(0.092, 0.270, 0.0052), rows(0.2735, 0.332, 0.0026), [0.3335, 0.3345, 0.3350]])
    rear = np.interp(z, [0.056, 0.080, 0.100, 0.200, 0.290, 0.320, 0.332, 0.335], [-0.0065, -0.0080, -0.0150, -0.0170, -0.0140, -0.0060, 0.0080, 0.0180])
    edge = np.interp(z, [0.056, 0.074, 0.086, 0.100, 0.150, 0.205, 0.245, 0.270, 0.288, 0.300, 0.308, 0.316, 0.324, 0.331, 0.335],
                     [0.0065, 0.0080, 0.0200, 0.0345, 0.0400, 0.0375, 0.0400, 0.0490, 0.0640, 0.0800, 0.0885, 0.0870, 0.0720, 0.0480, 0.0230])  # fmt: skip
    kernel = np.hanning(7) / np.hanning(7).sum()
    for line in (rear, edge):
        soft = np.convolve(np.pad(line, 3, mode="edge"), kernel, mode="valid")
        line[2:-4] = soft[2:-4]
    thick = np.interp(z, [0.056, 0.080, 0.110, 0.250, 0.320, 0.335], [0.0078, 0.0072, 0.0058, 0.0048, 0.0032, 0.0016])
    share = np.array([0.0, 0.04, 0.22, 0.45, 0.66, 0.82, 0.93, 1.0])
    full = np.array([0.70, 0.96, 1.0, 0.92, 0.74, 0.42, 0.16, 0.03])
    ground = ease(0.080, 0.100, z)[:, None]
    full_ = full * ground + (1 - ground) * np.array([0.8, 1, 1, 1, 1, 1, 1, 0.8])
    dent = 1 + 0.05 * objects.noise(271, len(z), len(share), (2, 4))
    across = rear[:, None] + (edge - rear)[:, None] * share
    # A nick here and there, and the edge has been whetted hollow.
    across[:, -1] -= 0.0007 * np.clip(objects.noise(272, len(z), 1, (1, 2))[:, 0] - 0.8, 0, 2) * ease(0.10, 0.12, z)
    y = 0.5 * thick[:, None] * full_ * dent
    ring = np.concatenate([np.stack([across, y, z[:, None] + 0 * y], axis=-1), np.stack([across, -y, z[:, None] + 0 * y], axis=-1)[:, ::-1]], axis=1)
    columns = ring.shape[1]
    s = np.concatenate([share, share[::-1], share[:1]])
    uv = on_steel(np.concatenate([across, across[:, ::-1], across[:, :1]], axis=1), (z - z[0])[:, None])
    bright = ease(0.70, 0.86, s + 0.03 * objects.noise(273, len(z), columns + 1, (1, 5))) * ground
    cloud = objects.noise(274, len(z), columns + 1, (3, 5))
    colour = mix(np.ones((len(z), columns + 1, 3)) * BLACK * 1.3, RUST, np.clip(0.30 * cloud - 0.02, 0, 0.6))
    colour = mix(colour, [0.80, 0.80, 0.79], bright)
    shells = wood.skin(ring, uv, 1.0 - 0.45 * bright, 1.0, (True, True), end_uv=np.repeat(on_steel(0.0, 0.0)[None], columns + 1, axis=0))
    shells[0][0][:, 8:11] = colour.reshape(-1, 3)
    for lid, _ in shells[1:]:
        lid[:, 8:11] = BLACK
    if outside(shells[0], np.stack([0.5 * (rear + edge), 0 * z, z], axis=1)) < 0:
        shells = [(v, f[:, ::-1]) for v, f in shells]
        for v, _ in shells:
            v[:, 4:7] *= -1
    iron = shells
    # The handle, with a knob at its end that keeps it in the hand, and a ring.
    h = np.concatenate([[-0.082, -0.0812, -0.079, -0.075], rows(-0.068, 0.056, 0.0065), [0.0605, 0.0620]])
    r = np.interp(h, [-0.082, -0.070, -0.054, -0.020, 0.030, 0.044, 0.062], [0.0168, 0.0192, 0.0168, 0.0146, 0.0150, 0.0146, 0.0140])
    hold = lambda at, _: 0.95 * wood.palms(at, (0.082, 0.062))
    parts += wood.pole(bow(h, -0.082, 0.062, 0.0015, 0.0), r, 22, seed=275, start=0.3, squash=0.86, edge=0.004,
                       tint=lambda at, turn: wood.worn(hold(at, turn), 0.15, (0.62, 0.52, 0.42), (0.74, 0.55, 0.36))[0], rough=lambda at, turn: wood.worn(hold(at, turn))[1])
    q = np.arange(26) * TAU / 26
    high = 0.054 + np.array([-0.0085, -0.0080, -0.0060, 0.0050, 0.0074, 0.0080, 0.0080])
    far = np.array([0.0140, 0.0162, 0.0167, 0.0162, 0.0156, 0.0146, 0.0060])
    band = np.stack([-far[:, None] * np.cos(q), 0.88 * far[:, None] * np.sin(q), np.broadcast_to(high[:, None], (7, 26))], axis=-1)
    iron += wood.skin(band, on_steel(0.05 * np.linspace(-1, 1, 27), (high - 0.054)[:, None]), 0.95, mix(BLACK * 1.4, RUST, 0.3), (False, False))
    iron += steeled(wood.stud([0, 0, -0.0818], [0, 0, -1], 0.0044, 0.0022, IRON, (0.02, 0.02), 10, RUST))
    return parts, iron


def outside(shell, middle):
    """More than nothing if the faces of a long thing look away from its middle line."""
    v, f = shell
    p = v[f, :3].astype(float)
    n = np.cross(p[:, 1] - p[:, 0], p[:, 2] - p[:, 0])
    c = p.mean(axis=1)
    line = np.stack([np.interp(c[:, 2], middle[:, 2], middle[:, k]) for k in range(3)], axis=1)
    return float((n * (c - line)).sum())


def mallet():
    """A head of hard wood on a handle that goes through it and is wedged."""
    parts = []
    centre, half = 0.212, 0.083
    x = np.concatenate([[-half, -half + 0.0008, -half + 0.003, -half + 0.008], rows(-half + 0.016, half - 0.016, 0.009), [half - 0.008, half - 0.003, half - 0.0008, half]])
    r = np.interp(np.abs(x), [0, 0.05, half], [0.0500, 0.0492, 0.0455])
    # Blows have pressed both faces, and torn their rims.
    bruise = lambda at, _: np.clip(ease(0.020, 0.0, at) + ease(2 * half - 0.020, 2 * half, at), 0, 1)
    head = wood.pole(np.stack([x, 0 * x, centre + 0 * x], axis=1), r, 34, up=(0, 1, 0), seed=281, start=0.2, edge=0.0065, flats=0.030,
                     tint=lambda at, turn: mix(np.ones((*at.shape, 3)) * [0.62, 0.48, 0.34], [0.86, 0.72, 0.55], 0.8 * bruise(at, turn)), rough=1.0)
    for lid, _ in head[1:]:
        lid[:, 8:11] = [0.92, 0.78, 0.60]
    parts += head
    # Drying has opened it a little along the grain.
    s = np.linspace(0, 1, 14)
    for turn, a, b in ((0.7, -0.080, 0.015), (2.5, -0.02, 0.081), (4.0, -0.082, -0.030), (5.4, 0.012, 0.080)):
        at = a + (b - a) * s
        far = np.interp(np.abs(at), [0, 0.05, half], [0.0500, 0.0492, 0.0462]) + 0.0003
        q = turn + 0.05 * np.sin(6 * s)
        path = np.stack([at, far * np.cos(q), centre + far * np.sin(q)], axis=1)
        parts += wood.strip(path, np.stack([0 * q, np.cos(q), np.sin(q)], axis=1), 0.0024 * np.sin(np.pi * (0.08 + 0.84 * s)), 0.0006, SPLIT, (0, 0), 0.08, around=6)
    top = centre + 0.0555
    z = np.concatenate([[-0.090, -0.0892, -0.087, -0.083], rows(-0.074, top - 0.004, 0.012), [top - 0.0015, top]])
    rr = np.interp(z, [-0.090, -0.070, 0.0, 0.10, centre - 0.05, top], [0.0158, 0.0166, 0.0152, 0.0146, 0.0154, 0.0140])
    hold = lambda at, _: 0.9 * wood.palms(at, (0.090, 0.070))
    parts += wood.pole(bow(z, -0.090, top, 0.0, 0.002), rr, 20, seed=282, start=0.6, squash=1.12, edge=0.003,
                       tint=lambda at, turn: wood.worn(hold(at, turn), 0, (0.66, 0.57, 0.46), (0.88, 0.70, 0.48))[0], rough=lambda at, turn: wood.worn(hold(at, turn))[1])
    wedge = np.stack([[-0.0100, 0, top - 0.002], [0.0100, 0, top - 0.002]]) + np.array([[0, 0.0, 0.0024]])
    parts += wood.strip(np.linspace(*wedge, 6), UP, 0.0042, 0.0046, SPLIT, (0, 0.1), 0.62, corner=0.3, around=8)
    return (parts,)


#: Each model with the layers of its parts.
MODELS = {
    "distaff": (distaff, ("wood", "wool")), "spindle": (spindle, ("wood", "wool", "wool")), "peel": (peel, ("wood",)), "spade": (spade, ("wood", "metal")),
    "churn": (churn, ("wood", "wood")), "basket": (basket, ("wood",)), "basket-lid": (basket_with_lid, ("wood", "wood")),
    "yoke": (yoke, ("wood", "straw", "straw")), "bill-hook": (bill_hook, ("wood", "metal")), "mallet": (mallet, ("wood",)),
}  # fmt: skip


def main():
    folder = Path(sys.argv[-1])
    chart = wood.atlas()
    for name in [name for name in MODELS if name in sys.argv] or MODELS:
        make, layers = MODELS[name]
        parts = make()
        print(f"{name}: {[wood.count(shells) for shells in parts]} triangles")
        surfaces = []
        for k, (layer, shells) in enumerate(zip(layers, parts, strict=True)):
            for v, _ in shells:
                v[:, 8:11] = np.minimum(v[:, 8:11], MOST)
            own = chart if k == 0 else {"wool": fleece, "metal": steel}[layer]() if k == 1 and layer in ("wool", "metal") else None
            surfaces.append((layer, own, wood.packed(shells)))
        objects.write(folder / f"{name}.bin", surfaces)


if __name__ == "__main__":
    main()
