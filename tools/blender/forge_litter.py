"""What has fallen to the ground round the anvil in two years.

    blender.exe tools/blender/forge_litter.py fixtures/life/forge-litter.bin

Black dust, flakes of scale, bits of charcoal, cinders, an old shoe and some
nails, round the anvil and the hearth and on the way between them. The origin
lies on the ground below the anvil. The model follows the ground of the yard, so
it belongs at (-11, 29) and is not turned: +X is east, -X the way to the hearth.
Part 0 is the dust where it covers everything, 1 what lies on it, and 2 the rim
where it thins out. That one has holes, through which the yard shows.

E: flakes and small balls of scale, slag, cinder and pieces of the hearth's
lining came from the Saxon smithy at Wharram, and so did most of the unused
nails of the village (S. Wrathmell, A History of Wharram Percy, 2012, pp. 158
to 161, G. McDonnell, E. Blakelock and S. Rubinson). C: how much of it lies
here and where.
"""
from pathlib import Path
import sys

import numpy as np

import iron
import objects
import smithy
from hewn import TAU, ease, mix
from smithy import lumps, rough_lumps, unit

# The ground of the yard about the anvil, in millimetres above that at the
# anvil: every 0.25 m from x = -2.5 to 2.5 in a row, from y = 2.5 down to -2.5.
GROUND = np.array([
    (98, 101, 91, 100, 104, 93, 92, 89, 93, 88, 89, 80, 78, 79, 79, 75, 74, 69, 59, 53, 50),
    (97, 92, 89, 92, 92, 87, 83, 81, 78, 78, 74, 70, 69, 77, 83, 75, 71, 60, 51, 44, 27),
    (91, 79, 78, 83, 82, 87, 76, 68, 66, 54, 57, 66, 73, 70, 67, 66, 51, 40, 35, 18, 7),
    (74, 70, 76, 70, 68, 64, 56, 61, 60, 52, 57, 61, 56, 50, 53, 40, 31, 24, 10, -1, -6),
    (79, 65, 75, 60, 55, 47, 43, 51, 44, 31, 40, 31, 37, 29, 24, 23, 9, 7, -3, -9, -15),
    (51, 52, 45, 43, 48, 39, 39, 39, 49, 38, 35, 30, 33, 35, 34, 30, 26, 17, 10, 4, -13),
    (68, 66, 61, 62, 62, 56, 47, 46, 51, 50, 42, 40, 46, 43, 41, 35, 32, 18, 10, 7, -13),
    (50, 62, 62, 60, 53, 56, 44, 35, 42, 50, 40, 44, 32, 40, 34, 31, 25, 19, 16, 0, -16),
    (59, 52, 58, 61, 57, 45, 30, 33, 31, 39, 41, 29, 27, 21, 16, 23, 9, 13, -1, -9, -20),
    (59, 48, 51, 57, 54, 37, 35, 42, 33, 20, 35, 34, 21, 18, 11, 8, 0, -10, -20, -28, -40),
    (53, 50, 42, 43, 47, 32, 25, 27, 14, -2, 0, -3, -2, -1, -7, -7, -19, -15, -22, -30, -40),
    (20, 26, 16, 15, 14, 7, 9, 8, 1, 10, 14, 12, 9, 16, 6, 1, -3, -14, -24, -32, -38),
    (36, 36, 21, 23, 18, 16, 17, 16, 21, 12, 17, 9, 15, 14, 6, 0, -2, -15, -32, -42, -43),
    (40, 38, 31, 26, 20, 16, 20, 13, 16, 13, 12, 10, 14, 0, 6, -5, -6, -13, -32, -43, -57),
    (40, 21, 21, 22, 24, 12, 11, 12, 1, 1, 14, 18, 11, 3, -7, -16, -13, -19, -43, -50, -62),
    (39, 38, 29, 24, 24, 17, 11, 11, 11, 8, 5, 8, 3, -7, -10, -23, -26, -38, -45, -41, -60),
    (46, 40, 33, 33, 29, 14, 11, 6, 5, 10, 12, 2, -2, -9, -10, -24, -38, -38, -45, -50, -66),
    (52, 54, 48, 36, 21, 16, 3, 6, 0, -2, -4, -1, -11, -20, -21, -31, -48, -47, -54, -71, -71),
    (73, 67, 48, 29, 24, 11, -4, 0, -3, -18, -20, -15, -27, -43, -42, -55, -57, -55, -55, -73, -81),
    (66, 65, 55, 48, 32, 7, 6, -13, -32, -36, -38, -52, -61, -73, -77, -76, -79, -73, -75, -92, -100),
    (81, 60, 47, 42, 25, 10, -3, -33, -63, -64, -68, -79, -75, -93, -97, -109, -103, -109, -105, -101, -100),
])[::-1] / 1000.0  # fmt: skip
CELL, HALF = 0.25, 2.5  # metres between two of them, and how far they go
WAY = (-1.20, 0.10)  # x from the hearth to the anvil, the middle of the black ground
FULL, EDGE, FAR = 0.62, 1.65, 2.5  # so far from it nothing else shows, so far there is some dust, and from the anvil
HEARTH, ROUND = (-1.75, 0.0, 0.46, 0.42), 0.17  # its middle, half of what it covers, and its corners
BLOCK = 0.205  # the radius of the anvil's block
DUST = (512, 1024, 0.0009)  # rows and columns of its chart, and metres of a texel
BLACK, TRODDEN = np.array([0.110, 0.104, 0.101]), np.array([0.235, 0.174, 0.122])  # tints of much and of little
RIM, TIMES = 512, 12  # texels of the chart of the rim each way, and how often it goes round the whole
LAP = 0.09  # what the first rows of it reach over the middle, as a share of the way out
HOLES = 0.0001  # the fourth number of a corner's place in a chart with holes, and the share of light that goes through
GRID = CELL / 8  # metres between the corners of the skin, which so lies evenly on the ground
SMITH, HELPER = np.array([-0.64, 0.0]), np.array([0.80, 0.0])  # their feet keep the ground clear


