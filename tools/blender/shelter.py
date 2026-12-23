"""A light roof on four poles over an open forge.

    blender.exe tools/blender/shelter.py fixtures/life/shelter.bin

It keeps sun and drizzle off, because a smith judges the heat of the iron by
its colour. The origin lies in the middle, 1.30 m above the ground, since a
model may not reach further than 2.6 m from it. +Y is north, where the roof is
lower. Below the hole for the smoke stands the hearth, at x = -0.75.

E: a smith has to work under a roof and in low light to see the colour of the
flame and the iron (S. Wrathmell, A History of Wharram Percy, 2012, p. 157, G.
McDonnell, E. Blakelock and S. Rubinson). C: this shelter and all its measures.
It is what a man could put up in a few days from the wood of the village: ash
poles with their bark, and the outer slabs and waste boards that are left when
a trunk is split.
"""
from pathlib import Path
import sys

import numpy as np

import hewn
import objects
import smithy
from hewn import TAU, ease, lines, mix
from smithy import rough_lumps, unit

UP = 1.30  # height of the origin above the ground
POLE_X, POLE_Y, THICK = 1.55, 1.15, 0.10  # where the poles stand, and their thickness
DEEP = 0.34  # they go into the ground. More would lie out of reach of the loader
SOUTH, NORTH = 2.45, 2.10  # the height of the roof at its edges, on the under side
HALF_X, HALF_Y = 1.78, 1.42  # it reaches this far from the middle
SMOKE = (-1.06, -0.46, -0.20, 0.17)  # the hole for the smoke, along X and along Y
HEARTH = np.array([-0.75, 0.0])
ROUND = 0.066  # the rafters

FALL = (SOUTH - NORTH) / (2 * HALF_Y)
BARK = (0.42, 0.42)  # metres of the bark's chart, up the pole and round it
STONE = 0.30  # metres of the chart of the stones


def under(y):
    """The under side of the rafters above the ground."""
    return 0.5 * (SOUTH + NORTH) - FALL * np.asarray(y)


def soot(p, n):
    """How black the smoke has made what looks down at this place."""
    far = np.hypot(p[..., 0] - HEARTH[0], 0.9 * (p[..., 1] - HEARTH[1]))
    return ease(1.45, 0.30, far + 0.16 * n)


def bark_chart(size=512):
    """Ash: grey, with shallow furrows that meet like the meshes of a net, and
    spots of lichen."""
    n = size
    v, u = np.mgrid[0:n, 0:n] / n
    bend = 0.010 * objects.noise(901, n, n, (22, 30)) + 0.003 * objects.noise(902, n, n, (5, 8))
    net = np.zeros((n, n))
    for turn, many in ((3, 13), (-3, 13), (5, 9)):
        # The chart repeats in both ways, so the furrows go round whole times.
        wave = np.abs(np.sin(np.pi * (many * (v + bend) + turn * u)))
        net = np.maximum(net, np.exp(-((wave / 0.20) ** 2)) * (0.7 if many == 9 else 1))
    some = ease(-0.6, 0.6, objects.noise(903, n, n, (30, 24)))
    net = net * (0.35 + 0.65 * some)
    fine, grain = objects.noise(904, n, n, (0.9, 0.9)), objects.noise(905, n, n, (4, 2))
    cloud = objects.noise(906, n, n, (60, 40))
    lichen = ease(1.0, 1.6, objects.noise(907, n, n, (13, 11)) + 0.4 * grain)
    tone = 1 + 0.10 * cloud + 0.09 * grain + 0.07 * fine - 0.55 * net
    colour = np.array([112, 106, 94]) * np.clip(tone, 0.25, 1.5)[:, :, None]
    colour = mix(colour, np.array([146, 150, 134]) * (1 + 0.06 * fine)[:, :, None], 0.75 * lichen)
    height = -0.0016 * net + 0.00025 * grain + 0.00010 * fine + 0.0002 * lichen
    chart = objects.chart(colour, np.full((n, n), 0.90), height, (BARK[0] / n, BARK[1] / n))
    return smithy.plainer(chart, (11, 20, 32), 60)


