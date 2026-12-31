"""What a steward sits on and counts on when he holds his court, for the living
village: a folding stool and a table with a checked cloth and counters.

    blender.exe -b --factory-startup -P tools/blender/court.py -- [NAME ...] fixtures/life

Both stand on the ground with the origin below their middle. He sits on the stool
as he likes, for it is the same from both sides, and at the table with his back to
-Y. The counters lie so that he reads them from there.

Measures and sources stand in docs/history/story-things.md.
"""
from pathlib import Path
import sys

import numpy as np

sys.path.insert(0, str(Path(__file__).parent))
import farm_wood as wood  # noqa: E402
import objects  # noqa: E402
import sack  # noqa: E402
from farm_wood import IRON, LEATHER, SPLIT, TAU, unit  # noqa: E402
from hewn import ease, mix  # noqa: E402
from house_tools import carved, ribbon, rod, rows, straight  # noqa: E402

OAK = np.array([0.40, 0.33, 0.25])


def moved(shells, turn=None, by=(0.0, 0.0, 0.0)):
    for v, _ in shells:
        if turn is not None:
            v[:, :3], v[:, 4:7] = v[:, :3] @ np.transpose(turn), v[:, 4:7] @ np.transpose(turn)
        v[:, :3] += by
    return shells


def about(axis, angle):
    axis = unit(np.asarray(axis, dtype=float))
    k = np.array([[0, -axis[2], axis[1]], [axis[2], 0, -axis[0]], [-axis[1], axis[0], 0]])
    return np.eye(3) + np.sin(angle) * k + (1 - np.cos(angle)) * k @ k


def hide(u, v, at=(0.0, 0.0)):
    """Leather is short on the chart, so it goes there and back both ways."""
    return wood.on(LEATHER, wood.back(np.asarray(u) + at[0], 0.0345), wood.back(np.asarray(v) + at[1], 0.132))


