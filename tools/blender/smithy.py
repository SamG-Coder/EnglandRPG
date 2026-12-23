"""Shapes and charts that the things of an open forge share.

forge.py, bellows.py, anvil.py, tub.py, smith_tools.py, iron.py,
coal_basket.py, shelter.py and forge_litter.py build on it. Lengths are in
metres.
"""
import numpy as np

import hewn
import objects
from hewn import TAU, ease, mix
from holding_build_maps import Field
from holding_wood import hardwood

TABLE = np.random.default_rng(1368).uniform(-1, 1, (64, 64, 64))


def lumps(p, size, seed=0):
    """Smooth noise in space, from -1 to 1. Its bumps are about this large."""
    q = np.asarray(p, dtype=float) / size + np.array([17.31, 5.17, 9.73]) * (seed + 1)
    i = np.floor(q).astype(int)
    f = q - i
    f = f * f * (3 - 2 * f)
    total = 0.0
    for a in (0, 1):
        for b in (0, 1):
            for c in (0, 1):
                part = np.where([a, b, c], f, 1 - f).prod(axis=-1)
                total = total + part * TABLE[(i[..., 0] + a) % 64, (i[..., 1] + b) % 64, (i[..., 2] + c) % 64]
    return total


def rough_lumps(p, size, seed=0):
    """The same with smaller bumps on the larger ones."""
    more = 0.5 * lumps(p, 0.47 * size, seed + 7) + 0.25 * lumps(p, 0.21 * size, seed + 13)
    return (lumps(p, size, seed) + more) / 1.4


def fold(x):
    """Runs from 0 to 1 and back, so that a part of a chart can go on without a seam."""
    return np.abs((np.asarray(x, dtype=float) + 1) % 2 - 1)


def unit(v):
    v = np.asarray(v, dtype=float)
    return v / np.linalg.norm(v, axis=-1, keepdims=True)


def turns(yaw, lean, roll):
    """Turns about Z, then Y, then the piece's own Z, for many pieces at once."""
    def about(a, i, j):
        m = np.zeros((*np.shape(a), 3, 3))
        m[..., [0, 1, 2], [0, 1, 2]] = 1
        m[..., i, i] = m[..., j, j] = np.cos(a)
        m[..., i, j], m[..., j, i] = -np.sin(a), np.sin(a)
        return m

    return about(yaw, 0, 1) @ about(lean, 2, 0) @ about(roll, 0, 1)


def thrifty(vertices, triangles, less=0):
    """What rough things need: a tenth of a millimetre, a degree and shades of
    three per cent. It keeps the files small. Crumbs need less."""
    out = np.array(vertices, dtype="<f4")
    for at, digits in ((slice(0, 3), 13), (slice(3, 4), 5), (slice(4, 7), 6), (slice(12, 14), 11)):
        digits -= less
        out[:, at] = np.round(out[:, at] * 2.0**digits) / 2.0**digits
    part, power = np.frexp(out[:, 8:11])
    out[:, 8:11] = np.ldexp(np.round(part * 32) / 32, power)
    return out, triangles


def plainer(planes, shades=(10, 18, 32), up=54):
    """Fewer shades in a chart of something rough, for the size of the file."""
    for plane, step in zip(planes, shades, strict=True):
        part = plane[:, :, :3].astype(int)
        step = np.array([step, step, up if plane is planes[1] else step])
        part = 128 + step * np.round((part - 128) / step)
        plane[:, :, :3] = np.clip(part, 0, 255)
    return planes


