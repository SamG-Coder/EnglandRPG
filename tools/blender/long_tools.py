"""Wooden things that people work with, for the living village.

    blender.exe tools/blender/long_tools.py fixtures/life

A rake with peg teeth, a staff for the watch, a stake that somebody points with
a hatchet, and the block on which he does it. All of them are C, plain forms for
which we have no original. The origin of the rake is a place for a hand. It leads
from there down to its head, and its teeth look along +X. The staff and the stake
stand on their points, and the block stands at its origin.
"""
from pathlib import Path
import sys

import numpy as np

import objects

TAU = 2 * np.pi
ASH, OAK = 690, 760  # kg per cubic metre
# From the upper hand to the middle of the head, and to the upper end.
RAKE, ABOVE = 1.55, 0.27
HEAD, TEETH = 0.62, 9
STAFF, STAKE = 1.80, 0.82
BLOCK, WIDE = 0.46, 0.185
# The map of a pole comes again after so many metres.
AGAIN = 1.0


def ease(a, b, x):
    t = np.clip((np.asarray(x, dtype=float) - a) / (b - a), 0, 1)
    return t * t * (3 - 2 * t)


def mix(a, b, t):
    t = np.asarray(t, dtype=float)[..., None]
    return a + (np.asarray(b, dtype=float) - a) * t


def stick(name, line, radius, around, seed, facets=0.0, start=0.0):
    """A stick along a line of points, as a drawknife leaves it: with flats that
    run along it, and nowhere quite round. Its map follows its length."""
    line, radius = np.asarray(line, dtype=float), np.asarray(radius, dtype=float)
    way = np.gradient(line, axis=0)
    way /= np.linalg.norm(way, axis=1, keepdims=True)
    # The same side of the stick stays the same side of its map.
    hint = np.eye(3)[np.argmin(np.abs(way.mean(axis=0)))]
    side = np.cross(way, hint)
    side /= np.linalg.norm(side, axis=1, keepdims=True)
    other = np.cross(way, side)
    angle = np.arange(around) * TAU / around
    uneven = objects.noise(seed, len(line), around, (around / 7, max(len(line) / 9, 1)))
    flats = np.abs(np.cos(3.5 * angle + 0.4)) - 0.64
    r = radius[:, None] * (1 + 0.012 * uneven - facets * flats)
    ring = (line[:, None] + r[:, :, None] * (np.cos(angle)[:, None] * side[:, None]
                                             + np.sin(angle)[:, None] * other[:, None]))  # fmt: skip
    far = np.append(0, np.cumsum(np.linalg.norm(np.diff(line, axis=0), axis=1)))
    uv = np.empty((len(line), around + 1, 2))
    uv[:, :, 0] = np.linspace(0, 1, around + 1)
    uv[:, :, 1] = ((start + far) / AGAIN)[:, None]
    return objects.shell(name, ring, uv)


def closed(length, step, first, last):
    """Places along a stick, close together at both ends, and how much of its
    radius it has there."""
    ends = np.array([0, 0.0012, 0.0035, 0.007])
    z = np.concatenate([ends, np.arange(0.015, length - 0.015, step), length - ends[::-1]])
    share = np.interp(z, [0, 0.0012, 0.0035, 0.007], [first, first + 0.6 * (1 - first), 0.985, 1])
    return z, share * np.interp(length - z, [0, 0.0012, 0.0035, 0.007], [last, last + 0.6 * (1 - last), 0.985, 1])


def rake():
    # The haft, from its upper end down to the head and a little through it.
    z, share = closed(ABOVE + RAKE + 0.02, 0.014, 0.75, 0.80)
    at = z - ABOVE
    radius = np.interp(at, [-ABOVE, 0.2, 1.1, RAKE], [0.0148, 0.0156, 0.0162, 0.0142])
    crooked = 0.010 * np.sin(1.9 * at + 0.4) - 0.010 * np.sin(0.4)
    line = np.stack([crooked, 0.6 * crooked * np.cos(at), at], axis=1)
    shells = [stick("Haft", line, radius * share, 26, 201, 0.05)]
    foot = np.array([np.interp(RAKE, at, line[:, 0]), np.interp(RAKE, at, line[:, 1]), RAKE])
    # The head is split from oak and lies across, thicker in the middle.
    y, share = closed(HEAD, 0.012, 0.86, 0.86)
    y = y - HEAD / 2
    line = foot + np.stack([0.002 * np.cos(5 * y), y, 0 * y], axis=1)
    shells.append(stick("Head", line, share * np.interp(np.abs(y), [0, 0.31], [0.0215, 0.0165]), 26, 207, 0.10, 0.4))
    # Peg teeth, each driven through the head and worn to its own length.
    rng = np.random.default_rng(211)
    for k, y in enumerate(np.linspace(-HEAD / 2 + 0.028, HEAD / 2 - 0.028, TEETH)):
        x, share = closed(0.128 - rng.uniform(0, 0.012), 0.012, 0.8, 0.45)
        lean = rng.normal(0, 0.012, 2)
        line = foot + np.stack([x - 0.026, y + lean[0] * x, lean[1] * x - 0.10 * np.clip(x - 0.04, 0, 1)], axis=1)
        radius = np.interp(x, [0, 0.05, 0.128], [0.0068, 0.0070, 0.0042])
        shells.append(stick("Tooth", line, radius * share, 12, 220 + k, 0.03, 0.1 * k))
    # Two bent withies keep the head square to the haft.
    for sign in (-1, 1):
        t = np.linspace(0, 1, 40)
        line = np.stack([foot[0] + 0.004 + 0.012 * np.sin(np.pi * t), foot[1] + sign * (0.012 + 0.185 * t ** 1.25),
                         RAKE - 0.33 * (1 - t) ** 0.9 - 0.002], axis=1)  # fmt: skip
        share = np.interp(t, [0, 0.03, 0.97, 1], [0.6, 1, 1, 0.6])
        shells.append(stick("Stay", line, 0.0058 * share, 12, 240 + sign, 0.03, 0.3))
    return shells


