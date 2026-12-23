"""The hearth of an open forge, for the living village.

    blender.exe tools/blender/forge.py fixtures/life/forge.bin

Chalk rubble bedded in clay, with a shallow bowl of charcoal on top and a low
wall on the side of the bellows, through which the clay mouth of their pipe
comes. The origin lies on the ground in the middle, +X is the way to the anvil
and the bellows stand on the side of -X.

E: charcoal of alder, ash, birch, hazel and willow has been found at Wharram.
Coal lay on a number of its sites from the 13th century on, and a smith there
would have had a use for it (S. Wrathmell, A History of Wharram Percy, 2012,
pp. 334 and 335). R: for the Saxon smithy the same book thinks of a hearth as
high as a man's waist, of stone or timber, with a lining of clay that was
renewed round the mouth of the pipe perhaps every week, and perhaps a bed of
sand (p. 158, G. McDonnell, E. Blakelock and S. Rubinson). No hearth of a smith
of the 14th century is known to me from there. C: that this one burns charcoal
alone, its shape, its measures and its colours.

Surfaces of the file: 0 the body, 1 ash and charcoal that never glows, 2 the
charcoal in the middle, whose layer is "straw" so that the program finds it.
"""
from pathlib import Path
import sys

import numpy as np

import objects
import smithy
from hewn import TAU, ease, mix
from smithy import lumps, rough_lumps, unit

LONG, BROAD, RIM = 0.92, 0.84, 0.70  # along X, along Y and up to the rim
WALL, INNER = 1.02, -0.225  # the top of the wall, and x of its inner face
LOW = RIM - 0.07  # so far down it goes over the edge of the body
MOUTH = np.array([-0.20, 0.0, 0.74])  # of the pipe
BOWL, FIRE = np.array([0.02, 0.0]), 0.17  # the middle of the burning charcoal and its radius
DEEP = 0.09  # below the ground
PALE = 0.60  # linear grey of the chart, so that a tint of 1 is a clean chalk

# Linear colours over that of the chart.
CHALK = np.array([0.47, 0.425, 0.345]) / PALE
CLAY = np.array([0.255, 0.180, 0.110]) / PALE
RED = np.array([0.300, 0.118, 0.055]) / PALE
GREY = np.array([0.175, 0.155, 0.135]) / PALE
SOOT = np.array([0.014, 0.013, 0.0125]) / PALE
GRIME = np.array([0.036, 0.032, 0.029]) / PALE  # charcoal dust that is ground into the clay
EARTH = np.array([0.120, 0.085, 0.055]) / PALE
PITCH = 0.0011  # metres of a texel of the clay
BED = 640  # rows of the chart with clay. Below them lies broken stone
STONE = 0.00062  # metres of a texel there
DULL = 0.181  # linear grey of the dust on the chart of the charcoal


def cracks(h, w, seed, cells, wide):
    """A net of cracks as clay gets them when it dries and burns, from 0 to 1."""
    rng = np.random.default_rng(seed)
    many, high = cells
    i, k = np.meshgrid(np.arange(many), np.arange(high))
    x = (i + rng.uniform(0.05, 0.95, i.shape)) / many
    y = (k + rng.uniform(0.05, 0.95, i.shape)) / high
    v, u = np.mgrid[0:h, 0:w]
    u = u / w + 0.012 * objects.noise(seed + 1, h, w, (26, 26)) + 0.0025 * objects.noise(seed + 2, h, w, (5, 5))
    v = v / h + 0.016 * objects.noise(seed + 3, h, w, (26, 26)) + 0.0035 * objects.noise(seed + 4, h, w, (5, 5))
    near = np.full((2, h, w), 9.0)
    for cx, cy in zip(x.ravel(), y.ravel(), strict=True):
        d = np.hypot(((u - cx + 0.5) % 1 - 0.5) * many, ((v - cy + 0.5) % 1 - 0.5) * high)
        near[1] = np.minimum(near[1], np.maximum(near[0], d))
        near[0] = np.minimum(near[0], d)
    return np.exp(-(((near[1] - near[0]) / wide) ** 2))


