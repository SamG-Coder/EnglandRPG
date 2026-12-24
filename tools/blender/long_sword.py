"""A long sword, which one hand can hold and two hands can use.

    blender.exe tools/blender/long_sword.py fixtures/arms/long.bin

R: Oakeshott's type XVIa of the fourteenth century: a hollow down the upper half
of the blade, below it a flat diamond with a ridge that runs into a stiff point,
a straight cross, a disc for a pommel, and a grip with room for two fists.
docs/history/long-sword.md has the measured swords that the sizes lie among. It
copies none of them.

C: a soldier has used it for some years and looked after it. Both edges have
nicks and have been to the stone since. The mark in the hollow is latten, laid
into cut lines, and part of its ring has fallen out. One arm of the cross is a
little bent. The leather of the grip has a seam down one side, is dark where the
two hands close and worn through to the cord behind the cross.

Millimetres about the middle of the closed right hand, +Z to the point. The left
hand lies a hundred farther down.
"""
from pathlib import Path
import sys

import numpy as np

import objects

THROAT, LENGTH, RADIUS = 51.0, 925.0, 25.5
POMMEL = -150.5 - RADIUS
ARM = 108.0
TAU = np.pi * 2
HOLLOW = 0.34  # Half as wide as this share of the blade.
MARK = 118.0
# Side, place, depth and half the length of each nick.
NICKS = [(1, 171, 0.9, 1.9), (1, 243, 0.45, 1.2), (1, 252, 0.7, 1.6), (1, 326, 1.35, 2.3),
         (1, 409, 0.4, 1.0), (1, 583, 0.55, 1.4), (1, 657, 1.05, 2.0), (1, 669, 0.4, 0.9),
         (1, 748, 0.5, 1.2), (-1, 207, 0.6, 1.4), (-1, 374, 0.85, 1.8), (-1, 541, 0.45, 1.1),
         (-1, 613, 1.15, 2.0), (-1, 624, 0.35, 0.9), (-1, 702, 0.5, 1.3)]  # fmt: skip
# The chart of the steel. Its left half is the blade, half a millimetre to the
# texel. The right half has the parts of the hilt one below the other.
W, H = 256, 2048
BASE = THROAT - 7
FINE = 0.41
RIM, BAR, KNOB, REST = 130, 530, 1070, 1200
ROUND = 388  # Rows once round the rim of the pommel.
RUST = [66, 45, 33]


def shell(name, rings, uv, rough=1.0, tint=1.0):
    return objects.shell(name, np.asarray(rings) * 0.001, np.asarray(uv), rough, tint)


def closed(points):
    """The map runs along the shape and ends where it began."""
    return np.concatenate([points, points[:, :1]], axis=1)


def spot(column, row):
    """A place in the right half of the chart, in texels."""
    return np.stack(np.broadcast_arrays((column + W / 2) / W, row / H), axis=-1)


def wide(z):
    """Half the width of the blade as it was forged."""
    t = np.clip((z - 800) / (LENGTH - 800), 0, 1)
    return np.interp(z, [0, 90, 420, 800], [25.4, 24.1, 19.8, 13.5]) * (1 - 0.975 * t**1.28)


def thick(z):
    return np.interp(z, [0, 60, 300, 520, 700, 800, 860, 900, 917, LENGTH],
                     [3.45, 3.28, 2.9, 2.74, 2.48, 2.22, 1.95, 1.48, 0.95, 0.3])  # fmt: skip


def bite(side, z):
    """How much a nick has taken off this edge."""
    lost = np.zeros_like(z, dtype=float)
    for which, at, deep, half in NICKS:
        if which == side:
            lost = np.maximum(lost, deep * np.clip(1 - np.abs(z - at) / half, 0, 1) ** 0.8)
    return lost


