"""Herbs that he picks, wild fruit on its stalks, and bunches that hang to dry.

    blender.exe tools/blender/herbs.py fixtures/life yarrow-1 waybread-bunch

A plant stands with its root at the origin and has two surfaces: what he takes,
and what stays in the ground. Broad leaves that he takes follow one by one. A
bunch has its knot at the origin and its heads along +Z, and four surfaces:
green, limp, dry, and the loop it hangs by.
Fruit hangs from the origin with +Y away from the bush. Sizes and habit follow
the photographs listed in docs/history/herbs.md (E). Every single plant is
made up (C).
"""
from pathlib import Path
import sys

import numpy as np

import objects

TAU = 2 * np.pi
GOLDEN = 2.39996
UP = np.array([0.0, 0.0, 1.0])
# Bands of the chart, from the first row to the last one. A leaf runs from its
# foot at the left to its tip, and a stem goes on beyond the right edge.
LEAF, BACK, STEM = (0.02, 0.40), (0.44, 0.58), (0.62, 0.76)
# Small things take their colour from the vertex and lie on a plain cell.
PETAL, CORN = (0.125, 0.885), (0.375, 0.885)
THROUGH = 0.27


def unit(v):
    return v / np.maximum(np.linalg.norm(v, axis=-1, keepdims=True), 1e-12)


def smooth(a, b, x):
    t = np.clip((x - a) / (b - a), 0, 1)
    return t * t * (3 - 2 * t)


def mix(a, b, t):
    return np.asarray(a) + (np.asarray(b) - np.asarray(a)) * np.asarray(t)[..., None]


def heading(angle, rise=0.0):
    """A direction at this angle round the stem and so far above the ground."""
    angle, rise = np.broadcast_arrays(angle, rise)
    c = np.cos(rise)
    return np.stack([np.cos(angle) * c, np.sin(angle) * c, np.sin(rise)], axis=-1)


# --- surfaces ---------------------------------------------------------------


def pack(points, normals, uv, faces, tint, rough=1.0, spec=0.04):
    v = np.zeros((len(points), 16), dtype="<f4")
    v[:, :3], v[:, 3], v[:, 4:7], v[:, 7] = points, rough, unit(normals), spec
    v[:, 8:11], v[:, 12:14], v[:, 14] = tint, uv, -1
    return v, np.asarray(faces, dtype="<u4")


def sheet(points, uv, tint, rough=1.0, spec=0.04):
    """A skin through rows of points. It looks to where the rows turn left."""
    rows, across, _ = points.shape
    a = (np.arange(rows - 1)[:, None] * across + np.arange(across - 1)).ravel()
    faces = np.concatenate([np.stack([a, a + 1, a + across + 1], 1),
                            np.stack([a, a + across + 1, a + across], 1)])  # fmt: skip
    normals = np.cross(np.gradient(points, axis=1), np.gradient(points, axis=0))
    tint = np.broadcast_to(tint, points.shape)
    flat = [x.reshape(-1, x.shape[-1]) for x in (points, normals, uv, tint)]
    return pack(flat[0], flat[1], flat[2], faces, flat[3], rough, spec)


def carried(line, first=None):
    """Two directions across a line, turned as little as it allows."""
    ahead = unit(np.gradient(line, axis=0))
    first = np.array([1.0, 0.0, 0.0]) if first is None else first
    if abs(ahead[0] @ unit(first)) > 0.95:
        first = np.array([0.0, 1.0, 0.0])
    across = []
    for d in ahead:
        first = unit(first - d * (first @ d))
        across.append(first)
    across = np.array(across)
    return ahead, across, np.cross(ahead, across)


def tube(line, radius, tint, sides=5, shape=None, long=0.12, ends=(True, True), rough=1.0):
    """A stem along a line. shape gives ridges, one factor for each side."""
    line = np.asarray(line, dtype=float)
    rows = len(line)
    ahead, across, up = carried(line)
    turn = np.arange(sides + 1) * TAU / sides
    ring = np.cos(turn)[None, :, None] * across[:, None] + np.sin(turn)[None, :, None] * up[:, None]
    ridge = np.ones(sides) if shape is None else np.asarray(shape)
    radius = np.broadcast_to(radius, rows)
    points = line[:, None] + ring * radius[:, None, None] * np.append(ridge, ridge[0])[None, :, None]
    way = np.append(0, np.cumsum(np.linalg.norm(np.diff(line, axis=0), axis=1))) / long
    v = STEM[0] + (STEM[1] - STEM[0]) * np.abs(1 - 2 * np.arange(sides + 1) / sides)
    uv = np.stack(np.broadcast_arrays(way[:, None], v[None]), axis=2)
    tint = np.broadcast_to(np.asarray(tint, dtype=float), (rows, 3))
    done = [sheet(points, uv, tint[:, None], rough)]
    # The skin is closed, so both edges of it share a normal.
    v0 = done[0][0].reshape(rows, sides + 1, 16)
    v0[:, :, 4:7] = ring
    for k, side in ((0, -1), (rows - 1, 1)):
        if ends[side > 0]:
            rim = np.vstack([points[k, :sides], line[k]])
            i = np.arange(sides)
            face = np.stack([i, (i + 1) % sides, np.full(sides, sides)][:: side], 1)
            at = np.tile(CORN, (sides + 1, 1))
            done.append(pack(rim, np.tile(side * ahead[k], (sides + 1, 1)), at, face, tint[k] * 1.5))
    return done


def blade(line, side, width, across, tint, band=LEAF, fold=0.0, cup=0.0, wave=None, rough=1.0,
          lift=0.0):  # fmt: skip
    """A leaf along its rib. side points to its left and width is half its
    breadth on the left and on the right, in rows. A fold raises both halves."""
    rows = len(line)
    s = np.linspace(1, -1, across)
    ahead = unit(np.gradient(line, axis=0))
    side = unit(side - ahead * np.sum(side * ahead, axis=1, keepdims=True))
    up = np.cross(ahead, side)
    width = np.asarray(width, dtype=float)
    half = np.where(s[None] > 0, width[:, :1], width[:, 1:])
    out = half * s[None]
    rise = fold * np.abs(out) + cup * out**2 / np.maximum(half, 1e-6)
    if wave is not None:
        rise = rise + wave * np.abs(s[None]) ** 2
    points = line[:, None] + side[:, None] * out[:, :, None] + up[:, None] * (rise + lift)[:, :, None]
    t = np.linspace(0.01, 0.99, rows)
    v = band[0] + (band[1] - band[0]) * (1 - s) / 2
    uv = np.stack(np.broadcast_arrays(t[:, None], v[None]), axis=2)
    tint = np.asarray(tint, dtype=float)
    return sheet(points, uv, tint[:, None] if tint.ndim == 2 else tint, rough)