def stone_chart(n=256):
    grit, lump = objects.noise(911, n, n, (1.8, 1.8)), objects.noise(912, n, n, (12, 12))
    cloud, pit = objects.noise(913, n, n, (40, 40)), np.clip(objects.noise(914, n, n, (3, 3)) - 1.4, 0, 1)
    tone = 1 + 0.09 * cloud + 0.07 * lump + 0.05 * grit - 0.45 * pit
    height = 0.0011 * lump + 0.0002 * grit - 0.0012 * pit
    colour = np.full(3, 176.0) * np.clip(tone, 0.2, 1.4)[:, :, None]
    return smithy.plainer(objects.chart(colour, np.full((n, n), 0.9), height, (STONE / n, STONE / n)))


def pole(path, thick, seed, around=22, cuts=(0, -1)):
    """A stick of ash with its bark: rings about a path, with knots. With it come
    the ends that can be seen, where it was cut."""
    path = np.asarray(path, dtype=float)
    step = unit(np.gradient(path, axis=0))
    side = unit(np.cross(step, [0.0, 1, 0] if abs(step[0, 1]) < 0.7 else [1.0, 0, 0]))
    up = np.cross(side, step)
    rng = np.random.default_rng(seed)
    q = np.arange(around) * TAU / around
    run = np.append(0, np.cumsum(np.linalg.norm(np.diff(path, axis=0), axis=1)))
    shape = 1 + 0.05 * np.cos(2 * q + rng.uniform(0, 6)) + 0.03 * np.cos(3 * q + rng.uniform(0, 6))
    r = 0.5 * np.broadcast_to(thick, len(path))[:, None] * shape
    r = r * (1 + 0.035 * objects.noise(seed, len(path), around, (1.6, 2.5)))
    for _ in range(int(run[-1] / 0.45) + 1):
        at, turn = rng.uniform(0.05, run[-1] - 0.05), rng.uniform(0, TAU)
        off = (q - turn + np.pi) % TAU - np.pi
        r = r + 0.13 * thick_at(thick) * np.exp(-(((run[:, None] - at) / 0.022) ** 2) - (off / 0.42) ** 2)
    ring = path[:, None] + (r * np.cos(q))[..., None] * side[:, None] + (r * np.sin(q))[..., None] * up[:, None]
    n = rough_lumps(ring, 0.12, seed)
    shade = np.ones(3) * (1 + 0.13 * n)[..., None]
    high = ring[..., 2] + UP
    # Mud at the foot, green on the shaded side, smoke above the hearth.
    shade = mix(shade, np.array([0.85, 0.98, 0.62]), 0.45 * ease(0.2, 0.9, n + 0.4 * (ring[..., 1] > 0)))
    shade = mix(shade, np.array([0.74, 0.55, 0.36]), 0.75 * ease(0.20, 0.03, high + 0.05 * n))
    shade = mix(shade, np.array([0.075, 0.068, 0.062]), 0.93 * soot(ring, n) * ease(1.6, 2.1, high))
    many = max(1, round(TAU * 0.5 * thick_at(thick) / BARK[1] * 2)) / 2
    loop = np.linspace(0, many, around + 1) + rng.random()
    uv = np.stack(np.meshgrid(run / BARK[0] + rng.random(), loop, indexing="ij"), axis=-1)
    bark = smithy.thrifty(*objects.shell("Pole", ring, uv, 1.0, np.clip(shade, 0.02, 1.95)))
    return bark, [cut(path[k], ring[k], step[k] * (1 if k else -1), seed) for k in cuts]