def blade():
    inner = np.array([0, 0.09, 0.17, 0.24, 0.29, 0.32, HOLLOW])
    outer = np.array([0.352, 0.38, 0.45, 0.56, 0.68, 0.79, 0.88, 0.94, 0.97, 0.985, 0.996])
    rows = [-5, 0, *np.arange(4, 846, 6), *(LENGTH - 80 * (1 - np.sin(np.linspace(0, TAU / 4, 22))))]
    for _, at, _, half in NICKS:
        rows += [at + step * half for step in (-1.15, -1, -0.45, 0, 0.45, 1, 1.15)]
    rows = np.unique(np.round(rows, 2))
    rows = rows[np.append(True, np.diff(rows) > 0.12)]
    rings, rough = [], []
    for z in rows:
        # The hollow ends in a tongue. Its columns stay together below it and
        # keep the ridge sharp.
        end = np.clip((z - 415) / 125, 0, 1)
        narrow = 0.28 + 0.72 * np.sqrt(1 - end**2)
        half = np.concatenate([inner * narrow, 1 - (1 - outer) * (1 - HOLLOW * narrow) / (1 - HOLLOW)])
        x = np.concatenate([[-1], -half[::-1], half[1:], [1]])
        x = np.concatenate([x, x[-2:0:-1]])
        side = np.where(np.arange(len(x)) < len(half) * 2, 1, -1)
        bend = np.interp(z, [0, 380, 580, LENGTH], [1.9, 1.7, 1.16, 1.12])
        face = 1 - np.abs(x) ** bend
        lip = 1 - (HOLLOW * narrow) ** bend
        deep = 0.29 * (1 - end**1.7)
        floor = lip - deep * np.sqrt(np.clip(1 - (x / (HOLLOW * narrow)) ** 2, 0, 1))
        inside = np.abs(x) < HOLLOW * narrow
        face = np.where(inside, face + (floor - face) * (1 - end**3), face)
        across = x * wide(z)
        across = np.clip(across, bite(-1, z) - wide(z), wide(z) - bite(1, z))
        rings.append(np.column_stack([across, side * thick(z) * np.maximum(face, 0), np.full_like(x, z + THROAT)]))
        rough.append(1 - 0.08 * np.abs(x) ** 6)
    rings = np.array(rings)
    uv = np.stack([(rings[:, :, 0] * 2 + W / 4) / W, (rings[:, :, 2] - BASE) * 2 / H], axis=2)
    return shell("Blade", rings, closed(uv), rough)


def eight(corner=0.62, soft=0.07):
    """A square with its corners cut off, as (32, 2). Each edge is a narrow face
    of its own, so that the flat ones stay flat."""
    points = np.array([[1, -corner], [1, corner], [corner, 1], [-corner, 1], [-1, corner], [-1, -corner],
                       [-corner, -1], [corner, -1]])  # fmt: skip
    after = np.roll(points, -1, axis=0)
    way = after - points
    long = np.linalg.norm(way, axis=1, keepdims=True)
    steps = [points + way / long * soft, points + way / long * 2.4 * soft]
    steps += [after - way / long * 2.4 * soft, after - way / long * soft]
    return np.stack(steps, axis=1).reshape(-1, 2)


def swell(far, sizes):
    """Half the size of the cross at so many millimetres from its middle. The
    hammer leaves no corner between one size and the next."""
    return np.mean([np.interp(far + d, [0, 13, 34, 80, 100, ARM], sizes) for d in range(-8, 9, 2)])