def ground(x, y):
    """The height of the yard, in the same triangles as the ground itself."""
    u, v = (np.asarray(x) + HALF) / CELL, (np.asarray(y) + HALF) / CELL
    i, j = (np.clip(np.floor(w).astype(int), 0, len(GROUND) - 2) for w in (u, v))
    u, v = u - i, v - j
    a, b, c, d = GROUND[j, i], GROUND[j, i + 1], GROUND[j + 1, i], GROUND[j + 1, i + 1]
    return np.where(u > v, a + u * (b - a) + v * (d - b), a + v * (c - a) + u * (d - c))


def apart(x, y):
    """How far a place lies from the block and from the hearth, below nothing
    inside of them. The corners of the hearth are round."""
    dx, dy = np.abs(x - HEARTH[0]) - HEARTH[2] + ROUND, np.abs(y - HEARTH[1]) - HEARTH[3] + ROUND
    outside = np.hypot(np.clip(dx, 0, None), np.clip(dy, 0, None))
    return np.hypot(x, y) - BLOCK, outside + np.minimum(np.maximum(dx, dy), 0) - ROUND


def astray(x, y):
    """How far a place lies from the way between the hearth and the anvil."""
    return np.hypot(x - np.clip(x, *WAY), y)


def thinning(p):
    """0 and less where the dust covers everything, 1 where the last of it lies."""
    x, y = p[..., 0], p[..., 1]
    far = astray(x, y) + 0.17 * rough_lumps(p, 0.70, 4) + 0.030 * rough_lumps(p, 0.17, 1)
    return np.maximum((far - FULL) / (EDGE - FULL), 1 - (FAR - np.hypot(x, y)) / 0.5)


def around(x, y):
    """How far round the black ground a place lies, from the east to both sides
    up to half of TIMES in the west."""
    on, wide = np.clip(x, *WAY), (FULL + EDGE) / 2
    half = np.pi * wide + WAY[1] - WAY[0]
    return (wide * np.arctan2(y, x - on) + np.sign(y) * (WAY[1] - on)) / half * TIMES / 2


