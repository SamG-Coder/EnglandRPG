"""What has fallen to the ground round the anvil in two years.

    blender.exe tools/blender/forge_litter.py fixtures/life/forge-litter.bin

Black dust, flakes of scale, bits of charcoal, cinders, an old shoe and some
nails, all within 1.5 m of the anvil. The origin lies on the ground below the
anvil. The model follows the ground of the yard, so it belongs at (-11, 29) and
is not turned: +X is east, -X the way to the hearth.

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
# anvil: every 0.25 m from x = -2 to 1.75 in a row, from y = 1.75 down to -2.
GROUND = np.array([
    (76, 70, 68, 64, 56, 61, 60, 52, 57, 61, 56, 50, 53, 40, 31, 24),
    (75, 60, 55, 47, 43, 51, 44, 31, 40, 31, 37, 29, 24, 23, 9, 7),
    (45, 43, 48, 39, 39, 39, 49, 38, 35, 30, 33, 35, 34, 30, 26, 17),
    (61, 62, 62, 56, 47, 46, 51, 50, 42, 40, 46, 43, 41, 35, 32, 18),
    (62, 60, 53, 56, 44, 35, 42, 50, 40, 44, 32, 40, 34, 31, 25, 19),
    (58, 61, 57, 45, 30, 33, 31, 39, 41, 29, 27, 21, 16, 23, 9, 13),
    (51, 57, 54, 37, 35, 42, 33, 20, 35, 34, 21, 18, 11, 8, 0, -10),
    (42, 43, 47, 32, 25, 27, 14, -2, 0, -3, -2, -1, -7, -7, -19, -15),
    (16, 15, 14, 7, 9, 8, 1, 10, 14, 12, 9, 16, 6, 1, -3, -14),
    (21, 23, 18, 16, 17, 16, 21, 12, 17, 9, 15, 14, 6, 0, -2, -15),
    (31, 26, 20, 16, 20, 13, 16, 13, 12, 10, 14, 0, 6, -5, -6, -13),
    (21, 22, 24, 12, 11, 12, 1, 1, 14, 18, 11, 3, -7, -16, -13, -19),
    (29, 24, 24, 17, 11, 11, 11, 8, 5, 8, 3, -7, -10, -23, -26, -38),
    (33, 33, 29, 14, 11, 6, 5, 10, 12, 2, -2, -9, -10, -24, -38, -38),
    (48, 36, 21, 16, 3, 6, 0, -2, -4, -1, -11, -20, -21, -31, -48, -47),
    (48, 29, 24, 11, -4, 0, -3, -18, -20, -15, -27, -43, -42, -55, -57, -55),
])[::-1] / 1000.0  # fmt: skip
CELL, EDGE = 0.25, 1.50  # metres between two of them, and how far the litter reaches
HEARTH, ROUND = (-1.75, 0.0, 0.46, 0.42), 0.17  # its middle, half of what it covers, and its corners
BLOCK = 0.205  # the radius of the anvil's block
DUST = (512, 1024, 0.0007)  # rows and columns of its chart, and metres of a texel
EARTH, BLACK = np.array([0.30, 0.225, 0.16]), np.array([0.125, 0.117, 0.112])  # tints of the dust
SMITH, HELPER = np.array([-0.64, 0.0]), np.array([0.80, 0.0])  # their feet keep the ground clear


def ground(x, y):
    """The height of the yard, in the same triangles as the ground itself."""
    u, v = (np.asarray(x) + 2.0) / CELL, (np.asarray(y) + 2.0) / CELL
    i, j = (np.clip(np.floor(w).astype(int), 0, 14) for w in (u, v))
    u, v = u - i, v - j
    a, b, c, d = GROUND[j, i], GROUND[j, i + 1], GROUND[j + 1, i], GROUND[j + 1, i + 1]
    return np.where(u > v, a + u * (b - a) + v * (d - b), a + v * (c - a) + u * (d - c))


def apart(x, y):
    """How far a place lies from the block and from the hearth, below nothing
    inside of them. The corners of the hearth are round."""
    dx, dy = np.abs(x - HEARTH[0]) - HEARTH[2] + ROUND, np.abs(y - HEARTH[1]) - HEARTH[3] + ROUND
    outside = np.hypot(np.clip(dx, 0, None), np.clip(dy, 0, None))
    return np.hypot(x, y) - BLOCK, outside + np.minimum(np.maximum(dx, dy), 0) - ROUND


def density(x, y):
    """From 1 beside the anvil and the hearth down to nothing."""
    block, hearth = (np.clip(d, 0, None) for d in apart(x, y))
    near = np.maximum(np.exp(-((block / 0.38) ** 1.6)), np.exp(-((hearth / 0.30) ** 1.5)))
    way = 0.55 * np.exp(-((y / 0.34) ** 2)) * ease(0.3, -0.2, x)
    feet = 1 - 0.30 * sum(np.exp(-(((x - f[0]) / 0.17) ** 2) - (((y - f[1]) / 0.24) ** 2)) for f in (SMITH, HELPER))
    return np.clip(np.maximum(near, way) * feet, 0, 1) * ease(EDGE, 0.95, np.hypot(x, y))


def dust_chart():
    """Pale, so that a tint can make it black dust or the earth of the yard."""
    h, w, texel = DUST
    grit, fine = objects.noise(921, h, w, (1.6, 1.6)), objects.noise(922, h, w, (0.8, 0.8))
    soft, cloud = objects.noise(923, h, w, (12, 12)), objects.noise(924, h, w, (60, 60))
    crumb = np.clip(objects.noise(925, h, w, (2.0, 2.0)) + 0.35 * soft - 1.9, 0, 0.5) / 0.5
    pale = np.clip(objects.noise(926, h, w, (1.7, 1.7)) - 2.4, 0, 0.4) / 0.4
    tone = 1 + 0.15 * grit + 0.06 * fine + 0.10 * soft + 0.08 * cloud
    colour = np.full(3, 176.0) * np.clip(tone, 0.3, 1.4)[:, :, None]
    colour = mix(mix(colour, np.array([46.0, 44, 43]), 0.9 * crumb), np.array([250.0, 248, 244]), 0.8 * pale)
    height = 0.00025 * grit + 0.0007 * soft + 0.0006 * crumb
    return smithy.plainer(objects.chart(colour, np.full((h, w), 0.95), height, (texel, texel)))


def dust():
    """A thin skin that comes out of the ground where much has fallen. Small
    lumps tear its edge, so that it ends in crumbs and not in a line."""
    line = np.linspace(-EDGE, EDGE, 197)
    x, y = np.meshgrid(line, line, indexing="ij")
    p = np.stack([x, y, 0 * x], axis=-1)
    n, m, grain = rough_lumps(p, 0.17, 1), rough_lumps(p, 0.05, 2), lumps(p, 0.017, 3)
    much, (block, hearth) = density(x, y), apart(x, y)
    high = 0.0080 * much + 0.0030 * n * (0.3 + much) + 0.0018 * m + 0.0020 * grain - 0.0048
    # Feet push it against the block and the hearth.
    foot = np.exp(-((np.clip(block, 0, None) / 0.035) ** 2)) + np.exp(-((np.clip(hearth, 0, None) / 0.040) ** 2))
    high += foot * (0.006 + 0.005 * n)
    high = np.where(np.hypot(x, y) > EDGE - 0.05, -0.02, np.maximum(high, -0.02))
    p[..., 2] = ground(x, y) + high
    black = ease(-0.0005, 0.0030, high)
    tone = mix(EARTH * (1 + 0.15 * n)[..., None], BLACK * (1 + 0.18 * n + 0.12 * m)[..., None], black)
    uv = np.stack([x / DUST[1], y / DUST[0]], axis=-1) / DUST[2]
    vertices, triangles = smithy.sheet(p, uv, 1.0, np.clip(tone, 0.02, 1.95))
    # What lies below the ground, the block or the hearth is left out.
    seen = (high > -0.003) & (block > -0.03) & (hearth > -0.10)
    used, inverse = np.unique(triangles[seen.ravel()[triangles].any(axis=1)], return_inverse=True)
    return smithy.thrifty(vertices[used], inverse.reshape(-1, 3).astype("<u4"))


def spots(rng, many, near=0.0, floor=0.0):
    """Places that follow the density and keep off the block and the hearth."""
    out = np.empty((0, 2))
    while len(out) < many:
        p = rng.uniform(-EDGE, EDGE, (20000, 2))
        clear = np.minimum(*apart(*p.T)) > 0.012
        p = p[clear & (rng.random(len(p)) < density(*p.T) ** 1.3 + floor * (np.hypot(*p.T) < EDGE - 0.1))]
        if near:
            for q in p:
                if len(out) < many and (not len(out) or np.square(out - q).sum(axis=1).min() > near**2):
                    out = np.vstack([out, q])
        else:
            out = np.vstack([out, p])
    return out[:many]


def flakes(rng, many, largest, floor, looks):
    """Scale or crumbs of charcoal: thin pieces that lie flat or stand up a
    little. They have only an upper side, five corners about a middle. looks
    are the colours and the roughness of one kind in each row."""
    at = spots(rng, many, 0.0, floor)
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
    v[:, :, 8:11] = (look[:, :3] * rng.uniform(0.5, 1.0, (many, 1)))[:, None]
    v[:, :, 12:14] = smithy.dust_at(points[..., 0] * 4, points[..., 1] * 4)
    k = np.arange(5)
    one = np.column_stack([k, (k + 1) % 5, np.full(5, 5)])
    return smithy.thrifty(v.reshape(-1, 16), (one + 6 * np.arange(many)[:, None, None]).reshape(-1, 3).astype("<u4"))


def bits(rng, many, sizes, build, near, floor, tones, ash=0.0):
    """Charcoal or cinders, half trodden into the dust."""
    at = spots(rng, many, near, floor)
    long = sizes[0] + (sizes[1] - sizes[0]) * rng.random(many) ** 2.2
    size = np.column_stack([long * rng.uniform(0.5, 0.85, many), long * rng.uniform(0.40, 0.70, many), long])
    z = ground(*at.T) + np.minimum(0.16 * size[:, 1] + 0.002, 0.020 - 0.5 * size[:, 1])
    tone = tones[rng.integers(0, len(tones), many)] * rng.uniform(0.8, 1.2, (many, 1))
    return smithy.thrifty(*smithy.coals(rng, np.column_stack([at, z]), size, tone, build, 0.18, ash), 1)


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
    rusty = np.array([0.95, 0.72, 0.55])
    return smithy.bar("Nail", path, [0, 1.0, 0], broad, 0.7 * broad, smithy.dust_at, 6, 0.45, tint=rusty)


def shoe():
    """Worn out: the calkins are ground down and rust sits on it."""
    vertices, triangles = iron.piece(iron.STAGES - 1, 1.0)
    vertices = vertices.copy()
    vertices[:, 0] = np.minimum(vertices[:, 0], 0.0065)
    n = rough_lumps(vertices[:, :3], 0.02, 5)
    vertices[:, 8:11] = np.clip(np.array([1.15, 0.72, 0.48]) * (1 + 0.25 * n)[:, None], 0.05, 1.95)
    vertices[:, 3] = 1.0
    vertices[:, 12:14] = smithy.dust_at(vertices[:, 1], vertices[:, 2])
    return vertices, triangles


def main():
    rng = np.random.default_rng(29)
    coal = np.array([[0.85, 0.85, 0.87], [1.0, 0.98, 0.95]])
    rust = np.array([[1.6, 1.25, 0.95], [1.15, 1.05, 1.0], [1.9, 1.7, 1.45]])
    bright, dull, black = (1.95, 1.95, 1.95, 0.45), (0.95, 0.90, 0.88, 0.75), (0.75, 0.75, 0.77, 0.90)
    things = [flakes(rng, 1300, 0.0062, 0.0, (bright, dull, dull)),
              flakes(rng, 1400, 0.0095, 0.010, (black,)),
              bits(rng, 240, (0.006, 0.026), smithy.BIT, 0.020, 0.012, coal),
              bits(rng, 46, (0.012, 0.030), smithy.LUMP, 0.05, 0.02, rust, 0.3)]  # fmt: skip
    things.append(smithy.thrifty(*lying(shoe(), (-0.30, 0.62), 2.2)))
    for _ in range(9):
        a, far, turn, roll = rng.uniform((0, 0.27, 0, 0), (TAU, 0.80, TAU, TAU))
        at = far * np.cos(a), far * np.sin(a)
        things.append(smithy.thrifty(*lying(nail(rng), at, turn, roll, 0.0015, 0.0)))
    skin = dust()
    objects.write(Path(sys.argv[-1]), [("other", dust_chart(), [skin]), ("other", smithy.coal_chart(), things)])
    p = np.concatenate([v[:, :3] for v, _ in [skin, *things]])
    high, far = p[:, 2] - ground(p[:, 0], p[:, 1]), np.hypot(p[:, 0], p[:, 1])
    print(f"At most {1000 * high.max():.0f} mm above the ground, within {far.max():.2f} m")


if __name__ == "__main__":
    main()