def chart(size=1024):
    """Clay in the upper part and broken chalk in the lower one, both pale."""
    h, w = BED, size
    grit = objects.noise(601, h, w, (3.0, 2.8))
    lump, cloud = objects.noise(603, h, w, (9, 8)), objects.noise(604, h, w, (44, 38))
    smear = objects.noise(605, h, w, (20, 12))
    some = ease(-0.4, 0.9, objects.noise(606, h, w, (60, 50)))
    wide, small = cracks(h, w, 610, (13, 8), 0.034), cracks(h, w, 620, (37, 23), 0.06)
    net = np.maximum(wide * (0.25 + 0.75 * some), 0.45 * small * some)
    chips = np.clip(objects.noise(607, h, w, (3.4, 3.0)) - 2.0, 0, 0.6) / 0.6
    tone = 1 + 0.10 * cloud + 0.06 * lump + 0.06 * grit + 0.05 * smear + 0.40 * chips
    tone = tone * (1 - 0.80 * net)
    colour = np.full(3, 199.0) * np.clip(tone, 0.1, 1.27)[:, :, None] ** 0.55
    height = 0.0007 * lump + 0.00018 * grit + 0.0007 * smear + 0.0004 * chips - 0.0030 * net
    clay = objects.chart(colour, np.full((h, w), 0.93), height, (PITCH, PITCH))

    h = size - BED
    grit = objects.noise(631, h, w, (2.8, 2.8))
    lump, cloud = objects.noise(633, h, w, (13, 11)), objects.noise(634, h, w, (50, 40))
    pit = np.clip(objects.noise(635, h, w, (3.4, 3.0)) - 1.5, 0, 1)
    split = np.clip(0.05 - np.abs(objects.noise(636, h, w, (60, 30))), 0, 0.05) / 0.05
    tone = 1 + 0.08 * cloud + 0.06 * lump + 0.05 * grit - 0.45 * pit - 0.40 * split
    colour = np.full(3, 199.0) * np.clip(tone, 0.1, 1.27)[:, :, None] ** 0.55
    height = 0.0008 * lump + 0.00010 * grit - 0.0009 * pit - 0.0006 * split
    rock = objects.chart(colour, np.full((h, w), 0.90), height, (STONE, STONE))
    return smithy.plainer([np.concatenate([a, b]) for a, b in zip(clay, rock, strict=True)], (15, 30, 32), 60)


def outline(many, closer=0.0):
    """The plan of the body: a rectangle whose corners have worn round. Gives
    points, the way out at each of them, and how far round they are. The more
    closer is, the more of the points lie at its corners."""
    t = np.linspace(0, TAU, 4001)
    c, s = np.cos(t), np.sin(t)
    far = (np.abs(c) ** 6 + np.abs(s) ** 6) ** (-1 / 6)
    line = np.column_stack([0.5 * LONG * far * c, 0.5 * BROAD * far * s])
    line *= (1 + 0.012 * np.sin(2 * t + 0.5) + 0.010 * np.sin(5 * t + 1.0) + 0.006 * np.sin(9 * t))[:, None]
    run = np.append(0, np.cumsum(np.linalg.norm(np.diff(line, axis=0), axis=1)))
    way = unit(np.diff(line, axis=0))
    pace = np.append(0, np.cumsum(np.diff(run) * (1 + closer * np.abs(way[:, 0] * way[:, 1]))))
    at = np.interp(np.linspace(0, pace[-1], many + 1)[:-1], pace, run)
    p = np.column_stack([np.interp(at, run, line[:, k]) for k in (0, 1)])
    step = np.roll(p, -1, axis=0) - np.roll(p, 1, axis=0)
    return p, unit(np.column_stack([step[:, 1], -step[:, 0]])), at, run[-1]


def level(x, y):
    """How high the clay on the top lies."""
    p = np.stack([x, y, 0 * x], axis=-1)
    far = np.hypot(x - BOWL[0], (y - BOWL[1]) / 1.05)
    edge = np.maximum(np.abs(x) / (0.5 * LONG), np.abs(y) / (0.5 * BROAD))
    worn = 0.030 * np.exp(-(((x - 0.44) / 0.10) ** 2) - ((y / 0.17) ** 2))  # where the iron is drawn out
    return (RIM - 0.006 + 0.010 * rough_lumps(p, 0.16, 3) + 0.004 * rough_lumps(p, 0.045, 4) - worn
            - 0.012 * ease(1.0, 0.55, edge) - 0.052 * ease(0.27, 0.13, far))  # fmt: skip


def grime(p):
    """How black the top is, from 0 to 1. In front, where iron and sleeves rub
    over the rim, some of it wears off again."""
    x, y = p[..., 0], p[..., 1]
    n, m, fine = (rough_lumps(p * [1, 1, 0], size, seed) for size, seed in ((0.13, 71), (0.045, 72), (0.018, 73)))
    far = np.hypot(x - BOWL[0], y - BOWL[1]) + 0.060 * n + 0.030 * m
    worn = np.exp(-(((x - 0.44) / 0.10) ** 2) - ((y / 0.21) ** 2)) * ease(-0.5, 0.4, m)
    return np.clip(0.42 + 0.56 * ease(0.47, 0.28, far) + 0.20 * m + 0.14 * fine - 0.45 * worn, 0, 0.98)