def density(x, y, wide=1.0):
    """From 1 beside the anvil and the hearth down to nothing. wide is how far
    away half of it is left, in metres, about."""
    block, hearth = (np.clip(d, 0, None) / wide for d in apart(x, y))
    near = np.maximum(np.exp(-0.7 * block**1.6), np.exp(-0.7 * hearth**1.6))
    feet = 1 - 0.22 * sum(np.exp(-(((x - f[0]) / 0.17) ** 2) - (((y - f[1]) / 0.24) ** 2)) for f in (SMITH, HELPER))
    return near * feet * ease(EDGE, 0.8, astray(x, y)) * ease(FAR, FAR - 0.6, np.hypot(x, y))


def dust_chart():
    """Dust that feet have trodden down, with crumbs, chalk and bits of straw in it."""
    h, w, texel = DUST
    grit, soft = objects.noise(921, h, w, (1.8, 1.8)), objects.noise(923, h, w, (11, 11))
    blot, cloud = objects.noise(922, h, w, (30, 24)), objects.noise(924, h, w, (80, 80))
    crumb = np.clip(objects.noise(925, h, w, (3.0, 2.6)) + 0.35 * soft - 1.9, 0, 0.4) / 0.4
    chalk = np.clip(objects.noise(926, h, w, (15, 13)) + 0.10 * grit - 1.85, 0, 0.2) / 0.2
    straw = np.zeros((h, w))
    rng = np.random.default_rng(927)
    y, x = np.mgrid[0:h, 0:w]
    for cx, cy, turn, long, wide in rng.uniform((0, 0, 0, 10, 1.0), (w, h, np.pi, 34, 2.2), (54, 5)):
        u, v = (x - cx + w / 2) % w - w / 2, (y - cy + h / 2) % h - h / 2
        along, off = u * np.cos(turn) + v * np.sin(turn), v * np.cos(turn) - u * np.sin(turn)
        straw = np.maximum(straw, ease(wide + 0.8, wide - 0.4, np.hypot(np.clip(np.abs(along) - long, 0, None), off)))
    tone = 1 + 0.10 * grit + 0.09 * soft + 0.075 * blot + 0.05 * cloud
    colour = np.full(3, 176.0) * np.clip(tone, 0.4, 1.4)[:, :, None]
    colour = mix(mix(colour, np.array([92.0, 88, 86]), 0.8 * crumb), np.array([236.0, 226, 170]), 0.75 * straw)
    colour = mix(colour, np.array([240.0, 238, 236]) * (1 + 0.04 * soft)[:, :, None], 0.85 * chalk)
    height = 0.00020 * grit + 0.0007 * soft + 0.0006 * crumb + 0.0007 * straw + 0.0009 * chalk
    return smithy.plainer(objects.chart(colour, np.full((h, w), 0.95), height, (texel, texel)))


def rim_chart():
    """Dust that thins out: it covers the first row, and from row to row less is
    left. The alpha of its colour tells where the yard shows through."""
    n = RIM

    def lumps_of(seed, *sizes):
        # Wider than high, as the chart is narrow where the rim begins.
        return sum(much * objects.noise(seed + k, n, n, (1.3 * size, 0.75 * size))
                   for k, (size, much) in enumerate(sizes))  # fmt: skip

    lump = lumps_of(931, (1.1, 0.75), (2.8, 0.80), (8.0, 0.60), (25, 0.50))
    rank = np.argsort(np.argsort(lump, axis=None)).reshape(n, n) / n**2  # from 0 to 1, and each as often
    out = ((np.arange(n) + 0.5) / n * (1 + LAP) - LAP)[:, None]
    left = np.where(out < 0.02, 1.2, 1.05 * (1 - np.clip(out, 0, 1)) ** 1.3 - 0.02)
    texel = (EDGE - FULL) / n
    tone = 1 + lumps_of(936, (1.8, 0.10), (6, 0.09), (17, 0.075), (45, 0.05))
    colour = np.full(3, 172.0) * np.clip(tone, 0.4, 1.4)[:, :, None]
    planes = smithy.plainer(objects.chart(colour, np.full((n, n), 0.95), 0.0003 * lump, (texel, texel)))
    # The renderer leaves out what has less than 0.43 of it.
    planes[0][:, :, 3] = 15 * np.clip(np.round((0.43 + 5 * (rank + left - 1)) * 17), 0, 17)
    return planes