def cross():
    """A straight bar with broken edges, thickest round the blade and a little
    wider again at its ends."""
    section = eight()
    run = np.append(0, np.cumsum(np.linalg.norm(np.diff(section, axis=0, append=section[:1]), axis=1)))
    run = run / run[-1]
    ends = [ARM, ARM - 0.25, ARM - 0.95, ARM - 1.2, ARM - 2]
    out = np.concatenate([ends, np.arange(102, 0, -4)])
    rings, uv = [], []
    for x in np.concatenate([-out, [0], out[::-1]]):
        far = abs(x)
        close = np.interp(far, [0, ARM - 1.2, ARM - 0.95, ARM - 0.25, ARM], [1, 1, 0.96, 0.82, 0.78])
        high = swell(far, [6.0, 5.8, 4.4, 3.9, 4.9, 5.1]) * close
        deep = swell(far, [6.8, 6.6, 4.7, 4.0, 4.1, 4.1]) * close
        bent = (2.3 if x > 0 else 0.5) * (far / ARM) ** 2.2
        rings.append(np.column_stack([np.full(32, x), section[:, 0] * deep, section[:, 1] * high + THROAT - 5 + bent]))
        uv.append(spot(4 + 112 * run, np.full(33, BAR + 4 + (x + ARM) / FINE)))
    # Both ends once more, with a place on the chart for their faces.
    for end in (0, -1):
        face = closed(spot(84 + rings[end][None, :, 1] / FINE, KNOB + 24 + (rings[end][None, :, 2] - THROAT) / FINE))[0]
        rings.insert(end if end == 0 else len(rings), rings[end])
        uv.insert(end if end == 0 else len(uv), face)
    return shell("Cross", rings, uv)


def pommel():
    """A thick disc with both edges turned off and a sunk round in each face."""
    flat = [(6.2, RADIUS), (6.55, RADIUS - 0.15), (6.9, RADIUS - 0.55), (7.4, RADIUS - 1.15),
            (12.9, 17.35), (13.4, 16.7), (13.65, 16.2), (13.73, 15.6), (13.73, 14.7), (13.65, 14.2),
            (13.35, 13.8), (12.75, 13.5), (12.5, 13.1), (12.45, 12.5), (12.45, 6), (12.45, 0.3)]  # fmt: skip
    q = np.arange(72) * TAU / 72
    turn = np.arange(73) / 72
    rings, uv = [], []

    def ring(y, r, rim):
        x, z = r * np.cos(q), r * np.sin(q)
        rings.append(np.column_stack([x, np.full(72, y), z + POMMEL]))
        if rim:
            uv.append(spot(np.full(73, 20 + y / FINE), RIM + 2 + ROUND * turn))
        else:
            loop = np.append(np.arange(72), 0)
            uv.append(spot(64 + x[loop] / FINE, 64 + z[loop] / FINE))

    for y, r in flat[::-1]:
        ring(-y, r, False)
    for y in (-6.2, -5.4, 0, 5.4, 6.2):
        ring(y, RADIUS, True)
    for y, r in flat:
        ring(y, r, False)
    return shell("Pommel", rings, uv)


def rivet():
    """A block under the pommel, and the end of the tang hammered down over it."""
    q = (np.arange(32) + 0.5) * TAU / 32
    box = np.column_stack([np.cos(q), np.sin(q)]) / np.maximum(np.abs(np.cos(q)), np.abs(np.sin(q)))[:, None]
    box = box * np.minimum(1, 1.62 / np.abs(box).sum(axis=1))[:, None]
    ball = np.column_stack([np.cos(q), np.sin(q)]) * (1 + 0.05 * np.cos(3 * q + 0.6) + 0.03 * np.cos(5 * q))[:, None]
    foot = POMMEL - RADIUS
    rings = [np.column_stack([box * [a, b], np.full(32, foot + z)])
             for z, a, b in [(2.2, 7.0, 5.6), (0, 6.9, 5.5), (-1.3, 6.75, 5.35), (-1.7, 6.5, 5.1),
                             (-4.3, 4.75, 3.95), (-4.6, 4.4, 3.6)]]  # fmt: skip
    rings += [np.column_stack([ball * r * [1.12, 1], np.full(32, foot + z) + 0.12 * (r > 1) * np.sin(2 * q)])
              for z, r in [(-4.62, 3.3), (-5.2, 3.35), (-6.0, 2.95), (-6.5, 2.1), (-6.75, 0.9)]]  # fmt: skip
    rings = np.array(rings)
    return shell("Rivet", rings, closed(spot(24 + rings[:, :, 0] / FINE, KNOB + 24 + rings[:, :, 1] / FINE)))