class Swarm:
    """Many pieces of one build: a box of a few cells whose points are moved.
    If they lie in something with their back, what is behind can be left out."""

    def __init__(self, *cells, back=-2.0):
        stock = hewn.Stock(*(np.linspace(-1, 1, n + 1) for n in cells))
        self.at = stock.points
        seen = self.at[stock.quads][:, :, 2].mean(axis=1) > back
        self.around, ways = stock.quads[seen], stock.ways[seen]
        keys, corner = np.unique(6 * self.around + ways[:, None], return_inverse=True)
        self.node, self.way = np.divmod(keys, 6)
        self.quads = corner.reshape(-1, 4)

    def shell(self, points, uv, rough=1.0, tint=1.0, crisp=True):
        """points is (pieces, points, 3) and uv (pieces, corners, 2). rough and
        tint are for each corner. Crisp pieces have sharp edges between sides."""
        many, count = len(points), len(self.node)
        faces, size = (self.quads, count) if crisp else (self.around, len(self.at))
        q = (points[:, self.node] if crisp else points)[:, faces]
        flat = np.cross(q[:, :, 2] - q[:, :, 0], q[:, :, 3] - q[:, :, 1])
        share = np.zeros((size, len(faces)))
        np.add.at(share, (faces, np.arange(len(faces))[:, None]), 1)
        normal = unit(np.einsum("nq,pqc->pnc", share, flat) + 1e-15)
        out = np.zeros((many, count, 16), dtype="<f4")
        out[:, :, :3] = points[:, self.node]
        out[:, :, 4:7] = normal if crisp else normal[:, self.node]
        out[:, :, 3], out[:, :, 7], out[:, :, 14] = rough, 0.04, -1
        out[:, :, 8:11], out[:, :, 12:14] = tint, uv
        one = self.quads[:, [0, 1, 2, 0, 2, 3]].reshape(-1, 3)
        triangles = (one + count * np.arange(many)[:, None, None]).reshape(-1, 3)
        return out.reshape(-1, 16), triangles.astype("<u4")


def sheet(points, uv, rough=1.0, tint=1.0):
    """An open skin over a grid of points, (rows, columns, 3). It looks to the
    side from which rows and columns run like X and Y."""
    p = np.asarray(points, dtype=float)
    rows, columns = p.shape[:2]
    i, j = np.meshgrid(np.arange(rows - 1), np.arange(columns - 1), indexing="ij")
    a = i * columns + j
    quads = np.stack([a, a + columns, a + columns + 1, a + 1], axis=-1).reshape(-1, 4)
    q = p.reshape(-1, 3)[quads]
    flat = np.cross(q[:, 2] - q[:, 0], q[:, 3] - q[:, 1])
    normal = np.zeros((rows * columns, 3))
    np.add.at(normal, quads, flat[:, None])
    out = np.zeros((rows, columns, 16), dtype="<f4")
    out[..., :3], out[..., 4:7] = p, unit(normal + 1e-15).reshape(rows, columns, 3)
    out[..., 3], out[..., 7], out[..., 14] = rough, 0.04, -1
    out[..., 8:11], out[..., 12:14] = tint, uv
    return out.reshape(-1, 16), quads[:, [0, 1, 2, 0, 2, 3]].reshape(-1, 3).astype("<u4")


# Charcoal

COAL = 512  # texels of its chart, each way
GRAIN = 0.00015  # metres of a texel on the sides and on the broken ends
DUST = 0.0004  # and of one on the dust