def heat(p):
    """Tints for what the fire has done to clay at these places."""
    x, y, z = p[..., 0], p[..., 1], p[..., 2]
    n, m = rough_lumps(p, 0.13, 11), rough_lumps(p, 0.05, 12)
    fire = np.linalg.norm(p - np.array([BOWL[0] - 0.10, 0.0, RIM + 0.03]), axis=-1) + 0.045 * n + 0.015 * m
    tone = CLAY * (1 + 0.16 * n + 0.10 * m)[..., None]
    tone = mix(tone, CLAY * [1.25, 1.22, 1.18], 0.5 * ease(0.1, 0.7, rough_lumps(p, 0.21, 14)))
    tone = mix(tone, RED * (1 + 0.15 * m)[..., None], 0.85 * ease(0.46, 0.30, fire))
    tone = mix(tone, GREY * (1 + 0.20 * m)[..., None], 0.80 * ease(0.33, 0.25, fire))
    top = ease(RIM - 0.050, RIM - 0.012, z + 0.010 * m) * ease(RIM + 0.09, RIM + 0.03, z)
    tone = mix(tone, GRIME * (1 + 0.25 * m)[..., None], grime(p) * top)
    tone = mix(tone, SOOT * (1.5 + 0.5 * m)[..., None], 0.95 * ease(0.27, 0.17, fire))
    # Smoke and black dust have run down from the rim, and rain and mud up from the ground.
    down = RIM - z + 0.10 * lumps(np.stack([x, y, 0.15 * z], axis=-1), 0.055, 15) + 0.05 * n
    tone = mix(tone, GRIME, 0.80 * ease(0.26, -0.02, down) * (0.55 + 0.45 * ease(-0.5, 0.5, m)))
    tone = mix(tone, EARTH * (1 + 0.2 * m)[..., None], 0.75 * ease(0.17, 0.02, z + 0.06 * n))
    return np.clip(tone, 0.01, 1.95)


def body():
    """The clay from the ground over the rim into the bowl."""
    p, out, run, whole = outline(208, 6)  # close at the corners, or low sun shows its flat sides
    around = len(p)
    turn = np.linspace(0.18, 1, 7) * TAU / 4
    up = np.concatenate([np.linspace(-DEEP, RIM - 0.045, 42), RIM - 0.045 + 0.045 * np.sin(turn)])
    push = np.concatenate([np.zeros(42), -0.040 * (1 - np.cos(turn))])
    rings, uv = [], []
    loop = np.append(run, whole)
    for z, inward in zip(up, push, strict=True):
        batter = 0.030 * (1 - z / RIM) - 0.012 * np.sin(np.pi * np.clip(z / RIM, 0, 1))
        base = np.column_stack([p + (batter + inward) * out, np.full(around, z)])
        rough = 0.013 * rough_lumps(base, 0.17, 1) + 0.0045 * rough_lumps(base, 0.06, 2)
        base[:, :2] += (rough - 0.010)[:, None] * out
        ring = base
        if z > RIM - 0.046:
            t = (z - RIM + 0.045) / 0.045
            ring = base * [1, 1, 0] + np.array([0, 0, 1]) * ((1 - t) * z + t * level(base[:, 0], base[:, 1]))[:, None]
        rings.append(ring)
    far = np.linalg.norm(np.diff(rings, axis=0), axis=2).mean(axis=1)
    far = np.append(0, np.cumsum(far))
    for v in (6 + far / far[-1] * (BED - 12)) / 1024:
        uv.append(np.column_stack([3 * loop / whole, np.full(around + 1, v)]))

    def flat(ring):
        q = ring[np.append(np.arange(around), 0)]
        return np.column_stack([0.5 + q[:, 0] / (PITCH * 1024 * 1.05), (0.5 * BED + q[:, 1] / (PITCH * 1.34)) / 1024])

    rim = rings[-1]
    rings.append(rim)
    uv.append(flat(rim))
    for t in np.append(1 - np.linspace(0, 1, 38)[1:-1] * 0.86, 0.02):
        ring = rim[:, :2] * t + BOWL * (1 - t)
        ring = np.column_stack([ring, level(ring[:, 0], ring[:, 1])])
        rings.append(ring)
        uv.append(flat(ring))
    rings = np.array(rings)
    clay = objects.shell("Body", rings, np.array(uv), 1.0, heat(rings))
    # Nobody sees what lies below the charcoal and below the wall.
    x, y, z = clay[0][:, :3].T
    under = (z > RIM - 0.09) & (np.hypot(x - BOWL[0], y - BOWL[1]) < 0.27)
    under |= (z > LOW + 0.02) & (x < INNER - 0.05) & (np.abs(y) < 0.33)
    return smithy.thrifty(*smithy.without(clay, under[clay[1]].all(axis=1)))