def rim(vertices, faces, place, thin):
    """The skin with holes. Its chart does not repeat by itself, so every
    triangle gets a place in one of its rounds."""
    at = place[faces]
    turns = TIMES * np.round((at - at[:, :1]) / TIMES)
    at = at - turns
    start = np.floor(at.min(axis=1))
    start += np.clip(at.max(axis=1) - start - 1, 0, None)
    keys = np.column_stack([faces.ravel(), (turns + start[:, None]).ravel()])
    keys, corner = np.unique(np.round(keys, 6), axis=0, return_inverse=True)
    which = keys[:, 0].astype(int)
    out = vertices[which].copy()
    out[:, 12] = np.clip(place[which] - keys[:, 1], 0, 1)
    out[:, 13], out[:, 15] = np.clip((thin[which] + LAP) / (1 + LAP), 0, 1), HOLES
    return out, corner.reshape(-1, 3).astype("<u4")


def dust():
    """A thin skin on the ground: what is black all over, and the rim, which
    has holes like a leaf."""
    line = np.linspace(-HALF, HALF, round(2 * HALF / GRID) + 1)
    x, y = np.meshgrid(line, line, indexing="ij")
    p = np.stack([x, y, 0 * x], axis=-1)
    n, m, grain = rough_lumps(p, 0.17, 1), rough_lumps(p, 0.05, 2), lumps(p, 0.017, 3)
    much, (block, hearth), thin = density(x, y), apart(x, y), thinning(p)
    inside = 1 - np.clip(thin, 0, 1)
    high = (0.0035 + 0.0030 * n) * much * inside + (0.0022 + 0.0010 * m + 0.0011 * grain) * inside**2
    # Feet push it against the block and the hearth.
    foot = np.exp(-((np.clip(block, 0, None) / 0.035) ** 2)) + np.exp(-((np.clip(hearth, 0, None) / 0.040) ** 2))
    p[..., 2] = ground(x, y) + 0.0009 + np.maximum(high + foot * (0.006 + 0.005 * n), 0)
    black = ease(0.05, 0.90, much + 0.20 * n + 0.16 * rough_lumps(p, 0.50, 7) + 0.10 * m) * (0.35 + 0.65 * inside)
    tone = np.clip(mix(TRODDEN, BLACK, black) * (1 + 0.16 * n + 0.10 * m)[..., None], 0.02, 1.95)
    # Turned and bent a little, so that nobody sees the chart come back in rows.
    u, v = 0.90 * x + 0.44 * y + 0.10 * lumps(p, 0.9, 5), 0.90 * y - 0.44 * x + 0.10 * lumps(p, 0.9, 6)
    vertices, triangles = smithy.sheet(p, np.stack([u / DUST[1], v / DUST[0]], axis=-1) / DUST[2], 1.0, tone)
    # What lies below the block and the hearth is left out.
    triangles = triangles[((block > -0.03) & (hearth > -0.10)).ravel()[triangles].any(axis=1)]
    corners = thin.ravel()[triangles]
    middle = smithy.without((vertices, triangles), corners.max(axis=1) > 0)
    faces = triangles[(corners.max(axis=1) > 0) & (corners.min(axis=1) < 1)]
    return smithy.thrifty(*middle), smithy.thrifty(*rim(vertices, faces, around(x, y).ravel(), thin.ravel()))