def tang():
    corner = np.array([[1, -0.6], [1, 0.6], [0.85, 1], [-0.85, 1], [-1, 0.6], [-1, -0.6], [-0.85, -1],
                       [0.85, -1]])  # fmt: skip
    rings = [np.column_stack([corner * [np.interp(z, [-203, -150, 45], [4.2, 5.6, 9.6]),
                                        np.interp(z, [-203, 45], [2.5, 3.0])], np.full(8, z)])
             for z in np.linspace(-203, 45, 24)]  # fmt: skip
    rings = np.array(rings)
    return shell("Tang", rings, closed(spot(100 + rings[:, :, 0], REST + 20 + (rings[:, :, 2] + 203) * 0.2)))


def steel():
    """The blade beside the parts of the hilt."""
    halves = zip(iron(), hilt(), strict=True)
    colour, rough, height, metal = (np.concatenate(pair, axis=1) for pair in halves)
    return objects.chart(colour, np.clip(rough, 0.2, 0.95), height, (0.0005, 0.0005), np.clip(metal, 0, 1))


def mix(old, new, share):
    share = np.clip(share, 0, 1)
    return old + (np.asarray(new) - old) * (share[:, :, None] if np.ndim(old) == 3 else share)


def rusted(colour, rough, rust):
    """Rust over steel, and how much of the metal it leaves. It is dark and dull.
    At its rim the colour changes before the metal goes, because whatever is
    pale and not metal looks like paint."""
    eaten = np.clip((rust - 0.3) / 0.5, 0, 1)
    return mix(colour, RUST, 0.94 * np.clip(2.4 * rust, 0, 1)), mix(rough, 0.74, eaten), 1 - 0.9 * eaten


def mark(x, z):
    """How much of a texel is latten: a cross with broad ends in a ring."""
    out, turn = np.hypot(x, z), np.arctan2(z, x)
    ring = np.clip((0.55 - np.abs(out - 5.9)) / 0.4 + 0.5, 0, 1)
    ring = ring * ((turn < 0.35) | (turn > 1.25))  # Here it has fallen out.
    near, far = np.minimum(abs(x), abs(z)), np.maximum(abs(x), abs(z))
    arm = np.clip((0.42 + 0.052 * far**2 - near) / 0.4 + 0.5, 0, 1) * np.clip((4.3 - far) / 0.4 + 0.5, 0, 1)
    return np.maximum(ring, arm), np.clip((0.55 - np.abs(out - 5.9)) / 0.4 + 0.5, 0, 1)