def crest(y):
    """The top of the wall. It has crumbled, more at its ends."""
    q = np.stack([0 * y, y, 0 * y], axis=-1)
    return WALL - 0.015 - 0.13 * np.abs(y / 0.41) ** 4 + 0.020 * rough_lumps(q, 0.13, 21) - 0.03 * ease(0.10, 0.36, y)


def wall():
    """The low wall that keeps the heat from the bellows."""
    around, rows = 184, 23
    half, thick = 0.410, 0.5 * (INNER + 0.5 * LONG)
    middle = INNER - thick
    t = np.linspace(0, TAU, 4001)
    c, s = np.cos(t), np.sin(t)
    far = (np.abs(c / thick) ** 5 + np.abs(s / half) ** 5) ** (-1 / 5)
    line = np.column_stack([far * c, far * s])
    out = unit(np.sign(line) * np.abs(line / [thick, half]) ** 4 / [thick, half])
    step = np.linalg.norm(np.diff(line, axis=0), axis=1)
    run = np.append(0, np.cumsum(step))
    # Where it turns, its points lie closer together, as in the body.
    turn = np.abs(out[1:, 0] * out[1:, 1])
    pace = np.append(0, np.cumsum(step * (1 + 5 * turn)))
    pick = np.interp(np.linspace(0, pace[-1], around + 1), pace, np.arange(len(t)))
    at, *p = (np.interp(pick, np.arange(len(t)), it) for it in (run, *line.T, *out.T))
    p = np.column_stack(p)[:-1]
    a = np.linspace(0, TAU / 4, 11)[1:]
    # For each ring: how far up, how far over the round edge, and how narrow it is along X and along Y.
    form = [(g, 0, 1, 1) for g in np.linspace(0, 0.86, rows)]
    form += [(0.86 + 0.14 * np.sin(b), np.sin(b), 0.48 + 0.52 * np.cos(b), 0.88 + 0.12 * np.cos(b)) for b in a]
    form += [(1, 1, x, y) for x, y in ((0.37, 0.853), (0.26, 0.826), (0.14, 0.797), (0.02, 0.768))]
    rings = []
    for g, over, x, y in form:
        q = np.column_stack([middle + x * p[:, 0] - 0.022 * g, y * p[:, 1], 0 * at[:-1]])
        q[:, 2] = LOW + g * (crest(q[:, 1]) - LOW)
        lump = 0.014 * rough_lumps(q, 0.14, 22) + 0.0045 * rough_lumps(q, 0.05, 23)
        q[:, :2] += lump[:, None] * p[:, 2:] * (1 - over) ** 0.5
        q[:, 2] += 0.007 * rough_lumps(q, 0.07, 26) * over + 0.006 * (1 - (x / 0.48) ** 2) * (x < 0.48)
        rings.append(q)
    # Below it turns in, so that no gap is left over the stones. The chart goes
    # round the sides, and from the top row on, which is there twice, it lies flat.
    foot = rings[0] * [0.8, 0.95, 1] + [0.2 * middle, 0, -0.012]
    top = rows + 6
    rings = np.array([foot, *rings[:top], *rings[top - 1 :]])
    far = np.append(0, np.cumsum(np.linalg.norm(np.diff(rings, axis=0), axis=2).mean(axis=1)))
    uv = np.empty((len(rings), around + 1, 2))
    uv[:, :, 0] = 2 * at / run[-1] + 0.37
    uv[:, :, 1] = (24 + far[:, None] / PITCH) / 1024
    flat = rings[top + 1 :, np.append(np.arange(around), 0), :2] / (PITCH * 1.34)
    uv[top + 1 :] = (flat + [512, 0.5 * BED]) / 1024
    skin = objects.shell("Wall", rings, uv, 1.0, burnt(rings))
    # Behind the ring of clay it is open, or one would see it in the hole.
    x, y, z = skin[0][:, :3].T
    hole = (x > middle) & (np.hypot(y - MOUTH[1], z - MOUTH[2]) < 0.075)
    return smithy.thrifty(*smithy.without(skin, hole[skin[1]].all(axis=1)))