def spots(rng, many, wide, near=0.0, floor=0.0):
    """Places that follow the density and keep off the block and the hearth."""
    out = np.empty((0, 2))
    while len(out) < many:
        p = rng.uniform(-FAR + 0.05, FAR - 0.05, (20000, 2))
        clear = np.minimum(*apart(*p.T)) > 0.012
        p = p[clear & (rng.random(len(p)) < density(*p.T, wide) ** 1.3 + floor * (astray(*p.T) < EDGE - 0.1))]
        p = p[np.hypot(*p.T) < FAR - 0.05]
        if near:
            for q in p:
                if len(out) < many and (not len(out) or np.square(out - q).sum(axis=1).min() > near**2):
                    out = np.vstack([out, q])
        else:
            out = np.vstack([out, p])
    return out[:many]


def flakes(rng, many, largest, looks):
    """Scale: thin pieces that lie flat or stand up a little. They have only an
    upper side, five corners about a middle. looks are the colours and the
    roughness of one kind in each row."""
    at = spots(rng, many, 0.45)
    size = 0.0012 + (largest - 0.0012) * rng.random(many) ** 2.5
    q = np.arange(5) * TAU / 5 + rng.uniform(0, TAU, (many, 1)) + rng.normal(0, 0.25, (many, 5))
    r = size[:, None] * rng.uniform(0.55, 1.1, (many, 5))
    tilt = rng.normal(0, 0.16, (many, 2))
    x, y = r * np.cos(q), r * np.sin(q)
    high = tilt[:, :1] * x + tilt[:, 1:] * y
    base = ground(*at.T) + 0.0036 * density(*at.T) + 0.0008
    ring = np.stack([at[:, :1] + x, at[:, 1:] + y, base[:, None] + high], axis=-1)
    points = np.concatenate([ring, np.column_stack([at, base + 0.12 * size])[:, None]], axis=1)
    look = np.array(looks)[rng.integers(0, len(looks), many)]
    v = np.zeros((many, 6, 16), dtype="<f4")
    v[:, :, :3], v[:, :, 4:7] = points, unit(np.column_stack([-tilt, np.ones(many)]))[:, None]
    v[:, :, 3], v[:, :, 7], v[:, :, 14] = look[:, 3:], 0.06, -1
    v[:, :, 8:11] = (smithy.BLACK_DUST * look[:, :3] * rng.uniform(0.5, 1.0, (many, 1)))[:, None]
    v[:, :, 12:14] = smithy.dust_at(points[..., 0] * 4, points[..., 1] * 4)
    k = np.arange(5)
    one = np.column_stack([k, (k + 1) % 5, np.full(5, 5)])
    return smithy.thrifty(v.reshape(-1, 16), (one + 6 * np.arange(many)[:, None, None]).reshape(-1, 3).astype("<u4"))


def crumbs(rng, many):
    """The smallest charcoal. A little of it lies everywhere."""
    at = spots(rng, many, 0.85, 0.0, 0.05)
    size = 0.0022 + 0.0075 * rng.random(many) ** 2.5
    tone = rng.uniform(0.7, 1.4, (many, 1)) * np.ones(3)
    place = np.column_stack([at, ground(*at.T) + 0.0030 * density(*at.T) + 0.12 * size])
    return smithy.thrifty(*smithy.crumbs(rng, place, size, tone), 1)


def bits(rng, many, sizes, build, near, floor, tones, ash=0.0):
    """Charcoal or cinders, half trodden into the dust."""
    at = spots(rng, many, 0.75, near, floor)
    long = sizes[0] + (sizes[1] - sizes[0]) * rng.random(many) ** 2.2
    size = np.column_stack([long * rng.uniform(0.5, 0.85, many), long * rng.uniform(0.40, 0.70, many), long])
    z = ground(*at.T) + np.minimum(0.16 * size[:, 1] + 0.002, 0.020 - 0.5 * size[:, 1])
    tone = tones[rng.integers(0, len(tones), many)] * rng.uniform(0.8, 1.2, (many, 1))
    shell = smithy.coals(rng, np.column_stack([at, z]), size, tone, build, 0.18, ash)
    return smithy.thrifty(*smithy.seen_from_above(*shell), 1)