def scatter(form, places, frames, sizes, tint, rough=1.0, spec=0.04):
    """One small form in many places. frames holds its axes in rows."""
    points, normals, faces, share, cell = form
    n, m = len(places), len(points)
    sizes = np.broadcast_to(np.asarray(sizes, dtype=float).reshape(n if np.ndim(sizes) else 1, -1),
                            (n, 3))  # fmt: skip
    p = np.einsum("mk,nk,nkx->nmx", points, sizes, frames) + places[:, None]
    q = np.einsum("mk,nk,nkx->nmx", normals, 1 / sizes, frames)
    # share says which of the colours of one place each corner has.
    colour = np.broadcast_to(tint, (n, *np.shape(tint)[-2:]))[:, share]
    f = faces[None] + (np.arange(n) * m)[:, None, None]
    uv = np.tile(np.broadcast_to(np.asarray(cell, dtype=float), (m, 2)), (n, 1))
    return pack(p.reshape(-1, 3), q.reshape(-1, 3), uv, f.reshape(-1, 3), colour.reshape(-1, 3),
                rough, spec)  # fmt: skip


def standing(ahead, turn):
    """Axes of small things whose third one looks ahead."""
    ahead = unit(np.asarray(ahead, dtype=float))
    first = np.where(np.abs(ahead[:, 2:]) > 0.9, [[1.0, 0, 0]], [[0, 0, 1.0]])
    x = unit(np.cross(first, ahead))
    y = np.cross(ahead, x)
    c, s = np.cos(turn)[:, None], np.sin(turn)[:, None]
    return np.stack([c * x + s * y, c * y - s * x, ahead], axis=1)


def ball(rings, sides, crown=False):
    """A round berry. Its stalk comes to the lower end of the third axis."""
    a = np.linspace(-np.pi / 2, np.pi / 2, rings + 2)[1:-1]
    turn = np.arange(sides) * TAU / sides
    p = [[0, 0, -1.0]]
    p += [[np.cos(b) * np.cos(t), np.cos(b) * np.sin(t), np.sin(b)] for b in a for t in turn]
    p += [[0, 0, 1.0]]
    k, faces = np.arange(sides), []
    n = (k + 1) % sides
    faces.append(np.stack([np.zeros_like(k), 1 + n, 1 + k], 1))
    for r in range(rings - 1):
        a0, b0 = 1 + r * sides, 1 + (r + 1) * sides
        faces += [np.stack([a0 + k, a0 + n, b0 + n], 1), np.stack([a0 + k, b0 + n, b0 + k], 1)]
    top = 1 + rings * sides
    faces.append(np.stack([np.full(sides, top), top - sides + k, top - sides + n], 1))
    p = np.array(p)
    share = np.zeros(len(p), dtype=int)
    if crown:
        share[-1] = 1
    return p, p.copy(), np.concatenate(faces), share, CORN


# --- charts -----------------------------------------------------------------


def srgb(linear):
    x = np.clip(linear, 0, 1)
    return 255 * np.where(x < 0.0031308, 12.92 * x, 1.055 * x ** (1 / 2.4) - 0.055)


def paper(seed, veins, size=256):
    """The chart of a species: veins of a leaf, ribs of a stem, plain cells.
    Its colours are shares of the colour that each vertex has."""
    y, x = np.meshgrid((np.arange(size) + 0.5) / size, (np.arange(size) + 0.5) / size, indexing="ij")
    tone, high, warm, through = (np.full((size, size), v) for v in (1.0, 0.0, 0.0, 0.0))
    rough, fine = np.full((size, size), 0.58), size / 512
    cloud = objects.noise(seed, size, size, (30 * fine, 14 * fine))
    grain = objects.noise(seed + 1, size, size, (2.2 * fine, 2.2 * fine))
    for k, (low, top) in enumerate((LEAF, BACK)):
        within = (y > low - 0.02) & (y < top + 0.02)
        s = np.clip((y - low) / (top - low) * 2 - 1, -1, 1)
        rib = veins(np.where(within, x, 0), np.where(within, s, 0))
        # A leaf bulges between its veins.
        value = 1 + 0.10 * cloud + 0.05 * grain + 0.42 * rib
        tone[within] = value[within]
        warm[within] = (0.35 * rib + 0.10 * cloud)[within]
        relief = (0.9 if k == 0 else -0.9) * -rib * 2.4 + 0.35 * cloud + 0.16 * grain
        high[within] = relief[within]
        rough[within] = (0.52 + 0.05 * grain + 0.05 * rib)[within] + 0.2 * k
        through[within] = THROUGH
    within = (y > STEM[0] - 0.02) & (y < STEM[1] + 0.02)
    ribs = np.sin((y - STEM[0]) / (STEM[1] - STEM[0]) * TAU * 3.5)
    fibre = objects.noise(seed + 2, size, size, (40 * fine, 1.6 * fine))
    tone[within] = (1 + 0.11 * ribs + 0.08 * fibre + 0.05 * grain)[within]
    high[within] = (1.1 * ribs + 0.25 * fibre)[within]
    rough[within] = 0.66
    cells = y > 0.78
    tone[cells] = (1 + 0.05 * grain + 0.04 * cloud)[cells]
    rough[cells] = 0.62
    through[cells & (x < 0.25)] = 0.36
    colour = tone[:, :, None] * np.stack([1 + 0.35 * warm, 1 + 0.10 * warm, 1 - 0.15 * warm], 2)
    # A share of one is a grey of 0.8, so that ribs can be lighter.
    planes = objects.chart(srgb(0.8 * colour), np.clip(rough, 0.2, 1), high, (3.2 / fine, 3.2 / fine))
    planes[2][:, :, 3] = np.clip(np.round(255 * (1 - through)), 0, 255)
    return planes


def lit(colour):
    return np.asarray(colour, dtype=float) / 0.8


def seven(x, s):
    """Veins along a leaf of waybread, and the fine net between them."""
    rib = np.zeros_like(x)
    for at, wide, much in ((0, 0.040, 1.0), (0.30, 0.030, 0.8), (0.56, 0.027, 0.7), (0.80, 0.024, 0.55)):
        rib += much * np.exp(-(((np.abs(s) - at) / wide) ** 2))
    net = np.exp(-((((x * 31 + 1.7 * np.sin(s * 9) + np.abs(s) * 2.2) % 1) - 0.5) / 0.10) ** 2)
    return rib + 0.16 * net


def pinnate(x, s):
    """One rib, and side veins that leave it forwards."""
    rib = np.exp(-((s / 0.05) ** 2)) * (1 - 0.5 * x)
    wave = np.exp(-(((((x - 0.24 * np.abs(s)) * 9) % 1 - 0.5) / 0.075) ** 2))
    return rib + 0.45 * wave * (1 - np.abs(s) ** 3)


# --- yarrow -----------------------------------------------------------------