def coal_chart():
    """Wood that has become charcoal: its sides in the upper half, with the
    grain along the rows, then a broken end and dust with ash."""
    n = COAL // 2
    fibre = objects.noise(501, n, COAL, (30, 0.8))
    band = objects.noise(502, n, COAL, (90, 3.5))
    cloud = objects.noise(503, n, COAL, (30, 20))
    fine = objects.noise(504, n, COAL, (0.8, 0.8))
    rng = np.random.default_rng(505)
    crack = np.zeros((n, COAL))
    v, u = np.mgrid[0:n, 0:COAL]
    for _ in range(44):
        # It shrinks and opens across the grain, in steps along the fibres.
        x, y, long = rng.uniform(0, COAL), rng.uniform(0, n), rng.uniform(14, 75)
        way = 5 * np.sin((v - y) / rng.uniform(5, 11)) + 0.18 * (v - y) * rng.normal(0, 1) + 3 * band[:, [int(x)]]
        off = (u - x - way + COAL / 2) % COAL - COAL / 2
        far = np.abs((v - y + n / 2) % n - n / 2)
        crack = np.maximum(crack, np.exp(-((off / rng.uniform(0.8, 1.9)) ** 2)) * ease(long, 0.4 * long, far))
    for _ in range(26):
        x, y, long = rng.uniform(0, COAL), rng.uniform(0, n), rng.uniform(40, 190)
        off = (v - y - 1.5 * np.sin(u / 23 + y) + n / 2) % n - n / 2
        far = np.abs((u - x + COAL / 2) % COAL - COAL / 2)
        crack = np.maximum(crack, np.exp(-((off / rng.uniform(0.7, 1.5)) ** 2)) * ease(long, 0.3 * long, far))
    tone = 1 + 0.16 * fibre + 0.12 * band + 0.12 * cloud + 0.07 * fine - 0.70 * crack
    side = (np.array([41, 40, 41]) * np.clip(tone, 0.2, 1.7)[:, :, None],
            np.clip(0.60 - 0.05 * fibre - 0.05 * cloud + 0.25 * crack, 0.38, 0.95),
            0.00002 * fibre + 0.00003 * band - 0.00028 * crack)  # fmt: skip

    y, x = np.mgrid[0:n, 0:n] - 0.31 * n
    bend, fine = objects.noise(506, n, n, (26, 26)), objects.noise(507, n, n, (0.8, 0.8))
    far, angle = np.hypot(x, y) + 3.0 * bend, np.arctan2(y, x)
    ring = 0.5 + 0.5 * np.cos(far * TAU / 9.5 + 1.4 * np.sin(far / 17))
    ray = np.interp(angle % TAU, np.linspace(0, TAU, 260), rng.normal(size=260))
    split = np.zeros((n, n))
    for turn in rng.uniform(0, TAU, 9):
        off = (angle - turn - 0.10 * np.sin(far / 19 + turn) + np.pi) % TAU - np.pi
        split = np.maximum(split, np.exp(-((off * far / rng.uniform(1.0, 2.6)) ** 2)) * (np.abs(off) < 1))
    lump = objects.noise(508, n, n, (6, 6))
    tone = 0.92 + 0.14 * ring + 0.10 * ray + 0.10 * fine + 0.10 * lump - 0.62 * split
    end = (np.array([39, 38, 38]) * np.clip(tone, 0.2, 1.7)[:, :, None], np.clip(0.74 + 0.05 * lump, 0.5, 0.95),
           0.00004 * ring + 0.00009 * lump + 0.00002 * fine - 0.00035 * split)  # fmt: skip

    grit, soft = objects.noise(509, n, n, (1.4, 1.4)), objects.noise(510, n, n, (9, 9))
    speck = np.clip(objects.noise(511, n, n, (1.1, 1.1)) + 0.5 * soft - 1.6, 0, 1)
    tone = 1 + 0.20 * grit + 0.12 * soft + 0.10 * objects.noise(512, n, n, (0.8, 0.8))
    dust = np.array([58, 55, 52]) * np.clip(tone, 0.3, 1.8)[:, :, None]
    dust = (mix(dust, np.array([150, 144, 134.0]), 0.8 * speck), np.full((n, n), 0.95), 0.00022 * grit + 0.0004 * soft)
    planes = [np.empty((COAL, COAL, 4), dtype=np.uint8) for _ in range(3)]
    for plane, a, b, c in zip(planes, objects.chart(*side, (GRAIN, GRAIN)), objects.chart(*end, (GRAIN, GRAIN)),
                              objects.chart(*dust, (DUST, DUST)), strict=True):  # fmt: skip
        plane[:n], plane[n:, :n], plane[n:, n:] = a, b, c
    return plainer(planes)


def dust_at(x, y):
    """The place on the chart of charcoal for dust, in metres."""
    wide = 0.94 * 0.5
    u, v = (0.515 + wide * fold(np.asarray(a) / (COAL * wide * DUST)) for a in (x, y))
    return np.stack([u, v], axis=-1)


CHUNK = Swarm(3, 3, 4)
LUMP = Swarm(2, 2, 3)
BIT = Swarm(2, 2, 2)


def chunks(rng, size, build=CHUNK):
    """Broken charcoal with its grain along Z. size holds the lengths of every
    piece in metres. It splits along the grain and snaps across it."""
    a, b, c = build.at.T
    many, one = len(size), len(a)
    k = rng.uniform(-1, 1, (many, 9, 1))
    x = a * (1 + 0.30 * k[:, 0] * b + 0.16 * k[:, 1] * c) + 0.16 * k[:, 2] * c
    y = b * (1 + 0.26 * k[:, 3] * a + 0.16 * k[:, 4] * c)
    # One side in two is the outside of the branch.
    y = y - (k[:, 5] > 0) * 0.30 * a * a * (b > 0.9)
    snapped = np.abs(c) > 0.99
    z = c + snapped * (0.22 * k[:, 6] * a + 0.22 * k[:, 7] * b + rng.normal(0, 0.09, (many, one)))
    out = np.stack([x, y, z], axis=-1)
    corner = (np.abs(a) + np.abs(b) + np.abs(c)) > 2.9
    out *= np.where(corner, 1 - 0.42 * rng.random((many, one)) ** 2, 1)[:, :, None]
    out += rng.normal(0, 0.035, (many, one, 3)) * [1, 1, 0.5]
    return 0.5 * out * np.asarray(size)[:, None]