def burnt(p):
    """The colours of the wall. Flames and smoke have licked up its inner face
    from the mouth of the pipe, wider the higher they came. Beside the mouth it
    was too hot for soot: the clay there is grey, and red round that."""
    tone = heat(p)
    middle = 0.5 * (INNER - 0.5 * LONG)
    inner = ease(middle - 0.05, middle + 0.05, p[..., 0] + 0.02 * lumps(p, 0.06, 24))
    n, m = rough_lumps(p, 0.09, 25), rough_lumps(p * [1, 1, 0.45], 0.028, 27)
    up = np.clip(p[..., 2] - MOUTH[2] + 0.06, 0, None)
    side = np.abs(p[..., 1]) + 0.035 * n + 0.012 * m
    tone = mix(tone, GRIME * (1 + 0.3 * m)[..., None], 0.80 * inner * ease(0.42, 0.24, side))
    tone = mix(tone, SOOT * (1 + 0.3 * m)[..., None], 0.96 * inner * ease(0.10 + 0.55 * up, 0.02 + 0.40 * up, side))
    far = np.hypot(p[..., 1] - MOUTH[1], p[..., 2] - MOUTH[2]) + 0.022 * n + 0.008 * m
    bare = inner * ease(0.050, -0.005, p[..., 2] - MOUTH[2] + 0.020 * n + 0.008 * m)
    tone = mix(tone, mix(RED, GREY, 0.4) * (0.62 + 0.16 * m)[..., None], 0.70 * bare * ease(0.170, 0.110, far))
    tone = mix(tone, GREY * (0.62 + 0.20 * m)[..., None], (0.30 * inner + 0.45 * bare) * ease(0.105, 0.070, far))
    return np.clip(tone, 0.01, 1.95)


def mouth():
    """The clay round the end of the pipe, put on again and again. The heat has
    turned its lip to black glass."""
    around = 60
    line = np.array([(-0.075, 0.139), (-0.049, 0.134), (-0.031, 0.123), (-0.020, 0.102), (-0.011, 0.078),
                     (-0.003, 0.061), (0.0, 0.049), (-0.001, 0.040), (-0.006, 0.033), (-0.014, 0.0285),
                     (-0.030, 0.026), (-0.060, 0.025), (-0.110, 0.024)])  # fmt: skip
    k = np.linspace(0, len(line) - 1, 34)
    line = np.column_stack([np.interp(k, np.arange(len(line)), line[:, i]) for i in (0, 1)])
    a = np.arange(around) * TAU / around
    r = line[:, 1, None] * (1 + 0.07 * np.sin(2 * a + 1) + 0.04 * np.sin(3 * a) + 0.03 * np.sin(5 * a + 2))
    rings = np.stack([np.broadcast_to(line[:, 0, None], r.shape), r * np.cos(a), 0.9 * r * np.sin(a)], axis=-1) + MOUTH
    drops = 0.0035 * rough_lumps(rings, 0.018, 32) * ease(0.085, 0.060, r)
    rings[..., 0] += (0.010 * rough_lumps(rings, 0.055, 31) + drops) * ease(0.028, 0.045, r)
    far = np.append(0, np.cumsum(np.linalg.norm(np.diff(line, axis=0), axis=1)))
    uv = np.empty((len(line), around + 1, 2))
    uv[:, :, 0] = 0.2 + np.linspace(0, 0.40, around + 1)
    uv[:, :, 1] = (0.1 + far / (PITCH * 1024))[:, None]
    glass = ease(0.076, 0.056, r + 0.014 * lumps(rings, 0.035, 33))
    tone = mix(burnt(rings), np.array([0.018, 0.021, 0.018]) / PALE, glass)
    tone = mix(tone, SOOT * 0.35, 1.0 * (r < 0.0275))
    skin = objects.shell("Mouth", rings, uv, 1 - 0.62 * glass, np.clip(tone, 0.008, 1.95))
    # The lid over its wide end would be seen in the hole.
    lid = skin[0][:, 13] < uv[0, 0, 1] + 0.001
    return smithy.thrifty(*smithy.without(skin, lid[skin[1]].all(axis=1)))


def rubble():
    """Chalk in the sides, in rough courses. Clay covers a part of it."""
    rng = np.random.default_rng(1368)
    p, out, _, whole = outline(900)
    at, size, way = [], [], []
    z = 0.02
    for high in (0.125, 0.140, 0.118, 0.130, 0.108):
        s = rng.uniform(0, 0.2)
        end = s + whole
        while s < end - 0.06:
            wide = rng.uniform(0.10, 0.235) if high > 0.11 else rng.uniform(0.09, 0.19)
            wide = min(wide, end - s)
            tall = high * rng.uniform(0.76, 1.02)
            k = int((s + wide / 2) % whole / whole * 900)
            deep = rng.uniform(0.13, 0.17)
            v = z + 0.5 * high + rng.uniform(-0.012, 0.012)
            batter = 0.030 * (1 - v / RIM) - 0.012 * np.sin(np.pi * v / RIM)
            # On the side of the bellows rain and heat have washed out the joints.
            stand = rng.normal(0.0015, 0.0055) + 0.009 * ease(0.3, 0.9, -out[k][0])
            place = np.append(p[k] + out[k] * (batter + stand - 0.5 * deep), v)
            if v < RIM - 0.075 or abs(place[0]) < 0.40:
                at.append(place)
                size.append([wide * 1.05, tall * 1.06, deep])
                way.append([np.append([-out[k][1], out[k][0]], 0), [0, 0, 1], np.append(out[k], 0)])
            s += wide + rng.uniform(0.002, 0.016)
        z += high * 0.985
    at, size, way = np.array(at), np.array(size), np.array(way)
    tilt = smithy.turns(0 * at[:, 0], 0 * at[:, 0], rng.normal(0, 0.05, len(at)))
    shape = smithy.rocks(rng, size, smithy.SET, rng.uniform(11, 20, len(at)))
    points = np.einsum("pkj,pnk->pnj", way, np.einsum("pij,pnj->pni", tilt, shape)) + at[:, None]
    return chalk(rng, points, shape)