def iron():
    h, w = H, W // 2
    z = ((np.arange(h) + 0.5) / 2 + BASE - THROAT)[:, None]
    x = ((np.arange(w) + 0.5) / 2 - w / 4)[None]
    side = np.sign(x)
    half = wide(np.clip(z, 0, LENGTH))
    share = np.abs(x) / half
    cloud = objects.noise(1, h, w, (10, 44))
    fine = objects.noise(2, h, w, (0.6, 26))
    pits = 0.70 * objects.noise(3, h, w, (3.0, 3.9)) + 0.17 * objects.noise(9, h, w, (1.2, 1.4))
    pits = pits + 0.72 * objects.noise(4, h, w, (9, 16))
    end = np.clip((z - 415) / 125, 0, 1)
    tongue = HOLLOW * (0.28 + 0.72 * np.sqrt(1 - end**2))
    hollow = np.clip((tongue - share) / 0.05 + 0.5, 0, 1) * (1 - end**3)
    # Clean steel, duller down in the hollow, where no stone comes.
    colour = np.array([176, 176, 174]) * (1 + 0.022 * cloud + 0.018 * fine)[:, :, None]
    colour = colour * (1 - 0.17 * hollow[:, :, None] * [0.9, 1.0, 1.1])
    rough = 0.375 + 0.028 * cloud + 0.022 * fine + 0.075 * hollow
    # It has stained most near the mouth of the scabbard and in the hollow.
    damp = np.interp(z, [0, 25, 120, 420, 925], [1.0, 0.85, 0.35, 0.10, 0.05]) + 0.27 * hollow
    stain = np.clip((objects.noise(5, h, w, (8, 17)) - 1.7 + 1.25 * damp) / 1.9, 0, 1)
    colour = colour * (1 - 0.23 * stain[:, :, None] * [0.7, 1.0, 1.25])
    rough = rough + 0.05 * stain
    # Both edges have been to the stone, by hand and not very evenly. Its marks
    # are finer than a texel, so what is left of them is a duller band.
    slant = np.rint(np.abs(x[0]) * 1.1).astype(int)
    stroke = objects.noise(6, h, w, (7, 0.7))
    stroke = np.stack([np.roll(stroke[:, c], slant[c]) for c in range(w)], axis=1)
    lost = np.where(side > 0, bite(1, z), bite(-1, z))
    near = half - np.abs(x)
    sweep = 3.6 + 0.8 * np.sin(z / 41 + side) + 0.5 * np.sin(z / 14.5 + 2 * side)
    sweep = sweep + 0.3 * objects.noise(7, h, 16, (30, 7))[:, :1]
    sweep = sweep + np.interp(z, [760, 830, 925], [0, 1.2, 3.0])
    bare = np.clip((sweep - near) / 0.9 + 0.5, 0, 1) * np.clip((z - 9) / 16, 0, 1)
    colour = mix(colour, np.array([197, 197, 195]) * (1 + 0.010 * stroke)[:, :, None], bare)
    rough = mix(rough, 0.35 + 0.006 * stroke, bare)
    # The scabbard has drawn fine lines along whatever stands highest.
    line = np.clip(objects.noise(8, h, w, (0.45, 90)) - 0.9, 0, 2)
    lip = np.exp(-(((share - tongue - 0.035) / 0.03) ** 2)) * (1 - end**3) + np.exp(-((x / 0.75) ** 2)) * end**3
    rub = np.clip((0.22 + 0.9 * lip) * line * (z < 930), 0, 0.9) + 0.35 * lip
    colour = mix(colour, [205, 205, 203], 0.55 * rub)
    rough = rough - 0.07 * np.clip(rub, 0, 1)
    height = 1.6e-6 * fine + 7e-7 * stroke * bare - 2.2e-6 * line
    # What other blades have left on it.
    cut = np.random.default_rng(1367)
    for _ in range(26):
        at, off, lean = cut.uniform(130, 800), cut.uniform(-17, 17), cut.uniform(-0.9, 0.9)
        run = (x - off) * np.cos(lean) + (z - at) * np.sin(lean)
        away = (z - at) * np.cos(lean) - (x - off) * np.sin(lean)
        scar = np.exp(-((away / 0.28) ** 2)) * np.clip((cut.uniform(2, 8) - np.abs(run)) / 1.5, 0, 1)
        colour = mix(colour, [203, 202, 200], 0.6 * scar)
        height = height - 7e-6 * scar
    torn = np.clip((lost - near + 0.6) / 0.6, 0, 1) * (lost > 0)
    colour, rough = mix(colour, [208, 207, 204], 0.75 * torn), mix(rough, 0.42, torn)
    latten, line = mark(x, z - MARK)
    # Old rust was scoured away and has left dark freckles. The stone has taken
    # them off the edges, and latten has none.
    rust = np.clip((pits - 2.55 + 0.95 * damp) / 1.1, 0, 1) * (1 - 0.9 * bare) * (1 - torn) * (1 - latten)
    colour, rough, metal = rusted(colour, rough, rust)
    height = height - 1.1e-5 * rust
    # Latten hammered into cut lines. Where it is gone the line is dark.
    gone = line * (1 - latten)
    colour = mix(colour, np.array([196, 152, 84]) * (1 + 0.05 * cloud + 0.05 * fine)[:, :, None], latten)
    colour = mix(colour, [58, 47, 40], 0.85 * np.clip(2 * gone, 0, 1))
    rough = mix(mix(rough, 0.36 + 0.04 * cloud, latten), 0.75, gone)
    height = height - 6e-5 * gone + 6e-6 * latten
    # Grease and dirt where the blade goes into the cross.
    foot = np.clip((3.2 + 0.5 * cloud - z) / 2.6, 0, 1)
    colour, rough = mix(colour, [62, 52, 45], 0.75 * foot), mix(rough, 0.62, 0.8 * foot)
    metal = metal - 0.10 * stain - 0.6 * np.clip(2 * gone - 1, 0, 1) - 0.4 * foot
    # Beside the blade there is nothing to show.
    colour, rough = mix(colour, [197, 197, 195], near < -1.5), mix(rough, 0.34, near < -1.5)
    return colour, rough, height * (near > -1.5), np.where(near < -1.5, 1, metal)