def cut(middle, ring, out, seed):
    """The end of a pole: pale wood with the marks of an axe, grey from the rain."""
    loop = np.concatenate([ring, ring[:1]]) - middle
    t = np.array([0.02, 0.35, 0.68, 0.93, 1.0])[:, None, None]
    p = middle + t * loop + out * (0.0012 + 0.003 * (1 - t))
    side, up = unit(loop[0]), unit(loop[len(ring) // 4])
    uv = hewn.across(t[..., 0] * (loop @ side) + 0.05, t[..., 0] * (loop @ up) + 0.03 * (seed % 5))
    p[..., 2] += 0.002 * rough_lumps(p, 0.02, seed)
    tone = np.array([1.25, 1.10, 0.90]) * (1 + 0.15 * rough_lumps(p, 0.05, seed + 1))[..., None]
    tone = mix(tone, np.array([0.30, 0.25, 0.20]), ease(0.8, 1.0, t[..., 0]))
    if np.dot(np.cross(loop[0], loop[1]), out) < 0:
        p, uv, tone = p[:, ::-1], uv[:, ::-1], tone[:, ::-1]
    return smithy.thrifty(*smithy.sheet(p, uv, 1.0, np.clip(tone, 0.02, 1.95)))


def thick_at(thick):
    return float(np.mean(thick))


def poles():
    """Each one is a young ash cut below a fork, which holds the beam."""
    out = []
    for k, (sx, sy) in enumerate(((-1, -1), (1, -1), (-1, 1), (1, 1))):
        x, y = sx * POLE_X, sy * POLE_Y
        crotch = float(under(y)) - 0.080 - UP
        low, high = -UP - DEEP, crotch + 0.012
        z = np.concatenate([[low], np.linspace(low + 0.05, high - 0.03, 38), [high - 0.012, high]])
        t = (z - low) / (high - low)
        lean = np.array([0.018 * np.sin(k + 1), 0.014 * np.cos(2 * k)])
        sway = 0.010 * np.sin(4.2 * t + k), 0.012 * np.sin(5 * t + 2 * k)
        path = np.column_stack([x + lean[0] * (1 - t) + sway[0], y + lean[1] * (1 - t) + sway[1], z])
        thick = THICK * (1.05 - 0.14 * t + 0.10 * ease(0.88, 1.0, t))
        thick[-2:] *= [0.8, 0.45]
        out.append(pole(path, thick, 20 + k, around=26, cuts=()))
        for way in (-1, 1):
            # The two arms of the fork stand on both sides of the beam.
            s = np.linspace(0, 1, 13)
            long = 0.150 if sy > 0 else 0.160
            far = 0.018 + 0.052 * np.sin(0.5 * np.pi * np.minimum(1.35 * s, 1))
            arm = np.column_stack([x + 0.006 * np.sin(6 * s + k), y + way * far, crotch - 0.105 + (0.105 + long) * s])
            out.append(pole(arm, 0.062 - 0.016 * s, 40 + 2 * k + (way > 0), around=16, cuts=(-1,)))
    return out


def beams():
    """One in the forks of each side and four rafters across them."""
    out = []
    for k, y in enumerate((-POLE_Y, POLE_Y)):
        x = np.linspace(-HALF_X + 0.03, HALF_X - 0.05 * k, 40)
        z = under(y) - 0.040 - UP + 0.006 * np.sin(2.1 * x + k)
        path = np.column_stack([x, y + 0.010 * np.sin(1.7 * x + 2 * k), z])
        out.append(pole(path, 0.080 - 0.008 * (x / HALF_X), 60 + k, around=20))
    for k, x in enumerate((-1.52, -0.36, 0.56, 1.50)):
        y = np.linspace(-HALF_Y + 0.02, HALF_Y, 34)
        z = under(y) + 0.5 * ROUND - UP + 0.005 * np.sin(2.9 * y + k)
        path = np.column_stack([x + 0.014 * np.sin(1.9 * y + k), y, z])
        out.append(pole(path, ROUND * (1.04 + 0.05 * (y / HALF_Y)), 70 + k, around=16))
    return out


def cover():
    """Boards along X, each row over the upper edge of the row below it."""
    rng = np.random.default_rng(1368)
    out, y, k = [], HALF_Y, 0
    top = under(0) + ROUND - UP
    while y > -HALF_Y + 0.06:
        wide = rng.uniform(0.17, 0.25)
        shown = wide - rng.uniform(0.045, 0.065)
        south = max(y - shown, -HALF_Y)
        cut = rng.uniform(-0.55, 0.65)
        inside = south < SMOKE[3] and y > SMOKE[2]
        ends = [(-HALF_X, SMOKE[0]), (SMOKE[1], HALF_X)] if inside else [(-HALF_X, cut + 0.06), (cut - 0.05, HALF_X)]
        for j, (a, b) in enumerate(ends):
            a, b = a + rng.normal(0, 0.022), b + rng.normal(0, 0.022)
            slab = rng.random() < 0.42
            # The lower edge lies on the row below, the upper one on the rafters.
            lift = 0.012 * (j == 1) * (not inside)
            out.append(board(rng, a, b, y + rng.normal(0, 0.006), y - wide, top, slab, lift, 100 * k + j))
        y = south
        k += 1
    return out


def board(rng, a, b, low, high, top, slab, lift, seed):
    """One slab or board from a to b. low and high are y of its two edges."""
    long, thick = b - a, rng.uniform(0.028, 0.040) if slab else rng.uniform(0.014, 0.021)
    x = lines((0, 0.006, 0.006), (0.006, long - 0.006, 0.105), (long - 0.006, long, 0.006))
    s = np.array([-1, -0.97, -0.80, -0.60, -0.42, -0.22, -0.03, 0])
    stock = hewn.Stock(x, s, np.array([0.0, 0.5, 1.0]))
    p, first = stock.points, stock.lattice.copy()
    first[:, 1] *= -1  # from the lower edge in the north to the upper one
    turn = rng.uniform(0, 6, 4)
    # Split wood is never straight: its edges wander and it is twisted a little.
    edge = 0.012 * np.sin(1.9 * first[:, 0] + turn[0]) + 0.006 * np.sin(5.3 * first[:, 0] + turn[1])
    way = 2 * first[:, 1] - 1
    here = low + (high - low) * first[:, 1] + edge * (0.4 + 0.6 * np.abs(way)) * np.sign(way)
    round_ = 0.30 + 0.70 * np.sqrt(np.clip(1 - way**2, 0, 1)) if slab else np.ones(len(p))
    body = thick * first[:, 2] * round_
    warp = 0.006 * np.sin(2.3 * first[:, 0] + turn[2]) * (first[:, 1] - 0.4)
    warp = warp + 0.004 * np.sin(1.3 * first[:, 0] + turn[3])
    step = 0.030 * (1 - first[:, 1]) ** 1.2
    p[:, 0], p[:, 1] = a + first[:, 0], here
    p[:, 2] = top - FALL * here + 0.004 + step + lift + warp + body
    stock.grown = np.column_stack([first[:, 0], (first[:, 1] - 0.5) * (low - high), body])
    stock.wear(2, 0.9)
    p += 0.0015 * rough_lumps(p * [0.3, 1, 1], 0.05, seed)[:, None] * stock.normals()
    n, m = rough_lumps(p * [0.35, 1, 1], 0.13, seed + 1), rough_lumps(p, 0.05, seed + 2)
    out = stock.normals()
    down = ease(0.2, -0.4, out[:, 2])
    base = np.array([1.0, 0.93, 0.84]) if rng.random() < 0.6 else np.array([1.12, 0.92, 0.70])
    tone = base * (rng.uniform(0.62, 1.05) + 0.12 * n + 0.06 * m)[:, None]
    if slab:
        # The rest of the bark on the round side.
        bark = np.array([0.46, 0.38, 0.30]) * (1 + 0.2 * m)[:, None]
        tone = mix(tone, bark, 0.8 * (1 - down) * ease(-0.2, 0.3, n + 0.3))
    # Lichen above, where it stays wet, and below the smoke.
    tone = mix(tone, np.array([0.80, 0.95, 0.58]), 0.40 * (1 - down) * ease(0.1, 0.8, n + 0.35 * (first[:, 1] < 0.35)))
    black = soot(p, n)
    tone = mix(tone, np.array([0.055, 0.050, 0.046]), 0.94 * black * down + 0.55 * (1 - down) * ease(0.72, 1.0, black))
    start, row = rng.uniform(0, 1.5), rng.uniform(-0.05, 0.05)

    def place(q, way):
        if way[1] == "x":
            return hewn.across(0.5 * q[:, 1], q[:, 2])
        return hewn.along(q[:, 0], 0.55 * q[:, 1] + row if way[1] == "z" else q[:, 2] + row, start)

    return smithy.thrifty(*stock.shell("Board", place, 1.0, np.clip(tone, 0.02, 1.95)))


def weights():
    """Three poles and a dozen stones lie on the boards."""
    rng = np.random.default_rng(5)
    logs = []
    top = under(0) + ROUND - UP
    for k, x in enumerate((-1.34, 0.10, 1.28)):
        y = np.linspace(-HALF_Y - 0.02, HALF_Y - 0.04, 30)
        z = top - FALL * y + 0.075 + 0.006 * np.sin(3 * y + k)
        path = np.column_stack([x + 0.05 * y * (k - 1) + 0.02 * np.sin(2 * y), y, z])
        logs.append(pole(path, 0.060 - 0.012 * (y / HALF_Y), 80 + k, around=14))
    many = 13
    at = np.column_stack([rng.uniform(-1.6, 1.6, 200), rng.uniform(-1.28, 1.22, 200)])
    keep = []
    for p in at:
        clear = min(abs(p[0] - x) for x in (-1.34, 0.10, 1.28)) > 0.17
        hole = SMOKE[0] - 0.12 < p[0] < SMOKE[1] + 0.12 and SMOKE[2] - 0.14 < p[1] < SMOKE[3] + 0.14
        if clear and not hole and all(np.hypot(*(p - q)) > 0.42 for q in keep) and len(keep) < many:
            keep.append(p)
    at = np.array(keep)
    size = rng.uniform((0.15, 0.12, 0.065), (0.24, 0.19, 0.10), (len(at), 3))
    shape = smithy.rocks(rng, size)
    shape = np.einsum("pij,pnj->pni", smithy.turns(rng.uniform(0, TAU, len(at)), 0 * at[:, 0], 0 * at[:, 0]), shape)
    place = np.column_stack([at, top - FALL * at[:, 1] + 0.040 + 0.45 * size[:, 2]])
    points = shape + place[:, None]
    build = smithy.ROCK
    q = points[:, build.node]
    axis = build.way // 2
    u, v = (np.choose(axis, [q[..., k] for k in three]) for three in ((1, 0, 0), (2, 2, 1)))
    uv = np.stack([u, v], axis=-1) / STONE
    n, m = rough_lumps(q, 0.09, 91), rough_lumps(q, 0.03, 92)
    tone = np.array([1.10, 1.02, 0.86]) * (0.92 + 0.12 * n + 0.08 * m)[..., None]
    tone = mix(tone, np.array([0.42, 0.44, 0.33]), 0.65 * ease(0.0, 0.5, n + 0.3 * m))
    stones = smithy.thrifty(*build.shell(points, uv, 1.0, np.clip(tone, 0.03, 1.95), edges="none"))
    return logs, stones


def main():
    logs, stones = weights()
    sticks = [*poles(), *beams(), *logs]
    wood = [*cover(), *(end for _, ends in sticks for end in ends)]
    parts = [("wood", hewn.atlas(500), wood), ("bark", bark_chart(), [bark for bark, _ in sticks]),
             ("stone", stone_chart(), [stones])]  # fmt: skip
    objects.write(Path(sys.argv[-1]), parts)
    far = max(np.linalg.norm(v[:, :3], axis=1).max() for _, _, shells in parts for v, _ in shells)
    print(f"It reaches {far:.3f} m from its origin. The poles go {DEEP:.2f} m into the ground")
    south, north = (float(under(y)) - 0.082 for y in (-POLE_Y, POLE_Y))
    print(f"Free height below the beams: {south:.2f} m in the south, {north:.2f} m in the north")


if __name__ == "__main__":
    main()