def chalk(rng, points, shape, colours=None, build=smithy.SET):
    """The skin of stones: each side has a place of its own on the chart."""
    many = len(points)
    # Measured on the box, so that the chart is not drawn out over the corners.
    half = 0.5 * np.ptp(shape, axis=1)[:, None]
    q = half * build.at[build.node]
    axis = build.way // 2
    u = np.choose(axis, [q[..., 1], q[..., 0], q[..., 0]])
    v, tall = (np.choose(axis, [it[..., 2], it[..., 2], it[..., 1]]) for it in (q, half))
    # The rows with stone do not repeat. A side lies between the first and the last of them.
    shift = rng.random((many, 6, 2))[:, build.way]
    first, room = (BED + 4) * STONE + tall, (1016 - BED) * STONE - 2 * tall
    uv = np.stack([shift[..., 0] + u / (1024 * STONE), (first + room * shift[..., 1] + v) / (1024 * STONE)], axis=-1)
    p = points[:, build.node]
    n, m = rough_lumps(p, 0.10, 41), rough_lumps(p, 0.035, 42)
    tone = CHALK * (rng.normal(1.0, 0.09, (many, 1)) * (1 + 0.09 * n))[..., None]
    tone = mix(tone, tone * [0.92, 0.84, 0.70], rng.uniform(0.0, 0.8, (many, 1)))
    # Clay is smeared over them, soot has run down and mud splashed up.
    tone = mix(tone, CLAY * (1 + 0.12 * m)[..., None], 0.80 * ease(-0.05, 0.40, n + 0.5 * m + 0.05))
    black = (colours or heat)(p)
    down = RIM - p[..., 2] + 0.10 * lumps(p * [1, 1, 0.15], 0.055, 15) + 0.05 * n
    fire = np.linalg.norm(p - np.array([BOWL[0] - 0.10, 0.0, RIM + 0.03]), axis=-1)
    tone = mix(tone, black, np.maximum(0.92 * ease(0.50, 0.38, fire), 0.70 * ease(0.30, 0.0, down)))
    tone = mix(tone, EARTH * (1 + 0.2 * m)[..., None], 0.72 * ease(0.19, 0.02, p[..., 2] + 0.06 * n))
    return smithy.thrifty(*build.shell(points, uv, 1.0, np.clip(tone, 0.01, 1.95), edges="none"), 1)


def wall_stones():
    """Some lie in the wall too, in its back, its face and on its top."""
    rng = np.random.default_rng(77)
    at, size, way = [], [], []
    for face in (-1, 1):
        for z, high in ((0.735, 0.110), (0.840, 0.105), (0.930, 0.085)):
            y = -0.39 + rng.uniform(0, 0.03)
            while y < 0.32:
                wide = min(rng.uniform(0.09, 0.20), 0.39 - y)
                m = y + wide / 2
                # They end below the round top. In front the wall is round at its ends
                # too, and a stone would stand out of it.
                top = min(crest(np.array(y)), crest(np.array(y + wide))) - 0.030
                tall = min(high, top - z + 0.5 * high)
                fits = face < 0 or 0.17 < abs(m) < 0.31 - 0.5 * wide
                if tall > 0.6 * high and fits:
                    deep, stand = 0.10, rng.uniform(0.004, 0.018) if face < 0 else rng.uniform(-0.004, 0.008)
                    x = (INNER if face > 0 else -0.5 * LONG) - 0.022 * (z - 0.63) / 0.39
                    at.append([x + face * (stand - 0.5 * deep), m, z - 0.5 * (high - tall)])
                    size.append([wide * 1.04, tall * rng.uniform(0.85, 1.05), deep])
                    way.append([[0, face, 0], [0, 0, 1], [face, 0, 0]])
                y += wide + rng.uniform(0.004, 0.02)
    at, size, way = np.array(at), np.array(size), np.array(way, dtype=float)
    shape = smithy.rocks(rng, size, smithy.SET, rng.uniform(8, 14, len(at)))
    out = [chalk(rng, np.einsum("pkj,pnk->pnj", way, shape) + at[:, None], shape, burnt)]
    y = np.array([-0.235, -0.065, 0.095, 0.225])
    size = np.column_stack([[0.15, 0.17, 0.14, 0.11], [0.16, 0.18, 0.17, 0.15], np.full(4, 0.075)])
    at = np.column_stack([0.5 * (INNER - 0.5 * LONG) - 0.022 + rng.normal(0, 0.010, 4), y, crest(y) - 0.030])
    shape = smithy.rocks(rng, size)
    turn = smithy.turns(TAU / 4 + rng.normal(0, 0.1, 4), rng.normal(0, 0.06, 4), 0 * y)
    points = np.einsum("pij,pnj->pni", turn, shape) + at[:, None]
    return [*out, chalk(rng, points, shape, burnt, smithy.ROCK)]