def feather(rng, pairs):
    """A leaf of yarrow, one long and flat: x along the rib, y to the left."""
    points, normals, faces = [], [], []

    def kite(foot, tip, wide, up):
        ahead = tip - foot
        side = unit(np.cross(up, ahead)) * wide
        k = len(points)
        points.extend([foot, foot + 0.45 * ahead + side, tip, foot + 0.45 * ahead - side])
        normals.extend([up] * 4)
        faces.extend([[k, k + 1, k + 2], [k, k + 2, k + 3]])

    for i in range(pairs):
        x = 0.10 + 0.88 * (i + 0.5) / pairs
        long = 0.115 * np.sin(np.pi * min(1, (x + 0.05)) ** 0.75) ** 0.7 + 0.012
        for hand in (1, -1):
            lean = 0.55 * (1 if (i + (hand > 0)) % 2 else -1) + rng.normal(0, 0.12)
            turn = np.radians(58 + rng.normal(0, 5))
            out = np.array([np.cos(turn), hand * np.sin(turn) * np.cos(lean), np.sin(lean) * np.sin(turn)])
            size = long * rng.uniform(0.85, 1.1)
            foot = np.array([x + rng.normal(0, 0.004), 0, 0])
            up = unit(np.cross(np.array([1.0, 0, 0]), out) * hand)
            kite(foot, foot + out * size, 0.0065, up)
            for j in range(4):
                t = 0.24 + 0.2 * j
                at = foot + out * size * t
                for flank in (1, -1):
                    fine = size * (0.42 - 0.24 * t) * rng.uniform(0.8, 1.15)
                    way = unit(out * 0.75 + flank * np.cross(up, out) * 0.8 + up * rng.normal(0, 0.35))
                    kite(at, at + way * fine, 0.0062, unit(up + rng.normal(0, 0.25, 3)))
    return np.array(points), np.array(normals), np.array(faces)


def laid(form, line, side, long, wide, tint):
    """A flat form along a line."""
    points, normals, faces = form
    t = np.linspace(0, 1, len(line))
    ahead = unit(np.gradient(line, axis=0))
    side = unit(side - ahead * np.sum(side * ahead, axis=1, keepdims=True))
    up = np.cross(ahead, side)
    x = np.clip(points[:, 0], 0, 1.05)

    def at(v):
        return np.stack([np.interp(x, t, v[:, k]) for k in range(3)], axis=1)

    a, b, c, p = at(ahead), at(side), at(up), at(line)
    more = (points[:, :1] - x[:, None]) * long
    own = p + a * more + (b * points[:, 1:2] + c * points[:, 2:3]) * long * wide
    normal = a * normals[:, :1] + b * normals[:, 1:2] + c * normals[:, 2:3]
    uv = np.stack([0.15 + 0.7 * x, np.full(len(x), 0.5 * (LEAF[0] + LEAF[1]) + 0.05)], axis=1)
    shade = np.asarray(tint) * (0.86 + 0.28 * np.abs(points[:, 1:2]) / 0.12)
    return pack(own, normal, uv, faces, shade)


def arch(foot, turn, rise, fall, long, rows, sway=0.0):
    """The rib of a leaf that leaves at one slope and bends to another."""
    t = np.linspace(0, 1, rows)
    slope = rise + (fall - rise) * t**1.3
    way = heading(turn + sway * t**2, slope)
    step = np.vstack([np.zeros(3), 0.5 * (way[1:] + way[:-1])]) * long / (rows - 1)
    line = foot + np.cumsum(step, axis=0)
    side = np.stack([-np.sin(turn + sway * t**2), np.cos(turn + sway * t**2), np.zeros(rows)], axis=1)
    return line, side


def stalk(rng, foot, lean, turn, high, rows=9):
    """A stem that leaves the ground aslant, straightens itself and sways."""
    t = np.linspace(0, 1, rows)
    line, _ = arch(foot, turn, np.pi / 2 - lean, np.pi / 2 - 0.25 * lean, high, rows)
    a = rng.uniform(0, TAU, 2)
    sway = np.sin(np.outer(t, rng.uniform(3, 6, 2)) + a) - np.sin(a)
    line[:, :2] += high * 0.014 * sway * t[:, None]
    return line


def split(at, line, *rest):
    """The rows of a stem below and above a cut at this height."""
    z = line[:, 2]
    k = max(1, int(np.argmax(z > at)))
    t = np.clip((at - z[k - 1]) / (z[k] - z[k - 1]), 0.02, 0.98)
    low, top = [], []
    for v in (line, *rest):
        middle = (v[k - 1] + (v[k] - v[k - 1]) * t)[None]
        low.append(np.concatenate([v[:k], middle]))
        top.append(np.concatenate([middle, v[k:]]))
    return low, top


def on(line, t):
    """A point of a line and its direction there."""
    x = np.linspace(0, 1, len(line))
    ahead = np.gradient(line, axis=0)
    return (np.array([np.interp(t, x, line[:, k]) for k in range(3)]),
            unit(np.array([np.interp(t, x, ahead[:, k]) for k in range(3)])))  # fmt: skip


def head_of_yarrow():
    """A flower head: five short broad rays, a disc and the green cup below."""
    points, normals, faces, share, cell = [], [], [], [], []

    def add(p, n, of, at):
        points.append(p)
        normals.append(n)
        share.append(of)
        cell.append(at)

    for k in range(5):
        a = TAU * k / 5
        n = len(points)
        for r, w, z in ((0.30, 0.24, 0.0), (0.72, 0.36, 0.05), (1.0, 0.24, -0.04)):
            for hand in (-1, 1):
                at = [r * np.cos(a) - hand * w * np.sin(a), r * np.sin(a) + hand * w * np.cos(a), z]
                add(at, [0.25 * np.cos(a), 0.25 * np.sin(a), 1], 0, PETAL)
        faces += [[n, n + 2, n + 3], [n, n + 3, n + 1], [n + 2, n + 4, n + 5], [n + 2, n + 5, n + 3]]
    n = len(points)
    for k in range(5):
        a = TAU * (k + 0.5) / 5
        add([0.37 * np.cos(a), 0.37 * np.sin(a), 0.04], [np.cos(a), np.sin(a), 0.7], 1, CORN)
        faces.append([n + k, n + (k + 1) % 5, n + 5])
    add([0, 0, 0.24], [0, 0, 1], 1, CORN)
    n = len(points)
    for z, r in ((-1.0, 0.12), (0.02, 0.38)):
        for k in range(5):
            a = TAU * k / 5
            add([r * np.cos(a), r * np.sin(a), z], [np.cos(a), np.sin(a), -0.35], 2, CORN)
    for k in range(5):
        m = (k + 1) % 5
        faces += [[n + k, n + m, n + 5 + m], [n + k, n + 5 + m, n + 5 + k]]
    form = [np.array(x) for x in (points, normals, faces, share, cell)]
    return form[0].astype(float), form[1].astype(float), form[2], form[3], form[4]


WHITE, BLUSH = np.array([0.66, 0.64, 0.58]), np.array([0.62, 0.50, 0.50])
CREAM, BROWN = np.array([0.46, 0.37, 0.19]), np.array([0.145, 0.095, 0.055])
GREEN, GREY = np.array([0.064, 0.106, 0.038]), np.array([0.115, 0.145, 0.075])
RED = np.array([0.130, 0.075, 0.045])