def lying(part, at, turn, roll=0.0, high=0.004, lean=0.03):
    """Puts a thing down on its broad side, X up."""
    vertices, triangles = part[0].copy(), part[1]
    flat = np.array([[0.0, 0, 1], [0, 1, 0], [-1, 0, 0]])  # X of the iron looks up
    m = smithy.turns(np.array([turn]), np.array([lean]), np.array([roll]))[0] @ flat.T
    x, y = at
    vertices[:, :3] = vertices[:, :3] @ m.T
    vertices[:, 2] -= vertices[:, 2].min()
    vertices[:, :3] += [x, y, float(ground(x, y)) - high]
    vertices[:, 4:7] = vertices[:, 4:7] @ m.T
    return vertices, triangles


def nail(rng):
    """A shoe nail, drawn thin and a little bent."""
    long = rng.uniform(0.038, 0.052)
    s = np.array([0, 0.0035, 0.008, 0.014, 0.4 * long + 0.006, 0.7 * long, 0.96 * long, long])
    broad = np.array([0.0075, 0.0082, 0.0060, 0.0048, 0.0044, 0.0036, 0.0016, 0.0010])
    bend = rng.normal(0, 0.10)
    path = np.column_stack([0 * s, bend * s * s / long, s])
    rusty = smithy.BLACK_DUST * np.array([1.10, 0.84, 0.64])
    return smithy.bar("Nail", path, [0, 1.0, 0], broad, 0.7 * broad, smithy.dust_at, 6, 0.45, tint=rusty)


def shoe():
    """Worn out: the calkins are ground down and rust sits on it."""
    vertices, triangles = iron.piece(iron.STAGES - 1, 1.0)
    vertices = vertices.copy()
    vertices[:, 0] = np.minimum(vertices[:, 0], 0.0065)
    n = rough_lumps(vertices[:, :3], 0.02, 5)
    vertices[:, 8:11] = smithy.BLACK_DUST * np.array([1.35, 0.85, 0.56]) * (1 + 0.25 * n)[:, None]
    vertices[:, 3] = 1.0
    vertices[:, 12:14] = smithy.dust_at(vertices[:, 1], vertices[:, 2])
    return vertices, triangles


def main():
    rng = np.random.default_rng(29)
    coal = np.array([[0.85, 0.85, 0.87], [1.0, 0.98, 0.95]])
    rust = np.array([[1.6, 1.25, 0.95], [1.15, 1.05, 1.0], [1.9, 1.7, 1.45]])
    bright, dull = (1.95, 1.95, 1.95, 0.45), (0.95, 0.90, 0.88, 0.75)
    things = [flakes(rng, 1300, 0.0062, (bright, dull, dull)), crumbs(rng, 2300),
              bits(rng, 230, (0.007, 0.018), smithy.CHIP, 0.020, 0.020, coal),
              bits(rng, 70, (0.016, 0.030), smithy.BIT, 0.050, 0.010, coal),
              bits(rng, 46, (0.012, 0.030), smithy.LUMP, 0.050, 0.020, rust, 0.3)]  # fmt: skip
    things.append(smithy.thrifty(*lying(shoe(), (-0.30, 0.62), 2.2)))
    for _ in range(9):
        a, far, turn, roll = rng.uniform((0, 0.27, 0, 0), (TAU, 0.80, TAU, TAU))
        at = far * np.cos(a), far * np.sin(a)
        things.append(smithy.thrifty(*lying(nail(rng), at, turn, roll, 0.0015, 0.0)))
    skins = dust()
    objects.write(Path(sys.argv[-1]), [("other", dust_chart(), skins[:1]), ("other", smithy.coal_chart(), things),
                                       ("other", rim_chart(), skins[1:])])  # fmt: skip
    p = np.concatenate([v[:, :3] for v, _ in [*skins, *things]])
    high, far = p[:, 2] - ground(p[:, 0], p[:, 1]), np.hypot(p[:, 0], p[:, 1])
    print(f"At most {1000 * high.max():.0f} mm above the ground, within {far.max():.2f} m")


if __name__ == "__main__":
    main()