def pole(name, length, radius, seed, point):
    """It stands on its point at the origin."""
    z, share = closed(length, 0.013, 0.20, 0.82)
    share *= np.interp(z, [0, point, length], [0.24, 1, 1])
    crooked = 0.008 * np.sin(2.3 * z + seed)
    line = np.stack([crooked - crooked[0], 0.7 * crooked * np.sin(1.3 * z), z], axis=1)
    return stick(name, line, share * np.interp(z, [0, length], radius), 28, seed, 0.05)


def ash(seed, fresh=0.0):
    """Ash that has been out in all weathers, or was cut this year."""
    h, w = 1024, 128
    fibre = objects.noise(seed, h, w, (0.8, 34))
    streak = objects.noise(seed + 1, h, w, (3.0, 120))
    cloud = objects.noise(seed + 2, h, w, (30, 46))
    pore = np.clip(objects.noise(seed + 3, h, w, (0.7, 7)) + 0.6 * streak - 1.4, 0, 1)
    tone = 1 + 0.07 * fibre + 0.10 * streak + 0.06 * cloud - 0.34 * pore
    colour = mix(np.array([131, 113, 90]), np.array([176, 146, 104]), np.full((h, w), fresh)) * tone[:, :, None]
    grey = np.clip(0.30 + 0.28 * cloud + 0.16 * streak, 0, 1) * (1 - fresh)
    colour = mix(colour, np.array([122, 116, 106]) * tone[:, :, None], 0.55 * grey)
    rough = 0.76 + 0.04 * fibre + 0.06 * pore - 0.08 * np.clip(cloud, 0, 1)
    height = 0.000022 * fibre + 0.000030 * streak - 0.00007 * pore
    return objects.chart(colour, np.round(32 * rough) / 32, height, (0.10 / w, AGAIN / h))


def block():
    """A short piece of an oak trunk, with its bark, and its upper end."""
    around, z = 180, np.concatenate([[0, 0.004], np.linspace(0.012, BLOCK - 0.012, 34), [BLOCK - 0.004, BLOCK]])
    angle = np.arange(around) * TAU / around
    out = 1 + 0.035 * np.cos(2 * angle + 0.6) + 0.022 * np.cos(3 * angle + 2.1) + 0.010 * np.cos(5 * angle)
    ridge = objects.noise(251, len(z), around, (1.5, 9)) * 0.0022
    root = 0.028 * (1 - ease(0, 0.16, z))[:, None] * (1 + np.cos(3 * angle + 0.9))
    edge = np.interp(z, [0, 0.004, BLOCK - 0.004, BLOCK], [0.985, 1, 1, 0.985])[:, None]
    r = (WIDE * out + root + ridge) * edge
    ring = np.stack([r * np.cos(angle), r * np.sin(angle), np.broadcast_to(z[:, None], r.shape)], axis=2)
    uv = np.empty((len(z), around + 1, 2))
    uv[:, :, 0], uv[:, :, 1] = np.linspace(0, 1, around + 1), (z / BLOCK)[:, None]
    trunk = objects.shell("Block", ring, uv)
    # The sawn end stands a hair above the bark, and has a map of its own.
    inner = ring[-1] * [0.955, 0.955, 1]
    rows = [inner * [1, 1, 0] + [0, 0, up] for up in (BLOCK - 0.010, BLOCK + 0.0012, BLOCK + 0.0020)]
    rows[2] = rows[2] * [0.992, 0.992, 1]
    face = np.stack(rows)
    loop = np.append(np.arange(around), 0)
    uv = 0.5 + face[:, loop, :2] / (2.3 * WIDE)
    return trunk, objects.shell("End", face, uv)