def aged(rng, colour, dry):
    """The colour of a leaf that has hung for a while."""
    hay = np.array([0.150, 0.158, 0.080])
    return mix(colour, hay * rng.uniform(0.75, 1.2), dry * 0.85)


def flat_head(rng, stem, wide, old, dry, apart=0.0049):
    """The flat head of a stem of yarrow, on its branches."""
    done = []
    end, ahead = on(stem, 1.0)
    # Heads as close together as they grow, with a ragged edge.
    points = []
    for _ in range(4000):
        r = wide * np.sqrt(rng.uniform())
        a = rng.uniform(0, TAU)
        p = np.array([r * np.cos(a), r * np.sin(a)])
        if r > wide * (0.80 + 0.2 * np.sin(3 * a + old * 9)):
            continue
        if all(np.hypot(*(p - q)) > apart for q in points):
            points.append(p)
    points = np.array(points)
    r = np.linalg.norm(points, axis=1)
    side, up = standing(ahead[None], np.zeros(1))[0][:2]
    dome = 0.35 * r**2 / wide + rng.normal(0, 0.0009, len(r))
    tops = end + side * points[:, :1] + up * points[:, 1:] + ahead * (0.012 - dome)[:, None]
    # Every branch carries the heads next to its end.
    count = max(5, len(points) // 8)
    ends = points[rng.permutation(len(points))[:count]]
    for _ in range(6):
        near = np.argmin(np.linalg.norm(points[:, None] - ends[None], axis=2), axis=1)
        ends = np.array([points[near == k].mean(0) if (near == k).any() else ends[k] for k in range(count)])
    near = np.argmin(np.linalg.norm(points[:, None] - ends[None], axis=2), axis=1)
    green = lit(aged(rng, mix(GREY, BROWN, 0.55 * old), dry))
    looks = np.empty_like(tops)
    for k, at in enumerate(ends):
        own = np.flatnonzero(near == k)
        if not len(own):
            continue
        far = np.linalg.norm(at) / wide
        foot, _ = on(stem, 0.955 - 0.085 * far)
        fork = end + side * at[0] * 0.86 + up * at[1] * 0.86 + ahead * (0.003 - 0.0045 * far)
        bow = foot + (fork - foot) * 0.55 + (side * at[0] + up * at[1]) * 0.12
        done += tube(np.array([foot, bow, fork]), [0.00062, 0.0005, 0.00045], green, 3, ends=(False, False))
        for i in own:
            root = tops[i] - ahead * 0.0030
            looks[i] = unit(tops[i] - fork) * 0.4 + ahead
            done += tube(np.array([fork, root]), 0.00026, green, 3, ends=(False, False))
    n = len(tops)
    state = np.clip(old + rng.normal(0, 0.22, n), 0, 1)
    ray = mix(mix(WHITE, BLUSH, rng.uniform(0, 0.5, n)), BROWN * 1.6, smooth(0.35, 0.95, state))
    ray = mix(ray, CREAM * 0.75, 0.75 * dry * np.ones(n))
    disc = mix(CREAM, BROWN, smooth(0.15, 0.8, state)) * rng.uniform(0.85, 1.15, (n, 1))
    cup = mix(GREY * 0.9, BROWN * 1.2, np.clip(state * 0.8 + 0.4 * dry, 0, 1))
    colours = lit(np.stack([ray, disc, cup], axis=1))
    size = 0.0028 * rng.uniform(0.9, 1.1, n) * (1 - 0.28 * smooth(0.4, 1, state)) * (1 - 0.18 * dry)
    done.append(scatter(head_of_yarrow(), tops, standing(looks, rng.uniform(0, TAU, n)),
                        np.stack([size, size, 0.0031 * np.ones(n)], 1), colours, 0.95))  # fmt: skip
    return done


def yarrow_stem(rng, foot, lean, turn, high, wide, old, dry=0.0, leaves=6, first=0.12, fine=11,
                apart=0.0049, cut=None):  # fmt: skip
    """One stem with its feathery leaves and its flat head, and what a cut
    through it leaves in the ground."""
    line = stalk(rng, foot, lean, turn, high, 10)
    t = np.linspace(0, 1, len(line))
    colour = lit(aged(rng, mix(mix(RED, GREY, 0.3), GREY, smooth(0.05, 0.6, t)), dry * 0.7))
    done, stub = [], []
    rows = (line, 0.0017 - 0.0007 * t, colour)
    ridges = (1.12, 0.92) * 3
    if cut is not None:
        low, rows = split(cut, *rows)
        stub = tube(*low, 6, ridges)
    done += tube(*rows, 6, ridges)
    for k in range(leaves):
        at = first + (0.80 - first) * (k + 0.3 * rng.uniform()) / leaves
        root, _ = on(line, at)
        long = (0.066 - 0.040 * at) * rng.uniform(0.9, 1.15) * (1 - 0.15 * dry)
        rise = np.radians(48 + rng.normal(0, 8)) + dry * 0.55
        rib, side = arch(root, turn + 1.7 + k * GOLDEN, rise, rise - 0.7 + 1.0 * dry, long, 7, rng.normal(0, 0.2))
        green = lit(aged(rng, GREEN * rng.uniform(0.85, 1.2), dry))
        done.append(laid(feather(rng, fine), rib, side, long, (1.05 - 0.5 * dry), green))
        done += tube(rib[:-1], np.linspace(0.00055, 0.0002, len(rib) - 1), green * 1.2, 3, ends=(False, False))
    done += flat_head(rng, line, wide, old, dry, apart)
    return done, line, stub


def yarrow(seed, stems):
    rng = np.random.default_rng(seed)
    top, stay = [], []
    for k, (high, wide, old) in enumerate(stems):
        turn = k * GOLDEN + rng.normal(0, 0.2)
        foot = heading(turn) * 0.007 - UP * 0.035
        lean = np.radians(rng.uniform(4, 11))
        done, line, stub = yarrow_stem(rng, foot, lean, turn, high, wide, old, cut=0.035)
        top += done
        stay += stub
        if k < 2:
            # A second and smaller head on a branch out of a leaf.
            root, _ = on(line, 0.62)
            side, _ = arch(root, turn + 2.2, 0.95, 1.40, high * 0.27, 7)
            top += tube(side, 0.0009, lit(GREY), 5, ends=(False, False))
            top += flat_head(rng, side, wide * 0.55, min(1, old + 0.25), 0.0)
    for k in range(9):
        # Leaves of shoots that have not flowered lie round the foot.
        turn = k * GOLDEN + 0.6
        long = rng.uniform(0.060, 0.115)
        rib, side = arch(heading(turn) * 0.010 - UP * 0.012, turn, rng.uniform(0.6, 1.1),
                         rng.uniform(-0.5, 0.1), long, 9, rng.normal(0, 0.3))  # fmt: skip
        rib[1:, 2] = np.maximum(rib[1:, 2], 0.005)
        green = lit(mix(GREEN, [0.16, 0.15, 0.05], rng.uniform(0, 0.3)))
        stay.append(laid(feather(rng, 15), rib, side, long, 0.92, green))
        stay += tube(rib[:-1], np.linspace(0.0008, 0.0003, 8), green * 1.15, 3, ends=(False, False))
    return paper(seed, pinnate), [top, stay]


# --- waybread ---------------------------------------------------------------

LEAFY, PALE = np.array([0.062, 0.125, 0.027]), np.array([0.150, 0.195, 0.070])
PLUM, STRAW = np.array([0.150, 0.075, 0.055]), np.array([0.235, 0.165, 0.080])


def broad_leaf(rng, foot, turn, rise, long, wide, colour, dry=0.0, ragged=0.0, lying=False, cut=None):
    """A leaf of waybread: a grooved stalk that opens into a broad blade. Of
    a cut one the foot of the stalk stays behind."""
    rows = 22
    t = np.linspace(0, 1, rows)
    bend = rng.uniform(0.35, 0.75) + 0.5 * lying
    line, side = arch(foot, turn, rise, rise - bend + dry * 0.9, long, rows, rng.normal(0, 0.25))
    if lying or cut is not None:
        # On the ground, and not in it.
        line[1:, 2] = np.maximum(line[1:, 2], 0.004 + 0.010 * np.sin(np.pi * t[1:]))
    b = np.clip((t - 0.38) / 0.62, 0, 1)
    shape = np.sin(np.pi * b**0.80) ** 0.62
    shape = 0.0032 * (1 - smooth(0.34, 0.48, t)) + wide * shape
    shape[-1] = 0.002
    # The edge has shallow and uneven teeth, and here and there a bite.
    edge = 1 + 0.045 * np.sin(t[:, None] * [23, 31] + rng.uniform(0, TAU, 2)) * smooth(0.45, 0.6, t)[:, None]
    bite = 1 - ragged * np.exp(-(((t[:, None] - rng.uniform(0.6, 0.85, 2)) / 0.035) ** 2))
    width = shape[:, None] * edge * bite * (1 - 0.5 * dry)
    wave = (0.0045 + 0.010 * dry) * np.sin(t * 21 + rng.uniform(0, TAU))[:, None] * smooth(0.45, 0.7, t)[:, None]
    fold = (0.55 * (1 - smooth(0.34, 0.52, t)) + 0.14 + 0.8 * dry)[:, None]
    tint = mix(mix(PLUM, PALE, rng.uniform(0.2, 0.9)), colour, smooth(0.25, 0.52, t))
    tint = lit(aged(rng, tint * (1 + 0.12 * (t[:, None] - 0.5)), dry))
    # The rib stands out below and carries the stalk.
    under = line - np.cross(unit(np.gradient(line, axis=0)), side) * 0.0009
    thick = np.interp(t, [0, 0.76, 1], [0.0021, 0.0007, 0.0003]) * (1 - 0.35 * dry)

    def pieces(line, side, width, tint, fold, wave, under, thick, ends):
        rib = thick > 0.00066
        return [blade(line, side, width, 9, tint, fold=fold, cup=0.06, wave=wave),
                *tube(under[rib], thick[rib], tint[rib] * 1.12, 5, ends=ends)]  # fmt: skip

    whole = (line, side, width, tint, fold, wave, under, thick)
    if cut is None:
        return pieces(*whole, (True, False)), []
    low, top = split(cut, *whole)
    return pieces(*top, (True, False)), pieces(*low, (True, True))


def spike(rng, foot, turn, lean, long, ripe, dry=0.0, cut=None):
    """A stalk of waybread with its seed cases, close together as beads."""
    line = stalk(rng, foot, lean, turn, long, 12)
    t = np.linspace(0, 1, 12)
    green = mix(mix(PALE, PLUM, 0.35), STRAW * 0.8, ripe * 0.6)
    rows, stub = (line, 0.0014 - 0.0005 * t, np.tile(lit(aged(rng, green, dry)), (12, 1))), []
    ridges = (1.1, 0.94) * 3
    if cut is not None:
        low, rows = split(cut, *rows)
        stub = tube(*low, 6, ridges)
    done = tube(*rows, 6, ridges)
    n = int(long * 0.58 / 0.0009)
    k = np.arange(n)
    at = 0.40 + 0.60 * (k + 0.5) / n
    points, ahead = (np.array(x) for x in zip(*(on(line, x) for x in at)))
    out = heading(k * GOLDEN)
    out = unit(out - ahead * np.sum(out * ahead, 1, keepdims=True))
    slim = np.interp(at, [0.40, 0.46, 0.85, 1.0], [0.6, 1, 0.95, 0.45])
    colour = mix(mix(LEAFY * 1.25, [0.16, 0.115, 0.045], ripe), BROWN, rng.uniform(0, 0.5, n) * (0.4 + ripe * 0.6))
    colour = lit(colour * rng.uniform(0.75, 1.2, (n, 1)))
    size = np.stack([0.00125 * slim, 0.00125 * slim, 0.0023 * slim], 1)
    done.append(scatter(ball(1, 5), points + out * (0.0017 * slim)[:, None],
                        standing(unit(out * 0.62 + ahead), rng.uniform(0, TAU, n)), size, colour[:, None]))  # fmt: skip
    return done, stub


def waybread(seed, leaves, long, rise, spikes):
    """Its spikes, what stays in the ground, and then each leaf by itself,
    because a hand gathers them one by one. Prints where the stalk of each leaf
    points and how steeply it rises, in degrees, for assets/life/herbs.json."""
    rng = np.random.default_rng(seed)
    top, stay, single, ways = [], [], [], []
    for k in range(leaves):
        turn = k * GOLDEN + rng.normal(0, 0.15)
        t = k / leaves
        foot = heading(turn) * 0.006 - UP * 0.012
        colour = mix(LEAFY, PALE * 0.9, rng.uniform(0, 0.35)) * rng.uniform(0.88, 1.12)
        size = long * rng.uniform(0.8, 1.1) * (1.08 - 0.45 * t)
        leaf, stub = broad_leaf(rng, foot, turn, rise + 0.45 * t + rng.normal(0, 0.07), size,
                                size * rng.uniform(0.185, 0.225), colour, ragged=rng.uniform(0, 0.4),
                                cut=0.006)  # fmt: skip
        single.append(leaf)
        stay += stub
        rib = leaf[0][0].reshape(-1, 9, 16)[:, 4, :3]
        x, y, z = rib[len(rib) * 2 // 5] - rib[0]
        ways.append([round(float(np.degrees(a)) % 360) for a in (np.arctan2(y, x), np.arctan2(z, np.hypot(x, y)))])
    for k in range(spikes):
        turn = k * GOLDEN + 1.1
        ears, stub = spike(rng, heading(turn) * 0.004 - UP * 0.010, turn, rng.uniform(0.18, 0.62),
                           long * rng.uniform(0.95, 1.35), rng.uniform(0.25, 1), cut=0.010)  # fmt: skip
        top += ears
        stay += stub
    for k in range(3):
        # The outermost leaves are old and lie on the ground.
        turn = k * 2.1 + rng.uniform(0, 1)
        size = long * rng.uniform(0.6, 0.85)
        old = mix([0.17, 0.16, 0.045], STRAW * 0.8, rng.uniform(0, 1))
        stay += broad_leaf(rng, heading(turn) * 0.007 - UP * 0.008, turn, 0.28, size, size * 0.17, old,
                           ragged=0.6, lying=True)[0]  # fmt: skip
    print("leaves", ways)
    return paper(seed, seven, 512), [top, stay, *single]


# --- mugwort ----------------------------------------------------------------

DARK, FELT = np.array([0.034, 0.072, 0.022]), np.array([0.300, 0.325, 0.270])
WOOD, BLOOM = np.array([0.118, 0.055, 0.042]), np.array([0.215, 0.185, 0.145])


def cut_leaf(rng, foot, turn, rise, long, lobes, dry=0.0):
    """A leaf of mugwort: narrow lobes, dark above and white with felt below."""
    done = []
    rib, side = arch(foot, turn, rise, rise - 0.9 + 1.3 * dry, long, 9, rng.normal(0, 0.25))
    dark = lit(aged(rng, DARK * rng.uniform(0.85, 1.25), dry * 0.7))
    felt = lit(FELT * rng.uniform(0.85, 1.05) * (1 - 0.15 * dry))
    t = np.linspace(0, 1, 4)
    slim = 1 - 0.55 * dry

    def lobe(root, way, side, size, wide):
        line = root + unit(way) * size * t[:, None]
        line = line - UP * (0.10 * size * t[:, None] ** 2) * (1 - dry) + rng.normal(0, 0.01 * size, 3) * t[:, None] ** 2
        width = np.array([0.45, 1.0, 0.72, 0.04])[:, None] * wide * slim * np.ones((1, 2))
        fold = 0.16 + 0.9 * dry
        across = np.tile(side, (4, 1))
        done.append(blade(line, across, width, 3, dark, fold=fold, rough=0.92))
        done.append(blade(line, across, width * 0.985, 3, felt, BACK, fold=fold, lift=-0.0003))

    for k in range(lobes):
        at = 0.22 + 0.60 * k / max(1, lobes - 1)
        root, ahead = on(rib, at)
        s = unit(np.array([np.interp(at, np.linspace(0, 1, 9), side[:, j]) for j in range(3)]))
        for hand in (1, -1):
            turned = np.radians(38 + rng.normal(0, 5)) * hand
            size = long * (0.50 - 0.30 * abs(at - 0.42)) * rng.uniform(0.85, 1.1)
            way = ahead * np.cos(turned) + s * np.sin(turned)
            lobe(root, way, np.cross(np.cross(ahead, s), way), size, long * 0.052)
    root, ahead = on(rib, 0.60)
    lobe(root, ahead, side[5], long * 0.52, long * 0.062)
    wing = np.interp(np.linspace(0, 1, 7), [0, 0.2, 1], [0.012, 0.018, 0.05])[:, None] * long * slim * np.ones((1, 2))
    done.append(blade(rib[:7], side[:7], wing, 3, dark, fold=0.2))
    done.append(blade(rib[:7], side[:7], wing * 0.98, 3, felt, BACK, fold=0.2, lift=-0.0003))
    return done


def mugwort_stem(rng, foot, lean, turn, high, dry=0.0, leaves=15, first=0.09, branches=11, apart=1.0,
                 cut=None):  # fmt: skip
    """A ribbed red stem, its leaves, and the small grey heads above."""
    line = stalk(rng, foot, lean, turn, high, 14)
    t = np.linspace(0, 1, 14)
    red = lit(mix(WOOD, mix(WOOD, GREY, 0.55), smooth(0.3, 1, t)))
    rows, stub = (line, high * (0.0042 - 0.0032 * t), red), []
    ridges = (1.1, 0.95, 1.06, 0.94, 1.1, 0.95, 1.0)
    if cut is not None:
        low, rows = split(cut, *rows)
        stub = tube(*low, 7, ridges)
    done = tube(*rows, 7, ridges)
    size = min(1.15, high / 0.75)
    for k in range(leaves):
        at = first + (0.74 - first) * (k + 0.4 * rng.uniform()) / leaves
        root, _ = on(line, at)
        long = (0.108 - 0.080 * at) * rng.uniform(0.85, 1.15) * size
        way, rise = turn + k * GOLDEN, rng.uniform(0.5, 0.95) + 0.5 * dry
        done += cut_leaf(rng, root, way, rise, long, 3 if at < 0.55 else 2, dry)
        # A shoot with small leaves sits above each large one.
        done += cut_leaf(rng, root + UP * 0.004, way + rng.normal(0, 0.5), rise + 0.4, long * 0.45, 1, dry)
    places, looks = [], []

    def heads(way, count, start):
        for at in np.linspace(start, 1, count):
            p, ahead = on(way, at)
            out = heading(rng.uniform(0, TAU), rng.uniform(-0.1, 0.9))
            places.append(p + out * 0.0022)
            looks.append(unit(out + 0.55 * ahead - UP * 0.25))

    heads(line, int(60 * high / 0.8 / apart), 0.84)
    for k in range(branches):
        share = k / branches
        root, _ = on(line, 0.44 + 0.50 * share)
        long = high * (0.27 - 0.20 * share) * rng.uniform(0.85, 1.15)
        around = turn + 0.9 + k * GOLDEN
        way, _ = arch(root, around, 0.85 + rng.normal(0, 0.1), 1.25, long, 6)
        done += tube(way, np.linspace(0.0012, 0.0006, 6), red[-1], 4, ends=(False, True))
        twigs = max(2, int(long / 0.029 / apart))
        for j in range(twigs):
            p, _ = on(way, 0.22 + 0.72 * j / twigs)
            short = rng.uniform(0.6, 1) * long * 0.24 * (1 - 0.5 * j / twigs)
            twig, _ = arch(p, around + (1.1 if j % 2 else -1.1), 0.75, 1.15, short, 3)
            done += tube(twig, 0.0005, red[-1], 3, ends=(False, False))
            heads(twig, int(2 + short / 0.0036 / apart), 0.12)
        heads(way, int(long / 0.0068 / apart), 0.25)
        done += cut_leaf(rng, root, around, 0.5 + 0.5 * dry, 0.036 * rng.uniform(0.8, 1.2) * size, int(k < 4), dry)
    places, looks = np.array(places), np.array(looks)
    n = len(places)
    body = mix(BLOOM, GREY, rng.uniform(0, 0.4, n)) * rng.uniform(0.75, 1.2, (n, 1))
    tuft = mix([0.20, 0.10, 0.06], [0.26, 0.17, 0.08], rng.uniform(0, 1, n))
    wide = np.tile([0.00135, 0.00135, 0.0021], (n, 1)) * rng.uniform(0.85, 1.2, (n, 1))
    done.append(scatter(ball(1, 5, True), places, standing(looks, rng.uniform(0, TAU, n)), wide,
                        lit(np.stack([body, tuft], 1))))  # fmt: skip
    return done, stub


def mugwort(seed, stems):
    rng = np.random.default_rng(seed)
    top, stay = [], []
    for k, high in enumerate(stems):
        turn = k * GOLDEN + rng.normal(0, 0.2)
        foot = heading(turn) * 0.008 - UP * 0.035
        done, stub = mugwort_stem(rng, foot, np.radians(rng.uniform(4, 10)), turn, high, cut=0.07)
        top += done
        stay += stub
    for k in range(5):
        # The lowest leaves have withered and hang down.
        turn = k * GOLDEN + 0.8
        leaf = cut_leaf(rng, heading(turn) * 0.009 + UP * rng.uniform(0.01, 0.05), turn, 0.35,
                        rng.uniform(0.06, 0.10), 3, 0.75)  # fmt: skip
        for v, f in leaf:
            v[:, 8:11] = v[:, 8:11] * 0.55 + lit(BROWN * 1.3) * 0.45
            v[:, 2] = np.maximum(v[:, 2], 0.004)
            stay.append((v, f))
    return paper(seed, pinnate), [top, stay]


# --- bunches ----------------------------------------------------------------

BAST = np.array([0.33, 0.26, 0.15])
# How far the loop reaches from the knot, and how far apart the pegs are.
LOOP, PEGS = 0.13, 0.21


def knot(rng):
    """Three turns of bast, and the loop beyond it that goes over a peg."""
    turn = np.linspace(0, 3.2 * TAU, 60)
    wide = 0.0118 + 0.0006 * np.sin(turn * 0.37)
    line = np.stack([wide * np.cos(turn), wide * np.sin(turn), -0.0035 + 0.0024 * turn / TAU], 1)
    t = np.linspace(0, 1, 40)
    side = 0.012 * np.sin(np.pi * t) ** 0.5
    loop = np.stack([np.where(t < 0.5, side, -side), 0.0125 + 0 * t, 0.002 - LOOP * np.sin(np.pi * t) ** 0.55], 1)
    return tube(line, 0.00125, lit(BAST), 5, long=0.03), tube(loop, 0.0011, lit(BAST), 5, long=0.03)


def bunch(name, seed):
    states = []
    for dry in (0.0, 0.5, 1.0):
        rng = np.random.default_rng(seed)
        done = []
        count = {"yarrow": 7, "waybread": 9, "mugwort": 4}[name]
        for k in range(count):
            # Every stem goes through the knot, so that they spread like a sheaf.
            turn = k * GOLDEN
            lean = np.radians(rng.uniform(3, 9))
            foot = heading(turn) * 0.0095 * np.sqrt((k + 0.2) / count)
            foot = foot - heading(turn, np.pi / 2 - lean) * rng.uniform(0.045, 0.062)
            if name == "yarrow":
                done += yarrow_stem(rng, foot, lean, turn, rng.uniform(0.30, 0.37), rng.uniform(0.020, 0.028),
                                    rng.uniform(0, 0.6), dry, 3, 0.32, 7, 0.0061)[0]  # fmt: skip
            elif name == "mugwort":
                done += mugwort_stem(rng, foot, lean, turn, rng.uniform(0.42, 0.50), dry, 5, 0.26, 7, 1.25)[0]
            else:
                size = rng.uniform(0.19, 0.24)
                colour = mix(LEAFY, PALE * 0.9, rng.uniform(0, 0.35))
                done += broad_leaf(rng, foot, turn, np.pi / 2 - lean, size, size * 0.20, colour, dry)[0]
                if k % 3 == 0:
                    done += spike(rng, foot, turn + 1.2, lean, 0.25, rng.uniform(0.4, 1), dry)[0]
        done += knot(rng)[0]
        states.append(done)
    states.append(knot(np.random.default_rng(seed))[1])
    return paper(seed, seven if name == "waybread" else pinnate), states


# --- fruit ------------------------------------------------------------------

PINK, BLACK = np.array([0.215, 0.042, 0.056]), np.array([0.0125, 0.0070, 0.0125])
UNRIPE = np.array([0.110, 0.020, 0.028])


def elder(seed, wide):
    """A head of elderberries, heavy and hanging from its red stalk."""
    rng = np.random.default_rng(seed)
    done, places, looks = [], [], []
    t = np.linspace(0, 1, 5)[:, None]
    down = np.array([0.0, 0.10, -1.0])
    neck = np.array([0.0, 0.0, 0.004]) + np.array([0, 0.018, 0]) * np.sin(t * 1.5) + unit(down) * 0.040 * t
    done += tube(neck, [0.0019, 0.0018, 0.0017, 0.0017, 0.0018], lit(mix(PINK, GREY, 0.35)), 6)

    def limb(root, way, long, thick, colour, rows):
        t = np.linspace(0, 1, rows)[:, None]
        line = root + unit(way) * long * t - UP * 0.10 * long * t**2
        done.extend(tube(line, np.linspace(thick, 0.75 * thick, rows), colour, 5 if thick > 0.0008 else 3,
                         ends=(False, False)))  # fmt: skip
        return line[-1], unit(line[-1] - line[-2])

    for a in range(5):
        out = heading(a * TAU / 5 + rng.normal(0, 0.15))
        end, way = limb(neck[-1], out * rng.uniform(0.75, 1.0) - UP * 0.70, wide * rng.uniform(0.26, 0.36), 0.0012,
                        lit(PINK), 4)  # fmt: skip
        for b in range(5):
            turn = heading(b * TAU / 5 + a)
            to, own = limb(end, way + turn * 0.80 - UP * 0.10, wide * rng.uniform(0.17, 0.27), 0.00075,
                           lit(PINK * 0.95), 3)  # fmt: skip
            for c in range(7):
                if rng.uniform() < 0.10:
                    continue
                turn = heading(c * GOLDEN + b)
                tip, last = limb(to, own + turn * 0.95 - UP * 0.2, rng.uniform(0.005, 0.010), 0.00036, lit(PINK * 0.8), 2)
                places.append(tip + last * 0.0032)
                looks.append(last)
    places, looks = np.array(places), np.array(looks)
    # Berries lie against each other, not in each other.
    for _ in range(40):
        gap = places[:, None] - places[None]
        far = np.linalg.norm(gap, axis=2) + np.eye(len(places))
        push = np.clip(0.0064 - far, 0, None) * (far < 0.99)
        places = places + 0.35 * (gap / far[:, :, None] * push[:, :, None]).sum(1)
    n = len(places)
    size = 0.0033 * rng.uniform(0.86, 1.1, n)
    skin = mix(BLACK, UNRIPE, (rng.uniform(0, 1, n) < 0.06) * 0.8) * rng.uniform(0.8, 1.5, (n, 1))
    crown = np.tile(np.array([0.05, 0.035, 0.03]), (n, 1))
    berries = scatter(ball(3, 7, True), places, standing(looks, rng.uniform(0, TAU, n)), size,
                      lit(np.stack([skin, crown], 1)), 0.36, 0.05)  # fmt: skip
    return paper(seed, pinnate), [[*done, berries]]


BARK, WAX, SLOE = np.array([0.050, 0.038, 0.032]), np.array([0.072, 0.098, 0.165]), np.array([0.012, 0.013, 0.028])


def sloe(seed, count):
    """A thorny twig of blackthorn: its sloes, which a hand strips off, and the
    twig that stays with a few leaves."""
    rng = np.random.default_rng(seed)
    long = 0.150
    t = np.linspace(0, 1, 12)
    line = np.stack([0.010 * np.sin(4 * t), long * t - 0.02, -0.018 * t**2], 1)
    done = tube(line, 0.0021 - 0.0011 * t, lit(BARK), 6, long=0.05)
    for k in range(4):
        root, ahead = on(line, 0.2 + 0.2 * k)
        way = unit(ahead + 1.3 * heading(np.array(k * 2.0), 0.5))
        done += tube(np.array([root, root + way * 0.010, root + way * 0.019]), [0.0011, 0.0007, 0.0001], lit(BARK), 5)
    fruit, places = [], []
    for k in range(count):
        root, ahead = on(line, 0.12 + 0.80 * (k + 0.5) / count)
        out = heading(np.array(0.9 + k * GOLDEN), -0.5)
        out[1] *= 0.5
        tip = root + unit(out) * rng.uniform(0.006, 0.009) - UP * 0.002
        fruit += tube(np.array([root, tip]), 0.00055, lit([0.075, 0.095, 0.035]), 4, ends=(False, False))
        places.append(tip + unit(out - UP * 0.7) * 0.0062)
    places = np.array(places)
    for _ in range(60):
        gap = places[:, None] - places[None]
        far = np.linalg.norm(gap, axis=2) + np.eye(count)
        push = np.clip(0.0132 - far, 0, None) * (far < 0.99)
        places = places + 0.4 * (gap / far[:, :, None] * push[:, :, None]).sum(1)
    form = ball(9, 14)
    size = 0.0065 * rng.uniform(0.88, 1.12, count)
    looks = unit(places - np.stack([0 * places[:, 0], places[:, 1], 0 * places[:, 2]], 1) - UP * 0.01)
    v, f = scatter(form, places, standing(looks, rng.uniform(0, TAU, count)),
                   np.stack([size, size, size * 1.06], 1), np.ones((count, 1, 3)), 0.8)  # fmt: skip
    # The bloom of the skin has been rubbed off where leaves touch it.
    rub = objects.noise(seed + 9, count, len(form[0]), (2.2, 0.01)).reshape(-1)
    share = smooth(-1.3, 0.5, rub)
    v[:, 8:11] = lit(mix(SLOE, WAX, share) * np.repeat(rng.uniform(0.75, 1.2, count), len(form[0]))[:, None])
    v[:, 3] = 0.45 + 0.55 * share
    fruit.append((v, f))
    for k in range(7):
        root, _ = on(line, 0.15 + 0.13 * k)
        turn = k * GOLDEN + 0.4
        size = rng.uniform(0.022, 0.036)
        rib, side = arch(root, turn, rng.uniform(0.2, 0.9), rng.uniform(-0.6, 0.1), size, 8, rng.normal(0, 0.3))
        b = np.linspace(0, 1, 8)
        width = (np.sin(np.pi * np.clip((b - 0.12) / 0.88, 0, 1) ** 0.9) ** 0.85 * size * 0.24 + 0.0005)[:, None] * np.ones((1, 2))
        old = mix([0.050, 0.095, 0.028], [0.24, 0.17, 0.035], rng.uniform(0, 1) ** 3)
        done.append(blade(rib, side, width, 5, lit(old), fold=0.25, rough=0.8))
    return paper(seed, pinnate), [fruit, done]


def rail():
    """A board with five oak pegs, flat against a wall. It looks to +X."""
    def box(lo, hi, tint):
        lo, hi = np.array(lo), np.array(hi)
        done = []
        for axis in range(3):
            for side in (0, 1):
                n = np.zeros(3)
                n[axis] = 1 if side else -1
                a, b = [k for k in range(3) if k != axis]
                p = np.tile(np.where(n > 0, hi, lo), (4, 1))
                p[:, a] = [lo[a], hi[a], hi[a], lo[a]]
                p[:, b] = [lo[b], lo[b], hi[b], hi[b]]
                f = np.array([[0, 1, 2], [0, 2, 3]])
                if np.cross(p[1] - p[0], p[2] - p[0]) @ n < 0:
                    f = f[:, ::-1]
                along = np.stack([p[:, 1] / 0.25, STEM[0] + (STEM[1] - STEM[0]) * (p[:, 2] - lo[2] + p[:, 0]) / 0.09], 1)
                done.append(pack(p, np.tile(n, (4, 1)), along, f, tint))
        return done

    oak = lit([0.150, 0.100, 0.060])
    done = box([0.0, -0.53, -0.034], [0.020, 0.53, 0.034], oak)
    for k in range(5):
        y = PEGS * (k - 2)
        line = np.array([[0.012, y, 0], [0.030, y, 0.003], [0.052, y, 0.008], [0.070, y, 0.013], [0.074, y, 0.014]])
        done += tube(line, [0.0075, 0.0072, 0.0066, 0.0060, 0.0040], oak * 1.25, 9,
                     (1.05, 0.96, 1.02, 0.97, 1.04, 0.95, 1.03, 0.98, 1.0), long=0.06)  # fmt: skip
    return paper(77, pinnate), [done]


THINGS = {
    "yarrow-1": lambda: yarrow(11, [(0.42, 0.036, 0.05), (0.35, 0.031, 0.25), (0.38, 0.027, 0.85)]),
    "yarrow-2": lambda: yarrow(23, [(0.30, 0.032, 0.12), (0.25, 0.026, 0.95), (0.32, 0.029, 0.35)]),
    "waybread-1": lambda: waybread(5, 11, 0.20, 0.50, 5),
    "waybread-2": lambda: waybread(17, 9, 0.135, 0.28, 4),
    "mugwort-1": lambda: mugwort(31, [0.92, 0.80, 0.70]),
    "mugwort-2": lambda: mugwort(47, [0.72, 0.62, 0.55]),
    "yarrow-bunch": lambda: bunch("yarrow", 101),
    "waybread-bunch": lambda: bunch("waybread", 103),
    "mugwort-bunch": lambda: bunch("mugwort", 107),
    "elderberries-1": lambda: elder(61, 0.105),
    "elderberries-2": lambda: elder(67, 0.080),
    "sloes-1": lambda: sloe(71, 7),
    "sloes-2": lambda: sloe(73, 5),
    "herb-rail": rail,
}

if __name__ == "__main__":
    folder, *names = sys.argv[1:]
    for name in names or THINGS:
        planes, surfaces = THINGS[name]()
        layer = "wood" if name == "herb-rail" else "leaves"
        parts = [(layer, None if k else planes, objects.tidy(shells)) for k, shells in enumerate(surfaces)]
        objects.write(Path(folder) / f"{name}.bin", parts)