def heap(x, y):
    """How high the black charcoal lies round the fire."""
    far = np.hypot(x - BOWL[0], y - BOWL[1])
    back = ease(0.10, -0.20, x)  # more of it towards the wall
    side = ease(0.05, 0.22, np.abs(y))
    high = (0.022 + 0.040 * back * side + 0.012 * side) * ease(0.37, 0.22, far)
    return high * ease(0.115, 0.185, far)


def fines(x, y):
    """How thick dust and small ash lie there. It comes to an end in patches."""
    p = np.stack([x, y, 0 * x], axis=-1)
    n, m, fine = rough_lumps(p, 0.12, 51), rough_lumps(p, 0.038, 52), rough_lumps(p, 0.013, 53)
    far = np.hypot(x - BOWL[0], y - BOWL[1]) + 0.055 * n + 0.020 * m
    return 0.0135 * ease(0.42, 0.25, far) + 0.75 * heap(x, y) + 0.0030 * m + 0.0014 * fine - 0.0035


def embers(x, y):
    """The bed of the fire. Its edge goes down below the dust round it."""
    p = np.stack([x, y, 0 * x], axis=-1)
    n = rough_lumps(p, 0.045, 61)
    far = np.hypot(x - BOWL[0], y - BOWL[1]) / FIRE + 0.10 * rough_lumps(p, 0.10, 64) + 0.05 * n
    high = 0.697 + 0.013 * (1 - far**2) + 0.005 * n + 0.002 * rough_lumps(p, 0.014, 62)
    return high - 0.045 * ease(0.78, 1.0, far)


def round_fire(near, far, rows, around=144):
    """Places round the fire, up to the wall and the rim."""
    a = np.linspace(0, TAU, around + 1)
    t = np.linspace(near, far, rows)[:, None]
    x = np.clip(BOWL[0] + t * np.cos(a), INNER - 0.012, 0.5 * LONG - 0.030)
    return x, np.clip(BOWL[1] + t * np.sin(a), 0.030 - 0.5 * BROAD, 0.5 * BROAD - 0.030)


def cold():
    """The dust round the fire. Next to the fire it is grey from ash, further
    out black, and at its edge it has the colour of the clay below it."""
    x, y = round_fire(FIRE - 0.025, 0.43, 34)
    thick = fines(x, y)
    p = np.stack([x, y, level(x, y) + thick], axis=-1)
    n, m = rough_lumps(p, 0.055, 54), rough_lumps(p, 0.017, 55)
    far = np.hypot(x - BOWL[0], y - BOWL[1])
    ashy = ease(0.29, 0.18, far + 0.05 * n) * ease(-0.35, 0.55, m + 0.6 * n)
    tone = mix(smithy.BLACK_DUST * (0.95 + 0.3 * n + 0.2 * m)[..., None], np.array([1.05, 1.0, 0.93]), 0.75 * ashy)
    tone = mix(heat(p) * PALE / DULL, tone, ease(0.0, 0.0050, thick + 0.001 * m))
    skin = smithy.sheet(p, 0.0, 1.0, np.clip(tone, 0.02, 1.95))
    skin = smithy.without(skin, (thick < -0.0015).ravel()[skin[1]].all(axis=1))
    return smithy.thrifty(*smithy.dusted(*skin))


def hot():
    """The dust and the ash between the burning pieces."""
    x, y = round_fire(0.004, FIRE + 0.006, 16, 72)
    p = np.stack([x, y, embers(x, y)], axis=-1)
    m = rough_lumps(p, 0.02, 63)
    return smithy.thrifty(*smithy.dusted(*smithy.sheet(p, 0.0, 1.0, np.clip(0.45 + 0.4 * m, 0.1, 1.5)[..., None])))