def field(seed, sizes):
    """Noise for the hilt. Round the rim of the pommel it ends as it began."""
    it = objects.noise(seed, H, W // 2, sizes)
    rim = objects.noise(seed + 40, ROUND, W // 2, sizes)
    it[RIM : RIM + ROUND + 4] = rim[(np.arange(ROUND + 4) - 2) % ROUND]
    return it


def hilt():
    h, w = H, W // 2
    row, column = np.arange(h)[:, None] + 0.5, np.arange(w)[None] + 0.5
    cloud = field(21, (12, 14))
    fine = field(22, (0.8, 0.8))
    pits = field(23, (1.9, 1.9)) + 0.8 * field(24, (10, 10))
    # The iron of the hilt kept its dark skin from the fire. Hands, cloth and
    # the belt have rubbed it bright where it stands out.
    skin = np.array([92, 88, 84]) * (1 + 0.07 * cloud + 0.03 * fine)[:, :, None]
    rough = 0.47 + 0.04 * cloud + 0.025 * fine
    rust = np.clip((pits - 2.35) / 1.0, 0, 1)
    worn = np.full((h, w), 0.0)
    disc = (row < RIM)
    out = np.hypot(column - 64, row - 64) * FINE
    face = np.exp(-(((out - 15.2) / 1.1) ** 2)) + np.clip((out - 22.6) / 2.2, 0, 1) + 0.28 * ((out > 17) & (out < 24))
    worn = np.where(disc, face, worn)
    strip = (row >= RIM) & (row < BAR - 2)
    worn = np.where(strip, 0.62 + 0.3 * np.clip(np.abs(column - 20) * FINE - 4.5, 0, 1), worn)
    bar = (row >= BAR) & (row < KNOB - 4)
    run = ((column - 4) / 112 * 8) % 1  # Along one of its eight sides.
    corner = np.minimum(run, 1 - run)
    tip = np.abs((row - BAR - 4) * FINE - ARM)
    worn = np.where(bar, 0.30 + 0.75 * np.exp(-((corner / 0.09) ** 2)) + np.clip((tip - 96) / 10, 0, 1) * 0.45, worn)
    knob = (row >= KNOB) & (row < REST - 40)
    worn = np.where(knob, 0.55, worn)
    worn = np.clip(worn * (0.72 + 0.20 * cloud + 0.10 * fine), 0, 0.95) * (1 - 0.75 * rust)
    colour = mix(skin, np.array([168, 166, 162]) * (1 + 0.02 * fine)[:, :, None], worn)
    rough = mix(rough, 0.345 + 0.03 * cloud + 0.02 * fine, worn)
    # Dirt stays in the sunk round of the pommel.
    dirt = disc * np.exp(-(((out - 13.1) / 0.7) ** 2)) + disc * (out < 12.8) * 0.35
    colour, rough = mix(colour, [54, 46, 40], 0.7 * dirt), mix(rough, 0.66, 0.7 * dirt)
    scratch = np.clip(field(25, (0.5, 24)) - 1.2, 0, 2) + np.clip(field(26, (24, 0.5)) - 1.3, 0, 2)
    colour = mix(colour, [186, 184, 180], 0.3 * scratch * (1 - dirt))
    colour, rough, metal = rusted(colour, rough, rust)
    height = -2.6e-5 * rust + 2.5e-6 * fine - 4e-6 * scratch + 5e-6 * cloud
    metal = metal - 0.16 * (1 - worn) - 0.3 * dirt
    flat = row >= REST - 40  # Nothing of the rest can be seen.
    colour = np.where(flat[:, :, None], 90.0, colour)
    rough, height, metal = (np.where(flat, flat_, it) for it, flat_ in ((rough, 0.6), (height, 0.0), (metal, 1.0)))
    return colour, rough, height, metal


PITCH = 2.9
AROUND = 48


def turns(z):
    """How often the cord has gone round. A hand winds it a little unevenly."""
    return z / PITCH + 0.13 * np.sin(z / 8.7) + 0.05 * np.sin(z / 3.7 + 2) + 0.16 * np.sin(z / 27 + 1)


def held(z):
    """Where the two hands close."""
    return np.clip(np.exp(-(((z + 2) / 33) ** 4)) + np.exp(-(((z + 100) / 34) ** 4)), 0, 1)


def proud(z, q):
    """How far the cord stands out under the leather. Palms have pressed it
    down. q runs from 0 to 1 round the grip."""
    palm = 0.5 + 0.5 * np.cos(TAU * (q - 0.2))
    slack = 0.10 * np.sin(z / 6.1 + 7 * q) + 0.08 * np.sin(z / 2.3 + 1)
    return 0.92 - 0.42 * held(z) * palm + slack


def girth(z):
    """The grip is an oval, 1.22 times as broad as this is thick. It ends in the
    pommel, a little below where the disc begins."""
    return np.interp(z, [-153, -149.5, -146, -140, -100, -55, -20, 18, 36, 39.5, 42],
                     [8.7, 9.9, 10.15, 9.85, 10.7, 11.05, 11.75, 11.4, 11.95, 11.85, 10.5])  # fmt: skip


def handle():
    """Two halves of ash on the tang, cord wound round them and thin leather
    drawn over it wet, so that every turn of the cord shows."""
    q = np.arange(AROUND) * TAU / AROUND
    ends = [-153, -151, -149.5, -148]
    rows = np.array([*ends, *np.arange(-147, 38.5, PITCH / 5), 39.4, 40.6, 41.4, 42])
    rings, uv, tint = [], [], []
    for z in rows:
        turn = turns(z) + q / TAU
        cord = np.sqrt(np.clip(1 - 0.94 * np.cos(np.pi * turn) ** 2, 0, 1)) * proud(z, q / TAU)
        close = np.clip(min(z + 149, 39 - z) / 2, 0, 1)
        # The two edges of the leather meet in a low ridge at one side.
        seam = np.exp(-(((q - TAU / 2) / 0.10) ** 2))
        r = girth(z) + close * 0.42 * (cord - 0.6) * (1 - 0.6 * seam) + close * 0.35 * seam
        rings.append(np.column_stack([1.22 * r * np.cos(q), r * np.sin(q), np.full(AROUND, z)]))
        uv.append(np.column_stack([np.arange(AROUND + 1) / AROUND, np.full(AROUND + 1, (z + 155) / 200)]))
        tint.append(np.ones((AROUND, 3)))
    return shell("Grip", np.array(rings), np.array(uv), 1.0, np.array(tint))


def cover():
    h, w = 512, 256
    z = ((np.arange(h) + 0.5) / h * 200 - 155)[:, None]
    q = ((np.arange(w) + 0.5) / w)[None]
    cloud, grain = objects.noise(31, h, w, (13, 16)), objects.noise(32, h, w, (0.9, 0.9))
    crease = np.clip(objects.noise(33, h, w, (5, 0.8)) - 1.1, 0, 2)
    turn = (turns(z) + q) % 1
    ridge = np.sqrt(np.clip(1 - (2 * turn - 1) ** 2, 0, 1))
    ridge = 1 - (1 - ridge) * np.clip(proud(z, q), 0, 1)
    # Brown calf, dark with sweat where the two hands close and dry elsewhere.
    colour = np.array([98, 63, 40]) * (1 + 0.09 * cloud + 0.05 * grain)[:, :, None]
    colour = colour * (1 - 0.36 * held(z)[:, :, None] * [0.92, 1.0, 1.06])
    rough = 0.66 + 0.04 * cloud + 0.04 * grain - 0.15 * held(z) * ridge
    colour = colour * (0.72 + 0.30 * ridge)[:, :, None]
    # The turns of the cord are rubbed pale on top.
    pale = np.clip(ridge - 0.86, 0, 1) / 0.14 * np.clip(0.45 + 0.5 * cloud + 0.25 * grain, 0, 1)
    colour = mix(colour, [140, 100, 68], 0.42 * pale)
    colour = colour * (1 - 0.12 * crease)[:, :, None]
    # The seam, drawn together by a slanting stitch every four millimetres.
    over = (q - 0.5) * 78
    split = np.exp(-((over / 0.3) ** 2))
    colour = colour * (1 - 0.55 * split)[:, :, None]
    stitch = np.exp(-((((z / 4 + over * 0.14) % 1 - 0.5) * 4 / 0.42) ** 2)) * np.clip((1.7 - np.abs(over)) / 0.4, 0, 1)
    stitch = stitch * (np.abs(z + 54) < 90)
    colour, rough = mix(colour, [150, 124, 90], 0.85 * stitch), mix(rough, 0.8, stitch)
    # Behind the cross the first finger has worn through to the cord.
    torn = objects.noise(34, h, w, (3.4, 2.2))
    hole = np.hypot((((q - 0.03 + 0.5) % 1) - 0.5) * 78 / 7.5, (z - 30.5) / 6.2) + 0.13 * cloud + 0.09 * torn
    bare = np.clip((1 - hole) / 0.09 + 0.5, 0, 1)
    strand = np.abs(np.sin(np.pi * (46 * q + 1.5 * turn)))
    cord = np.array([150, 124, 88]) * (0.62 + 0.30 * strand * ridge + 0.14 * ridge + 0.05 * grain)[:, :, None]
    colour, rough = mix(colour, cord, bare), mix(rough, 0.86, bare)
    lip = np.exp(-(((hole - 1.07) / 0.05) ** 2)) * (1 - bare)
    colour = mix(colour, [128, 96, 68], 0.6 * lip)
    height = 3.0e-5 * grain + 2e-5 * cloud - 5e-5 * crease + 1.1e-4 * stitch - 1.4e-4 * split
    height = height * (1 - bare) + bare * (9e-5 * strand * ridge - 2.2e-4) + 1.0e-4 * ridge
    # Waxed thread holds both ends of the leather.
    bound = (np.abs(z - 38.2) < 2.3) | (np.abs(z + 147.3) < 2.3)
    thread = np.abs(np.sin(np.pi * (z / 0.92 + q)))
    waxed = np.array([88, 70, 50]) * (0.55 + 0.5 * thread + 0.05 * grain)[:, :, None]
    colour = np.where(bound[:, :, None], waxed, colour)
    rough = np.where(bound, 0.62 + 0.04 * grain, rough)
    height = np.where(bound, 2.2e-4 * thread, height)
    return objects.chart(colour, np.clip(rough, 0.3, 0.95), height, (0.0003, 0.00039))


if __name__ == "__main__":
    objects.write(Path(sys.argv[-1]), [
        ("metal", steel(), objects.tidy([blade(), cross(), pommel(), rivet(), tang()])),
        ("leather", cover(), objects.tidy([handle()])),
    ])  # fmt: skip