def stool():
    """Two pairs of crossed legs on a pin, joined by four rails, with a sling of
    leather nailed over the upper two."""
    high, wide, deep = 0.455, 0.400, 0.385  # to the top of the rails, between them, and from front to back
    parts = []
    foot = 0.5 * 0.430
    lean = np.arctan2(0.5 * wide + foot, high - 0.03)
    long = (high - 0.03) / np.cos(lean)
    for side in (-1, 1):
        for way in (-1, 1):
            z = np.concatenate([[0, 0.0008, 0.003, 0.008], rows(0.03, long - 0.02, 0.030), [long - 0.008, long - 0.003, long - 0.0008, long]])
            ends = np.interp(z, [0, 0.0008, 0.003, 0.008, long - 0.008, long - 0.003, long - 0.0008, long], [0.86, 0.94, 0.99, 1, 1, 0.99, 0.94, 0.86])
            swell = 0.041 + 0.013 * np.exp(-(((z - 0.5 * long) / 0.055) ** 2)) + 0.006 * np.exp(-(((z - 0.02) / 0.04) ** 2))
            hands = lambda at, across: 0.65 * ease(0.72 * long, long, at)
            tint = lambda at, across, front: mix(np.ones((*at.shape, 3)) * OAK * 1.10, OAK * [1.45, 1.35, 1.2], hands(at, across)) * (1 - 0.35 * ease(0.06, 0.0, at))[..., None]
            leg = carved(z, swell * ends, 0.0235 * ends, corner=0.42, tint=tint, rough=lambda at, across: 1 - 0.3 * hands(at, across), seed=921 + side + 3 * way, around=28, dents=0.012, start=0.15 * way)
            # The broad side of a leg looks to the front, and it leans to the left or right.
            turn = np.stack([[0, 1.0, 0], [way * np.cos(lean), 0, -np.sin(lean)], [way * np.sin(lean), 0, np.cos(lean)]], axis=1)
            if np.linalg.det(turn) < 0:
                turn[:, 0] *= -1
            # One pair stands just inside of the other.
            out = side * (0.5 * deep - (0.012 if way > 0 else 0.037))
            parts += moved(leg, turn, (-way * foot, out, 0.0))
        # The pin through both, with a washer and its end beaten over.
        cross = high * foot / (foot + 0.5 * wide) - 0.012
        y = side * 0.5 * deep
        for r, thick, tone in ((0.0125, 0.0016, 1.2), (0.0062, 0.0042, 1.6)):
            parts += wood.stud((0.0, y + side * 0.0004, cross), (0, side, 0), r, thick, IRON, (0.03, 0.02), around=14, tint=tone)
    for way in (-1, 1):
        y = np.concatenate([[-0.5 * deep - 0.020, -0.5 * deep - 0.019], rows(-0.5 * deep, 0.5 * deep, 0.032), [0.5 * deep + 0.019, 0.5 * deep + 0.020]])
        for x, z, r in ((way * 0.5 * wide, high - 0.018, 0.0165), (way * foot * 0.93, 0.045, 0.0125)):
            line = np.stack([x + 0.0015 * np.sin(9 * y), y, z + 0 * y], axis=1)
            grip = lambda at, turn: 0.25 + 0 * at
            parts += wood.pole(line, r, 16, up=(0, 0, 1), seed=930 + way, start=0.5 * way, edge=0.002, flats=0.02,
                               tint=lambda at, turn: wood.worn(grip(at, turn))[0] * [0.86, 0.80, 0.74], rough=0.9)  # fmt: skip
    # The seat hangs down a little and has taken the shape of whoever sat on it.
    n, m = 61, 27
    s = np.linspace(-1, 1, n)
    v = np.linspace(-1, 1, m)
    across, along = np.meshgrid(s, v, indexing="ij")
    reach = 0.5 * wide + 0.0185
    x = reach * across
    u = np.clip(np.abs(x) / (0.5 * wide), 0, 1)
    sag = 0.044 * (1 - u**2) + 0.016 * np.exp(-((x / 0.09) ** 2) - ((0.165 * along) / 0.11) ** 2)
    top = high - 0.0005 - sag + 0.0022 * objects.noise(941, n, m, (8, 5)) * (1 - u**4)
    round_ = np.maximum(np.abs(x) - 0.5 * wide, 0) / 0.0185
    top = np.where(np.abs(x) > 0.5 * wide, high + 0.0005 - 0.0185 * (1 - np.sqrt(np.clip(1 - round_**2, 0, 1))), top)
    y = 0.165 * along * (1 - 0.05 * (1 - u**2))
    p = np.stack([x, y, top], axis=-1)
    # Down round the rail on both sides.
    tail = np.linspace(0.006, 0.030, 4)
    for end in (0, -1):
        more = np.stack([np.repeat(p[end, None, :, 0], 4, axis=0) - np.sign(p[end, 0, 0]) * 0.10 * tail[:, None], np.repeat(p[end, None, :, 1], 4, axis=0), p[end, None, :, 2] - tail[:, None]], axis=-1)
        p = np.concatenate([more[::-1], p]) if end == 0 else np.concatenate([p, more])
    parts += leathern(p, 0.0032, 943)
    for way in (-1, 1):
        for at in np.linspace(-0.145, 0.145, 8):
            parts += wood.stud((way * (0.5 * wide + 0.0180), at, high - 0.027), (way, 0, 0.1), 0.0052, 0.0030, IRON, (0.02, -0.02), around=10, tint=(1.98, 1.75, 1.15))
    # The feet stand on their edge.
    return [("wood", wood.atlas(), moved(parts, None, (0, 0, 0.010)))]