def lots(rng, many, apart, sizes, density, broad=(0.42, 0.85)):
    """Pieces between two lengths: where each lies, and its breadth, thickness
    and length. density(far from the fire, x, y) says how likely one is there."""
    half = np.array([0.5 * LONG, 0.5 * BROAD]) - 0.030

    def spread(r, n):
        return r.uniform([INNER + 0.008, -half[1]], half, (n, 2))

    at = smithy.scattered(rng, many, apart, spread,
                          lambda x, y: density(np.hypot(x - BOWL[0], y - BOWL[1]), x, y))  # fmt: skip
    long = sizes[0] * (sizes[1] / sizes[0]) ** rng.random(len(at))
    wide = long * rng.uniform(*broad, len(at))
    return at, np.column_stack([wide, wide * rng.uniform(0.55, 0.95, len(at)), long])


def charcoal():
    """All of it, piece by piece: first what burns, then the black heap round it
    from middling pieces to large ones and at last the crumbs. Gives the black
    pieces and the burning ones."""
    rng = np.random.default_rng(14)
    half = 0.5 * np.array([LONG, BROAD])
    lies = smithy.Heap(rng, lambda x, y: np.where(np.hypot(x - BOWL[0], y - BOWL[1]) < FIRE, embers(x, y),
                                                  level(x, y) + np.maximum(fines(x, y), 0)), -half, half)  # fmt: skip

    def fire(far, x, y):
        return 1.0 * (far < FIRE - 0.012)

    def round_it(far, x, y):
        front = 1 - 0.75 * np.exp(-(((x - 0.36) / 0.16) ** 2) - ((y / 0.10) ** 2))  # the iron goes in there
        return front * (far > FIRE + 0.004) * ease(0.37, 0.24, far)

    def strewn(far, x, y):
        return (far > FIRE - 0.030) * (0.10 + 0.90 * ease(0.44, 0.24, far))

    burning, black = [], []
    for many, apart, sizes, build in (
        (95, 0.021, (0.018, 0.036), smithy.LUMP),
        (34, 0.040, (0.030, 0.050), smithy.CHUNK),
        (90, 0.012, (0.009, 0.018), smithy.CHIP),
    ):
        at, size = lots(rng, many, apart, sizes, fire)
        edge = np.hypot(*(at - BOWL).T) / FIRE
        shade = rng.uniform(0.8, 1.3, (len(at), 1)) * np.ones(3)
        burning.append(lies.pile(at, size, shade, build, ash=rng.uniform(0.1, 0.5 + 0.5 * edge), sink=0.6))
    for many, apart, sizes, build, density in (
        (150, 0.022, (0.020, 0.036), smithy.LUMP, round_it),
        (58, 0.036, (0.036, 0.062), smithy.CHUNK, round_it),
        (26, 0.050, (0.038, 0.075), smithy.CHUNK, None),
        (110, 0.021, (0.018, 0.034), smithy.LUMP, strewn),
        (320, 0.010, (0.008, 0.018), smithy.CHIP, strewn),
    ):
        branch = density is None
        at, size = lots(rng, many, apart, sizes, density or round_it, (0.30, 0.45) if branch else (0.42, 0.85))
        far = np.hypot(*(at - BOWL).T)
        shade = rng.uniform(0.7, 1.35, (len(at), 1)) * np.ones(3)
        ash = 0.75 * np.exp(-(((far - FIRE) / 0.035) ** 2)) * rng.random(len(at))
        black.append(lies.pile(at, size, shade, build, ash, branch))
    at, size = lots(rng, 620, 0.004, (0.003, 0.0085), strewn)
    shade = rng.uniform(0.7, 1.6, (len(at), 1)) * np.ones(3)
    black.append(smithy.thrifty(*smithy.crumbs(rng, np.column_stack([at, lies.at(*at.T)]), size[:, 2], shade), 1))
    # Some have fallen down and lie at the foot.
    p, way, *_ = outline(400)
    k = rng.integers(0, 400, 34)
    long = 0.008 + 0.026 * rng.random(34) ** 2
    at = np.column_stack([p[k] + way[k] * rng.uniform(0.035, 0.16, (34, 1)), 0.18 * long])
    size = np.column_stack([long * 0.65, long * 0.55, long])
    shade = rng.uniform(0.8, 1.2, (34, 1)) * np.ones(3)
    black.append(smithy.thrifty(*smithy.coals(rng, at, size, shade, smithy.BIT), 1))
    return black, burning


def main():
    clay = [body(), wall(), mouth(), rubble(), *wall_stones()]
    black, burning = charcoal()
    objects.write(Path(sys.argv[-1]), [("stone", chart(), clay), ("other", smithy.coal_chart(), [cold(), *black]),
                                       ("straw", None, [hot(), *burning])])  # fmt: skip
    print(f"The rim lies at z = {RIM:.3f}, the pipe ends at {MOUTH.tolist()}, the wall goes up to z = {WALL:.3f}")
    print(f"The burning charcoal goes up to z = {max(v[:, 2].max() for v, _ in burning):.3f}")


if __name__ == "__main__":
    main()