def bark():
    h, w = 256, 512
    ridge = objects.noise(261, h, w, (3.5, 30)) + 0.5 * objects.noise(262, h, w, (1.6, 11))
    fine = objects.noise(263, h, w, (0.9, 1.4))
    cloud = objects.noise(264, h, w, (35, 25))
    high = 1 / (1 + np.exp(-2.6 * ridge))
    tone = 1 + 0.07 * fine + 0.06 * cloud
    colour = mix(np.array([44, 37, 31]), np.array([112, 99, 84]), high) * tone[:, :, None]
    moss = np.clip(0.4 * cloud + 0.3 * fine - 0.55, 0, 1) * high
    colour = mix(colour, np.array([92, 100, 66]), 0.6 * moss)
    height = 0.0022 * high + 0.00010 * fine
    return objects.chart(colour, np.round(32 * (0.90 - 0.06 * high)) / 32, height, (TAU * WIDE / w, BLOCK / h))


def end():
    """Rings, a few cracks from the heart, and the cuts of many hatchets."""
    n = 512
    wide = 2.3 * WIDE
    y, x = (np.mgrid[0:n, 0:n] + 0.5) / n * wide - wide / 2
    warp = objects.noise(271, n, n, (110, 110)) * 0.004
    r, a = np.hypot(x + 0.012, y - 0.008) + warp, np.arctan2(y - 0.008, x + 0.012)
    year = 0.5 + 0.5 * np.cos(TAU * r / 0.0046 + 0.6 * objects.noise(272, n, n, (60, 60)))
    fine = objects.noise(273, n, n, (1.0, 1.0))
    cloud = objects.noise(274, n, n, (40, 40))
    ray = objects.noise(275, 1, n, (2.2, 1))[0]
    ray = np.interp((a / TAU + 0.5) % 1, np.arange(n) / n, ray)
    tone = 1 - 0.13 * year ** 3 + 0.05 * fine + 0.05 * cloud + 0.035 * ray
    colour = mix(np.array([138, 116, 88]), np.array([118, 104, 86]), np.clip(0.5 + 0.3 * cloud, 0, 1)) * tone[:, :, None]
    colour = mix(colour, np.array([176, 150, 110]) * tone[:, :, None], 0.5 * (1 - ease(0.030, 0.075, np.hypot(x, y))))
    dark, height = np.zeros((n, n)), 0.00006 * year + 0.00003 * fine
    rng = np.random.default_rng(277)
    for k in range(5):
        turn = TAU * k / 5 + rng.uniform(-0.4, 0.4)
        long = rng.uniform(0.07, 0.16)
        along = x * np.cos(turn) + y * np.sin(turn)
        across = -x * np.sin(turn) + y * np.cos(turn) + 0.0022 * np.sin(38 * along + k)
        crack = np.exp(-((across / (0.0011 * (1.15 - along / long).clip(0.05))) ** 2)) * (along > 0) * (along < long)
        dark, height = np.maximum(dark, crack), height - 0.0022 * crack
    for _ in range(70):
        c = rng.normal(0, 0.055, 2)
        turn = rng.normal(0.4, 0.55)
        along = (x - c[0]) * np.cos(turn) + (y - c[1]) * np.sin(turn)
        across = -(x - c[0]) * np.sin(turn) + (y - c[1]) * np.cos(turn)
        cut = np.exp(-((across / 0.00075) ** 2)) * (1 - ease(0.026, 0.036, np.abs(along)))
        dark, height = np.maximum(dark, 0.55 * cut), height - 0.0009 * cut
    colour = mix(colour, np.array([46, 38, 30]), 0.85 * dark)
    return objects.chart(colour, np.round(32 * (0.82 + 0.05 * fine - 0.04 * year)) / 32, height, (wide / n, wide / n))


def packed(vertices, triangles):
    """No more digits than anybody could see, so that the file stays small."""
    digits = np.array([16] * 3 + [8] + [9] * 3 + [8] * 5 + [13] * 2 + [8] * 2)
    return np.round(vertices * 2.0**digits) / 2.0**digits, triangles


def plain(planes):
    """Every fourth shade, which nobody sees in what is so uneven."""
    for plane, step in zip(planes, (4, 2, 8), strict=True):
        plane[:, :, :3] = np.minimum(np.round(plane[:, :, :3] / step) * step, 255)
    return planes


if __name__ == "__main__":
    folder = Path(sys.argv[-1])

    def save(name, density, surfaces):
        weight = sum(objects.volume(*it) for _, _, shells in surfaces for it in shells) * density
        print(f"{name}: {weight:.2f} kg")
        surfaces = [(layer, plain(chart), [packed(*it) for it in shells]) for layer, chart, shells in surfaces]
        objects.write(folder / f"{name}.bin", surfaces)

    save("rake", ASH, [("wood", ash(281), rake())])
    save("staff", ASH, [("wood", ash(291), [pole("Staff", STAFF, [0.0168, 0.0150], 295, 0.09)])])
    save("stake", ASH, [("wood", ash(301, 0.6), [pole("Stake", STAKE, [0.0205, 0.0170], 305, 0.13)])])
    trunk, top = block()
    save("block", OAK, [("bark", bark(), [trunk]), ("wood", end(), [top])])