def coal_uv(rng, points, build=CHUNK):
    p = points[:, build.node]
    many = len(points)
    shift = rng.random((many, 1, 2))
    across = np.where(build.way // 2 == 0, p[:, :, 1], p[:, :, 0])
    side = np.stack([shift[:, :, 0] + p[:, :, 2] / (COAL * GRAIN),
                     0.05 + 0.40 * shift[:, :, 1] + 0.7 * across / (COAL * GRAIN)], axis=-1)  # fmt: skip
    side[:, :, 1] = 0.004 + 0.492 * fold((side[:, :, 1] - 0.004) / 0.492)
    end = np.stack([0.17 + 0.16 * shift[:, :, 0] + p[:, :, 0] / (COAL * GRAIN),
                    0.67 + 0.16 * shift[:, :, 1] + p[:, :, 1] / (COAL * GRAIN)], axis=-1)  # fmt: skip
    end[:, :, 0] = np.clip(end[:, :, 0], 0.004, 0.496)
    end[:, :, 1] = np.clip(end[:, :, 1], 0.504, 0.996)
    return np.where((build.way // 2 == 2)[None, :, None], end, side)


def coals(rng, at, size, tint, build=CHUNK, lean=0.45, ash=0.0):
    """Pieces of charcoal that lie at these places, mostly on their long side."""
    many = len(at)
    shape = chunks(rng, size, build)
    turn = turns(rng.uniform(0, TAU, many), TAU / 4 + rng.normal(0, lean, many), rng.uniform(0, TAU, many))
    points = np.einsum("pij,pnj->pni", turn, shape) + np.asarray(at)[:, None]
    tint = np.broadcast_to(tint, (many, 3))[:, None] * np.ones((1, len(build.node), 1))
    if ash:
        # White ash stays on what looks up.
        rim = np.clip(np.einsum("pij,pnj->pni", turn, unit(shape))[:, build.node, 2], 0, 1)
        tint = mix(tint, np.array([4.6, 4.4, 4.0]), ash * rim**2 * rng.random((many, len(build.node))) ** 2)
    return build.shell(points, coal_uv(rng, shape, build), 1.0, np.minimum(tint, 1.95))


def scattered(rng, many, near, spread, density):
    """Places in the plane that keep off each other. density(x, y) from 0 to 1
    says how likely one is there."""
    kept = np.empty((0, 2))
    for _ in range(60):
        new = spread(rng, 4 * many)
        new = new[rng.random(len(new)) < density(new[:, 0], new[:, 1])]
        for p in new:
            if len(kept) == many:
                return kept
            if not len(kept) or np.square(kept - p).sum(axis=1).min() > near**2:
                kept = np.vstack([kept, p])
    return kept


# Rubble

ROCK = Swarm(6, 6, 4)
SET = Swarm(5, 5, 4, back=-0.1)  # one that lies in a wall and looks along +Z


def rocks(rng, size, build=ROCK, blunt=16.0, lean=0.10):
    """Broken stones, (pieces, points, 3): a box with leaning faces and corners
    that are knocked off. size holds the lengths of every piece."""
    way = np.tan(build.at * 0.72)
    way = unit(way)
    many = len(size)
    faces = np.concatenate([np.eye(3), -np.eye(3)])
    lean = unit(faces + rng.normal(0, lean, (many, 6, 3)))
    far = rng.uniform(0.88, 1.0, (many, 6))
    cut = unit(rng.choice([-1.0, 1.0], (many, 7, 3)) * rng.uniform(0.35, 1.0, (many, 7, 3)))
    lean = np.concatenate([lean, cut], axis=1)
    far = np.concatenate([far, rng.uniform(1.02, 1.32, (many, 7))], axis=1)
    reach = np.clip(np.einsum("pjc,nc->pnj", lean, way) / far[:, None], 0, None)
    r = (reach**blunt).sum(axis=2) ** (-1 / blunt)
    points = way * r[:, :, None] * 0.5
    seed = rng.integers(0, 40, many)
    bump = np.stack([rough_lumps(p + 3 * k, 0.45, k) for p, k in zip(points, seed, strict=True)])
    return points * (1 + 0.045 * bump)[:, :, None] * np.asarray(size)[:, None]


# Iron from the forge

def scale(h, w, pitch, seed, bright=0.0, blow=0.012, rust=1.0):
    """Forged iron under its black scale. Where bright is 1 it is rubbed clean.
    blow is how wide the marks of the hammer are, in metres."""
    px, py = pitch
    mark = objects.noise(seed, h, w, (blow / px, blow / py))
    cloud = objects.noise(seed + 1, h, w, (2.4 * blow / px, 2.4 * blow / py))
    spot = objects.noise(seed + 2, h, w, (0.0011 / px, 0.0011 / py))
    fine = objects.noise(seed + 3, h, w, (0.8, 0.8))
    flake = ease(0.2, 0.9, 0.6 * spot + 0.5 * cloud)
    bright = np.broadcast_to(bright, (h, w))
    bright = ease(0.25, 0.75, bright + 0.16 * mark + 0.10 * cloud + 0.05 * spot) * (bright > 0)
    colour = np.array([52, 51, 53]) * (1 + 0.06 * cloud + 0.06 * fine + 0.05 * mark)[:, :, None]
    colour = mix(colour, np.array([82, 74, 68]) * (1 + 0.10 * fine)[:, :, None], 0.55 * flake)
    rust = rust * np.clip(0.5 * spot + 0.5 * cloud - 0.85, 0, 1) * (1 - bright)
    colour = mix(colour, np.array([96, 63, 42]) * (1 + 0.12 * fine)[:, :, None], 0.7 * rust)
    colour = mix(colour, np.array([172, 170, 166]) * (1 + 0.03 * fine + 0.03 * mark)[:, :, None], bright)
    rough = 0.56 + 0.10 * flake + 0.22 * rust + 0.03 * fine
    rough = rough + (0.27 + 0.03 * mark + 0.02 * fine - rough) * bright
    metal = (0.42 - 0.20 * flake - 0.35 * rust) * (1 - bright) + bright
    height = 0.00016 * mark * (1 - 0.55 * bright) + (0.00005 * flake + 0.00004 * spot) * (1 - bright)
    return colour, np.clip(rough, 0.12, 1), height, np.clip(metal, 0, 1)


def with_metal(maps, texel):
    """In the order that objects.chart takes them."""
    colour, rough, height, metal = maps
    return colour, rough, height, (texel, texel), metal


BLACK = 0.0005  # metres of a texel of long pieces of black iron


def black_chart(seed, bright=0.0, h=256, w=1024, rust=0.35):
    """Iron with its forge scale. Its length runs along the rows."""
    return hewn.coarse(objects.chart(*with_metal(scale(h, w, (BLACK, BLACK), seed, bright, rust=rust), BLACK)))


def on_black(u, v, row=0.0):
    """Its chart, for metres along the iron and round it."""
    return np.stack([0.004 + u / (BLACK * 1024), 0.004 + (v + row) / (BLACK * 256)], axis=-1)


def smooth(at, x, y):
    """A line through points that does not swing beyond them."""
    step = np.diff(y) / np.diff(x)
    same = step[1:] * step[:-1] > 0
    inner = np.where(same, 2 * step[1:] * step[:-1] / np.where(same, step[1:] + step[:-1], 1), 0)
    slope = np.concatenate([step[:1], inner, step[-1:]])
    k = np.clip(np.searchsorted(x, at) - 1, 0, len(x) - 2)
    d = x[k + 1] - x[k]
    t = np.clip((at - x[k]) / d, 0, 1)
    return ((2 * t**3 - 3 * t**2 + 1) * y[k] + (t**3 - 2 * t**2 + t) * d * slope[k] + (3 * t**2 - 2 * t**3) * y[k + 1]
            + (t**3 - t**2) * d * slope[k + 1])  # fmt: skip


def heart(shells):
    """Volume and centre of closed shells together."""
    total, centre = 0.0, np.zeros(3)
    for vertices, triangles in shells:
        a, b, c = (vertices[triangles[:, i], :3].astype(float) for i in range(3))
        part = (a * np.cross(b, c)).sum(axis=1) / 6
        total += part.sum()
        centre += (part[:, None] * (a + b + c) / 4).sum(axis=0)
    return total, centre / total


def leather(h, w, pitch, seed=41):
    """Greased cowhide, dark from soot and hands, with creases along the rows."""
    cloud = objects.noise(seed, h, w, (70, 26))
    patch = objects.noise(seed + 1, h, w, (12, 7))
    grain = objects.noise(seed + 2, h, w, (1.1, 1.0))
    crease = np.abs(objects.noise(seed + 3, h, w, (26, 2.2)))
    crease = np.clip(0.30 - crease, 0, 0.30) / 0.30
    net = np.clip(0.22 - np.abs(objects.noise(seed + 4, h, w, (4.2, 3.2))), 0, 0.22) / 0.22
    colour = np.array([70, 53, 41]) * (1 + 0.10 * cloud + 0.08 * patch + 0.05 * grain)[:, :, None]
    colour = colour * (1 - 0.30 * crease - 0.16 * net)[:, :, None]
    rough = 0.58 + 0.05 * cloud + 0.04 * patch + 0.10 * crease
    height = 1.6e-5 * grain - 9.0e-5 * crease - 4.0e-5 * net + 5.0e-5 * patch
    return objects.chart(colour, np.clip(rough, 0.3, 0.95), height, pitch)


# Things that are drawn out: bars, sticks and heads of hammers

def bar(name, path, side, wide, thick, place, around=20, corner=0.35, dents=0.0, seed=0, tint=1.0):
    """A bar along a path. side says which way its width goes. A corner of 1
    makes it round and a small one square. place(along, round) gives the chart
    for metres along it and round it. Its ends are blunt."""
    path = np.asarray(path, dtype=float)
    count = len(path)
    side = np.broadcast_to(np.asarray(side, dtype=float), path.shape)
    step = unit(np.gradient(path, axis=0))
    out = unit(np.cross(step, side))
    side = np.cross(out, step)
    q = (np.arange(around) + 0.5) * TAU / around
    a, b = (np.sign(v) * np.abs(v) ** corner for v in (np.cos(q), np.sin(q)))
    wide, thick = (0.5 * np.broadcast_to(v, count)[:, None] for v in (wide, thick))
    blow = 1 + dents * objects.noise(seed, count, around, (2.0, 2.2)) if dents else 1.0
    rings = path[:, None] + (wide * a * blow)[..., None] * side[:, None] + (thick * b * blow)[..., None] * out[:, None]
    round_ = np.append(0, np.cumsum(np.linalg.norm(np.diff(rings, axis=1, append=rings[:, :1]), axis=2).max(axis=0)))
    run = np.append(0, np.cumsum(np.linalg.norm(np.diff(path, axis=0), axis=1)))
    # Two smaller rings close each end.
    deep = [min(wide[k, 0], thick[k, 0]) for k in (0, -1)]
    head = [path[0] + k * (rings[0] - path[0]) - step[0] * d * deep[0] for k, d in ((0.60, 0.24), (0.92, 0.10))]
    foot = [path[-1] + k * (rings[-1] - path[-1]) + step[-1] * d * deep[1] for k, d in ((0.92, 0.10), (0.60, 0.24))]
    rings = np.concatenate([head, rings, foot])
    before, after = run[0] - np.array([0.45, 0.1]) * deep[0], run[-1] + np.array([0.1, 0.45]) * deep[1]
    u, v = np.meshgrid(np.concatenate([before, run, after]) - before[0], round_, indexing="ij")
    return objects.shell(name, rings, place(u, v), 1.0, tint)


def studs(at, out, size, place, tint=1.0, around=8, high=0.34):
    """Many heads of nails at once. size is the breadth of each. Their edges
    lie a little in what they hold. place(k) gives the middle on the chart."""
    at, out = np.asarray(at, dtype=float), unit(out)
    many = len(at)
    size = np.broadcast_to(size, many)
    side = unit(np.cross(out, np.where(np.abs(out[:, 2:]) < 0.6, [[0, 0, 1.0]], [[1.0, 0, 0]])))
    up = np.cross(out, side)
    rng = np.random.default_rng(many)
    q = np.arange(around) * TAU / around + rng.uniform(0, 1, (many, 1))
    shape = 0.5 * size[:, None] * (1 + 0.10 * rng.normal(size=(many, around)))
    rows = [(-0.12, 1.0), (0.10, 0.96), (0.26, 0.62)]
    points = [at[:, None] + (h * high * 2 * size)[:, None, None] * out[:, None]
              + (r * shape * np.cos(q))[..., None] * side[:, None] + (r * shape * np.sin(q))[..., None] * up[:, None]
              for h, r in rows]  # fmt: skip
    points = np.concatenate([*points, at[:, None] + (0.31 * high * 2 * size)[:, None, None] * out[:, None]], axis=1)
    one = []
    for r in range(2):
        for k in range(around):
            a, b = r * around + k, r * around + (k + 1) % around
            one += [(a, b, b + around), (a, b + around, a + around)]
    one += [(2 * around + k, 2 * around + (k + 1) % around, 3 * around) for k in range(around)]
    one = np.array(one)
    p = points[:, one]
    flat = np.cross(p[:, :, 1] - p[:, :, 0], p[:, :, 2] - p[:, :, 0])
    normal = np.zeros_like(points)
    for c in range(3):
        for k in range(len(one)):
            normal[:, one[k, c]] += flat[:, k]
    v = np.zeros((many, points.shape[1], 16), dtype="<f4")
    v[:, :, :3], v[:, :, 4:7] = points, unit(normal + 1e-15)
    v[:, :, 3], v[:, :, 7], v[:, :, 14] = 1, 0.04, -1
    v[:, :, 8:11] = np.asarray(tint) * rng.uniform(0.8, 1.2, (many, 1, 1))
    here = points - at[:, None]
    middle = np.array([place(k) for k in range(many)])
    v[:, :, 12] = middle[:, None, 0] + np.einsum("pnj,pj->pn", here, side) * middle[:, None, 2]
    v[:, :, 13] = middle[:, None, 1] + np.einsum("pnj,pj->pn", here, up) * middle[:, None, 3]
    triangles = (one + points.shape[1] * np.arange(many)[:, None, None]).reshape(-1, 3).astype("<u4")
    return v.reshape(-1, 16), triangles


def ash(w, h, broad, long, palms=(), seed=2731, first=250):
    """Ash with its grain along the rows, broad and long in metres. palms are
    (middle, half the length, strength) of the places where hands go."""
    f = Field("carved", {"carved": (928, h, 0.380, long, seed, 1)})
    height, tint, hue, _ = (field[:, first : first + w].astype(float) for field in hardwood(f, carved=True))
    z = (np.arange(h)[:, None] + 0.5) / h * long
    cloud = objects.noise(seed + 1, h, w, (50, 60))
    fibre = objects.noise(seed + 2, h, w, (0.7, 9))
    pore = np.clip(objects.noise(seed + 3, h, w, (0.7, 4)) - 1.3, 0, 1)
    tint = tint + 0.12 * fibre - 0.40 * pore
    height = height + 0.00002 * fibre - 0.00006 * pore
    colour = np.array([134, 111, 82]) * np.clip(0.45 + 0.55 * tint, 0.3, 1.4)[:, :, None]
    colour *= 1 + hue[:, :, None] * np.array([0.10, 0.0, -0.16])
    palm = sum((k * np.exp(-(((z - at) / half) ** 4)) for at, half, k in palms), np.zeros((h, 1)))
    palm = np.clip(palm * (0.86 + 0.12 * cloud), 0, 1)
    colour = mix(colour, np.array([72, 54, 38]) * np.clip(0.75 + 0.25 * tint, 0.4, 1.2)[:, :, None], 0.75 * palm)
    dirt = np.clip(0.25 + 0.30 * cloud, 0, 1)
    colour = mix(colour, [58, 50, 42], 0.55 * dirt)
    rough = 0.76 - 0.32 * palm + 0.05 * dirt
    return hewn.coarse(objects.chart(colour, rough, 0.55 * height, (broad / w, long / h)))


def merged(w, h, *parts):
    """One chart out of several. Each part is (row, column, planes)."""
    out = [np.zeros((h, w, 4), dtype=np.uint8) for _ in range(3)]
    out[1][:] = (128, 128, 255, 255)
    for row, column, planes in parts:
        for plane, piece in zip(out, planes, strict=True):
            plane[row : row + piece.shape[0], column : column + piece.shape[1]] = piece
    return out