def leathern(p, thick, seed):
    """A hide over the places p, with its edges turned round."""
    n, m, _ = p.shape
    out = unit(np.cross(np.gradient(p, axis=1), np.gradient(p, axis=0)))
    out *= np.sign(out[n // 2, m // 2, 2])
    a, b = p + 0.5 * thick * out, p - 0.5 * thick * out
    edge = lambda k: p[:, k : k + 1] + (p[:, k : k + 1] - p[:, 1 if k == 0 else m - 2][:, None]) * 0.10
    ring = np.concatenate([a, edge(m - 1), b[:, ::-1], edge(0)], axis=1)
    run = np.append(0, np.cumsum(np.linalg.norm(np.diff(p[:, m // 2], axis=0), axis=1)))
    far = np.append(0, np.cumsum(np.linalg.norm(np.diff(p[n // 2], axis=0), axis=1)))
    wide = np.concatenate([far, [far[-1]], far[::-1], [0.0], [0.0]])
    uv = hide(run[:, None], wide[None], (0.011, 0.02))
    cloud = objects.noise(seed, n, ring.shape[1] + 1, (9, 6))
    cloud[:, -1] = cloud[:, 0]
    rub = np.exp(-(((np.append(ring[..., 0], ring[:, :1, 0], axis=1)) / 0.15) ** 2))
    tint = mix(np.ones((n, ring.shape[1] + 1, 3)) * [0.78, 0.66, 0.58], [1.12, 1.00, 0.86], 0.7 * rub) * (1 + 0.10 * cloud)[..., None]
    shells = wood.outward(wood.skin(ring, uv, 1 - 0.25 * rub, 1.0, (True, True), end_uv=np.repeat(hide(0.0, 0.0)[None], ring.shape[1] + 1, axis=0)))
    shells[0][0][:, 8:11] = tint.reshape(-1, 3)
    for lid, _ in shells[1:]:
        lid[:, 8:11] = [0.7, 0.6, 0.5]
    return shells


# The table

TOP, WIDE, DEEP, HANG = 0.745, 1.10, 0.66, 0.235
SQUARE = 0.055


def cover(x, y):
    """Where a point of the cloth comes to lie. x and y are metres on the flat cloth
    from its middle."""
    bx, by = 0.5 * WIDE + 0.004, 0.5 * DEEP + 0.004
    ox, oy = np.maximum(np.abs(x) - bx, 0), np.maximum(np.abs(y) - by, 0)
    round_ = 0.011  # it goes over the edge in a bend
    q = 0.5 * np.pi * round_
    ex, ey = np.clip(ox / q, 0, 1), np.clip(oy / q, 0, 1)
    down = np.hypot(np.maximum(ox - q, 0), np.maximum(oy - q, 0))
    px = np.sign(x) * (np.minimum(np.abs(x), bx) + round_ * np.sin(0.5 * np.pi * ex))
    py = np.sign(y) * (np.minimum(np.abs(y), by) + round_ * np.sin(0.5 * np.pi * ey))
    pz = TOP + 0.0016 - round_ * (1 - np.cos(0.5 * np.pi * np.maximum(ex, ey))) - down
    # It hangs in folds which grow towards its hem, and at the corners in a deep one.
    t = np.clip(down / HANG, 0, 1.2)
    fx = 0.016 * np.sin(x / 0.062 + 1.2) + 0.010 * np.sin(x / 0.029 + 0.4)
    fy = 0.015 * np.sin(y / 0.058 + 0.3) + 0.010 * np.sin(y / 0.027 + 2.0)
    corner = np.clip(np.minimum(ox, oy) / (0.55 * HANG), 0, 1)
    long = oy >= ox
    push_y = np.where(oy > 0, t * (0.012 + fx) * (1 - corner), 0)
    push_x = np.where(ox > 0, t * (0.012 + fy) * (1 - corner), 0)
    # At a corner both sides meet in a fold that points outwards.
    fold = 0.105 * np.sin(np.pi * np.clip(corner, 0, 1) * 0.5) * np.minimum(t * 1.6, 1)
    px = px + np.sign(x) * (np.where(long, 0.35, 1.0) * push_x + fold * 0.62)
    py = py + np.sign(y) * (np.where(long, 1.0, 0.35) * push_y + fold * 0.62)
    # Nobody has pulled it straight.
    pz = pz + 0.0011 * (np.sin(7 * x + 9 * y + 1) + np.sin(17 * x - 11 * y)) * (down <= 0) * np.minimum(ex == 0, ey == 0) + 0.0011 * (down <= 0)
    return np.stack([px, py, pz], axis=-1)


def cloth():
    """Woven in squares, dark and light. Each square has points of its own, so that
    its edge is as sharp as a thread."""
    nx, ny = 28, 20
    step = 0.0004
    tile = sack.SIDE / 4 * sack.THREAD * 0.42  # finer yarn than that of a sack
    xs, ys = (np.arange(n + 1) * SQUARE - 0.5 * n * SQUARE for n in (nx, ny))
    fine = 6
    vertices, faces, start = [], [], 0
    t = np.linspace(0, 1, fine)
    i, j = np.meshgrid(np.arange(fine - 1), np.arange(fine - 1), indexing="ij")
    a, b, c, d = i * fine + j, i * fine + j + 1, (i + 1) * fine + j + 1, (i + 1) * fine + j
    quads = np.stack([a, d, c, a, c, b], axis=-1).reshape(-1, 3)
    rng = np.random.default_rng(951)
    for side in (1, -1):
        for kx in range(nx):
            for ky in range(ny):
                # Nobody sees the cloth from below where it lies on the boards.
                if side < 0 and max(abs(xs[kx]), abs(xs[kx + 1])) < 0.5 * WIDE and max(abs(ys[ky]), abs(ys[ky + 1])) < 0.5 * DEEP:
                    continue
                x, y = np.meshgrid(xs[kx] + SQUARE * t, ys[ky] + SQUARE * t, indexing="ij")
                p = cover(x, y)
                n = np.cross(cover(x + step, y) - cover(x - step, y), cover(x, y + step) - cover(x, y - step))
                # Where a fold is as sharp as a knife the cloth looks straight out.
                sharp = np.linalg.norm(n, axis=-1) < 1e-9
                n[sharp] = np.stack([x, y, 0 * x], axis=-1)[sharp]
                n = unit(n)
                v = np.zeros((fine * fine, 16))
                v[:, :3] = (p + 0.0007 * side * n).reshape(-1, 3)
                v[:, 4:7] = side * n.reshape(-1, 3)
                v[:, 3], v[:, 7], v[:, 14] = 1.0, 0.04, -1
                dark = (kx + ky) % 2 == 0
                tone = np.array([0.100, 0.094, 0.088]) if dark else np.array([0.98, 0.93, 0.83])
                # Hands and ink have been on it.
                spot = 1 - 0.16 * np.exp(-((x / 0.36) ** 2 + ((y + 0.20) / 0.16) ** 2)) + 0.05 * np.sin(5 * x + 7 * y) * np.sin(11 * x - 4 * y)
                v[:, 8:11] = tone * rng.uniform(0.97, 1.03) * spot.reshape(-1, 1)
                v[:, 12:14] = np.stack([x.ravel() / tile, y.ravel() / tile], axis=1)
                vertices.append(v)
                faces.append((quads if side > 0 else quads[:, ::-1]) + start)
                start += len(v)
    # The hem closes it at the edge.
    count = 200
    corners = np.array([(xs[0], ys[0]), (xs[-1], ys[0]), (xs[-1], ys[-1]), (xs[0], ys[-1])])
    shells = [(np.vstack(vertices), np.vstack(faces).astype("<u4"))]
    for k in range(4):
        s = np.linspace(0, 1, count)[:, None]
        line = corners[k] + (corners[(k + 1) % 4] - corners[k]) * s
        path = cover(line[:, 0], line[:, 1])
        far = np.linalg.norm(line - line[0], axis=1)
        q = np.arange(6) * TAU / 6
        _, side, up = wood.frame(path, (0.3, 0.4, 0.87))
        rings = path[:, None] + 0.0014 * (np.cos(q)[:, None] * side[:, None] + np.sin(q)[:, None] * up[:, None])
        uv = np.stack(np.broadcast_arrays(np.arange(7) * 0.004 / tile, far[:, None] / tile), axis=-1)
        shells += wood.outward(wood.skin(rings, uv, 1.0, (0.80, 0.75, 0.66), (False, False)))
    return shells


def pence(middle, z, rng, tone):
    """One counter of latten, 23 mm across, struck on both sides."""
    r = 0.0117 * rng.uniform(0.96, 1.04)
    q = np.arange(20) * TAU / 20
    line = np.array([(0.0, 0.0013), (0.35, 0.00125), (0.42, 0.00145), (0.50, 0.00120), (0.76, 0.00125), (0.84, 0.00155), (0.95, 0.00135), (1.0, 0.0009), (0.99, 0.0002)])
    rr = np.maximum(line[:, :1], 1e-3) * r
    tilt = rng.normal(0, 0.012, 2)
    x, y = rr * np.cos(q), rr * np.sin(q)
    rings = np.stack([middle[0] + x, middle[1] + y, z + line[:, 1:] + tilt[0] * x + tilt[1] * y], axis=-1)
    turn = np.append(q, TAU)
    uv = wood.on(IRON, 0.02 + rr * np.cos(turn), 0.015 + rr * np.sin(turn))
    return wood.outward(wood.skin(rings, uv, 0.72, tone, (False, True), end_uv=uv[-1]))


def table():
    rng = np.random.default_rng(961)
    parts = []
    # Three boards on two trestles. Little of them is seen below the cloth.
    for k in range(3):
        long = rows(0, WIDE, 0.10)
        z = np.concatenate([[0, 0.001, 0.004], long[1:-1], [WIDE - 0.004, WIDE - 0.001, WIDE]])
        ends = np.interp(z, [0, 0.001, 0.004, WIDE - 0.004, WIDE - 0.001, WIDE], [0.985, 0.996, 1, 1, 0.996, 0.985])
        plank = carved(z, DEEP / 3 * 0.992 * ends, 0.028 * ends, corner=0.16, tint=OAK * rng.uniform(0.9, 1.1), seed=962 + k, around=28, dents=0.006, start=0.3 * k)
        turn = np.stack([[0, 0, 1.0], [0, 1.0, 0], [-1.0, 0, 0]], axis=1)
        parts += moved(plank, turn, (0.5 * WIDE, (k - 1) * DEEP / 3, TOP - 0.0145))
    for way in (-1, 1):
        x = way * 0.375
        beam = rows(-0.29, 0.29, 0.058)
        parts += moved(carved(beam + 0.29, 0.062, 0.050, corner=0.25, tint=OAK * 0.95, seed=971 + way, around=24, dents=0.01),
                       np.stack([[1.0, 0, 0], [0, 0, 1.0], [0, -1.0, 0]], axis=1), (x, 0.29, TOP - 0.060))  # fmt: skip
        for side in (-1, 1):
            for lean in (-1, 1):
                top, foot = np.array([x + lean * 0.006, side * 0.21, TOP - 0.070]), np.array([x + lean * 0.135, side * 0.265, 0.0])
                t = np.linspace(0, 1, 12)[:, None]
                parts += wood.pole(foot + (top - foot) * t, np.interp(t[:, 0], [0, 1], [0.0165, 0.0205]), 14, up=(1, 0, 0), seed=975 + lean + 3 * side,
                                   start=0.2 * side, edge=0.003, flats=0.03, tint=OAK * [1.3, 1.25, 1.2])  # fmt: skip
        for side in (-1, 1):
            y = side * 0.247
            parts += rod(np.stack([x + np.linspace(-0.093, 0.093, 6), np.full(6, y), np.full(6, 0.235)], axis=1), 0.0105, wood.HAZEL, 0.9, 9)
    # Counters: a heap, two piles and the sum that lies in lines of units, scores and hundreds.
    base = TOP + 0.0042
    brass = np.array([1.98, 1.55, 0.62])
    lay = lambda x, y, z=0.0: pence((x, y), base + z, rng, brass * rng.uniform(0.72, 1.0))
    for line, (y, each) in enumerate(((-0.165, 6), (-0.110, 3), (-0.055, 9), (0.0, 1))):
        for k in range(each):
            parts += lay(-0.12 + 0.0262 * k + rng.normal(0, 0.0012), y + rng.normal(0, 0.0016) + 0.0 * line)
    for x, y, high in ((0.31, -0.06, 8), (0.342, -0.052, 5), (0.318, -0.018, 6)):
        for k in range(high):
            parts += lay(x + rng.normal(0, 0.0010), y + rng.normal(0, 0.0010), 0.00150 * k)
    for x, y, z in ((0.300, -0.135, 0), (0.322, -0.126, 0), (0.345, -0.140, 0), (0.311, -0.158, 0), (0.335, -0.162, 0), (0.322, -0.142, 0.0016), (0.364, -0.120, 0), (0.281, -0.166, 0)):
        parts += lay(x, y, z)
    parts += inkhorn((-0.36, 0.13, base))
    return [("linen", sack.weave(), cloth()), ("wood", wood.atlas(), parts)]


def inkhorn(at):
    """The tip of a horn in a round foot of wood, and two goose quills in it."""
    parts = []
    z = np.array([0.0, 0.0008, 0.004, 0.012, 0.0165, 0.0180, 0.0185])
    r = np.array([0.031, 0.0325, 0.0330, 0.0310, 0.0250, 0.0205, 0.0190])
    parts += wood.pole(straight(z), r, 28, seed=981, edge=0, tint=OAK * 1.1, flats=0.004)
    z = np.concatenate([np.linspace(0.010, 0.070, 9), [0.0715, 0.0715, 0.069, 0.060]])
    r = np.concatenate([np.linspace(0.0125, 0.0188, 9), [0.0182, 0.0160, 0.0158, 0.0150]])
    q = np.arange(28) * TAU / 28
    rings = np.stack([r[:, None] * np.cos(q), r[:, None] * np.sin(q), np.broadcast_to(z[:, None], (len(z), 28))], axis=-1)
    fold = 0.0255 * (1 - 2 * np.abs(2 * np.arange(29) / 28 - 1))
    parts += wood.outward(wood.skin(rings, wood.on(wood.HORN, fold, (z - 0.04)[:, None]), 1.0, 1.25, (False, True), end_uv=np.repeat(wood.on(wood.HORN, 0, 0)[None], 29, axis=0)))
    parts[-1][0][:, 8:11] = 0.10
    for turn, lean, long in ((0.7, 0.42, 0.215), (2.5, 0.50, 0.200)):
        out = np.array([np.cos(turn), np.sin(turn), 0.0])
        t = np.linspace(0, 1, 16)
        path = np.outer(-0.008 + (0.006 + long * np.sin(lean)) * t + 0.014 * t**2, out) + np.outer(0.030 + long * np.cos(lean) * t, [0, 0, 1.0])
        parts += rod(path, np.interp(t, [0, 0.35, 1], [0.0021, 0.0019, 0.0007]), SPLIT, (1.35, 1.40, 1.45), 7, (0, 0.05), (0.2, 0.1, 1.0))
        # The vane is cut short on one side.
        s = np.linspace(0.30, 1.0, 14)
        line = np.stack([np.interp(s, t, path[:, i]) for i in range(3)], axis=1)
        side = unit(np.cross(out, [0, 0, 1.0]))
        for way, wide in ((1, 0.0085), (-1, 0.0046)):
            half = wide * np.interp(s, [0.30, 0.38, 0.85, 1.0], [0.25, 1.0, 0.9, 0.15])
            parts += ribbon(line + np.outer(way * half * 0.95, side), unit(np.cross(np.gradient(line, axis=0), side)), 2 * half, 0.0006, SPLIT, (0, -0.05), (1.25, 1.27, 1.28), around=6)
    return moved(parts, None, at)


MODELS = {"folding-stool": stool, "court-table": table}


def main():
    folder = Path(sys.argv[-1])
    for name in [name for name in MODELS if name in sys.argv] or MODELS:
        surfaces = [(layer, chart, wood.packed(shells)) for layer, chart, shells in MODELS[name]()]
        objects.write(folder / f"{name}.bin", surfaces)


if __name__ == "__main__":
    main()
